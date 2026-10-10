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
        return jdbc.query("SELECT state_json FROM learner_assessments WHERE user_id = ?",
                (rs, rowNum) -> parse(rs.getString("state_json")), userId).stream().findFirst();
    }

    public void save(String userId, AssessmentState state) {
        String json;
        try {
            json = mapper.writeValueAsString(state);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Cannot serialize assessment state", exception);
        }
        Timestamp now = Timestamp.from(Instant.now());
        if (jdbc.update("UPDATE learner_assessments SET state_json = ?, updated_at = ? WHERE user_id = ?",
                json, now, userId) == 0) {
            jdbc.update("INSERT INTO learner_assessments (user_id, state_json, updated_at) VALUES (?, ?, ?)",
                    userId, json, now);
        }
    }

    private AssessmentState parse(String json) {
        try {
            return mapper.readValue(json, AssessmentState.class);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Cannot parse saved assessment state", exception);
        }
    }
}
