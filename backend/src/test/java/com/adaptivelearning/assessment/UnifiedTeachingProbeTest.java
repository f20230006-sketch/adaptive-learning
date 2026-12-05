package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.model.ChatCompletionsModelGateway;
import com.adaptivelearning.model.InterventionType;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import static org.junit.jupiter.api.Assertions.*;

class UnifiedTeachingProbeTest {
    @Test
    @EnabledIfSystemProperty(named = "unifiedTeachingProbe", matches = "true")
    void recordFourRealInterventionsAndPromptV2Grade() throws Exception {
        var mapper = new ObjectMapper();
        var catalog = new CatalogService(mapper, "expanded-v1");
        var gateway = new ChatCompletionsModelGateway(mapper,
                "http://127.0.0.1:18746/v1/chat/completions", "", "Qwen/Qwen3-1.7B", false, null, "prompt-v2");
        var service = new AssessmentService(catalog, gateway);
        var question = catalog.question("q_ml_basics_003");
        String wrong = "The label is an input column, just like the size of the property.";
        String complete = "A feature goes into the model and a label is the target it learns to predict. Floor area can be a feature and predicted rent the label.";
        var outputs = new LinkedHashMap<String, Object>();
        var grade = service.grade(question, wrong);
        outputs.put("prompt-v2", grade);
        for (var type : InterventionType.values()) {
            String response = gateway.generateIntervention(type, question,
                    type == InterventionType.APPLICATION_EXAMPLE ? complete : wrong, grade);
            assertFalse(response.isBlank());
            outputs.put(type.name(), response);
        }
        mapper.writerWithDefaultPrettyPrinter().writeValue(
                Path.of("target", "unified-teaching-probe.json").toFile(),
                Map.of("provider", "local Qwen3-1.7B", "outputs", outputs));
    }
}
