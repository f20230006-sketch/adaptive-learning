package com.adaptivelearning.assessment;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.ArrayList;
import java.util.List;

/**
 * Per-skill learner state. {@code misconceptions} holds catalogue IDs the grader reported for this
 * skill that no later strong answer has cleared; {@code resolvedMisconceptions} holds the cleared ones.
 * States saved before these fields existed load with empty lists.
 */
public record SkillProgress(double mastery, double uncertainty, int attempts,
        List<String> misconceptions, List<String> resolvedMisconceptions) {
    static final int MAX_TRACKED = 20;

    @JsonCreator
    public SkillProgress(@JsonProperty("mastery") double mastery,
            @JsonProperty("uncertainty") double uncertainty,
            @JsonProperty("attempts") int attempts,
            @JsonProperty("misconceptions") List<String> misconceptions,
            @JsonProperty("resolvedMisconceptions") List<String> resolvedMisconceptions) {
        this.mastery = mastery;
        this.uncertainty = uncertainty;
        this.attempts = attempts;
        this.misconceptions = misconceptions == null ? List.of() : List.copyOf(misconceptions);
        this.resolvedMisconceptions = resolvedMisconceptions == null ? List.of() : List.copyOf(resolvedMisconceptions);
    }

    public SkillProgress(double mastery, double uncertainty, int attempts) {
        this(mastery, uncertainty, attempts, List.of(), List.of());
    }

    public static SkillProgress initial() {
        return new SkillProgress(0.5, 1.0, 0);
    }

    public SkillProgress withScore(double score) {
        int nextAttempts = attempts + 1;
        double nextMastery = (mastery * attempts + score) / nextAttempts;
        return new SkillProgress(nextMastery, 1.0 / Math.sqrt(nextAttempts + 1), nextAttempts,
                misconceptions, resolvedMisconceptions);
    }

    /**
     * Detected labels become active. A strong answer (score at least 0.75) with no label detected
     * moves the active labels to resolved, which is the evidence that a correction worked.
     */
    public SkillProgress withMisconceptions(List<String> detected, double score) {
        List<String> active = new ArrayList<>(misconceptions);
        List<String> resolved = new ArrayList<>(resolvedMisconceptions);
        if (detected == null || detected.isEmpty()) {
            if (score >= 0.75 && !active.isEmpty()) {
                resolved.removeAll(active);
                resolved.addAll(active);
                active.clear();
            }
        } else {
            for (String id : detected) {
                resolved.remove(id);
                if (!active.contains(id)) {
                    active.add(id);
                }
            }
        }
        return new SkillProgress(mastery, uncertainty, attempts, latest(active), latest(resolved));
    }

    private static List<String> latest(List<String> ids) {
        return List.copyOf(ids.size() <= MAX_TRACKED ? ids : ids.subList(ids.size() - MAX_TRACKED, ids.size()));
    }
}
