package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExtendedSelectionBenchmarkTest {
    private static final double GAP_THRESHOLD = .75;
    private final CatalogService catalog = new CatalogService(new ObjectMapper());
    private final AssessmentService assessment = new AssessmentService(catalog, null);
    private final List<String> skills = catalog.skills().stream().map(Skill::id).sorted().toList();
    private final List<Question> originalOrder = catalog.questions().stream()
            .sorted(Comparator.comparingDouble(Question::difficulty).thenComparing(Question::id)).toList();

    @Test
    @EnabledIfSystemProperty(named = "selectionBenchmark", matches = "true")
    void savePairedTrials() throws Exception {
        Path file = Path.of("target", "selection-extended.csv");
        try (var writer = Files.newBufferedWriter(file)) {
            writer.write("seed,profile,replicate,budget,noise,policy,gaps,tp,fp,fn,asked,covered,"
                    + "first_detection_penalized,prerequisite_violations,mae,rmse,elapsed_ns\n");
            for (long seed : List.of(20261125L, 20261126L, 20261127L)) {
                for (String profile : List.of("beginner", "intermediate", "advanced", "isolated",
                        "multiple", "weak_foundation", "uneven", "noisy")) {
                    for (int replicate = 0; replicate < 12; replicate++) {
                        long trialSeed = 31 * seed + replicate;
                        var truth = truth(profile, trialSeed);
                        for (int budget : List.of(6, 12, 18)) {
                            for (double noise : List.of(0.0, 0.12, 0.25)) {
                                for (String policy : List.of("adaptive", "fixed", "random",
                                        "no_prerequisites", "no_reassessment", "no_difficulty_penalty")) {
                                    writer.write(seed + "," + profile + "," + replicate + "," + budget + ","
                                            + noise + "," + policy + "," + trial(truth, policy, budget,
                                                    Math.hypot(noise, profile.equals("noisy") ? .15 : 0),
                                                    trialSeed) + "\n");
                                }
                            }
                        }
                    }
                }
            }
        }
        assertTrue(Files.size(file) > 100_000);
    }

    Map<String, Double> truth(String profile, long seed) {
        Random random = new Random(seed);
        var hidden = new HashMap<String, Double>();
        var order = new ArrayList<>(skills);
        Collections.shuffle(order, random);
        for (int i = 0; i < order.size(); i++) {
            double value = switch (profile) {
                case "beginner" -> .18 + .50 * random.nextDouble();
                case "intermediate" -> .42 + .56 * random.nextDouble();
                case "advanced" -> .72 + .27 * random.nextDouble();
                case "isolated" -> i == 0 ? .25 : .95;
                case "multiple" -> i < 4 ? .30 : .90;
                case "weak_foundation" -> order.get(i).equals("ml_basics") ? .25 : .90;
                case "uneven", "noisy" -> .15 + .83 * random.nextDouble();
                default -> throw new IllegalArgumentException(profile);
            };
            hidden.put(order.get(i), value);
        }
        return hidden;
    }

    private String trial(Map<String, Double> truth, String policy, int budget, double noise, long seed) {
        var state = assessment.start();
        var order = new ArrayList<>(originalOrder);
        if (policy.equals("random")) {
            Collections.shuffle(order, new Random(seed));
        }
        Set<String> trueGaps = new HashSet<>();
        truth.forEach((skill, mastery) -> { if (mastery < GAP_THRESHOLD) trueGaps.add(skill); });
        int first = budget + 1;
        int violations = 0;
        long elapsed = 0;
        for (int index = 0; index < budget; index++) {
            long start = System.nanoTime();
            Question question = switch (policy) {
                case "fixed", "random" -> order.get(index);
                default -> assessment.nextQuestion(state, !policy.equals("no_prerequisites"),
                        !policy.equals("no_reassessment"), !policy.equals("no_difficulty_penalty"));
            };
            elapsed += System.nanoTime() - start;
            if (question == null) {
                break;
            }
            var progress = new HashMap<>(state.skills());
            if (question.prerequisites().stream().anyMatch(id -> progress.get(id).mastery() < .6)) {
                violations++;
            }
            double score = truth.get(question.skill())
                    + noise * new Random(31 * seed + question.id().hashCode()).nextGaussian();
            score = Math.max(0, Math.min(1, score));
            progress.put(question.skill(), progress.get(question.skill()).withScore(score));
            var answered = new ArrayList<>(state.answeredQuestionIds());
            answered.add(question.id());
            state = new AssessmentState(progress, answered);
            if (trueGaps.contains(question.skill()) && progress.get(question.skill()).mastery() < GAP_THRESHOLD) {
                first = Math.min(first, index + 1);
            }
        }
        int tp = 0;
        int fp = 0;
        int covered = 0;
        double absolute = 0;
        double squared = 0;
        for (String skill : skills) {
            SkillProgress estimate = state.skills().get(skill);
            if (estimate.attempts() > 0) {
                covered++;
                if (estimate.mastery() < GAP_THRESHOLD) {
                    if (trueGaps.contains(skill)) {
                        tp++;
                    } else {
                        fp++;
                    }
                }
            }
            double delta = estimate.mastery() - truth.get(skill);
            absolute += Math.abs(delta);
            squared += delta * delta;
        }
        return String.join(",", List.of(
                "" + trueGaps.size(), "" + tp, "" + fp, "" + (trueGaps.size() - tp),
                "" + state.answeredQuestionIds().size(), "" + covered, "" + first, "" + violations,
                "" + absolute / skills.size(), "" + Math.sqrt(squared / skills.size()), "" + elapsed));
    }
}
