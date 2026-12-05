package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.model.ChatCompletionsModelGateway;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.web.server.ResponseStatusException;

class GroundedGraderProbeTest {
    @Test
    @EnabledIfSystemProperty(named = "graderProbe", matches = "true")
    void recordMatchedAuthoredProbes() throws Exception {
        var mapper = new ObjectMapper();
        var catalog = new CatalogService(mapper);
        String caseFile = System.getProperty("probeCases");
        var cases = mapper.readTree((caseFile == null ? Path.of("..", "research", "grounded_probe_cases.json")
                : Path.of(caseFile)).toFile());
        String url = System.getProperty("probeUrl", "http://127.0.0.1:18731/v1/chat/completions");
        String model = System.getProperty("probeModel", "Qwen/Qwen3-1.7B");
        String mode = System.getProperty("probeMode", "base");
        String defaults = mode.equals("base") ? "original,grounded,grounded-schema" : "original";
        var styles = Arrays.asList(System.getProperty("probeStyles", defaults).split(","));
        Path file = Path.of("target", "grader-v2-" + mode + ".jsonl");
        var accepted = new HashSet<String>();
        boolean resume = caseFile != null;
        if (resume && Files.exists(file)) {
            for (String line : Files.readAllLines(file)) {
                var previous = mapper.readTree(line);
                if (previous.has("prediction")) {
                    accepted.add(previous.path("style").asText() + ":" + previous.path("reference").path("id").asText());
                }
            }
        }
        var modeOption = resume ? StandardOpenOption.APPEND : StandardOpenOption.TRUNCATE_EXISTING;
        try (var writer = Files.newBufferedWriter(file, StandardOpenOption.CREATE, StandardOpenOption.WRITE, modeOption)) {
            for (String style : styles) {
                for (var test : cases) {
                    if (accepted.contains(style + ":" + test.path("id").asText())) {
                        continue;
                    }
                    var traces = new ArrayList<ChatCompletionsModelGateway.AttemptTrace>();
                    var gateway = new ChatCompletionsModelGateway(mapper, url, "", model, false, traces::add, style);
                    var service = new AssessmentService(catalog, gateway);
                    var result = mapper.createObjectNode();
                    result.set("reference", test);
                    result.put("style", style);
                    result.put("model", model);
                    result.put("source", resume ? "fixed V4 development calibration" : "authored development probe");
                    long start = System.nanoTime();
                    try {
                        var actual = service.grade(catalog.question(test.path("question").asText()),
                                test.path("answer").asText());
                        result.set("prediction", mapper.valueToTree(actual));
                    } catch (ResponseStatusException e) {
                        result.put("http_status", e.getStatusCode().value());
                        result.put("error", e.getReason());
                    }
                    result.put("elapsed_ms", (System.nanoTime() - start) / 1_000_000);
                    result.set("attempts", mapper.valueToTree(traces));
                    writer.write(mapper.writeValueAsString(result));
                    writer.newLine();
                    writer.flush();
                }
            }
        }
    }
}
