package com.adaptivelearning.accounts;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

@Repository
public class AccountRepository {
    private static final RowMapper<UserAccount> USER_MAPPER = (rs, rowNum) -> user(rs);
    private final JdbcTemplate jdbc;

    public AccountRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<UserAccount> byEmail(String email) {
        return jdbc.query("SELECT * FROM app_users WHERE email = ?", USER_MAPPER, email)
                .stream().findFirst();
    }

    public Optional<UserAccount> byId(String id) {
        return jdbc.query("SELECT * FROM app_users WHERE id = ?", USER_MAPPER, id)
                .stream().findFirst();
    }

    public List<UserAccount> allUsers() {
        return jdbc.query("SELECT * FROM app_users ORDER BY created_at DESC", USER_MAPPER);
    }

    public long adminCount() {
        return jdbc.queryForObject("SELECT COUNT(*) FROM app_users WHERE role = 'ADMIN'", Long.class);
    }

    public UserAccount create(String email, String displayName, String passwordHash, Role role) {
        String id = UUID.randomUUID().toString();
        Instant now = Instant.now();
        jdbc.update("INSERT INTO app_users (id, email, display_name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                id, email, displayName, passwordHash, role.name(), Timestamp.from(now));
        return new UserAccount(id, email, displayName, passwordHash, role, now);
    }

    public UserAccount updateName(String id, String displayName) {
        jdbc.update("UPDATE app_users SET display_name = ? WHERE id = ?", displayName, id);
        return byId(id).orElseThrow();
    }

    public UserAccount updateRole(String id, Role role) {
        jdbc.update("UPDATE app_users SET role = ? WHERE id = ?", role.name(), id);
        jdbc.update("DELETE FROM login_sessions WHERE user_id = ?", id);
        return byId(id).orElseThrow();
    }

    public void updatePassword(String id, String passwordHash) {
        jdbc.update("UPDATE app_users SET password_hash = ? WHERE id = ?", passwordHash, id);
        jdbc.update("DELETE FROM login_sessions WHERE user_id = ?", id);
    }

    public void saveSession(String tokenHash, String userId, Instant expiresAt) {
        jdbc.update("INSERT INTO login_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                tokenHash, userId, Timestamp.from(expiresAt));
    }

    public Optional<UserAccount> bySession(String tokenHash) {
        return jdbc.query("""
                SELECT u.* FROM app_users u
                JOIN login_sessions s ON s.user_id = u.id
                WHERE s.token_hash = ? AND s.expires_at > ?
                """, USER_MAPPER, tokenHash, Timestamp.from(Instant.now())).stream().findFirst();
    }

    public void deleteSession(String tokenHash) {
        jdbc.update("DELETE FROM login_sessions WHERE token_hash = ?", tokenHash);
    }

    public void recordAttempt(String userId, String questionId, String skillId, double correctness) {
        jdbc.update("""
                INSERT INTO assessment_events (id, user_id, question_id, skill_id, correctness, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """, UUID.randomUUID().toString(), userId, questionId, skillId, correctness,
                Timestamp.from(Instant.now()));
    }

    public List<Attempt> recentAttempts(String userId) {
        return jdbc.query("""
                SELECT question_id, skill_id, correctness, created_at
                FROM assessment_events WHERE user_id = ?
                ORDER BY created_at DESC LIMIT 20
                """, (rs, rowNum) -> new Attempt(
                rs.getString("question_id"), rs.getString("skill_id"),
                rs.getDouble("correctness"), rs.getTimestamp("created_at").toInstant()), userId);
    }

    public List<SkillSummary> skillSummary() {
        return jdbc.query("""
                SELECT skill_id, COUNT(*) AS attempts, AVG(correctness) AS mean_score
                FROM assessment_events GROUP BY skill_id ORDER BY skill_id
                """, (rs, rowNum) -> new SkillSummary(
                rs.getString("skill_id"), rs.getLong("attempts"), rs.getDouble("mean_score")));
    }

    public long distinctLearners() {
        return jdbc.queryForObject("SELECT COUNT(DISTINCT user_id) FROM assessment_events", Long.class);
    }

    public record Attempt(String questionId, String skillId, double correctness, Instant createdAt) {}
    public record SkillSummary(String skillId, long attempts, double meanScore) {}

    private static UserAccount user(ResultSet rs) throws SQLException {
        return new UserAccount(rs.getString("id"), rs.getString("email"),
                rs.getString("display_name"), rs.getString("password_hash"),
                Role.valueOf(rs.getString("role")), rs.getTimestamp("created_at").toInstant());
    }
}
