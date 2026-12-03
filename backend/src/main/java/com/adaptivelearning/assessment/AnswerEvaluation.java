package com.adaptivelearning.assessment;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonInclude;
import java.util.List;

public record AnswerEvaluation(
        Double correctness,
        @JsonProperty("skills_demonstrated") List<String> skillsDemonstrated,
        @JsonProperty("skills_missing") List<String> skillsMissing,
        List<String> misconceptions,
        String evidence,
        /** Grader's own estimate (0..1) that the score is right; null when the model omits it. */
        @JsonInclude(JsonInclude.Include.NON_NULL) Double confidence) {
    public AnswerEvaluation(double correctness, List<String> skillsDemonstrated, List<String> skillsMissing,
            List<String> misconceptions, String evidence) {
        this(correctness, skillsDemonstrated, skillsMissing, misconceptions, evidence, null);
    }
}
