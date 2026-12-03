"""Gold scoring rules from docs/DATASET_GUIDE.md section 3, so humans and scripts agree."""

import catalog

STATUS_VALUE = {"met": 1.0, "partial": 0.5, "not_met": 0.0}


def snap(base):
    """Nearest anchor; a tie rounds down (0.625 -> 0.5)."""
    best = 0.0
    for anchor in catalog.ANCHORS:
        if abs(anchor - base) < abs(best - base) - 1e-9:
            best = anchor
    return best


def correctness_from(coverage, has_misconception=False, states_wrong_fact=False):
    if not coverage:
        return 0.0
    base = sum(STATUS_VALUE[status] for status in coverage) / len(coverage)
    score = snap(base)
    if has_misconception:
        score = min(score, 0.5)
    elif states_wrong_fact:
        score = min(score, 0.75)
    return score


def target_skill_lists(question, correctness):
    """skills_demonstrated / skills_missing auto-fill rule (section 6): target skill only."""
    if correctness >= 0.75:
        return [question["skill"]], []
    return [], [question["skill"]]
