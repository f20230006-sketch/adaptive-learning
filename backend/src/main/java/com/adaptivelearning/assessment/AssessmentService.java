package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.Skill;
import com.adaptivelearning.model.ModelGateway;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AssessmentService {
    private final CatalogService catalog;
    private final ModelGateway modelGateway;
    private final DiagnosticSelection diagnosticSelection;
    private final boolean hybrid;

    public AssessmentService(CatalogService catalog, ModelGateway modelGateway) {
        this(catalog, modelGateway, "original");
    }

    @Autowired
    public AssessmentService(CatalogService catalog, ModelGateway modelGateway,
            @Value("${ASSESSMENT_POLICY:original}") String policy) {
        this.catalog = catalog;
        this.modelGateway = modelGateway;
        this.diagnosticSelection = new DiagnosticSelection(catalog);
        this.hybrid = switch (policy) {
            case "original" -> false;
            case "hybrid" -> true;
            default -> throw new IllegalArgumentException("ASSESSMENT_POLICY must be original or hybrid");
        };
    }

    public AssessmentState start() {
        Map<String, SkillProgress> skills = new HashMap<>();
        for (Skill skill : catalog.skills()) {
            skills.put(skill.id(), SkillProgress.initial());
        }
        return new AssessmentState(Map.copyOf(skills), List.of());
    }

    public Question nextQuestion(AssessmentState state) {
        var selection = selection(state);
        return selection == null ? null : selection.question();
    }

    DiagnosticSelection.Selection selection(AssessmentState state) {
        if (hybrid) {
            validateState(state);
            return diagnosticSelection.select(state, true, true);
        }
        Question selected = nextQuestion(state, true, true, true);
        return selected == null ? null
                : new DiagnosticSelection.Selection(selected, DiagnosticSelection.Purpose.INSTRUCTION);
    }

    AssessmentState nextPractice(AssessmentState state) {
        if (selection(state) != null) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Finish the current assessment first");
        }
        return new AssessmentState(state.skills(), List.of());
    }

    Question nextQuestion(AssessmentState state, boolean usePrerequisites,
            boolean allowReassessment, boolean useDifficultyPenalty) {
        validateState(state);
        if (allowReassessment && !state.answeredQuestionIds().isEmpty()) {
            String lastId = state.answeredQuestionIds().get(state.answeredQuestionIds().size() - 1);
            Question lastQuestion = catalog.question(lastId);
            if (state.skills().get(lastQuestion.skill()).mastery() < 0.75) {
                Question reassessment = catalog.questions().stream()
                        .filter(question -> question.skill().equals(lastQuestion.skill()))
                        .filter(question -> !state.answeredQuestionIds().contains(question.id()))
                        .filter(question -> !usePrerequisites || prerequisitesMet(question, state))
                        .min(Comparator.comparing(Question::id))
                        .orElse(null);
                if (reassessment != null) {
                    return reassessment;
                }
            }
        }
        return catalog.questions().stream()
                .filter(question -> !state.answeredQuestionIds().contains(question.id()))
                .filter(question -> !usePrerequisites || prerequisitesMet(question, state))
                .max(Comparator.comparingDouble((Question question) -> priority(question, state, useDifficultyPenalty))
                        .thenComparing(Question::id, Comparator.reverseOrder()))
                .orElse(null);
    }

    private boolean prerequisitesMet(Question question, AssessmentState state) {
        return question.prerequisites().stream().allMatch(id -> state.skills().get(id).mastery() >= 0.6);
    }

    public AnswerResult answer(String questionId, String answer, AssessmentState state) {
        validateState(state);
        if (answer == null || answer.isBlank() || answer.length() > 4000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Answer must contain 1 to 4000 characters");
        }
        Question question = catalog.question(questionId);
        if (question == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Unknown question");
        }
        var expected = selection(state);
        if (expected == null || !expected.question().id().equals(questionId)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Answer the current question first");
        }

        AnswerEvaluation evaluation = grade(question, answer);
        Map<String, SkillProgress> updatedSkills = new HashMap<>(state.skills());
        updatedSkills.put(question.skill(),
                state.skills().get(question.skill()).withScore(evaluation.correctness()));
        List<String> answered = new ArrayList<>(state.answeredQuestionIds());
        answered.add(question.id());
        AssessmentState updated = new AssessmentState(Map.copyOf(updatedSkills), List.copyOf(answered));
        String hint = evaluation.correctness() < 0.75
                && expected.purpose() != DiagnosticSelection.Purpose.DIAGNOSTIC
                ? modelGateway.generateHint(question, answer, evaluation)
                : null;
        var next = selection(updated);
        return new AnswerResult(updated, evaluation, hint, next == null ? null : next.question(),
                next == null ? null : next.purpose().name());
    }

    AnswerEvaluation grade(Question question, String answer) {
        Set<String> allowedSkillIds = skillWithPrerequisites(question.skill());
        List<Misconception> allowedMisconceptions = catalog.misconceptionsFor(question);
        AnswerEvaluation evaluation = modelGateway.evaluate(question, answer, allowedSkillIds, allowedMisconceptions);
        validateEvaluation(evaluation, allowedSkillIds, allowedMisconceptions);
        return evaluation;
    }

    private double priority(Question question, AssessmentState state, boolean useDifficultyPenalty) {
        SkillProgress progress = state.skills().get(question.skill());
        return 2 * (1 - progress.mastery()) + progress.uncertainty()
                + (progress.attempts() == 0 ? 0.3 : 0)
                - (useDifficultyPenalty ? 0.2 * question.difficulty() : 0);
    }

    private void validateState(AssessmentState state) {
        if (state == null || state.skills() == null || state.answeredQuestionIds() == null
                || !state.skills().keySet().equals(catalog.skills().stream()
                        .map(Skill::id).collect(java.util.stream.Collectors.toSet()))
                || state.answeredQuestionIds().stream().anyMatch(
                        id -> catalog.question(id) == null)
                || state.answeredQuestionIds().stream().distinct().count()
                        != state.answeredQuestionIds().size()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid assessment state");
        }
        for (SkillProgress progress : state.skills().values()) {
            if (progress == null || !Double.isFinite(progress.mastery())
                    || progress.mastery() < 0 || progress.mastery() > 1
                    || !Double.isFinite(progress.uncertainty())
                    || progress.uncertainty() < 0 || progress.uncertainty() > 1
                    || progress.attempts() < 0 || progress.attempts() > 1000) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid skill progress");
            }
        }
    }

    /**
     * The grader is told to judge the target skill, so it is shown that skill and the skills it
     * builds on, never the learner's whole profile.
     */
    private Set<String> skillWithPrerequisites(String skillId) {
        Map<String, Skill> byId = new HashMap<>();
        for (Skill skill : catalog.skills()) {
            byId.put(skill.id(), skill);
        }
        Set<String> collected = new LinkedHashSet<>();
        collectSkill(byId, skillId, collected);
        return Set.copyOf(collected);
    }

    private void collectSkill(Map<String, Skill> byId, String skillId, Set<String> collected) {
        if (!collected.add(skillId)) {
            return;
        }
        Skill skill = byId.get(skillId);
        if (skill == null) {
            return;
        }
        for (String prerequisite : skill.prerequisites()) {
            collectSkill(byId, prerequisite, collected);
        }
    }

    private void validateEvaluation(AnswerEvaluation evaluation, Set<String> allowedSkillIds,
            List<Misconception> allowedMisconceptions) {
        Set<String> allowedMisconceptionIds = new LinkedHashSet<>();
        for (Misconception misconception : allowedMisconceptions) {
            allowedMisconceptionIds.add(misconception.id());
        }
        if (evaluation != null && evaluation.misconceptions() != null
                && !allowedMisconceptionIds.containsAll(evaluation.misconceptions())) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Model returned invalid evaluation");
        }
        if (evaluation == null || evaluation.correctness() == null
                || !Double.isFinite(evaluation.correctness())
                || evaluation.correctness() < 0 || evaluation.correctness() > 1
                || evaluation.skillsDemonstrated() == null
                || evaluation.skillsMissing() == null
                || evaluation.misconceptions() == null
                || evaluation.evidence() == null || evaluation.evidence().isBlank()
                || evaluation.skillsDemonstrated().stream().anyMatch(Objects::isNull)
                || evaluation.skillsMissing().stream().anyMatch(Objects::isNull)
                || !allowedSkillIds.containsAll(evaluation.skillsDemonstrated())
                || !allowedSkillIds.containsAll(evaluation.skillsMissing())
                || evaluation.skillsDemonstrated().stream().anyMatch(evaluation.skillsMissing()::contains)) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Model returned invalid evaluation");
        }
    }

    public record AnswerResult(
            AssessmentState state,
            AnswerEvaluation evaluation,
            String hint,
            Question nextQuestion,
            String nextPurpose) {}
}
