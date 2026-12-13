package com.adaptivelearning.model;

import java.util.List;

/** A question proposed by the model. The backend validates it and decides whether to use it. */
public record QuestionDraft(String question, List<String> expectedConcepts) {}
