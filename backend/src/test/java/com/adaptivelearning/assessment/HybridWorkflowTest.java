package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.adaptivelearning.catalog.Question;
import com.adaptivelearning.model.ModelGateway;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest(properties = "ASSESSMENT_POLICY=hybrid")
@AutoConfigureMockMvc
class HybridWorkflowTest {
    @Autowired MockMvc http;
    @Autowired ObjectMapper mapper;
    @MockitoBean ModelGateway model;

    @Test
    void routesDiagnosticsAndKeepsMasteryAcrossPracticeSessions() throws Exception {
        String token = register();
        JsonNode step = request(token, "/api/assessment/start", Map.of());
        http.perform(post("/api/assessment/practice").header("Authorization", token))
                .andExpect(status().isConflict());
        when(model.evaluate(any(), anyString(), anySet(), anyList())).thenAnswer(call -> {
            Question q = call.getArgument(0);
            return new AnswerEvaluation(.25, List.of(), List.of(q.skill()), List.of(), "Coverage is partial.");
        });
        when(model.generateHint(any(), anyString(), any())).thenReturn("Focus on this foundation.");
        assertEquals("INSTRUCTION", step.path("question").path("purpose").asText());
        var seen = new HashSet<String>();
        int probes = 0;
        var probed = new HashSet<String>();
        while (!step.path("question").isNull()) {
            var q = step.path("question");
            assertTrue(seen.add(q.path("id").asText()));
            step = request(token, "/api/assessment/answer",
                    Map.of("questionId", q.path("id").asText(), "answer", "Provisional answer"));
            if (seen.size() == 1) {
                assertEquals("REMEDIATION", step.path("question").path("purpose").asText());
                assertEquals(q.path("skill"), step.path("question").path("skill"));
            }
            if (q.path("purpose").asText().equals("DIAGNOSTIC")) {
                probes++;
                assertTrue(probed.add(q.path("skill").asText()), "Only one probe per skill");
                assertTrue(step.path("hint").isNull(), "A blocked probe cannot trigger teaching");
            }
            assertTrue(seen.size() <= 33);
        }
        assertTrue(probes > 0);
        JsonNode previous = step.path("state").path("skills");
        assertEquals(step.path("state"), request(token, "/api/assessment/start", Map.of()).path("state"));
        step = request(token, "/api/assessment/practice", Map.of());
        assertEquals(previous, step.path("state").path("skills"));
        assertEquals(0, step.path("state").path("answeredQuestionIds").size());
        assertFalse(step.path("question").isNull());
        http.perform(get("/api/student/attempts").header("Authorization", token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(seen.size()));
    }

    @Test
    void providerTimeoutAndRejectedGradeLeaveStateAndHistoryIntact() throws Exception {
        String token = register();
        var start = request(token, "/api/assessment/start", Map.of());
        String qid = start.path("question").path("id").asText();
        String payload = mapper.writeValueAsString(Map.of("questionId", qid, "answer", "A submission"));
        when(model.evaluate(any(), anyString(), anySet(), anyList()))
                .thenThrow(new ResponseStatusException(HttpStatus.GATEWAY_TIMEOUT))
                .thenReturn(new AnswerEvaluation(1.5, List.of(), List.of(), List.of(), "Invalid"));
        for (int expected : List.of(504, 502)) {
            http.perform(post("/api/assessment/answer").header("Authorization", token)
                    .contentType(MediaType.APPLICATION_JSON).content(payload)).andExpect(status().is(expected));
        }
        var current = http.perform(get("/api/assessment/current").header("Authorization", token))
                .andExpect(status().isOk()).andReturn().getResponse();
        assertEquals(start.path("state"), mapper.readTree(current.getContentAsString()).path("state"));
        http.perform(get("/api/student/attempts").header("Authorization", token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(0));
        verify(model, never()).generateHint(any(), anyString(), any());
    }

    private String register() throws Exception {
        return "Bearer " + request(null, "/api/auth/register", Map.of(
                "email", UUID.randomUUID() + "@example.test", "displayName", "Hybrid learner",
                "password", "correct horse battery")).path("token").asText();
    }

    private JsonNode request(String token, String route, Map<String, ?> payload) throws Exception {
        var request = post(route).contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(payload));
        if (token != null) {
            request.header("Authorization", token);
        }
        return mapper.readTree(http.perform(request).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString());
    }
}
