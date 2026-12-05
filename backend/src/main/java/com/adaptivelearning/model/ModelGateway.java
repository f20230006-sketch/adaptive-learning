package com.adaptivelearning.model;

import com.adaptivelearning.assessment.AnswerEvaluation;
import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import java.util.List;
import java.util.Set;

public interface ModelGateway {
    AnswerEvaluation evaluate(Question question, String answer,
            Set<String> allowedSkillIds, List<Misconception> allowedMisconceptions);

    default String generateIntervention(InterventionType type, Question question, String answer,
            AnswerEvaluation evaluation) {
        return generateHint(question, answer, evaluation);
    }

    String generateHint(Question question, String answer, AnswerEvaluation evaluation);
}
