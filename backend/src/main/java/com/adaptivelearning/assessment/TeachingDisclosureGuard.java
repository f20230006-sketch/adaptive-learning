package com.adaptivelearning.assessment;

import com.adaptivelearning.catalog.Question;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/** A conservative release check. Lexical overlap cannot establish semantic safety. */
final class TeachingDisclosureGuard {
    private static final Pattern TOKEN = Pattern.compile("[\\p{L}]{3,}|[0-9]+(?:\\.[0-9]+)?");
    private static final Set<String> COMMON = Set.of("the", "and", "with", "for", "that", "from",
            "this", "can", "its", "are", "what", "does", "how", "would", "which", "model", "data");

    private TeachingDisclosureGuard() {}

    static boolean related(Question current, Question next) {
        if (current.skill().equals(next.skill()) || next.prerequisites().contains(current.skill())
                || current.prerequisites().contains(next.skill())) {
            return true;
        }
        Set<String> overlap = tokens(String.join(" ", current.expectedConcepts()));
        overlap.retainAll(tokens(String.join(" ", next.expectedConcepts())));
        return overlap.size() >= 2;
    }

    static boolean discloses(String teaching, Question next) {
        Set<String> shown = tokens(teaching);
        for (String concept : next.expectedConcepts()) {
            Set<String> rubric = tokens(concept);
            if (shown.stream().anyMatch(token -> Character.isDigit(token.charAt(0)) && rubric.contains(token))) {
                return true;
            }
            int size = rubric.size();
            rubric.retainAll(shown);
            if (size > 0 && (rubric.size() == size || (rubric.size() >= 2 && 3 * rubric.size() >= 2 * size))) {
                return true;
            }
        }
        return false;
    }

    private static Set<String> tokens(String text) {
        Set<String> result = new HashSet<>();
        TOKEN.matcher(text.toLowerCase(Locale.ROOT)).results().map(match -> match.group())
                .filter(token -> !COMMON.contains(token)).forEach(result::add);
        return result;
    }
}
