package com.adaptivelearning.catalog;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record Question(
        String id,
        String question,
        String skill,
        double difficulty,
        String type,
        List<String> prerequisites,
        @JsonProperty("expected_concepts") List<String> expectedConcepts) {}
