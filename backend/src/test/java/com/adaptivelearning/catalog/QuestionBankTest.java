package com.adaptivelearning.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;

/**
 * Integrity checks for the proposed question bank and misconception vocabulary, neither of
 * which CatalogService loads yet. These assert the rules CatalogService already enforces plus
 * the ones it does not: difficulty banding, transitive prerequisites, question reachability,
 * and misconception references.
 */
class QuestionBankTest {
    private static final String SKILLS = "data/skills.json";
    private static final String QUESTIONS = "data/questions.json";
    private static final String MISCONCEPTIONS = "data/misconceptions.json";

    /** Difficulty stays on the 0..1 scale CatalogService enforces; these are the five bands. */
    private static final double[] BAND_UPPER_BOUND = {0.20, 0.40, 0.60, 0.80, 1.00};
    /** CatalogService does not validate type at all; this is the bank's own convention. */
    private static final Set<String> ALLOWED_TYPES =
            Set.of("conceptual", "scenario", "comparison", "misconception");
    private static final int MINIMUM_QUESTIONS_PER_SKILL = 2;
    private static final String ENTRY_SKILL = "ml_basics";
    private static final int MINIMUM_ENTRY_SKILL_QUESTIONS = 3;
    private static final double PREREQUISITE_MASTERY = 0.6;

    /** A plain mapper, like the one AssessmentServiceTest and SkillGraphTest use. */
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void questionIdsAreUnique() throws IOException {
        List<Question> questions = readQuestions();
        Set<String> ids = new LinkedHashSet<>();
        for (Question question : questions) {
            assertTrue(ids.add(question.id()), "duplicate question ID " + question.id());
        }
        assertEquals(questions.size(), ids.size());
    }

    @Test
    void requiredFieldsArePresent() throws IOException {
        for (Question question : readQuestions()) {
            String where = "question " + question.id();
            assertTrue(question.id() != null && !question.id().isBlank(), "blank ID in the bank");
            assertTrue(question.question() != null && !question.question().isBlank(), where + " has no text");
            assertTrue(question.skill() != null && !question.skill().isBlank(), where + " has no skill");
            assertTrue(question.type() != null && ALLOWED_TYPES.contains(question.type()),
                    where + " has unsupported type " + question.type());
            assertTrue(question.prerequisites() != null, where + " has null prerequisites");
            assertTrue(question.expectedConcepts() != null && !question.expectedConcepts().isEmpty(),
                    where + " has no expected concepts, so the grader would get an empty rubric");
            for (String concept : question.expectedConcepts()) {
                assertTrue(concept != null && !concept.isBlank(), where + " has a blank expected concept");
            }
        }
    }

    @Test
    void everyQuestionSkillAndPrerequisiteExists() throws IOException {
        Map<String, List<String>> graph = readSkillGraph();
        for (Question question : readQuestions()) {
            assertTrue(graph.containsKey(question.skill()),
                    "question " + question.id() + " targets unknown skill " + question.skill());
            for (String prerequisite : question.prerequisites()) {
                assertTrue(graph.containsKey(prerequisite),
                        "question " + question.id() + " requires unknown skill " + prerequisite);
            }
            assertFalse(question.prerequisites().contains(question.skill()),
                    "question " + question.id() + " lists its own skill as a prerequisite");
        }
    }

    @Test
    void difficultyStaysOnTheScaleCatalogServiceAccepts() throws IOException {
        for (Question question : readQuestions()) {
            assertTrue(question.difficulty() >= 0 && question.difficulty() <= 1,
                    "question " + question.id() + " has difficulty " + question.difficulty()
                            + ", which CatalogService rejects");
        }
    }

    @Test
    void allFiveDifficultyBandsAreUsed() throws IOException {
        Set<Integer> bands = new TreeSet<>();
        for (Question question : readQuestions()) {
            bands.add(band(question.difficulty()));
        }
        assertEquals(Set.of(1, 2, 3, 4, 5), bands, "the bank does not spread across all five bands");
    }

