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
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AssessmentService {
    private final CatalogService catalog;
    private final ModelGateway modelGateway;

    public AssessmentService(CatalogService catalog, ModelGateway modelGateway) {
        this.catalog = catalog;
        this.modelGateway = modelGateway;
    }

    public AssessmentState start() {
        Map<String, SkillProgress> skills = new HashMap<>();
        for (Skill skill : catalog.skills()) {
            skills.put(skill.id(), SkillProgress.initial());
        }
        return new AssessmentState(Map.copyOf(skills), List.of());
    }

    public Question nextQuestion(AssessmentState state) {
        validateState(state);
        if (!state.answeredQuestionIds().isEmpty()) {
            String lastId = state.answeredQuestionIds().get(state.answeredQuestionIds().size() - 1);
            Question lastQuestion = catalog.question(lastId);
            if (state.skills().get(lastQuestion.skill()).mastery() < 0.75) {
                Question reassessment = catalog.questions().stream()
                        .filter(question -> question.skill().equals(lastQuestion.skill()))
                        .filter(question -> !state.answeredQuestionIds().contains(question.id()))
                        .min(Comparator.comparing(Question::id))
                        .orElse(null);
                if (reassessment != null) {
                    return reassessment;
                }
            }
        }
        return catalog.questions().stream()
                .filter(question -> !state.answeredQuestionIds().contains(question.id()))
                .filter(question -> question.prerequisites().stream()
                        .allMatch(id -> state.skills().get(id).mastery() >= 0.6))
                .max(Comparator.comparingDouble((Question question) -> priority(question, state))
                        .thenComparing(Question::id, Comparator.reverseOrder()))
                .orElse(null);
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
        Question expected = nextQuestion(state);
        if (expected == null || !expected.id().equals(questionId)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Answer the current question first");
        }

        Set<String> allowedSkillIds = skillWithPrerequisites(question.skill());
        List<Misconception> allowedMisconceptions = catalog.misconceptionsFor(question);
        AnswerEvaluation evaluation =
                modelGateway.evaluate(question, answer, allowedSkillIds, allowedMisconceptions);
        validateEvaluation(evaluation, state, allowedMisconceptions);
        Map<String, SkillProgress> updatedSkills = new HashMap<>(state.skills());
        updatedSkills.put(question.skill(),
                state.skills().get(question.skill()).withScore(evaluation.correctness()));
        List<String> answered = new ArrayList<>(state.answeredQuestionIds());
        answered.add(question.id());
        AssessmentState updated = new AssessmentState(Map.copyOf(updatedSkills), List.copyOf(answered));
        String hint = evaluation.correctness() < 0.75
                ? modelGateway.generateHint(question, answer, evaluation)
                : null;
        return new AnswerResult(updated, evaluation, hint, nextQuestion(updated));
    }

    private double priority(Question question, AssessmentState state) {
        SkillProgress progress = state.skills().get(question.skill());
        return 2 * (1 - progress.mastery()) + progress.uncertainty()
                + (progress.attempts() == 0 ? 0.3 : 0) - 0.2 * question.difficulty();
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

    private void validateEvaluation(AnswerEvaluation evaluation, AssessmentState state,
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
                || (evaluation.confidence() != null && (!Double.isFinite(evaluation.confidence())
                        || evaluation.confidence() < 0 || evaluation.confidence() > 1))
                || evaluation.skillsDemonstrated().stream().anyMatch(Objects::isNull)
                || evaluation.skillsMissing().stream().anyMatch(Objects::isNull)
                || !state.skills().keySet().containsAll(evaluation.skillsDemonstrated())
                || !state.skills().keySet().containsAll(evaluation.skillsMissing())) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Model returned invalid evaluation");
        }
    }

    public record AnswerResult(
            AssessmentState state,
            AnswerEvaluation evaluation,
            String hint,
            Question nextQuestion) {}
}
