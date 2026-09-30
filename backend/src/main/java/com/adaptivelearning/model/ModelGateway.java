package com.adaptivelearning.model;

import com.adaptivelearning.assessment.AnswerEvaluation;
import com.adaptivelearning.catalog.Question;
import java.util.Set;

public interface ModelGateway {
    AnswerEvaluation evaluate(Question question, String answer, Set<String> allowedSkillIds);
    String generateHint(Question question, String answer, AnswerEvaluation evaluation);
}
