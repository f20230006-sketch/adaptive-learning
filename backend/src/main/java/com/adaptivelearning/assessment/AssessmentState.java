package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.Question;
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/**
 * Learner state for one round. {@code generatedQuestions} keeps questions the model drafted for this
 * learner, so answered generated IDs still resolve after a restart. States saved before this field
 * existed load with an empty list.
 */
public record AssessmentState(Map<String, SkillProgress> skills, List<String> answeredQuestionIds,
        List<Question> generatedQuestions) {
    @JsonCreator
    public AssessmentState(@JsonProperty("skills") Map<String, SkillProgress> skills,
            @JsonProperty("answeredQuestionIds") List<String> answeredQuestionIds,
            @JsonProperty("generatedQuestions") List<Question> generatedQuestions) {
        this.skills = skills;
        this.answeredQuestionIds = answeredQuestionIds;
        this.generatedQuestions = generatedQuestions == null ? List.of() : List.copyOf(generatedQuestions);
    }

    public AssessmentState(Map<String, SkillProgress> skills, List<String> answeredQuestionIds) {
        this(skills, answeredQuestionIds, List.of());
    }
}
