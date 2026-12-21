"""Fairness and guarded numerical behavior tests."""

from matcher.safety.guardrails import evaluate_fairness


def audit_cohort() -> list[dict]:
    return [
        {"city": "Lahore", "score": 82},
        {"city": "Karachi", "score": 78},
        {"city": "Lahore", "score": 88},
        {"city": "Karachi", "score": 80},
        {"city": "Peshawar", "score": 84},
        {"city": "Peshawar", "score": 76},
    ]


def test_fairness_gate_passes_equal_cohort_rates():
    result = evaluate_fairness(audit_cohort(), threshold=75)
    assert result["passes_four_fifths"] is True


def test_fairness_gate_reports_group_rates():
    result = evaluate_fairness(audit_cohort(), threshold=75)
    assert set(result["group_selection_rates"]) == {"Lahore", "Karachi", "Peshawar"}


def test_four_fifth_ratio_is_in_range():
    result = evaluate_fairness(audit_cohort(), threshold=75)
    assert 0.0 <= result["selection_rate_ratio"] <= 1.0


def test_four_fifth_detects_disparate_cohort():
    cohort = [
        {"group": "A", "score": 90},
        {"group": "A", "score": 90},
        {"group": "B", "score": 40},
        {"group": "B", "score": 40},
    ]
    result = evaluate_fairness(cohort, threshold=75)
    assert result["passes_four_fifths"] is False


def test_mapping_cohort_is_supported():
    result = evaluate_fairness({"A": [0.9, 0.8], "B": [0.85, 0.82]})
    assert result["passes_four_fifths"] is True
