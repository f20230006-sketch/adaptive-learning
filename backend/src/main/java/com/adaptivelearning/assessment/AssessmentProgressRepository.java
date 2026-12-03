package com.adaptivelearning.assessment;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class AssessmentProgressRepository {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public AssessmentProgressRepository(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public Optional<AssessmentState> load(String userId) {
        return snapshot(userId).map(Snapshot::state);
    }

    Optional<Snapshot> snapshot(String userId) {
        return jdbc.query("SELECT state_json, updated_at FROM learner_assessments WHERE user_id = ?",
                (rs, rowNum) -> new Snapshot(parse(rs.getString("state_json")), rs.getTimestamp("updated_at")),
                userId).stream().findFirst();
    }

    AssessmentState initialize(String userId, AssessmentState initial) {
        // Serialize assessment starts for this account, including the first insert.
        jdbc.queryForObject("SELECT id FROM app_users WHERE id = ? FOR UPDATE", String.class, userId);
        return load(userId).orElseGet(() -> {
            jdbc.update("INSERT INTO learner_assessments (user_id, state_json, updated_at) VALUES (?, ?, ?)",
                    userId, serialize(initial), Timestamp.from(Instant.now()));
            return initial;
        });
    }

    boolean advance(String userId, Snapshot snapshot, AssessmentState state) {
        return jdbc.update("""
                UPDATE learner_assessments SET state_json = ?, updated_at = ?
                WHERE user_id = ? AND updated_at = ?
                """, serialize(state), Timestamp.from(Instant.now()), userId, snapshot.updatedAt()) == 1;
    }

    private String serialize(AssessmentState state) {
        try {
            return mapper.writeValueAsString(state);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Cannot serialize assessment state", exception);
        }
    }

    private AssessmentState parse(String json) {
        try {
            return mapper.readValue(json, AssessmentState.class);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Cannot parse saved assessment state", exception);
        }
    }

    record Snapshot(AssessmentState state, Timestamp updatedAt) {}
}
