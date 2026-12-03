package com.adaptivelearning.assessment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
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
        when(modelGateway.evaluate(any(), any(), any(), any()))
                .thenReturn(new AnswerEvaluation(0.9, List.of("supervised_learning"),
                        List.of(), List.of(), "The answer distinguishes labels.", 0.85));
        String startJson = mockMvc.perform(post("/api/assessment/start")
                        .header("Authorization", "Bearer " + token))
                .andReturn().getResponse().getContentAsString();
        JsonNode start = mapper.readTree(startJson);
        String questionId = start.path("question").path("id").asText();
        String request = mapper.writeValueAsString(Map.of(
                "questionId", questionId,
                "answer", "Labeled versus unlabeled examples"));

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