    @Test
    void everySkillHasEnoughQuestionsAtDifferentDifficulties() throws IOException {
        Map<String, List<String>> graph = readSkillGraph();
        Map<String, List<Double>> bySkill = new LinkedHashMap<>();
        for (Question question : readQuestions()) {
            bySkill.computeIfAbsent(question.skill(), key -> new ArrayList<>()).add(question.difficulty());
        }
        assertEquals(graph.keySet(), bySkill.keySet(), "not every skill in the graph has questions");
        for (Map.Entry<String, List<Double>> entry : bySkill.entrySet()) {
            int required = ENTRY_SKILL.equals(entry.getKey())
                    ? MINIMUM_ENTRY_SKILL_QUESTIONS
                    : MINIMUM_QUESTIONS_PER_SKILL;
            assertTrue(entry.getValue().size() >= required,
                    "skill " + entry.getKey() + " has " + entry.getValue().size()
                            + " questions, fewer than the " + required + " required");
            assertEquals(entry.getValue().size(), new HashSet<>(entry.getValue()).size(),
                    "skill " + entry.getKey() + " repeats a difficulty, so selection cannot order its questions");
        }
    }

    /**
     * Prerequisites must cover the skill's whole ancestry, because the selection gate reads the
     * question's own list rather than walking the graph. Extra entries are allowed so a question
     * can depend on a skill outside its ancestry, as q_classification_002 does on linear_regression.
     */
    @Test
    void prerequisitesCoverTheWholeTransitiveChain() throws IOException {
        Map<String, List<String>> graph = readSkillGraph();
        for (Question question : readQuestions()) {
            Set<String> required = closure(graph, question.skill());
            for (String skill : required) {
                assertTrue(question.prerequisites().contains(skill),
                        "question " + question.id() + " targets " + question.skill()
                                + " but omits transitive prerequisite " + skill);
            }
            for (String prerequisite : question.prerequisites()) {
                assertTrue(graph.containsKey(prerequisite),
                        "question " + question.id() + " adds prerequisite " + prerequisite
                                + ", which is not a skill in the graph");
            }
        }
    }

    /**
     * The selection gate gives a question only when every prerequisite is at 0.6 mastery, so a
     * bank can silently strand questions behind a skill that has no questions of its own.
     */
    @Test
    void aLearnerAnsweringPerfectlyCanReachEveryQuestion() throws IOException {
        List<Question> questions = readQuestions();
        Map<String, Double> mastery = new HashMap<>();
        Map<String, Integer> attempts = new HashMap<>();
        for (String skill : readSkillGraph().keySet()) {
            mastery.put(skill, 0.5);
            attempts.put(skill, 0);
        }
        Set<String> answered = new LinkedHashSet<>();
        boolean progressed = true;
        while (progressed) {
            progressed = false;
            for (Question question : questions) {
                if (answered.contains(question.id())) {
                    continue;
                }
                boolean unlocked = question.prerequisites().stream()
                        .allMatch(id -> mastery.get(id) >= PREREQUISITE_MASTERY);
                if (!unlocked) {
                    continue;
                }
                int next = attempts.get(question.skill()) + 1;
                mastery.put(question.skill(),
                        (mastery.get(question.skill()) * attempts.get(question.skill()) + 1.0) / next);
                attempts.put(question.skill(), next);
                answered.add(question.id());
                progressed = true;
            }
        }
        Set<String> unreachable = new LinkedHashSet<>();
        for (Question question : questions) {
            if (!answered.contains(question.id())) {
                unreachable.add(question.id());
            }
        }
        assertEquals(Set.of(), unreachable, "these questions can never be selected: " + unreachable);
    }

