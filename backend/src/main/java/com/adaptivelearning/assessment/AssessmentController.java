package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.accounts.AccountRepository;
import com.adaptivelearning.accounts.UserAccount;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assessment")
public class AssessmentController {
    private final AssessmentService service;
    private final CatalogService catalog;
    private final AccountRepository accounts;
    private final AssessmentProgressRepository progress;
    private final TransactionTemplate transaction;

    public AssessmentController(AssessmentService service, CatalogService catalog,
            AccountRepository accounts, AssessmentProgressRepository progress, TransactionTemplate transaction) {
        this.service = service;
        this.catalog = catalog;
        this.accounts = accounts;
        this.progress = progress;
        this.transaction = transaction;
    }

    @PostMapping("/start")
    @Transactional
    public StepResponse start(@AuthenticationPrincipal UserAccount user) {
        AssessmentState state = progress.initialize(user.id(), service.start());
        return new StepResponse(publicState(state), publicQuestion(service.selection(state)), null, null);
    }

    @GetMapping("/current")
    public ResponseEntity<StepResponse> current(@AuthenticationPrincipal UserAccount user) {
        AssessmentState state = progress.load(user.id()).orElse(null);
        return state == null ? ResponseEntity.noContent().build()
                : ResponseEntity.ok(new StepResponse(
                        publicState(state), publicQuestion(service.selection(state)), null, null));
    }

    @PostMapping("/practice")
    public StepResponse practice(@AuthenticationPrincipal UserAccount user) {
        var snapshot = progress.snapshot(user.id()).orElseThrow(
                () -> new ResponseStatusException(HttpStatus.CONFLICT, "Start an assessment first"));
        var state = service.nextPractice(snapshot.state());
        if (!progress.advance(user.id(), snapshot, state)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Assessment advanced. Reload and try again.");
        }
        return new StepResponse(publicState(state), publicQuestion(service.selection(state)), null, null);
    }

    @PostMapping("/answer")
    public StepResponse answer(@AuthenticationPrincipal UserAccount user,
            @RequestBody AnswerRequest request) {
        var snapshot = progress.snapshot(user.id()).orElseThrow(
                () -> new ResponseStatusException(HttpStatus.CONFLICT, "Start an assessment first"));
        AssessmentService.AnswerResult result =
                service.answer(request.questionId(), request.answer(), snapshot.state());
        transaction.executeWithoutResult(status -> {
            if (!progress.advance(user.id(), snapshot, result.state())) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Assessment advanced. Reload and try again.");
            }
            // The skill comes from the result because generated questions are not in the catalogue.
            accounts.recordAttempt(user.id(), request.questionId(),
                    result.scoreUpdate().skill(), result.evaluation().correctness());
        });
        return new StepResponse(publicState(result.state()),
                publicQuestion(result.nextQuestion(), result.nextPurpose()),
                result.evaluation(), result.hint(), result.interventionType(), result.scoreUpdate());
    }

    /** Generated questions carry their rubric, so the browser receives the state without them. */
    private static AssessmentState publicState(AssessmentState state) {
        return new AssessmentState(state.skills(), state.answeredQuestionIds());
    }

    private PublicQuestion publicQuestion(DiagnosticSelection.Selection selection) {
        return selection == null ? null : publicQuestion(selection.question(), selection.purpose().name());
    }

    private PublicQuestion publicQuestion(Question question, String purpose) {
        return question == null ? null : new PublicQuestion(
                question.id(), question.question(), question.skill(),
                question.difficulty(), question.type(), purpose);
    }

    public record AnswerRequest(String questionId, String answer) {}

    public record PublicQuestion(
            String id, String question, String skill, double difficulty, String type, String purpose) {}

    public record StepResponse(
            AssessmentState state,
            PublicQuestion question,
            AnswerEvaluation evaluation,
            String hint,
            com.adaptivelearning.model.InterventionType interventionType,
            AssessmentService.ScoreUpdate scoreUpdate) {
        public StepResponse(AssessmentState state, PublicQuestion question, AnswerEvaluation evaluation, String hint) {
            this(state, question, evaluation, hint, null, null);
        }
    }
}
