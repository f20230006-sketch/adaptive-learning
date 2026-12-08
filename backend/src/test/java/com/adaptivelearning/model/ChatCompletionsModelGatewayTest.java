package com.adaptivelearning.model;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.adaptivelearning.assessment.AnswerEvaluation;
import com.adaptivelearning.catalog.Misconception;
import com.adaptivelearning.catalog.Question;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.web.server.ResponseStatusException;

class ChatCompletionsModelGatewayTest {
    private static final Question QUESTION = new Question("q_clustering_002",
            "Does choosing the number of groups make the method supervised?",
            "clustering", 0.6, "misconception", List.of("ml_basics", "unsupervised_learning"),
            List.of("the number of groups is a setting, not a label"));
    private static final List<Misconception> ALLOWED = List.of(
            new Misconception("mc_clustering_k_implies_supervised", "clustering",
                    "Choosing the number of groups makes it supervised",
                    "Treats the supplied number of clusters as if it were labeled training data.",
                    List.of("q_clustering_002")));

    @Test
    void parsesAssessmentAndHintFromChatEndpoint() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AtomicInteger requests = new AtomicInteger();
        List<String> bodies = new ArrayList<>();
        HttpServer server = stubEndpoint(mapper, requests, bodies);
        try {
            ChatCompletionsModelGateway gateway = gatewayFor(mapper, server, false);

            AnswerEvaluation evaluation = gateway.evaluate(QUESTION,
                    "Clusters use labels", Set.of("clustering"), ALLOWED);
            String hint = gateway.generateHint(QUESTION, "Clusters use labels", evaluation);

            assertEquals(0.4, evaluation.correctness());
            assertEquals(List.of("clustering"), evaluation.skillsMissing());
            assertEquals(List.of("mc_clustering_k_implies_supervised"), evaluation.misconceptions());
            assertEquals("Think about whether examples have class labels.", hint);
            assertEquals(2, requests.get());
        } finally {
            server.stop(0);
        }
    }

    @Test
    void requestCarriesAllowedMisconceptionsAndDeterministicDecoding() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AtomicInteger requests = new AtomicInteger();
        List<String> bodies = new ArrayList<>();
        HttpServer server = stubEndpoint(mapper, requests, bodies);
        try {
            gatewayFor(mapper, server, false)
                    .evaluate(QUESTION, "Clusters use labels", Set.of("clustering"), ALLOWED);

            JsonNode payload = mapper.readTree(bodies.get(0));
            assertEquals(0, payload.path("temperature").asInt(-1));
            assertFalse(payload.has("response_format"),
                    "JSON mode is off by default, so no response_format should be sent");

            JsonNode input = mapper.readTree(payload.path("messages").path(1).path("content").asText());
            JsonNode offered = input.path("allowed_misconceptions");
            assertEquals(1, offered.size());
            assertEquals("mc_clustering_k_implies_supervised", offered.path(0).path("id").asText());
            assertEquals("Choosing the number of groups makes it supervised",
                    offered.path(0).path("name").asText());
            assertTrue(offered.path(0).path("description").asText().contains("labeled training data"));
            assertTrue(offered.path(0).path("questions").isMissingNode(),
                    "the internal question links should not be sent to the grader");
            assertEquals(ChatCompletionsModelGateway.PROMPT_VERSION,
                    input.path("prompt_version").asText());
            assertEquals(List.of("clustering"),
                    mapper.convertValue(input.path("allowed_skill_ids"), List.class));
        } finally {
            server.stop(0);
        }
    }

    @Test
    void jsonModeAddsResponseFormatOnlyWhenEnabled() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AtomicInteger requests = new AtomicInteger();
        List<String> bodies = new ArrayList<>();
        HttpServer server = stubEndpoint(mapper, requests, bodies);
        try {
            gatewayFor(mapper, server, true)
                    .evaluate(QUESTION, "Clusters use labels", Set.of("clustering"), ALLOWED);

            JsonNode payload = mapper.readTree(bodies.get(0));
            assertEquals("json_object", payload.path("response_format").path("type").asText());
            assertEquals(0, payload.path("temperature").asInt(-1));
        } finally {
            server.stop(0);
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"{", "{\"correctness\":1}", "{\"correctness\":\"1\","
            + "\"skills_demonstrated\":[],\"skills_missing\":[],\"misconceptions\":[],\"evidence\":\"Text\"}",
            "{\"correctness\":1,\"skills_demonstrated\":[4],\"skills_missing\":[],\"misconceptions\":[],"
            + "\"evidence\":\"Text\"}", "{} {}"})
    void invalidStructureHasExactlyOneRetry(String invalid) throws Exception {
        var mapper = new ObjectMapper();
        var traces = new ArrayList<ChatCompletionsModelGateway.AttemptTrace>();
        HttpServer server = rawEndpoint(mapper, 200, invalid);
        try {
            var gateway = new ChatCompletionsModelGateway(mapper,
                    "http://127.0.0.1:" + server.getAddress().getPort() + "/",
                    "", "test-model", false, traces::add);
            var error = assertThrows(ResponseStatusException.class,
                    () -> gateway.evaluate(QUESTION, "Answer", Set.of("clustering"), ALLOWED));
            assertEquals(502, error.getStatusCode().value());
            assertEquals(2, traces.size());
            assertTrue(traces.stream().noneMatch(ChatCompletionsModelGateway.AttemptTrace::validSchema));
        } finally {
            server.stop(0);
        }
    }

    @Test
    void rateLimitFailsWithoutSubstitutingAGrade() throws Exception {
        var mapper = new ObjectMapper();
        HttpServer server = rawEndpoint(mapper, 429, "Rate limited");
        try {
            var error = assertThrows(ResponseStatusException.class,
                    () -> gatewayFor(mapper, server, false).evaluate(
                            QUESTION, "Answer", Set.of("clustering"), ALLOWED));
            assertEquals(503, error.getStatusCode().value());
        } finally {
            server.stop(0);
        }
    }

    private HttpServer rawEndpoint(ObjectMapper mapper, int status, String content) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            byte[] body = responseBody(mapper, content).getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(status, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });
        server.start();
        return server;
    }

    private ChatCompletionsModelGateway gatewayFor(
            ObjectMapper mapper, HttpServer server, boolean jsonMode) {
        return new ChatCompletionsModelGateway(mapper,
                "http://127.0.0.1:" + server.getAddress().getPort() + "/v1/chat/completions",
                "", "test-model", jsonMode);
    }

    private HttpServer stubEndpoint(ObjectMapper mapper, AtomicInteger requests, List<String> bodies)
            throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", exchange -> {
            if (exchange.getRequestHeaders().containsKey("Upgrade")) {
                exchange.sendResponseHeaders(502, -1);
                exchange.close();
                return;
            }
            int requestNumber = requests.incrementAndGet();
            bodies.add(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            String content = requestNumber == 1
                    ? "{\"correctness\":0.4,\"skills_demonstrated\":[],"
                    + "\"skills_missing\":[\"clustering\"],"
                    + "\"misconceptions\":[\"mc_clustering_k_implies_supervised\"],"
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
        return server;
    }

    private static String responseBody(ObjectMapper mapper, String content) throws IOException {
        return mapper.writeValueAsString(Map.of(
                "choices", List.of(Map.of("message", Map.of("content", content)))));
    }
}
