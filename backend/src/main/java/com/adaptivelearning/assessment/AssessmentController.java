package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.Question;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assessment")
public class AssessmentController {
    private final AssessmentService service;

    public AssessmentController(AssessmentService service) {
        this.service = service;
    }

    @PostMapping("/start")
    public StepResponse start() {
        AssessmentState state = service.start();
        return new StepResponse(state, publicQuestion(service.nextQuestion(state)), null, null);
    }

    @PostMapping("/answer")
    public StepResponse answer(@RequestBody AnswerRequest request) {
        AssessmentService.AnswerResult result =
                service.answer(request.questionId(), request.answer(), request.state());
        return new StepResponse(result.state(), publicQuestion(result.nextQuestion()),
                result.evaluation(), result.hint());
    }

    private PublicQuestion publicQuestion(Question question) {
        return question == null ? null : new PublicQuestion(
                question.id(), question.question(), question.skill(),
                question.difficulty(), question.type());
    }

    public record AnswerRequest(String questionId, String answer, AssessmentState state) {}

    public record PublicQuestion(
            String id, String question, String skill, double difficulty, String type) {}

    public record StepResponse(
            AssessmentState state,
            PublicQuestion question,
            AnswerEvaluation evaluation,
            String hint) {}
}
