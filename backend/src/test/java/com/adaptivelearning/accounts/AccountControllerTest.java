package com.adaptivelearning.accounts;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
        "ADMIN_EMAIL=admin@example.test",
        "ADMIN_PASSWORD=very-long-admin-password"
})
@AutoConfigureMockMvc
class AccountControllerTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void studentRegistrationAndRolePromotionEnforceBoundaries() throws Exception {
        mvc.perform(post("/api/assessment/start")).andExpect(status().isUnauthorized());

        String email = "student-" + UUID.randomUUID() + "@example.test";
        JsonNode registered = request(post("/api/auth/register"), Map.of(
                "email", email, "displayName", "Test Student",
                "password", "student-long-password"));
        String studentToken = registered.path("token").asText();
        String studentId = registered.path("user").path("id").asText();
        mvc.perform(get("/api/auth/me").header("Authorization", bearer(studentToken)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role").value("STUDENT"));
        mvc.perform(get("/api/admin/users").header("Authorization", bearer(studentToken)))
                .andExpect(status().isForbidden());
        mvc.perform(post("/api/assessment/start").header("Authorization", bearer(studentToken)))
                .andExpect(status().isOk());

        JsonNode admin = request(post("/api/auth/login"), Map.of(
                "email", "admin@example.test", "password", "very-long-admin-password"));
        String adminToken = admin.path("token").asText();
        mvc.perform(patch("/api/admin/users/" + studentId + "/role")
                        .header("Authorization", bearer(adminToken))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"role\":\"TEACHER\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.role").value("TEACHER"));
        mvc.perform(get("/api/auth/me").header("Authorization", bearer(studentToken)))
                .andExpect(status().isUnauthorized());

        JsonNode teacher = request(post("/api/auth/login"), Map.of(
                "email", email, "password", "student-long-password"));
        String teacherToken = teacher.path("token").asText();
        mvc.perform(get("/api/teacher/summary").header("Authorization", bearer(teacherToken)))
                .andExpect(status().isOk());
        mvc.perform(get("/api/reviewer/summary").header("Authorization", bearer(teacherToken)))
                .andExpect(status().isForbidden());
        mvc.perform(post("/api/assessment/start").header("Authorization", bearer(teacherToken)))
                .andExpect(status().isForbidden());
    }

    private JsonNode request(org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder builder,
            Map<String, String> body) throws Exception {
        String result = mvc.perform(builder.contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(body)))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return mapper.readTree(result);
    }

    private String bearer(String token) {
        return "Bearer " + token;
    }
}
