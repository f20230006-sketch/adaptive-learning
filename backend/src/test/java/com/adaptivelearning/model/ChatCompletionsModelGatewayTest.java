package com.adaptivelearning.model;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.adaptivelearning.assessment.AnswerEvaluation;
import com.adaptivelearning.catalog.Question;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ChatCompletionsModelGatewayTest {
    @Test
    void parsesAssessmentAndHintFromChatEndpoint() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AtomicInteger requests = new AtomicInteger();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", exchange -> {
            int requestNumber = requests.incrementAndGet();
            String content = requestNumber == 1
                    ? "{\"correctness\":0.4,\"skills_demonstrated\":[],"
                    + "\"skills_missing\":[\"clustering\"],\"misconceptions\":[],"
                    + "\"evidence\":\"Missing the role of labels.\"}"
                    : "{\"hint\":\"Think about whether examples have class labels.\"}";
            byte[] body = responseBody(mapper, content).getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });
        server.start();
        try {
            ChatCompletionsModelGateway gateway = new ChatCompletionsModelGateway(
                    mapper,
                    "http://127.0.0.1:" + server.getAddress().getPort() + "/v1/chat/completions",
                    "", "test-model");
            Question question = new Question("q_clustering_001", "Explain clustering",
                    "clustering", 0.4, "conceptual", List.of(),
                    List.of("groups without labels"));

            AnswerEvaluation evaluation = gateway.evaluate(question,
                    "Clusters use labels", Set.of("clustering"));
            String hint = gateway.generateHint(question, "Clusters use labels", evaluation);

            assertEquals(0.4, evaluation.correctness());
            assertEquals(List.of("clustering"), evaluation.skillsMissing());
            assertEquals("Think about whether examples have class labels.", hint);
            assertEquals(2, requests.get());
        } finally {
            server.stop(0);
        }
    }

    private static String responseBody(ObjectMapper mapper, String content) throws IOException {
        return mapper.writeValueAsString(Map.of(
                "choices", List.of(Map.of("message", Map.of("content", content)))));
    }
}
