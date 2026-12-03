package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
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

class HybridBenchmarkTest {
    private static final List<String> FAMILIES = List.of("beginner", "intermediate", "advanced",
            "isolated", "multiple", "weak_foundation", "uneven", "noisy");
    private static final List<String> POLICIES = List.of("original", "fixed", "random", "strict_fixed",
            "strict_random", "hybrid", "diagnostic_fixed", "diagnostic_random", "no_probes", "no_followup");
    private final CatalogService catalog = new CatalogService(new ObjectMapper(),
            System.getProperty("hybridCatalog", "rubrics-v1"));
    private final AssessmentService original = new AssessmentService(catalog, null);
    private final DiagnosticSelection hybrid = new DiagnosticSelection(catalog);
    private final ExtendedSelectionBenchmarkTest profiles = new ExtendedSelectionBenchmarkTest();
    private final List<Question> fixedOrder = catalog.questions().stream()
            .sorted(Comparator.comparingDouble(Question::difficulty).thenComparing(Question::id)).toList();

    @Test
    @EnabledIfSystemProperty(named = "hybridBenchmark", matches = "dev|final")
    void runMatchedProfiles() throws Exception {
        String split = System.getProperty("hybridBenchmark");
        boolean expanded = catalog.version().equals("expanded-v1");
        if (expanded && !split.equals("dev")) {
            throw new IllegalArgumentException("Expanded catalogue experiments are development-only");
        }
        int first = expanded ? 20261221 : split.equals("dev") ? 20261201 : 20261211;
        int count = split.equals("dev") ? 3 : 5;
        var policies = new ArrayList<>(POLICIES);
        if (split.equals("dev")) {
            policies.addAll(List.of("hybrid_two_followups", "recency", "beta"));
        }
        try (var writer = Files.newBufferedWriter(Path.of("target", "hybrid-" + (expanded ? "expanded-v1-" : "") + split + ".csv"))) {
            writer.write("seed,family,replicate,budget,noise,transition,policy,tp,fp,fn,asked,covered,unassessed,"
                    + "first,stopped,diagnostic_unknown,diagnostic_weak,instructional_bypass,"
                    + "instructional_weak,mae,rmse,elapsed_ns\n");
            for (int seed = first; seed < first + count; seed++) {
                for (String family : FAMILIES) {
                    for (int rep = 0; rep < 12; rep++) {
                        long key = seed * 500L + rep;
                        Map<String, Double> latent = profiles.truth(family, key);
                        for (int budget : List.of(6, 12, 18)) {
                            for (double noise : List.of(0.0, .12, .25)) {
                                for (double transition : budget == 12 && noise == .12
                                        ? List.of(0.0, .15) : List.of(0.0)) {
                                    for (String policy : policies) {
                                        writer.write(seed + "," + family + "," + rep + "," + budget + ","
                                                + noise + "," + transition + "," + policy + ","
                                                + simulate(latent, key, budget,
                                                    Math.hypot(noise, family.equals("noisy") ? .15 : 0),
                                                    transition, policy) + "\n");
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    private DiagnosticSelection.Selection choose(AssessmentState state, List<Question> order, String policy) {
        return switch (policy) {
            case "hybrid", "recency", "beta" -> hybrid.select(state, true, true);
            case "hybrid_two_followups" -> hybrid.select(state, true, true, true);
            case "no_probes" -> hybrid.select(state, false, true);
            case "no_followup" -> hybrid.select(state, true, false);
            case "original" -> wrap(original.nextQuestion(state), false);
            default -> chooseOrder(state, order, policy);
        };
    }

    private DiagnosticSelection.Selection chooseOrder(AssessmentState state, List<Question> order, String policy) {
        var available = order.stream().filter(q -> !state.answeredQuestionIds().contains(q.id())).toList();
        if (policy.equals("fixed") || policy.equals("random")) {
            return wrap(available.stream().findFirst().orElse(null), false);
        }
        var eligible = available.stream().filter(q -> DiagnosticSelection.eligible(q, state)).toList();
        if (policy.startsWith("diagnostic")) {
            Question novel = eligible.stream().filter(q -> state.skills().get(q.skill()).attempts() == 0)
                    .findFirst().orElse(null);
            if (novel != null) {
                return wrap(novel, false);
            }
            Question probe = available.stream().filter(q -> DiagnosticSelection.canProbe(q, state))
                    .findFirst().orElse(null);
            if (probe != null) {
                return wrap(probe, true);
            }
        }
        return wrap(eligible.stream().findFirst().orElse(null), false);
    }

    private static DiagnosticSelection.Selection wrap(Question q, boolean diagnostic) {
        return q == null ? null : new DiagnosticSelection.Selection(q, diagnostic
                ? DiagnosticSelection.Purpose.DIAGNOSTIC : DiagnosticSelection.Purpose.INSTRUCTION);
    }

    private String simulate(Map<String, Double> initial, long key, int budget, double noise,
            double transition, String policy) {
        var state = original.start();
        var truth = new HashMap<>(initial);
        var order = new ArrayList<>(fixedOrder);
        if (policy.endsWith("random")) {
            Collections.shuffle(order, new Random(key));
        }
        Set<String> taught = new HashSet<>();
        int first = budget + 1;
        int diagnosticUnknown = 0;
        int diagnosticWeak = 0;
        int instructionalBypass = 0;
        int instructionalWeak = 0;
        long time = 0;
        for (int index = 0; index < budget; index++) {
            long start = System.nanoTime();
            var selection = choose(state, order, policy);
            time += System.nanoTime() - start;
            if (selection == null) {
                break;
            }
            Question q = selection.question();
            boolean eligible = DiagnosticSelection.eligible(q, state);
            var progress = new HashMap<>(state.skills());
            boolean weakPrerequisite = q.prerequisites().stream()
                    .map(progress::get).anyMatch(p -> p.attempts() > 0 && p.mastery() < .60);
            boolean diagnostic = selection.purpose() == DiagnosticSelection.Purpose.DIAGNOSTIC;
            if (diagnostic) {
                if (weakPrerequisite) {
                    diagnosticWeak++;
                } else {
                    diagnosticUnknown++;
                }
            } else if (!eligible) {
                instructionalBypass++;
                if (weakPrerequisite) {
                    instructionalWeak++;
                }
            }
            double latent = truth.get(q.skill());
            double observed = Math.max(0, Math.min(1,
                    latent + noise * new Random(31 * key + q.id().hashCode()).nextGaussian()));
            SkillProgress updated = estimate(progress.get(q.skill()), observed, policy);
            progress.put(q.skill(), updated);
            ArrayList<String> history = new ArrayList<>(state.answeredQuestionIds());
            history.add(q.id());
            state = new AssessmentState(progress, history);
            if (updated.mastery() < .75 && latent < .75) {
                first = Math.min(first, index + 1);
            }
            if (transition > 0 && eligible && !diagnostic && observed < .75 && taught.add(q.skill())) {
                truth.put(q.skill(), Math.min(1, latent + transition));
            }
        }
        int tp = 0, fp = 0, fn = 0, covered = 0;
        double absolute = 0, squared = 0;
        for (String id : truth.keySet().stream().sorted().toList()) {
            var observed = state.skills().get(id);
            boolean actual = truth.get(id) < .75;
            boolean found = observed.attempts() > 0 && observed.mastery() < .75;
            if (found && actual) {
                tp++;
            } else if (found) {
                fp++;
            } else if (actual) {
                fn++;
            }
            covered += observed.attempts() > 0 ? 1 : 0;
            double delta = observed.mastery() - truth.get(id);
            absolute += Math.abs(delta);
            squared += delta * delta;
        }
        int asked = state.answeredQuestionIds().size();
        return String.join(",", List.of("" + tp, "" + fp, "" + fn, "" + asked, "" + covered,
                "" + (truth.size() - covered), "" + first, "" + (asked < budget ? 1 : 0),
                "" + diagnosticUnknown, "" + diagnosticWeak, "" + instructionalBypass,
                "" + instructionalWeak, "" + absolute / truth.size(),
                "" + Math.sqrt(squared / truth.size()), "" + time));
    }

    private static SkillProgress estimate(SkillProgress previous, double score, String policy) {
        int n = previous.attempts();
        SkillProgress mean = previous.withScore(score);
        double mastery = switch (policy) {
            case "recency" -> n == 0 ? score : .5 * (previous.mastery() + score);
            case "beta" -> ((n + 2) * previous.mastery() + score) / (n + 3);
            default -> mean.mastery();
        };
        return new SkillProgress(mastery, mean.uncertainty(), mean.attempts());
    }
}
