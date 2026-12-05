package com.adaptivelearning.catalog;

import java.util.List;

public record Skill(String id, String name, List<String> prerequisites) {}
