package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.model.ModelGateway;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

class AssessmentServiceTest {
    private final CatalogService catalog = new CatalogService(new ObjectMapper());

    @Test
    void answerUpdatesTargetSkillAndSelectsAnotherQuestion() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.9));
        AssessmentState initial = service.start();
        Question first = service.nextQuestion(initial);

        AssessmentService.AnswerResult result =
                service.answer(first.id(), "A considered answer", initial);

        assertEquals(1, result.state().skills().get(first.skill()).attempts());
        assertEquals(0.9, result.state().skills().get(first.skill()).mastery());
        assertEquals(1, result.state().answeredQuestionIds().size());
        assertNotNull(result.nextQuestion());
        assertNotEquals(first.id(), result.nextQuestion().id());
    }

    @Test
    void invalidModelScoreCannotChangeLearnerState() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(1.5));
        AssessmentState initial = service.start();
        Question first = service.nextQuestion(initial);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> service.answer(first.id(), "A considered answer", initial));

        assertEquals(HttpStatus.BAD_GATEWAY, error.getStatusCode());
        assertEquals(0, initial.skills().get(first.skill()).attempts());
    }

    @Test
    void cannotAnswerQuestionOutOfSequence() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.8));
        AssessmentState initial = service.start();
        Question later = catalog.questions().stream()
                .filter(question -> !question.id().equals(service.nextQuestion(initial).id()))
                .findFirst().orElseThrow();

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> service.answer(later.id(), "A considered answer", initial));

        assertEquals(HttpStatus.CONFLICT, error.getStatusCode());
    }

    @Test
    void differentWeaknessesLeadToDifferentTargetSkills() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.8));
        AssessmentState initial = service.start();
        Map<String, SkillProgress> firstSkills = new java.util.HashMap<>(initial.skills());
        firstSkills.put("supervised_learning", new SkillProgress(0.1, 0.5, 1));
        firstSkills.put("unsupervised_learning", new SkillProgress(0.9, 0.5, 1));
        Map<String, SkillProgress> secondSkills = new java.util.HashMap<>(initial.skills());
        secondSkills.put("supervised_learning", new SkillProgress(0.9, 0.5, 1));
        secondSkills.put("unsupervised_learning", new SkillProgress(0.1, 0.5, 1));

        String firstTarget = service.nextQuestion(
                new AssessmentState(firstSkills, List.of())).skill();
        String secondTarget = service.nextQuestion(
                new AssessmentState(secondSkills, List.of())).skill();

        assertEquals("supervised_learning", firstTarget);
        assertEquals("unsupervised_learning", secondTarget);
    }
    private static class StubModel implements ModelGateway {
        private final double score;

        StubModel(double score) {
            this.score = score;
        }

        @Override
        public AnswerEvaluation evaluate(Question question, String answer, Set<String> allowedSkillIds) {
            return new AnswerEvaluation(score, List.of(question.skill()), List.of(),
                    List.of(), "The answer addresses the target concept.");
        }

        @Override
        public String generateHint(Question question, String answer, AnswerEvaluation evaluation) {
            return "Consider the labels in the training data.";
        }
    }
}
