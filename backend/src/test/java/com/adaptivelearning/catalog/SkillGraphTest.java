package com.adaptivelearning.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;

/**
 * Integrity checks for the active skill graph. CatalogService rejects dangling references but
 * has no cycle detection, and a cycle would silently make questions unreachable instead of
 * failing the catalog load.
 */
class SkillGraphTest {
    private static final String GRAPH = "data/skills.json";

    /** The four pilot skills, with the names they shipped with. Questions reference these IDs. */
    private static final Map<String, String> REQUIRED_SKILLS = Map.of(
            "supervised_learning", "Supervised Learning",
            "unsupervised_learning", "Unsupervised Learning",
            "classification", "Classification",
            "clustering", "Clustering");

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void graphHasRequiredFieldsAndUniqueIds() throws IOException {
        List<Skill> skills = readSkills();
        for (Skill skill : skills) {
            assertTrue(skill.id() != null && !skill.id().isBlank(), GRAPH + " has a blank skill ID");
            assertTrue(skill.name() != null && !skill.name().isBlank(),
                    GRAPH + " skill " + skill.id() + " has a blank name");
            assertTrue(skill.prerequisites() != null,
                    GRAPH + " skill " + skill.id() + " has null prerequisites");
        }
        assertEquals(skills.size(), indexById(skills).size(), GRAPH + " has duplicate skill IDs");
    }

    @Test
    void everyPrerequisiteResolvesToAnExistingSkill() throws IOException {
        Map<String, Skill> skills = skillsById();
        for (Skill skill : skills.values()) {
            for (String prerequisite : skill.prerequisites()) {
                assertTrue(skills.containsKey(prerequisite),
                        GRAPH + ": skill " + skill.id() + " requires unknown skill " + prerequisite);
            }
            assertTrue(!skill.prerequisites().contains(skill.id()),
                    GRAPH + ": skill " + skill.id() + " is its own prerequisite");
        }
    }

    @Test
    void prerequisiteGraphIsAcyclic() throws IOException {
        Map<String, Skill> skills = skillsById();
        Set<String> settled = new HashSet<>();
        for (String id : skills.keySet()) {
            walk(skills, id, new ArrayDeque<>(), new HashSet<>(), settled);
        }
        assertEquals(skills.size(), settled.size(), GRAPH + ": not every skill was reachable");
    }

    @Test
    void everyQuestionSkillAndPrerequisiteExists() throws IOException {
        Map<String, Skill> skills = skillsById();
        for (Question question : readQuestions()) {
            assertTrue(skills.containsKey(question.skill()),
                    GRAPH + " is missing skill " + question.skill() + " used by " + question.id());
            for (String prerequisite : question.prerequisites()) {
                assertTrue(skills.containsKey(prerequisite),
                        GRAPH + " is missing prerequisite " + prerequisite + " used by " + question.id());
            }
        }
    }

    @Test
    void graphKeepsExistingSkillIdsAndNames() throws IOException {
        Map<String, Skill> skills = skillsById();
        for (Map.Entry<String, String> required : REQUIRED_SKILLS.entrySet()) {
            assertTrue(skills.containsKey(required.getKey()),
                    GRAPH + " drops pilot skill " + required.getKey());
            assertEquals(required.getValue(), skills.get(required.getKey()).name(),
                    GRAPH + " renames pilot skill " + required.getKey());
        }
    }

    @Test
    void graphStaysWithinTheDocumentedSkillCount() throws IOException {
        int count = skillsById().size();
        assertTrue(count >= 10 && count <= 15,
                "README and MODEL_ARCHITECTURE target 10 to 15 skills, found " + count);
    }

    /** Depth-first walk that reports the full cycle path rather than just failing. */
    private void walk(Map<String, Skill> skills, String id,
            Deque<String> path, Set<String> onPath, Set<String> settled) {
        if (settled.contains(id)) {
            return;
        }
        if (!onPath.add(id)) {
            List<String> cycle = new ArrayList<>(path);
            cycle.add(id);
            fail(GRAPH + " has a prerequisite cycle: " + String.join(" -> ", cycle));
        }
        path.addLast(id);
        for (String prerequisite : skills.get(id).prerequisites()) {
            walk(skills, prerequisite, path, onPath, settled);
        }
        path.removeLast();
        onPath.remove(id);
        settled.add(id);
    }

    private Map<String, Skill> skillsById() throws IOException {
        return indexById(readSkills());
    }

    private Map<String, Skill> indexById(List<Skill> skills) {
        Map<String, Skill> result = new LinkedHashMap<>();
        for (Skill skill : skills) {
            result.putIfAbsent(skill.id(), skill);
        }
        return result;
    }

    private List<Skill> readSkills() throws IOException {
        return mapper.readValue(new ClassPathResource(GRAPH).getInputStream(), SkillFile.class).skills();
    }

    private List<Question> readQuestions() throws IOException {
        return mapper.readValue(
                new ClassPathResource("data/questions.json").getInputStream(), QuestionFile.class).questions();
    }

    private record SkillFile(List<Skill> skills) {}
    private record QuestionFile(List<Question> questions) {}
}
