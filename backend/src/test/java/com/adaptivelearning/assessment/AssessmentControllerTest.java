package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.adaptivelearning.catalog.CatalogService;
import com.adaptivelearning.catalog.Skill;
import com.adaptivelearning.model.ModelGateway;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AssessmentControllerTest {
    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper mapper;

    @Autowired
    private CatalogService catalog;

    @MockitoBean
    private ModelGateway modelGateway;

    @Test
    void startReturnsQuestionWithoutGradingRubric() throws Exception {
        String token = registerStudent();
        String body = mockMvc.perform(
                        post("/api/assessment/start").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.question.id").isNotEmpty())
                .andExpect(jsonPath("$.question.expectedConcepts").doesNotExist())
                .andReturn().getResponse().getContentAsString();

        // Every skill the catalog knows about starts at 0.5, whatever the graph currently holds.
        JsonNode skills = mapper.readTree(body).path("state").path("skills");
        assertEquals(catalog.skills().size(), skills.size(),
                "a fresh assessment does not cover every catalog skill");
        for (Skill skill : catalog.skills()) {
            assertEquals(0.5, skills.path(skill.id()).path("mastery").asDouble(-1),
                    "skill " + skill.id() + " does not start at 0.5 mastery");
        }
    }

    @Test
    void answerReturnsUpdatedStateAndFollowUpQuestion() throws Exception {
        String token = registerStudent();
        String startJson = mockMvc.perform(post("/api/assessment/start")
                        .header("Authorization", "Bearer " + token))
                .andReturn().getResponse().getContentAsString();
        JsonNode start = mapper.readTree(startJson);
        String questionId = start.path("question").path("id").asText();
        String targetSkill = start.path("question").path("skill").asText();
        when(modelGateway.evaluate(any(), any(), any(), any()))
                .thenReturn(new AnswerEvaluation(0.9, List.of(targetSkill),
                        List.of(), List.of(), "The answer distinguishes features and labels."));
        String request = mapper.writeValueAsString(Map.of(
                "questionId", questionId,
                "answer", "In a house price model, floor area is a feature and the sale price is the label."));

        mockMvc.perform(post("/api/assessment/answer")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.evaluation.correctness").value(0.9))
                .andExpect(jsonPath("$.state.answeredQuestionIds.length()").value(1))
                .andExpect(jsonPath("$.question.id").isNotEmpty())
                .andExpect(jsonPath("$.question.expectedConcepts").doesNotExist());
    }

    @Test
    void concurrentSubmissionsCommitOneObservation() throws Exception {
        String authorization = "Bearer " + registerStudent();
        String startBody = mockMvc.perform(post("/api/assessment/start").header("Authorization", authorization))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        var question = mapper.readTree(startBody).path("question");
        var barrier = new CyclicBarrier(2);
        when(modelGateway.evaluate(any(), any(), any(), any())).thenAnswer(invocation -> {
            barrier.await(10, TimeUnit.SECONDS);
            return new AnswerEvaluation(1.0, List.of(question.path("skill").asText()), List.of(),
                    List.of(), "Correct");
        });
        String request = mapper.writeValueAsString(Map.of(
                "questionId", question.path("id").asText(), "answer", "Submission"));
        var workers = Executors.newFixedThreadPool(2);
        try {
            java.util.concurrent.Callable<Integer> submit = () -> mockMvc.perform(post("/api/assessment/answer")
                    .header("Authorization", authorization).contentType(MediaType.APPLICATION_JSON)
                    .content(request)).andReturn().getResponse().getStatus();
            var first = workers.submit(submit);
            var second = workers.submit(submit);
            var outcomes = java.util.Set.of(first.get(15, TimeUnit.SECONDS), second.get(15, TimeUnit.SECONDS));
            assertEquals(java.util.Set.of(200, 409), outcomes);
        } finally {
            workers.shutdownNow();
        }
        mockMvc.perform(get("/api/student/attempts").header("Authorization", authorization))
                .andExpect(status().isOk()).andExpect(jsonPath("$.length()").value(1));
    }

    private String registerStudent() throws Exception {
        String body = mapper.writeValueAsString(Map.of(
                "email", "learner-" + UUID.randomUUID() + "@example.test",
                "displayName", "Test Learner",
                "password", "correct horse battery"));
        String response = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        return mapper.readTree(response).path("token").asText();
    }
}
