package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Misconception;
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
    void confidenceOutsideZeroToOneIsRejected() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.5, List.of(), 1.4));
        AssessmentState initial = service.start();
        Question first = service.nextQuestion(initial);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> service.answer(first.id(), "A considered answer", initial));

        assertEquals(HttpStatus.BAD_GATEWAY, error.getStatusCode());
    }

    @Test
    void missingConfidenceIsAccepted() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.5, List.of(), null));
        AssessmentState initial = service.start();
        Question first = service.nextQuestion(initial);

        AssessmentService.AnswerResult result = service.answer(first.id(), "A considered answer", initial);

        assertEquals(1, result.state().skills().get(first.skill()).attempts());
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
        Map<String, SkillProgress> firstSkills = masteredProfile();
        firstSkills.put("supervised_learning", new SkillProgress(0.1, 0.5, 1));
        Map<String, SkillProgress> secondSkills = masteredProfile();
        secondSkills.put("unsupervised_learning", new SkillProgress(0.1, 0.5, 1));

        String firstTarget = service.nextQuestion(
                new AssessmentState(firstSkills, List.of())).skill();
        String secondTarget = service.nextQuestion(
                new AssessmentState(secondSkills, List.of())).skill();

        assertEquals("supervised_learning", firstTarget);
        assertEquals("unsupervised_learning", secondTarget);
    }

    /**
     * Every skill starts mastered so the single weak skill is what drives selection. A profile
     * left at the initial 0.5 would block questions behind unmet prerequisites and would also
     * let an untouched skill win on the first-assessment bonus instead of the weak one.
     */
    private Map<String, SkillProgress> masteredProfile() {
        Map<String, SkillProgress> skills = new java.util.HashMap<>();
        for (com.adaptivelearning.catalog.Skill skill : catalog.skills()) {
            skills.put(skill.id(), new SkillProgress(0.9, 0.5, 1));
        }
        return skills;
    }
    @Test
    void unknownMisconceptionIdCannotChangeLearnerState() {
        AssessmentService service = new AssessmentService(catalog,
                new StubModel(0.4, List.of("mc_not_in_the_vocabulary")));
        AssessmentState initial = service.start();
        Question first = service.nextQuestion(initial);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> service.answer(first.id(), "A considered answer", initial));

        assertEquals(HttpStatus.BAD_GATEWAY, error.getStatusCode());
        assertEquals(0, initial.skills().get(first.skill()).attempts());
    }

    @Test
    void misconceptionAllowedForTheQuestionIsAccepted() {
        Question clustering = weakClusteringQuestion();
        String allowed = catalog.misconceptionsFor(clustering).stream()
                .map(Misconception::id).findFirst().orElseThrow();
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.4, List.of(allowed)));

        AssessmentService.AnswerResult result = service.answer(clustering.id(),
                "Clustering sorts rows into the classes we already know",
                new AssessmentState(weakClusteringProfile(), List.of()));

        assertEquals(List.of(allowed), result.evaluation().misconceptions());
    }

    @Test
    void graderSeesOnlyTheTargetSkillAndItsPrerequisites() {
        RecordingModel model = new RecordingModel();
        AssessmentService service = new AssessmentService(catalog, model);
        Question clustering = weakClusteringQuestion();

        service.answer(clustering.id(), "A considered answer",
                new AssessmentState(weakClusteringProfile(), List.of()));

        assertEquals(Set.of("clustering", "unsupervised_learning", "ml_basics"), model.allowedSkillIds);
        assertNotEquals(catalog.skills().size(), model.allowedSkillIds.size());
    }

    @Test
    void graderSeesOnlyTheMisconceptionsLinkedToTheQuestion() {
        RecordingModel model = new RecordingModel();
        AssessmentService service = new AssessmentService(catalog, model);
        Question clustering = weakClusteringQuestion();

        service.answer(clustering.id(), "A considered answer",
                new AssessmentState(weakClusteringProfile(), List.of()));

        assertEquals(catalog.misconceptionsFor(clustering), model.allowedMisconceptions);
        assertNotEquals(catalog.misconceptions().size(), model.allowedMisconceptions.size());
        for (Misconception misconception : model.allowedMisconceptions) {
            assertTrue(misconception.skill().equals(clustering.skill())
                            || misconception.questions().contains(clustering.id()),
                    "unrelated label offered to the grader: " + misconception.id());
        }
    }

    /** A profile where clustering is the only weak skill, so a clustering question comes next. */
    private Map<String, SkillProgress> weakClusteringProfile() {
        Map<String, SkillProgress> skills = masteredProfile();
        skills.put("clustering", new SkillProgress(0.1, 0.5, 1));
        return skills;
    }

    private Question weakClusteringQuestion() {
        AssessmentService service = new AssessmentService(catalog, new StubModel(0.4));
        Question next = service.nextQuestion(new AssessmentState(weakClusteringProfile(), List.of()));
        assertEquals("clustering", next.skill());
        return next;
    }

    private static class StubModel implements ModelGateway {
        private final double score;
        private final List<String> misconceptions;
        private final Double confidence;

        StubModel(double score) {
            this(score, List.of());
        }

        StubModel(double score, List<String> misconceptions) {
            this(score, misconceptions, 0.9);
        }

        StubModel(double score, List<String> misconceptions, Double confidence) {
            this.score = score;
            this.misconceptions = misconceptions;
            this.confidence = confidence;
        }

        @Override
        public AnswerEvaluation evaluate(Question question, String answer,
                Set<String> allowedSkillIds, List<Misconception> allowedMisconceptions) {
            return new AnswerEvaluation(score, List.of(question.skill()), List.of(),
                    misconceptions, "The answer addresses the target concept.", confidence);
        }

        @Override
        public String generateHint(Question question, String answer, AnswerEvaluation evaluation) {
            return "Consider the labels in the training data.";
        }
    }

    /** Captures what the service chose to reveal to the grader. */
    private static class RecordingModel implements ModelGateway {
        private Set<String> allowedSkillIds;
        private List<Misconception> allowedMisconceptions;

        @Override
        public AnswerEvaluation evaluate(Question question, String answer,
                Set<String> skillIds, List<Misconception> misconceptions) {
            this.allowedSkillIds = skillIds;
            this.allowedMisconceptions = misconceptions;
            return new AnswerEvaluation(0.9, List.of(question.skill()), List.of(),
                    List.of(), "The answer addresses the target concept.", null);
        }

        @Override
        public String generateHint(Question question, String answer, AnswerEvaluation evaluation) {
            return "Consider the labels in the training data.";
        }
    }
}
