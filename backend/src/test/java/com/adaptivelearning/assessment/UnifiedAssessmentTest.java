package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.model.InterventionType;
import com.adaptivelearning.model.ModelGateway;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class UnifiedAssessmentTest {
    private final CatalogService catalog = new CatalogService(new ObjectMapper(), "expanded-v1");

    @Test
    void expandedCataloguePreservesEveryFrozenRubricAndAddsThirtyQuestions() {
        var frozen = new CatalogService(new ObjectMapper());
        assertEquals(33, frozen.questions().size());
        assertEquals(63, catalog.questions().size());
        assertEquals(38, catalog.misconceptions().size());
        for (var question : frozen.questions()) {
            assertEquals(question, catalog.question(question.id()));
            assertEquals(frozen.misconceptionsFor(question), catalog.misconceptionsFor(question));
        }
    }

    @Test
    void typedRoutesDeliverGeneratedLessonsForRelatedFollowups() {
        assertRoute(.4, false, InterventionType.PREREQUISITE_LESSON);
        assertRoute(.65, false, InterventionType.HINT);
        assertRoute(.85, false, InterventionType.APPLICATION_EXAMPLE);
        assertRoute(.4, true, InterventionType.MISCONCEPTION_CORRECTION);
    }

    @Test
    void lowConfidenceWithholdsMasteryWithoutErasingGradeOrRepeatingItem() {
        var gateway = mock(ModelGateway.class);
        var service = new AssessmentService(catalog, gateway, "hybrid", "typed", "withhold-low");
        var state = service.start();
        var question = service.nextQuestion(state);
        var weakConfidence = new AnswerEvaluation(.95, List.of(question.skill()), List.of(), List.of(), "Evidence", .59);
        when(gateway.evaluate(any(), anyString(), anySet(), anyList())).thenReturn(weakConfidence);
        var result = service.answer(question.id(), "A response", state);
        assertEquals(.95, result.evaluation().correctness());
        assertNull(result.scoreUpdate().previousMastery());
        assertNull(result.scoreUpdate().updatedMastery());
        assertEquals("WITHHELD_LOW_CONFIDENCE", result.scoreUpdate().decision());
        assertEquals(0, result.state().skills().get(question.skill()).attempts());
        assertNotEquals(question.id(), result.nextQuestion().id());
        verify(gateway, never()).generateIntervention(any(), any(), anyString(), any());
    }

    @Test
    void classroomProcessHintDoesNotCallEitherTeachingModel() {
        var gateway = mock(ModelGateway.class);
        var service = new AssessmentService(catalog, gateway, "hybrid", "process", "mean");
        var state = service.start();
        when(gateway.evaluate(any(), anyString(), anySet(), anyList())).thenReturn(
                new AnswerEvaluation(.5, List.of(), List.of(), List.of(), "Rubric feedback"));
        var result = service.answer(service.nextQuestion(state).id(), "Weak response", state);
        assertEquals(AssessmentService.PROCESS_GUIDANCE, result.hint());
        verify(gateway, never()).generateIntervention(any(), any(), anyString(), any());
        verify(gateway, never()).generateHint(any(), anyString(), any());
    }

    @Test
    void lessonThatDisclosesTheNextRubricFallsBackToProcessGuidance() {
        var gateway = mock(ModelGateway.class);
        var service = new AssessmentService(catalog, gateway, "hybrid", "typed", "mean");
        var state = service.start();
        var question = service.nextQuestion(state);
        when(gateway.evaluate(any(), anyString(), anySet(), anyList())).thenReturn(
                new AnswerEvaluation(.4, List.of(), List.of(), List.of(), "Evidence", .9));
        // A lesson that recites every rubric concept in the bank must leak whatever comes next.
        String leak = catalog.questions().stream().flatMap(q -> q.expectedConcepts().stream())
                .collect(java.util.stream.Collectors.joining(". "));
        when(gateway.generateIntervention(any(), any(), anyString(), any())).thenReturn(leak);
        var result = service.answer(question.id(), "A response", state);
        assertNotNull(result.nextQuestion());
        assertTrue(TeachingDisclosureGuard.discloses(leak, result.nextQuestion()));
        assertEquals(AssessmentService.PROCESS_GUIDANCE, result.hint());
        assertEquals(InterventionType.HINT, result.interventionType());
    }

    @Test
    void detectDirectConceptAndNumericFollowupDisclosure() {
        var next = catalog.question("q_gradient_descent_003");
        assertTrue(TeachingDisclosureGuard.discloses("After one step the answer is 1.95.", next));
        assertTrue(TeachingDisclosureGuard.discloses("The gradient points in the direction in which the loss increases.", next));
        assertFalse(TeachingDisclosureGuard.discloses(AssessmentService.PROCESS_GUIDANCE, next));
    }

    private void assertRoute(double score, boolean hasMisconception, InterventionType expected) {
        var gateway = mock(ModelGateway.class);
        var service = new AssessmentService(catalog, gateway, "hybrid", "typed", "withhold-low");
        var state = service.start();
        var question = service.nextQuestion(state);
        var labels = hasMisconception ? List.of(catalog.misconceptionsFor(question).get(0).id()) : List.<String>of();
        var evaluation = new AnswerEvaluation(score, List.of(), List.of(), labels, "Evidence", .60);
        when(gateway.evaluate(any(), anyString(), anySet(), anyList())).thenReturn(evaluation);
        when(gateway.generateIntervention(any(), any(), anyString(), any())).thenReturn("Picture a shop sorting receipts.");
        var result = service.answer(question.id(), "A response", state);
        assertEquals(expected, result.interventionType(), expected.name());
        assertEquals("Picture a shop sorting receipts.", result.hint());
        verify(gateway).generateIntervention(eq(expected), eq(question), anyString(), eq(evaluation));
        assertEquals("ACCEPTED", result.scoreUpdate().decision());
        assertEquals(score, result.scoreUpdate().updatedMastery());
    }
}
