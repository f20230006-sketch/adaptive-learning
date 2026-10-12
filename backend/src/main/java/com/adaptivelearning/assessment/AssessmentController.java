package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.accounts.AccountRepository;
import com.adaptivelearning.accounts.UserAccount;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.annotation.Transactional;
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

    public AssessmentController(AssessmentService service, CatalogService catalog,
            AccountRepository accounts, AssessmentProgressRepository progress) {
        this.service = service;
        this.catalog = catalog;
        this.accounts = accounts;
        this.progress = progress;
    }

    @PostMapping("/start")
    @Transactional
    public StepResponse start(@AuthenticationPrincipal UserAccount user) {
        AssessmentState state = service.start();
        progress.save(user.id(), state);
        return new StepResponse(state, publicQuestion(service.nextQuestion(state)), null, null);
    }

    @GetMapping("/current")
    public ResponseEntity<StepResponse> current(@AuthenticationPrincipal UserAccount user) {
        AssessmentState state = progress.load(user.id()).orElse(null);
        return state == null ? ResponseEntity.noContent().build()
                : ResponseEntity.ok(new StepResponse(
                        state, publicQuestion(service.nextQuestion(state)), null, null));
    }

    @PostMapping("/answer")
    @Transactional
    public StepResponse answer(@AuthenticationPrincipal UserAccount user,
            @RequestBody AnswerRequest request) {
        AssessmentState state = progress.load(user.id()).orElseThrow(
                () -> new ResponseStatusException(HttpStatus.CONFLICT, "Start an assessment first"));
        AssessmentService.AnswerResult result =
                service.answer(request.questionId(), request.answer(), state);
        progress.save(user.id(), result.state());
        accounts.recordAttempt(user.id(), request.questionId(),
                catalog.question(request.questionId()).skill(), result.evaluation().correctness());
        return new StepResponse(result.state(), publicQuestion(result.nextQuestion()),
                result.evaluation(), result.hint());
    }

    private PublicQuestion publicQuestion(Question question) {
        return question == null ? null : new PublicQuestion(
                question.id(), question.question(), question.skill(),
                question.difficulty(), question.type());
    }

    public record AnswerRequest(String questionId, String answer) {}

    public record PublicQuestion(
            String id, String question, String skill, double difficulty, String type) {}

    public record StepResponse(
            AssessmentState state,
            PublicQuestion question,
            AnswerEvaluation evaluation,
            String hint) {}
}
