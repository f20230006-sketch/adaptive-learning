package com.adaptivelearning.assessment;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record AnswerEvaluation(
        Double correctness,
        @JsonProperty("skills_demonstrated") List<String> skillsDemonstrated,
        @JsonProperty("skills_missing") List<String> skillsMissing,
        List<String> misconceptions,
        String evidence) {}
