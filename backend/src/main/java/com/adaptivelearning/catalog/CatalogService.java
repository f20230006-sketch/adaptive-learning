package com.adaptivelearning.catalog;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final Map<String, Skill> skills;
    private final Map<String, Question> questions;

    public CatalogService(ObjectMapper mapper) {
        try {
            List<Skill> loadedSkills = mapper.readValue(
                    new ClassPathResource("data/skills.json").getInputStream(), SkillFile.class).skills();
            List<Question> loadedQuestions = mapper.readValue(
                    new ClassPathResource("data/questions.json").getInputStream(), QuestionFile.class).questions();
            skills = uniqueSkills(loadedSkills);
            questions = uniqueQuestions(loadedQuestions);
            validateReferences();
        } catch (IOException exception) {
            throw new IllegalStateException("Cannot load assessment catalog", exception);
        }
    }

    public List<Skill> skills() {
        return List.copyOf(skills.values());
    }

    public List<Question> questions() {
        return List.copyOf(questions.values());
    }

    public Question question(String id) {
        return questions.get(id);
    }

    private Map<String, Skill> uniqueSkills(List<Skill> source) {
        Map<String, Skill> result = new LinkedHashMap<>();
        for (Skill skill : source) {
            if (skill.id() == null || skill.id().isBlank()
                    || skill.prerequisites() == null || result.putIfAbsent(skill.id(), skill) != null) {
                throw new IllegalStateException("Invalid or duplicate skill ID");
            }
        }
        return Collections.unmodifiableMap(result);
    }

    private Map<String, Question> uniqueQuestions(List<Question> source) {
        Map<String, Question> result = new LinkedHashMap<>();
        for (Question question : source) {
            if (question.id() == null || question.id().isBlank()
                    || question.question() == null || question.question().isBlank()
                    || question.expectedConcepts() == null || question.expectedConcepts().isEmpty()
                    || question.prerequisites() == null
                    || question.difficulty() < 0 || question.difficulty() > 1
                    || result.putIfAbsent(question.id(), question) != null) {
                throw new IllegalStateException("Invalid or duplicate question");
            }
        }
        return Collections.unmodifiableMap(result);
    }

    private void validateReferences() {
        for (Skill skill : skills.values()) {
            if (!skills.keySet().containsAll(skill.prerequisites())) {
                throw new IllegalStateException("Unknown prerequisite for " + skill.id());
            }
        }
        for (Question question : questions.values()) {
            if (!skills.containsKey(question.skill())
                    || !skills.keySet().containsAll(question.prerequisites())) {
                throw new IllegalStateException("Unknown skill in question " + question.id());
            }
        }
    }

    private record SkillFile(List<Skill> skills) {}
    private record QuestionFile(List<Question> questions) {}
}
