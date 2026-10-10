package com.adaptivelearning.accounts;

import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
public class AccountController {
    private final AccountService accounts;

    public AccountController(AccountService accounts) {
        this.accounts = accounts;
    }

    @PostMapping("/auth/register")
    public AccountService.LoginResult register(@RequestBody RegisterRequest request) {
        return accounts.register(request.email(), request.displayName(), request.password());
    }

    @PostMapping("/auth/login")
    public AccountService.LoginResult login(@RequestBody LoginRequest request) {
        return accounts.login(request.email(), request.password());
    }

    @GetMapping("/auth/me")
    public UserAccount.PublicProfile me(@AuthenticationPrincipal UserAccount user) {
        return user.profile();
    }

    @PatchMapping("/auth/me")
    public UserAccount.PublicProfile updateMe(@AuthenticationPrincipal UserAccount user,
            @RequestBody UpdateNameRequest request) {
        return accounts.updateName(user, request.displayName());
    }

    @PostMapping("/auth/password")
    public void changePassword(@AuthenticationPrincipal UserAccount user,
            @RequestBody PasswordRequest request) {
        accounts.changePassword(user, request.currentPassword(), request.newPassword());
    }

    @DeleteMapping("/auth/session")
    public void logout(@RequestHeader("Authorization") String authorization) {
        accounts.logout(authorization.startsWith("Bearer ") ? authorization.substring(7) : null);
    }

    @GetMapping("/admin/users")
    public List<UserAccount.PublicProfile> users() {
        return accounts.users();
    }

    @PatchMapping("/admin/users/{id}/role")
    public UserAccount.PublicProfile changeRole(@AuthenticationPrincipal UserAccount actor,
            @PathVariable String id, @RequestBody RoleRequest request) {
        if (request.role() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Role is required");
        }
        return accounts.changeRole(actor, id, request.role());
    }

    public record RegisterRequest(String email, String displayName, String password) {}
    public record LoginRequest(String email, String password) {}
    public record UpdateNameRequest(String displayName) {}
    public record PasswordRequest(String currentPassword, String newPassword) {}
    public record RoleRequest(Role role) {}
}
