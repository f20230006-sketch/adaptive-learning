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
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.core.io.ClassPathResource;

/**
 * Integrity checks for every skill graph in the data directory, including drafts that
 * CatalogService does not load yet. CatalogService rejects dangling references but has no
 * cycle detection, and a cycle would silently make questions unreachable instead of failing.
 */
class SkillGraphTest {
    private static final String ACTIVE = "data/skills.json";
    private static final String PROPOSED = "data/skills.proposed.json";
    private static final Set<String> REQUIRED_IDS =
            Set.of("supervised_learning", "unsupervised_learning", "classification", "clustering");

    private final ObjectMapper mapper = new ObjectMapper();

    @ParameterizedTest
    @ValueSource(strings = {ACTIVE, PROPOSED})
    void graphHasRequiredFieldsAndUniqueIds(String resource) throws IOException {
        List<Skill> skills = readSkills(resource);
        for (Skill skill : skills) {
            assertTrue(skill.id() != null && !skill.id().isBlank(), resource + " has a blank skill ID");
            assertTrue(skill.name() != null && !skill.name().isBlank(),
                    resource + " skill " + skill.id() + " has a blank name");
            assertTrue(skill.prerequisites() != null,
                    resource + " skill " + skill.id() + " has null prerequisites");
        }
        assertEquals(skills.size(), indexById(skills).size(), resource + " has duplicate skill IDs");
    }

    @ParameterizedTest
    @ValueSource(strings = {ACTIVE, PROPOSED})
    void everyPrerequisiteResolvesToAnExistingSkill(String resource) throws IOException {
        Map<String, Skill> skills = skillsById(resource);
        for (Skill skill : skills.values()) {
            for (String prerequisite : skill.prerequisites()) {
                assertTrue(skills.containsKey(prerequisite),
                        resource + ": skill " + skill.id() + " requires unknown skill " + prerequisite);
            }
            assertTrue(!skill.prerequisites().contains(skill.id()),
                    resource + ": skill " + skill.id() + " is its own prerequisite");
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {ACTIVE, PROPOSED})
    void prerequisiteGraphIsAcyclic(String resource) throws IOException {
        Map<String, Skill> skills = skillsById(resource);
        Set<String> settled = new HashSet<>();
        for (String id : skills.keySet()) {
            walk(resource, skills, id, new ArrayDeque<>(), new HashSet<>(), settled);
        }
        assertEquals(skills.size(), settled.size(), resource + ": not every skill was reachable");
    }

    @ParameterizedTest
    @ValueSource(strings = {ACTIVE, PROPOSED})
    void everyQuestionSkillAndPrerequisiteExists(String resource) throws IOException {
        Map<String, Skill> skills = skillsById(resource);
        for (Question question : readQuestions()) {
            assertTrue(skills.containsKey(question.skill()),
                    resource + " is missing skill " + question.skill() + " used by " + question.id());
            for (String prerequisite : question.prerequisites()) {
                assertTrue(skills.containsKey(prerequisite),
                        resource + " is missing prerequisite " + prerequisite + " used by " + question.id());
            }
        }
    }

    @Test
    void proposedGraphKeepsExistingSkillIdsAndNames() throws IOException {
        Map<String, Skill> active = skillsById(ACTIVE);
        Map<String, Skill> proposed = skillsById(PROPOSED);
        assertEquals(REQUIRED_IDS, active.keySet(), "the active graph no longer holds the four pilot skills");
        for (String id : REQUIRED_IDS) {
            assertTrue(proposed.containsKey(id), "proposed graph drops skill " + id);
            assertEquals(active.get(id).name(), proposed.get(id).name(),
                    "proposed graph renames skill " + id);
        }
    }

    @Test
    void proposedGraphStaysWithinTheDocumentedSkillCount() throws IOException {
        int count = skillsById(PROPOSED).size();
        assertTrue(count >= 10 && count <= 15,
                "README and MODEL_ARCHITECTURE target 10 to 15 skills, found " + count);
    }

    /** Depth-first walk that reports the full cycle path rather than just failing. */
    private void walk(String resource, Map<String, Skill> skills, String id,
            Deque<String> path, Set<String> onPath, Set<String> settled) {
        if (settled.contains(id)) {
            return;
        }
        if (!onPath.add(id)) {
            List<String> cycle = new ArrayList<>(path);
            cycle.add(id);
            fail(resource + " has a prerequisite cycle: " + String.join(" -> ", cycle));
        }
        path.addLast(id);
        for (String prerequisite : skills.get(id).prerequisites()) {
            walk(resource, skills, prerequisite, path, onPath, settled);
        }
        path.removeLast();
        onPath.remove(id);
        settled.add(id);
    }

    private Map<String, Skill> skillsById(String resource) throws IOException {
        return indexById(readSkills(resource));
    }

    private Map<String, Skill> indexById(List<Skill> skills) {
        Map<String, Skill> result = new LinkedHashMap<>();
        for (Skill skill : skills) {
            result.putIfAbsent(skill.id(), skill);
        }
        return result;
    }

    private List<Skill> readSkills(String resource) throws IOException {
        return mapper.readValue(new ClassPathResource(resource).getInputStream(), SkillFile.class).skills();
    }

    private List<Question> readQuestions() throws IOException {
        return mapper.readValue(
                new ClassPathResource("data/questions.json").getInputStream(), QuestionFile.class).questions();
    }

    private record SkillFile(List<Skill> skills) {}
    private record QuestionFile(List<Question> questions) {}
}
