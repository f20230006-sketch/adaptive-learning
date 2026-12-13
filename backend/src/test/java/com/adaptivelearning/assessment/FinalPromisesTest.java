package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.*;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
import com.adaptivelearning.model.InterventionType;
import com.adaptivelearning.model.ModelGateway;
import com.adaptivelearning.model.QuestionDraft;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

/** Score-policy selection, stop rule, misconception tracking and question generation. */
class FinalPromisesTest {
    private final CatalogService catalog = new CatalogService(new ObjectMapper(), "expanded-v1");

    /** Answers on {@code weakSkill} score 0.25 with a misconception unless they contain "better". */
    private static ModelGateway gateway(String weakSkill) {
        return new ModelGateway() {
            @Override
            public AnswerEvaluation evaluate(Question question, String answer, Set<String> skills,
                    List<Misconception> offered) {
                boolean weak = question.skill().equals(weakSkill) && !answer.contains("better");
                List<String> labels = weak && !offered.isEmpty() ? List.of(offered.get(0).id()) : List.of();
                return new AnswerEvaluation(weak ? 0.25 : 0.9, List.of(), List.of(), labels, "stub", 0.9);
            }

            @Override
            public String generateHint(Question question, String answer, AnswerEvaluation evaluation) {
                return "hint";
            }

            @Override
            public String generateIntervention(InterventionType type, Question question, String answer,
                    AnswerEvaluation evaluation) {
                return "Lesson on the gap";
            }

            @Override
            public QuestionDraft generateQuestion(Skill skill, Question example, List<Misconception> targets) {
                return new QuestionDraft("A shop has unlabeled customer records. How would you group customers, and why?",
                        List.of("no labels are available", "group customers by similarity"));
            }
        };
    }

    private AssessmentService service(String weakSkill, String generation) {
        return new AssessmentService(catalog, gateway(weakSkill), "score", "typed", "withhold-low", 12, generation);
    }

    @Test
    void scorePolicyExplainsEveryChoiceAndStopsAtTheBudget() {
        var service = service("clustering", "off");
        var state = service.start();
        var selection = service.selection(state);
        assertNotNull(selection.breakdown());
        int answered = 0;
        AssessmentService.AnswerResult result = null;
        while (selection != null) {
            result = service.answer(selection.question().id(), "answer", state);
            if (result.nextQuestion() != null) {
                assertNotNull(result.scoreUpdate().nextQuestionScore());
                assertTrue(result.scoreUpdate().nextQuestionReason().contains("Score:"));
            }
            state = result.state();
            selection = service.selection(state);
            answered++;
        }
        assertEquals(12, answered);
        assertTrue(result.scoreUpdate().nextQuestionReason().startsWith("Session complete"));
        assertNotNull(service.selection(service.nextPractice(state)));
    }

    @Test
    void weakAnswerIsReassessedAndItsMisconceptionIsStored() {
        var service = service("ml_basics", "off");
        var state = service.start();
        var first = service.selection(state).question();
        assertEquals("ml_basics", first.skill());
        var result = service.answer(first.id(), "answer", state);
        assertEquals(InterventionType.MISCONCEPTION_CORRECTION, result.interventionType());
        assertEquals("REMEDIATION", result.nextPurpose());
        assertEquals("ml_basics", result.nextQuestion().skill());
        assertEquals(1, result.state().skills().get("ml_basics").misconceptions().size());
    }

    @Test
    void strongAnswerResolvesStoredMisconception() {
        var progress = SkillProgress.initial().withScore(0.25).withMisconceptions(List.of("mc_x"), 0.25);
        assertEquals(List.of("mc_x"), progress.misconceptions());
        var corrected = progress.withScore(1.0).withMisconceptions(List.of(), 1.0);
        assertTrue(corrected.misconceptions().isEmpty());
        assertEquals(List.of("mc_x"), corrected.resolvedMisconceptions());
    }

    @Test
    void generatedFollowUpIsValidatedTaggedAndAnswerable() {
        var service = service("ml_basics", "remediation");
        var state = service.start();
        var result = service.answer(service.selection(state).question().id(), "answer", state);
        Question generated = result.nextQuestion();
        assertEquals(ScoredSelection.GENERATED_TYPE, generated.type());
        assertTrue(generated.id().startsWith("gen_ml_basics_"));
        assertEquals("ml_basics", generated.skill());
        var next = service.answer(generated.id(), "a better answer", result.state());
        assertEquals(0.9, next.evaluation().correctness().doubleValue());
    }

    @Test
    void stateSavedBeforeThisChangeStillLoads() throws Exception {
        var mapper = new ObjectMapper();
        var legacy = mapper.readValue("{\"skills\":{\"ml_basics\":{\"mastery\":0.4,\"uncertainty\":0.7,\"attempts\":1}},"
                + "\"answeredQuestionIds\":[\"q_ml_basics_001\"]}", AssessmentState.class);
        assertTrue(legacy.generatedQuestions().isEmpty());
        assertTrue(legacy.skills().get("ml_basics").misconceptions().isEmpty());
        var roundTrip = mapper.readValue(mapper.writeValueAsString(legacy), AssessmentState.class);
        assertEquals(legacy, roundTrip);
    }
}
