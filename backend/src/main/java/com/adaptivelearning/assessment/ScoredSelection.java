package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * The selection rule from the proposal:
 * score = weakness + uncertainty + importance + information value - repetition.
 * Prerequisite gating and the re-assessment after a lesson are kept. Unassessed skills whose
 * prerequisites are weak can be probed (no lesson) when they outscore the eligible questions.
 */
final class ScoredSelection {
    static final double ELIGIBLE_MASTERY = 0.60;
    static final double REMEDIATE_BELOW = 0.60;
    static final int MAX_FOLLOW_UP_ATTEMPTS = 2;
    static final String GENERATED_TYPE = "ai_generated";

    record Breakdown(double weakness, double uncertainty, double importance, double infoValue, double repetition) {
        double total() {
            return weakness + uncertainty + importance + infoValue - repetition;
        }

        Map<String, Double> asMap() {
            Map<String, Double> values = new LinkedHashMap<>();
            values.put("weakness", round(weakness));
            values.put("uncertainty", round(uncertainty));
            values.put("importance", round(importance));
            values.put("infoValue", round(infoValue));
            values.put("repetition", round(repetition));
            values.put("total", round(total()));
            return values;
        }

        String describe() {
            return String.format(Locale.ROOT,
                    "weakness %.2f + uncertainty %.2f + importance %.2f + info value %.2f - repetition %.2f = %.2f",
                    weakness, uncertainty, importance, infoValue, repetition, total());
        }

        private static double round(double value) {
            return Math.round(value * 100.0) / 100.0;
        }
    }

    private final Map<String, Double> importance;

    ScoredSelection(CatalogService catalog) {
        Map<String, Skill> byId = new HashMap<>();
        Map<String, Set<String>> dependents = new HashMap<>();
        for (Skill skill : catalog.skills()) {
            byId.put(skill.id(), skill);
            dependents.put(skill.id(), new HashSet<>());
        }
        for (Skill skill : catalog.skills()) {
            addDependent(skill.id(), skill.id(), byId, dependents, new HashSet<>());
        }
        double most = dependents.values().stream().mapToInt(Set::size).max().orElse(0);
        Map<String, Double> weights = new HashMap<>();
        for (var entry : dependents.entrySet()) {
            weights.put(entry.getKey(), most == 0 ? 0.0 : entry.getValue().size() / most);
        }
        this.importance = Map.copyOf(weights);
    }

    /** Every skill that builds on {@code current}, directly or through other skills, counts towards its importance. */
    private static void addDependent(String origin, String current, Map<String, Skill> byId,
            Map<String, Set<String>> dependents, Set<String> visited) {
        Skill skill = byId.get(current);
        if (skill == null || !visited.add(current)) {
            return;
        }
        for (String prerequisite : skill.prerequisites()) {
            Set<String> set = dependents.get(prerequisite);
            if (set != null) {
                set.add(origin);
            }
            addDependent(origin, prerequisite, byId, dependents, visited);
        }
    }

    static boolean eligible(Question question, AssessmentState state) {
        return question.prerequisites().stream().allMatch(id -> {
            SkillProgress progress = state.skills().get(id);
            return progress != null && progress.mastery() >= ELIGIBLE_MASTERY;
        });
    }

    /** A weak result right after a lesson earns up to two re-assessments on the same skill. */
    static boolean needsFollowUp(SkillProgress progress) {
        return progress.attempts() >= 1 && progress.attempts() <= MAX_FOLLOW_UP_ATTEMPTS
                && progress.mastery() < REMEDIATE_BELOW;
    }

    Breakdown score(Question question, AssessmentState state, Map<String, Long> askedThisRound) {
        SkillProgress progress = state.skills().get(question.skill());
        double weakness = 1 - progress.mastery();
        double infoValue = 1 - Math.abs(question.difficulty() - progress.mastery());
        double repetition = 0.5 * askedThisRound.getOrDefault(question.skill(), 0L);
        return new Breakdown(weakness, progress.uncertainty(), importance.getOrDefault(question.skill(), 0.0),
                infoValue, repetition);
    }

    DiagnosticSelection.Selection select(AssessmentState state, Map<String, Question> pool) {
        Set<String> answered = new HashSet<>(state.answeredQuestionIds());
        List<Question> available = pool.values().stream().filter(q -> !answered.contains(q.id())).toList();
        Map<String, Long> asked = state.answeredQuestionIds().stream().map(pool::get).filter(Objects::nonNull)
                .collect(Collectors.groupingBy(Question::skill, Collectors.counting()));

        if (!state.answeredQuestionIds().isEmpty()) {
            Question last = pool.get(state.answeredQuestionIds().get(state.answeredQuestionIds().size() - 1));
            SkillProgress progress = last == null ? null : state.skills().get(last.skill());
            if (progress != null && needsFollowUp(progress)) {
                Question followUp = available.stream()
                        .filter(q -> q.skill().equals(last.skill()))
                        .filter(q -> eligible(q, state))
                        .min(Comparator.comparing((Question q) -> !GENERATED_TYPE.equals(q.type()))
                                .thenComparingDouble(Question::difficulty)
                                .thenComparing(Question::id))
                        .orElse(null);
                if (followUp != null) {
                    return new DiagnosticSelection.Selection(followUp, DiagnosticSelection.Purpose.REMEDIATION,
                            score(followUp, state, asked));
                }
            }
        }

        // Eligible questions and diagnostic probes of unassessed, blocked skills compete on the same
        // score, so a weak foundation does not lock the learner into repeating one skill.
        DiagnosticSelection.Selection instruction = best(available.stream().filter(q -> eligible(q, state)).toList(),
                state, asked, DiagnosticSelection.Purpose.INSTRUCTION);
        DiagnosticSelection.Selection probe = best(available.stream()
                        .filter(q -> state.skills().get(q.skill()).attempts() == 0 && !eligible(q, state))
                        .toList(),
                state, asked, DiagnosticSelection.Purpose.DIAGNOSTIC);
        if (instruction == null) {
            return probe;
        }
        if (probe == null) {
            return instruction;
        }
        return probe.breakdown().total() > instruction.breakdown().total() + 1e-9 ? probe : instruction;
    }

    private DiagnosticSelection.Selection best(List<Question> candidates, AssessmentState state,
            Map<String, Long> asked, DiagnosticSelection.Purpose purpose) {
        Question bestQuestion = null;
        Breakdown bestScore = null;
        for (Question question : candidates) {
            Breakdown breakdown = score(question, state, asked);
            if (bestScore == null || breakdown.total() > bestScore.total() + 1e-9
                    || (Math.abs(breakdown.total() - bestScore.total()) <= 1e-9
                            && question.id().compareTo(bestQuestion.id()) < 0)) {
                bestQuestion = question;
                bestScore = breakdown;
            }
        }
        return bestQuestion == null ? null : new DiagnosticSelection.Selection(bestQuestion, purpose, bestScore);
    }
}
