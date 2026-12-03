package com.adaptivelearning.catalog;

import java.util.List;

public record Misconception(
        String id,
        String skill,
        String name,
        String description,
        List<String> questions) {}
