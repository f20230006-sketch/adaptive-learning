package com.adaptivelearning.model;

import static org.junit.jupiter.api.Assertions.*;

import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;

class GroundedRubricTest {
    private final ObjectMapper mapper = new ObjectMapper();
    private final Question question = new Question("q", "What is a label?", "ml_basics",
            .2, "conceptual", List.of(), List.of("input", "output"));
    private final Misconception misconception = new Misconception("mc", "ml_basics", "Input confusion",
            "Confuses target with input", List.of("q"));

    @Test
    void roundsQuarterTiesDownAndUsesGroundedCaps() throws Exception {
        var object = mapper.readTree("""
                {"concepts":[{"status":"partial","span":"the input feature"},{"status":"met","span":"the desired output"}],
                 "misconceptions":[{"id":"mc","span":"it's always another input"}],"other_error":""}
                """);
        var answer = "It sees the input feature and learns the desired output; it's always another input.";
        assertTrue(GroundedRubric.shape(object, 2));
        var result = GroundedRubric.grade(object, question, answer, List.of(misconception));
        assertEquals(.50, result.correctness());
        assertEquals(List.of("mc"), result.misconceptions());
        assertEquals(List.of("ml_basics"), result.skillsMissing());
    }

    @Test
    void rejectsUnsupportedEvidenceAndInventedLabel() throws Exception {
        var invented = mapper.readTree("""
                {"concepts":[{"status":"met","span":"fabricated"},{"status":"missing","span":""}],
                 "misconceptions":[],"other_error":""}
                """);
        assertTrue(GroundedRubric.shape(invented, 2));
        assertThrows(IllegalArgumentException.class, () ->
                GroundedRubric.grade(invented, question, "The label is an output", List.of(misconception)));
        var unknownLabel = mapper.readTree("""
                {"concepts":[{"status":"missing","span":""},{"status":"missing","span":""}],
                 "misconceptions":[{"id":"unknown","span":"an output"}],"other_error":""}
                """);
        assertThrows(IllegalArgumentException.class, () ->
                GroundedRubric.grade(unknownLabel, question, "The label is an output", List.of(misconception)));
    }

    @Test
    void requiresOrderedJudgmentsWithoutExtraModelScore() throws Exception {
        var result = mapper.readTree("""
                {"concepts":[{"status":"missing","span":""}],"misconceptions":[],"other_error":"","correctness":1}
                """);
        assertFalse(GroundedRubric.shape(result, 2));
    }
}
