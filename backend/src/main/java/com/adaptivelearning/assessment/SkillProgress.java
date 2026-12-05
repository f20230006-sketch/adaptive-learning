package com.adaptivelearning.assessment;

public record SkillProgress(double mastery, double uncertainty, int attempts) {
    public static SkillProgress initial() {
        return new SkillProgress(0.5, 1.0, 0);
    }

    public SkillProgress withScore(double score) {
        int nextAttempts = attempts + 1;
        double nextMastery = (mastery * attempts + score) / nextAttempts;
        return new SkillProgress(nextMastery, 1.0 / Math.sqrt(nextAttempts + 1), nextAttempts);
    }
}
