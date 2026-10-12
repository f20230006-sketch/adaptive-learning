package com.adaptivelearning.accounts;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AccountService {
    private static final SecureRandom RANDOM = new SecureRandom();
    private final AccountRepository repository;
    private final PasswordEncoder encoder;
    private final String adminEmail;
    private final String adminPassword;

    public AccountService(AccountRepository repository, PasswordEncoder encoder,
            @Value("${ADMIN_EMAIL:}") String adminEmail,
            @Value("${ADMIN_PASSWORD:}") String adminPassword) {
        this.repository = repository;
        this.encoder = encoder;
        this.adminEmail = adminEmail;
        this.adminPassword = adminPassword;
    }

    public void bootstrapAdmin() {
        if (adminEmail.isBlank() || adminPassword.isBlank()) return;
        if (adminPassword.length() < 12) {
            throw new IllegalStateException("ADMIN_PASSWORD must be at least 12 characters");
        }
        String email = normalizeEmail(adminEmail);
        repository.byEmail(email).ifPresent(existing -> {
            if (existing.role() != Role.ADMIN) {
                throw new IllegalStateException("ADMIN_EMAIL belongs to a non-admin account");
            }
        });
        if (repository.byEmail(email).isPresent()) return;
        repository.create(email, "Administrator", encoder.encode(adminPassword), Role.ADMIN);
    }

    public LoginResult register(String email, String displayName, String password) {
        String normalizedEmail = normalizeEmail(email);
        validateName(displayName);
        validatePassword(password);
        try {
            UserAccount user = repository.create(normalizedEmail, displayName.trim(),
                    encoder.encode(password), Role.STUDENT);
            return new LoginResult(user.profile(), newSession(user));
        } catch (DuplicateKeyException exception) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email is already registered");
        }
    }

    public LoginResult login(String email, String password) {
        String normalizedEmail = normalizeEmail(email);
        UserAccount user = repository.byEmail(normalizedEmail)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid credentials"));
        if (password == null || !encoder.matches(password, user.passwordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid credentials");
        }
        return new LoginResult(user.profile(), newSession(user));
    }

    public UserAccount.PublicProfile updateName(UserAccount user, String displayName) {
        validateName(displayName);
        return repository.updateName(user.id(), displayName.trim()).profile();
    }

    @Transactional
    public void changePassword(UserAccount user, String oldPassword, String newPassword) {
        if (oldPassword == null || !encoder.matches(oldPassword, user.passwordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Current password is incorrect");
        }
        validatePassword(newPassword);
        repository.updatePassword(user.id(), encoder.encode(newPassword));
    }

    public List<UserAccount.PublicProfile> users() {
        return repository.allUsers().stream().map(UserAccount::profile).toList();
    }

    @Transactional
    public UserAccount.PublicProfile changeRole(UserAccount actor, String userId, Role role) {
        UserAccount target = repository.byId(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
        if (target.id().equals(actor.id())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Cannot change your own role");
        }
        if (target.role() == Role.ADMIN && role != Role.ADMIN && repository.adminCount() <= 1) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Cannot remove the last admin");
        }
        return repository.updateRole(userId, role).profile();
    }

    public UserAccount authenticated(String token) {
        if (token == null || token.length() > 200 || token.isBlank()) return null;
        return repository.bySession(hash(token)).orElse(null);
    }

    public void logout(String token) {
        if (token != null && !token.isBlank() && token.length() <= 200) {
            repository.deleteSession(hash(token));
        }
    }

    private String newSession(UserAccount user) {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        repository.saveSession(hash(token), user.id(), Instant.now().plus(12, ChronoUnit.HOURS));
        return token;
    }

    private static String hash(String token) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(token.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
    }

    private static String normalizeEmail(String email) {
        if (email == null || email.length() > 254 || !email.matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a valid email address");
        }
        return email.trim().toLowerCase(Locale.ROOT);
    }

    private static void validateName(String name) {
        if (name == null || name.isBlank() || name.trim().length() > 80) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Name must contain 1 to 80 characters");
        }
    }

    private static void validatePassword(String password) {
        if (password == null || password.length() < 12 || password.length() > 128) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Password must contain 12 to 128 characters");
        }
    }

    public record LoginResult(UserAccount.PublicProfile user, String token) {}
}
