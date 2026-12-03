package com.adaptivelearning.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CatalogControllerTest {
    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper mapper;

    @Autowired
    private CatalogService catalog;

    /**
     * The endpoint must report the catalog it actually loaded and list every skill after the
     * skills it builds on. Both are checked against the catalog rather than against fixed
     * numbers, so expanding or trimming the skill graph does not need this test edited.
     */
    @Test
    void returnsActiveCatalogInPrerequisiteOrder() throws Exception {
        String body = mockMvc.perform(get("/api/catalog"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        JsonNode response = mapper.readTree(body);

        assertEquals(catalog.questions().size(), response.path("questionCount").asInt(-1),
                "questionCount does not match the loaded question bank");

        List<String> returned = new ArrayList<>();
        for (JsonNode skill : response.path("skills")) {
            returned.add(skill.path("id").asText());
        }
        assertEquals(catalog.skills().stream().map(Skill::id).toList(), returned,
                "the endpoint changed the catalog's skill order");

        Set<String> alreadyListed = new LinkedHashSet<>();
        for (Skill skill : catalog.skills()) {
            for (String prerequisite : skill.prerequisites()) {
                assertTrue(alreadyListed.contains(prerequisite),
                        "skill " + skill.id() + " is listed before its prerequisite " + prerequisite);
            }
            alreadyListed.add(skill.id());
        }
        assertEquals(catalog.skills().size(), alreadyListed.size());
    }
}
