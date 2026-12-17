# Proves two runs with seed=42 match identically
"""Tests for seeded synthetic data generation."""

from datetime import datetime

from matcher.data_gen import (
    generate_dataset,
    to_jsonl_bytes,
)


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


def test_jsonl_output_is_byte_reproducible():
    data = generate_dataset(seed=42)

    run1 = {
        name: to_jsonl_bytes(records)
        for name, records in data.items()
    }
    run2 = {
        name: to_jsonl_bytes(records)
        for name, records in generate_dataset(seed=42).items()
    }

    assert run1 == run2


def test_synthetic_schema_is_realistic():
    data = generate_dataset(seed=42)

    experience_levels = {candidate["years_exp"] for candidate in data["candidates"]}
    assert 0 in experience_levels
    assert max(experience_levels) >= 10

    messy_skill_values = {
        skill
        for candidate in data["candidates"]
        for skill in candidate["raw_skills"]
    }
    messy_skill_values.update(
        skill
        for job in data["jobs"]
        for field in ("required_skills", "preferred_skills")
        for skill in job[field]
    )
    assert len(messy_skill_values) > 20

    for job in data["jobs"]:
        datetime.strptime(job["created_at"], "%Y-%m-%dT%H:%M:%S")

    for outcome in data["outcomes"]:
        datetime.strptime(outcome["applied_at"], "%Y-%m-%dT%H:%M:%S")
