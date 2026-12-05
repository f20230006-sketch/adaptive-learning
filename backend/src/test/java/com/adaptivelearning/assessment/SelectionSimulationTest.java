package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class SelectionSimulationTest {
    private static final int BUDGET = 12;
    private static final int TRIALS = 150;
    private final CatalogService catalog = new CatalogService(new ObjectMapper());
    private final AssessmentService assessment = new AssessmentService(catalog, null);

    @Test
    void comparePoliciesWithOneSimulatedGap() {
        List<String> skills = catalog.skills().stream().map(Skill::id).sorted().toList();
        for (String policy : List.of("adaptive", "fixed", "random")) {
            int found = 0;
            int totalCost = 0;
            double totalError = 0;
            for (int trial = 0; trial < TRIALS; trial++) {
                String gap = skills.get(trial % skills.size());
                List<Question> order = new ArrayList<>(catalog.questions());
                order.sort(Comparator.comparingDouble(Question::difficulty).thenComparing(Question::id));
                if (policy.equals("random")) {
                    Collections.shuffle(order, new Random(20261125L + trial));
                }
                AssessmentState state = assessment.start();
                int firstDetection = BUDGET + 1;
                for (int attempt = 1; attempt <= BUDGET; attempt++) {
                    Question question = policy.equals("adaptive") ? assessment.nextQuestion(state)
                            : order.get(attempt - 1);
                    if (question == null) {
                        break;
                    }
                    boolean isGap = question.skill().equals(gap);
                    var progress = new HashMap<>(state.skills());
                    progress.put(question.skill(), progress.get(question.skill()).withScore(isGap ? 0.25 : 1.0));
                    var answered = new ArrayList<>(state.answeredQuestionIds());
                    assertTrue(!answered.contains(question.id()));
                    answered.add(question.id());
                    state = new AssessmentState(progress, answered);
                    if (isGap && firstDetection == BUDGET + 1) {
                        firstDetection = attempt;
                        found++;
                    }
                }
                totalCost += firstDetection;
                for (String skill : skills) {
                    double truth = skill.equals(gap) ? 0.25 : 1.0;
                    totalError += Math.abs(state.skills().get(skill).mastery() - truth);
                }
            }
            System.out.printf(java.util.Locale.ROOT,
                    "%s: detected=%d/%d, mean penalized questions=%.3f, mastery MAE=%.3f%n",
                    policy, found, TRIALS, (double) totalCost / TRIALS,
                    totalError / (TRIALS * skills.size()));
        }
    }
}
