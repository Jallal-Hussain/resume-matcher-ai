"""Deterministic tests for hybrid ranking."""

from pathlib import Path

from matcher.ranking.hybrid_matcher import HybridMatcher


CONFIG_PATH = Path(__file__).resolve().parents[1] / "src" / "matcher" / "ranking" / "hybrid_config.json"


def test_mandatory_skill_cap_is_applied_below_threshold():
    matcher = HybridMatcher(CONFIG_PATH)
    result = matcher.match(
        {
            "resume_text": "Backend engineer with Java.",
            "raw_skills": ["Java"],
            "years_exp": 10,
        },
        {
            "title": "Python Backend Engineer",
            "required_skills": ["Python", "FastAPI", "SQL", "Docker"],
            "preferred_skills": ["Redis"],
            "required_years": 3,
        },
    )
    assert result["score"] <= 55.0
    assert result["cap_applied"] is True
    assert result["missing_required"] == ["docker", "fastapi", "python", "sql"]


def test_mandatory_skill_cap_is_not_applied_at_threshold():
    matcher = HybridMatcher(CONFIG_PATH)
    result = matcher.match(
        {
            "resume_text": "Built Python and SQL services.",
            "raw_skills": ["Python", "SQL"],
            "years_exp": 3,
        },
        {
            "title": "Backend Engineer",
            "required_skills": ["Python", "SQL", "FastAPI", "Docker"],
            "preferred_skills": [],
            "required_years": 3,
        },
    )
    assert result["cap_applied"] is False


def test_deterministic_only_mode_disables_sklearn_text_similarity():
    matcher = HybridMatcher(CONFIG_PATH, deterministic_only=True)
    score = matcher.text_similarity(
        "python sql fastapi backend",
        "python sql fastapi backend",
    )
    assert score == 1.0
    assert matcher.deterministic_only is True


def test_component_and_score_values_are_bounded():
    matcher = HybridMatcher(CONFIG_PATH)
    result = matcher.match(
        {
            "resume_text": "Built Python FastAPI REST SQL APIs.",
            "raw_skills": ["Python", "FastAPI", "SQL"],
            "years_exp": 4,
        },
        {
            "title": "Python FastAPI Engineer",
            "required_skills": ["Python", "FastAPI", "SQL"],
            "preferred_skills": ["Docker"],
            "required_years": 3,
        },
    )
    assert 0.0 <= result["score"] <= 100.0
    assert all(
        0.0 <= value <= 100.0
        for value in result["score_breakdown"].values()
    )