    @Test
    void misconceptionsAreUniqueAndReferenceRealSkillsAndQuestions() throws IOException {
        Map<String, List<String>> graph = readSkillGraph();
        Set<String> questionIds = new LinkedHashSet<>();
        for (Question question : readQuestions()) {
            questionIds.add(question.id());
        }
        List<Misconception> misconceptions = readMisconceptions();
        Set<String> ids = new LinkedHashSet<>();
        Map<String, Integer> perSkill = new LinkedHashMap<>();
        for (Misconception misconception : misconceptions) {
            String where = "misconception " + misconception.id();
            assertTrue(misconception.id() != null && !misconception.id().isBlank(), "blank misconception ID");
            assertTrue(ids.add(misconception.id()), "duplicate misconception ID " + misconception.id());
            assertTrue(misconception.name() != null && !misconception.name().isBlank(), where + " has no name");
            assertTrue(misconception.description() != null && !misconception.description().isBlank(),
                    where + " has no description");
            assertTrue(graph.containsKey(misconception.skill()),
                    where + " references unknown skill " + misconception.skill());
            assertTrue(misconception.questions() != null,
                    where + " has a null questions list; use [] for a skill-level label");
            for (String questionId : misconception.questions()) {
                assertTrue(questionIds.contains(questionId),
                        where + " references unknown question " + questionId);
            }
            perSkill.merge(misconception.skill(), 1, Integer::sum);
        }
        assertEquals(graph.keySet(), perSkill.keySet(), "not every skill has misconception labels");
        for (Map.Entry<String, Integer> entry : perSkill.entrySet()) {
            assertTrue(entry.getValue() >= 1 && entry.getValue() <= 4,
                    "skill " + entry.getKey() + " has " + entry.getValue()
                            + " misconception labels, outside the agreed 1 to 4");
        }
    }

    /**
     * Both proposed files must load through a strict mapper, because two existing tests build
     * the catalog with {@code new ObjectMapper()} rather than the Spring-configured one.
     */
    @Test
    void activeBankLoadsThroughAStrictMapper() throws IOException {
        assertEquals(33, readQuestions().size());
        assertEquals(38, readMisconceptions().size());
    }

    /**
     * Documents why no rubric field was added to the question schema: an unknown property is
     * tolerated by Spring's mapper but rejected by the plain one the existing tests use.
     */
    @Test
    void anExtraQuestionFieldWouldBreakTheStrictMapper() {
        String withRubric = """
                {"id":"q_demo_001","question":"Why?","skill":"ml_basics","difficulty":0.3,
                 "type":"conceptual","prerequisites":[],"expected_concepts":["a concept"],
                 "rubric":"full marks for naming generalization"}
                """;
        assertThrows(IOException.class, () -> mapper.readValue(withRubric, Question.class),
                "a rubric field would load here, so the schema could be extended without a code change");
    }

    private int band(double difficulty) {
        for (int index = 0; index < BAND_UPPER_BOUND.length; index++) {
            if (difficulty <= BAND_UPPER_BOUND[index]) {
                return index + 1;
            }
        }
        return BAND_UPPER_BOUND.length;
    }

    private Set<String> closure(Map<String, List<String>> graph, String skill) {
        Set<String> result = new LinkedHashSet<>();
        collect(graph, skill, result);
        return result;
    }

    private void collect(Map<String, List<String>> graph, String skill, Set<String> result) {
        for (String prerequisite : graph.getOrDefault(skill, List.of())) {
            if (result.add(prerequisite)) {
                collect(graph, prerequisite, result);
            }
        }
    }

    private Map<String, List<String>> readSkillGraph() throws IOException {
        Map<String, List<String>> graph = new LinkedHashMap<>();
        for (Skill skill : mapper.readValue(
                new ClassPathResource(SKILLS).getInputStream(), SkillFile.class).skills()) {
            graph.put(skill.id(), skill.prerequisites());
        }
        return graph;
    }

    private List<Question> readQuestions() throws IOException {
        return mapper.readValue(
                new ClassPathResource(QUESTIONS).getInputStream(), QuestionFile.class).questions();
    }

    private List<Misconception> readMisconceptions() throws IOException {
        return mapper.readValue(
                new ClassPathResource(MISCONCEPTIONS).getInputStream(), MisconceptionFile.class).misconceptions();
    }

    private record Misconception(
            String id, String skill, String name, String description, List<String> questions) {}

    private record SkillFile(List<Skill> skills) {}
    private record QuestionFile(List<Question> questions) {}
    private record MisconceptionFile(List<Misconception> misconceptions) {}
}
