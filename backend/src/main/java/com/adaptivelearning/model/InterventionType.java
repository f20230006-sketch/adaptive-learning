package com.adaptivelearning.model;

public enum InterventionType {
    APPLICATION_EXAMPLE("Use a different scenario and show how the topic applies there."),
    MISCONCEPTION_CORRECTION("Address the reported false belief and explain the distinction it misses."),
    HINT("Give a single clue that helps the learner build the missing reasoning."),
    PREREQUISITE_LESSON("Teach the weak foundational idea needed before a dependent topic.");

    private final String instruction;

    InterventionType(String instruction) {
        this.instruction = instruction;
    }

    public String instruction() {
        return instruction;
    }
}
