package com.adaptivelearning.model;

import com.adaptivelearning.assessment.AnswerEvaluation;
import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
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

    /**
     * Drafts a new short-answer question for a skill, styled on {@code example} and aimed at the
     * learner's active misconceptions. Returns null when the gateway cannot generate questions.
     */
    default QuestionDraft generateQuestion(Skill skill, Question example, List<Misconception> targets) {
        return null;
    }
}
