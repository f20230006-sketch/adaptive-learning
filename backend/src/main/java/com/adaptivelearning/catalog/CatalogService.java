package com.adaptivelearning.catalog;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final Map<String, Skill> skills;
    private final Map<String, Question> questions;
    private final Map<String, Misconception> misconceptions;

    private final String version;

    public CatalogService(ObjectMapper mapper) {
        this(mapper, "rubrics-v1");
    }

    @Autowired
    public CatalogService(ObjectMapper mapper, @Value("${CATALOG_VERSION:rubrics-v1}") String version) {
        this.version = version;
        String questionFile = switch (version) {
            case "rubrics-v1" -> "data/questions.json";
            case "expanded-v1" -> "data/questions-expanded-v1.json";
            default -> throw new IllegalArgumentException("Unknown CATALOG_VERSION");
        };
        try {
            List<Skill> loadedSkills = mapper.readValue(
                    new ClassPathResource("data/skills.json").getInputStream(), SkillFile.class).skills();
            List<Question> loadedQuestions = mapper.readValue(
                    new ClassPathResource(questionFile).getInputStream(), QuestionFile.class).questions();
            List<Misconception> loadedMisconceptions = mapper.readValue(
                    new ClassPathResource("data/misconceptions.json").getInputStream(),
                    MisconceptionFile.class).misconceptions();
            skills = uniqueSkills(loadedSkills);
            questions = uniqueQuestions(loadedQuestions);
            misconceptions = uniqueMisconceptions(loadedMisconceptions);
            validateReferences();
        } catch (IOException exception) {
            throw new IllegalStateException("Cannot load assessment catalog", exception);
        }
    }

    public String version() {
        return version;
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

    public List<Misconception> misconceptions() {
        return List.copyOf(misconceptions.values());
    }

    /**
     * The labels a learner could plausibly show on this question: every label for the target
     * skill, plus labels from other skills that were explicitly linked to this question.
     */
    public List<Misconception> misconceptionsFor(Question question) {
        if (question == null) {
            return List.of();
        }
        List<Misconception> result = new ArrayList<>();
        for (Misconception misconception : misconceptions.values()) {
            if (misconception.skill().equals(question.skill())
                    || misconception.questions().contains(question.id())) {
                result.add(misconception);
            }
        }
        return List.copyOf(result);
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
                    || !Double.isFinite(question.difficulty()) || question.difficulty() < 0 || question.difficulty() > 1
                    || result.putIfAbsent(question.id(), question) != null) {
                throw new IllegalStateException("Invalid or duplicate question");
            }
        }
        return Collections.unmodifiableMap(result);
    }

    private Map<String, Misconception> uniqueMisconceptions(List<Misconception> source) {
        Map<String, Misconception> result = new LinkedHashMap<>();
        for (Misconception misconception : source) {
            if (misconception.id() == null || misconception.id().isBlank()
                    || misconception.name() == null || misconception.name().isBlank()
                    || misconception.description() == null || misconception.description().isBlank()
                    || misconception.questions() == null
                    || result.putIfAbsent(misconception.id(), misconception) != null) {
                throw new IllegalStateException("Invalid or duplicate misconception");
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
        for (Misconception misconception : misconceptions.values()) {
            if (!skills.containsKey(misconception.skill())
                    || !questions.keySet().containsAll(misconception.questions())) {
                throw new IllegalStateException("Unknown reference in misconception " + misconception.id());
            }
        }
    }

    private record SkillFile(List<Skill> skills) {}
    private record QuestionFile(List<Question> questions) {}
    private record MisconceptionFile(List<Misconception> misconceptions) {}
}
