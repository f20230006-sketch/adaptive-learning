package com.adaptivelearning.assessment;

import java.util.List;
import java.util.Map;

public record AssessmentState(Map<String, SkillProgress> skills, List<String> answeredQuestionIds) {}
