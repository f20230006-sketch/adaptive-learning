package com.adaptivelearning.assessment;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.adaptivelearning.model.ModelGateway;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;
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

    @MockitoBean
    private ModelGateway modelGateway;

    @Test
    void startReturnsQuestionWithoutGradingRubric() throws Exception {
        mockMvc.perform(post("/api/assessment/start"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.question.id").isNotEmpty())
                .andExpect(jsonPath("$.question.expectedConcepts").doesNotExist())
                .andExpect(jsonPath("$.state.skills.supervised_learning.mastery").value(0.5));
    }

    @Test
    void answerReturnsUpdatedStateAndFollowUpQuestion() throws Exception {
        when(modelGateway.evaluate(any(), any(), any(), any()))
                .thenReturn(new AnswerEvaluation(0.9, List.of("supervised_learning"),
                        List.of(), List.of(), "The answer distinguishes labels."));
        String startJson = mockMvc.perform(post("/api/assessment/start"))
                .andReturn().getResponse().getContentAsString();
        JsonNode start = mapper.readTree(startJson);
        String questionId = start.path("question").path("id").asText();
        String request = mapper.writeValueAsString(Map.of(
                "questionId", questionId,
                "answer", "Labeled versus unlabeled examples",
                "state", start.path("state")));

        mockMvc.perform(post("/api/assessment/answer")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.evaluation.correctness").value(0.9))
                .andExpect(jsonPath("$.state.answeredQuestionIds.length()").value(1))
                .andExpect(jsonPath("$.question.id").isNotEmpty())
                .andExpect(jsonPath("$.question.expectedConcepts").doesNotExist());
    }
}
