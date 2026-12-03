package com.adaptivelearning.catalog;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/catalog")
public class CatalogController {
    private final CatalogService catalog;

    public CatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping
    public CatalogSummary summary() {
        return new CatalogSummary(catalog.skills(), catalog.questions().size(), catalog.version());
    }

    public record CatalogSummary(List<Skill> skills, int questionCount, String version) {}
}
