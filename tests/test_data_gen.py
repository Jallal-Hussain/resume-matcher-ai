# Proves two runs with seed=42 match identically
"""Tests for seeded synthetic data generation."""

from matcher.data_gen import generate_dataset


def test_generate_dataset_seed_42_is_reproducible():
    run1 = generate_dataset(seed=42)
    run2 = generate_dataset(seed=42)
    assert run1 == run2


def test_dataset_counts_and_schema():
    data = generate_dataset(seed=42)

    assert len(data["candidates"]) == 300
    assert len(data["jobs"]) == 60
    assert len(data["outcomes"]) == 1200

    candidate = data["candidates"][0]
    assert set(candidate) == {
        "candidate_id",
        "city",
        "years_exp",
        "raw_skills",
        "resume_text",
    }

    job = data["jobs"][0]
    assert set(job) == {
        "job_id",
        "title",
        "required_skills",
        "preferred_skills",
        "created_at",
    }

    outcome = data["outcomes"][0]
    assert set(outcome) == {
        "candidate_id",
        "job_id",
        "applied_at",
        "shortlisted",
    }
    assert outcome["shortlisted"] in (0, 1)
