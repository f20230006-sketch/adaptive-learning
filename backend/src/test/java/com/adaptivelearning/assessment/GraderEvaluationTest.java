package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.model.ChatCompletionsModelGateway;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.web.server.ResponseStatusException;

class GraderEvaluationTest {
    @Test
    @EnabledIfEnvironmentVariable(named = "GRADER_EVAL_SPLIT", matches = "dev|test_seen|test_unseen")
    void evaluateGoldAgainstConfiguredModel() throws Exception {
        var mapper = new ObjectMapper();
        var catalog = new CatalogService(mapper);
        String split = System.getenv("GRADER_EVAL_SPLIT");
        List<JsonNode> cases = new ArrayList<>();
        Path input = Path.of(System.getenv().getOrDefault("GRADER_DATASET", "../dataset/answers.jsonl"));
        String datasetHash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(input)));
        for (String line : Files.readAllLines(input)) {
            JsonNode row = mapper.readTree(line);
            if (split.equals(row.path("split").asText())) {
                assertTrue(row.path("gold").isObject(), "Missing gold for " + row.path("answer_id"));
                cases.add(row);
            }
        }
        assertTrue(!cases.isEmpty(), "Evaluation split is empty");
        String url = System.getenv().getOrDefault("MODEL_API_URL", "");
        String model = System.getenv().getOrDefault("MODEL_NAME", "");
        String style = System.getenv().getOrDefault("MODEL_ASSESSMENT_STYLE", "original");
        assertTrue(!url.isBlank() && !model.isBlank(), "Set MODEL_API_URL and MODEL_NAME");
        List<ChatCompletionsModelGateway.AttemptTrace> attempts = new ArrayList<>();
        var gateway = new ChatCompletionsModelGateway(mapper, url,
                System.getenv().getOrDefault("MODEL_API_KEY", ""), model,
                Boolean.parseBoolean(System.getenv("MODEL_JSON_MODE")), attempts::add, style);
        var assessment = new AssessmentService(catalog, gateway);
        Path output = Path.of("target", "grader-" + split + "-" + java.util.UUID.randomUUID() + ".jsonl");
        try (var writer = Files.newBufferedWriter(output, StandardOpenOption.CREATE_NEW)) {
            for (JsonNode row : cases) {
                long start = System.nanoTime();
                attempts.clear();
                var result = mapper.createObjectNode();
                result.put("answer_id", row.path("answer_id").asText());
                result.put("split", split);
                result.put("model", model);
                result.put("dataset_sha256", datasetHash);
                result.put("question_id", row.path("question_id").asText());
                result.put("category", row.path("category").asText());
                result.put("skill", catalog.question(row.path("question_id").asText()).skill());
                result.set("adversarial_type", row.path("adversarial_type"));
                result.put("prompt", style.equals("original") ? ChatCompletionsModelGateway.PROMPT_VERSION
                        : style.equals("prompt-v2") ? "prompt-v2" : "grounded-rubric-v2");
                result.put("assessment_style", style);
                result.set("gold", row.path("gold"));
                try {
                    var prediction = assessment.grade(catalog.question(row.path("question_id").asText()),
                            row.path("learner_answer").asText());
                    ObjectNode predictionRecord = mapper.valueToTree(prediction);
                    var finalAttempt = attempts.isEmpty() ? null : attempts.get(attempts.size() - 1);
                    if (finalAttempt != null && Boolean.TRUE.equals(finalAttempt.groundedQuoteCheck())) {
                        String raw = finalAttempt.rawResponse();
                        JsonNode grounded = mapper.readTree(raw.substring(raw.indexOf('{'), raw.lastIndexOf('}') + 1));
                        var coverage = predictionRecord.putArray("concept_coverage");
                        for (JsonNode concept : grounded.path("concepts")) {
                            String status = concept.path("status").asText();
                            coverage.add(status.equals("missing") ? "not_met" : status);
                        }
                    }
                    result.set("prediction", predictionRecord);
                } catch (ResponseStatusException exception) {
                    result.set("error", mapper.valueToTree(Map.of("status", exception.getStatusCode().value(),
                            "reason", exception.getReason())));
                }
                result.put("latency_ms", (System.nanoTime() - start) / 1_000_000);
                result.set("attempts", mapper.valueToTree(attempts));
                result.put("retry_count", Math.max(0, attempts.size() - 1));
                writer.write(mapper.writeValueAsString(result));
                writer.newLine();
            }
        }
        System.out.println(output.toAbsolutePath());
    }
}
