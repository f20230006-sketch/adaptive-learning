package com.adaptivelearning.accounts;

import java.time.Instant;

public record UserAccount(
        String id,
        String email,
        String displayName,
        String passwordHash,
        Role role,
        Instant createdAt) {

    public PublicProfile profile() {
        return new PublicProfile(id, email, displayName, role, createdAt);
    }

    public record PublicProfile(String id, String email, String displayName, Role role, Instant createdAt) {}
}
