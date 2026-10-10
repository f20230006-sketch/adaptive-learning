package com.adaptivelearning.accounts;

import java.util.List;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class AnalyticsController {
    private final AccountRepository repository;

    public AnalyticsController(AccountRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/student/attempts")
    public List<AccountRepository.Attempt> myAttempts(@AuthenticationPrincipal UserAccount user) {
        return repository.recentAttempts(user.id());
    }

    @GetMapping({"/teacher/summary", "/reviewer/summary"})
    public Summary summary() {
        return new Summary(repository.distinctLearners(), repository.skillSummary());
    }

    public record Summary(long activeLearners, List<AccountRepository.SkillSummary> skills) {}
}
