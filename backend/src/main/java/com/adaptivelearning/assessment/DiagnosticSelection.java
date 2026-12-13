package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class DiagnosticSelection {
    enum Purpose { INSTRUCTION, REMEDIATION, DIAGNOSTIC }

    /** {@code breakdown} is set only by the score policy, so the learner can see why an item was chosen. */
    record Selection(Question question, Purpose purpose, ScoredSelection.Breakdown breakdown) {
        Selection(Question question, Purpose purpose) {
            this(question, purpose, null);
        }
    }

    private final CatalogService catalog;

    DiagnosticSelection(CatalogService catalog) {
        this.catalog = catalog;
    }

    static boolean eligible(Question question, AssessmentState state) {
        return question.prerequisites().stream().allMatch(id -> state.skills().get(id).mastery() >= .60);
    }

    static boolean canProbe(Question question, AssessmentState state) {
        return state.skills().get(question.skill()).attempts() == 0 && !eligible(question, state);
    }

    Selection select(AssessmentState state, boolean probes, boolean immediateReassessment) {
        return select(state, probes, immediateReassessment, false);
    }

    Selection select(AssessmentState state, boolean probes, boolean immediateReassessment, boolean earlyRepeats) {
        Set<String> answered = new HashSet<>(state.answeredQuestionIds());
        List<Question> available = catalog.questions().stream().filter(q -> !answered.contains(q.id())).toList();
        Comparator<Question> easier = Comparator.comparingDouble(Question::difficulty).thenComparing(Question::id);
        if (immediateReassessment && !answered.isEmpty()) {
            List<String> history = state.answeredQuestionIds();
            Question previous = catalog.question(history.get(history.size() - 1));
            long repeatedSkills = history.size() - history.stream()
                    .map(id -> catalog.question(id).skill()).distinct().count();
            boolean blocksInstruction = state.skills().get(previous.skill()).mastery() < .60
                    && available.stream().anyMatch(q -> q.prerequisites().contains(previous.skill()));
            if (repeatedSkills < (earlyRepeats ? 2 : 1) && (earlyRepeats || blocksInstruction)
                    && eligible(previous, state)
                    && state.skills().get(previous.skill()).attempts() == 1
                    && state.skills().get(previous.skill()).mastery() < .75) {
                Question followup = available.stream().filter(q -> q.skill().equals(previous.skill()))
                        .filter(q -> eligible(q, state)).min(easier).orElse(null);
                if (followup != null) {
                    return new Selection(followup, Purpose.REMEDIATION);
                }
            }
        }

        Question coverage = available.stream().filter(q -> state.skills().get(q.skill()).attempts() == 0)
                .filter(q -> eligible(q, state)).min(easier).orElse(null);
        if (coverage != null) {
            return new Selection(coverage, Purpose.INSTRUCTION);
        }
        if (probes) {
            Comparator<Question> probeOrder = Comparator.comparingLong((Question q) -> q.prerequisites().stream()
                    .filter(id -> state.skills().get(id).attempts() > 0 && state.skills().get(id).mastery() < .60)
                    .count()).thenComparing(easier);
            Question probe = available.stream().filter(q -> canProbe(q, state)).min(probeOrder).orElse(null);
            if (probe != null) {
                return new Selection(probe, Purpose.DIAGNOSTIC);
            }
        }
        return available.stream().filter(q -> eligible(q, state))
                .min(Comparator.comparingDouble((Question q) -> state.skills().get(q.skill()).mastery())
                        .thenComparing(easier))
                .map(q -> new Selection(q, Purpose.INSTRUCTION)).orElse(null);
    }
}
