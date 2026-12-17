# Seeded synthetic candidates, jobs & outcomes
"""Generate reproducible synthetic candidates, jobs, and application outcomes."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

WINDOW_START = datetime(2026, 12, 17)
WINDOW_END = datetime(2027, 6, 17)

N_CANDIDATES = 300
N_JOBS = 60
N_OUTCOMES = 1200
FRESH_GRAD_RATE = 0.18

CITIES = [
    "Karachi",
    "Lahore",
    "Islamabad",
    "Rawalpindi",
    "Faisalabad",
    "Peshawar",
    "Multan",
    "Hyderabad",
    "Quetta",
    "Sialkot",
    "Skardu",
]

# Canonical skill -> messy surface forms (casing, aliases, trailing spaces)
SKILL_VARIANTS: dict[str, list[str]] = {
    "python": ["Python", "python ", "PYTHON", "Python3", "py"],
    "javascript": ["JavaScript", "javascript", "JS", "Javascript "],
    "typescript": ["TypeScript", "typescript", "TS", "Typescript "],
    "nodejs": ["Node.js", "NodeJS", "node js", "nodejs", "Node"],
    "react": ["React", "react ", "React.js", "ReactJS"],
    "sql": ["SQL", "sql", "Sql ", "MySQL", "PostgreSQL"],
    "java": ["Java", "java ", "JAVA", "Java8"],
    "docker": ["Docker", "docker ", "DOCKER", "Docker Compose"],
    "aws": ["AWS", "aws", "Amazon Web Services", "Aws "],
    "git": ["Git", "git ", "GIT", "Github", "GitHub"],
    "fastapi": ["FastAPI", "fastapi", "Fast Api", "FastAPI "],
    "django": ["Django", "django ", "DJANGO"],
    "flask": ["Flask", "flask ", "FLASK"],
    "machine learning": ["Machine Learning", "ML", "ml ", "machine learning"],
    "data analysis": ["Data Analysis", "data analysis", "DataAnalytics", "analytics"],
    "excel": ["Excel", "excel ", "MS Excel", "EXCEL"],
    "communication": ["Communication", "communication ", "comms"],
    "agile": ["Agile", "agile ", "Scrum", "AGILE"],
}

CANONICAL_SKILLS = list(SKILL_VARIANTS.keys())

JOB_TITLES = [
    "Backend Engineer",
    "Frontend Engineer",
    "Full Stack Developer",
    "Data Analyst",
    "Data Scientist",
    "DevOps Engineer",
    "QA Engineer",
    "Mobile Developer",
    "ML Engineer",
    "Software Engineer",
    "Cloud Engineer",
    "Business Analyst",
]


def _random_timestamp(rng: random.Random, start: datetime, end: datetime) -> datetime:
    span = int((end - start).total_seconds())
    if span <= 0:
        return start
    return start + timedelta(seconds=rng.randint(0, span))


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _messy_skill(rng: random.Random, canonical: str) -> str:
    return rng.choice(SKILL_VARIANTS[canonical])


def _normalize_for_overlap(skill: str) -> str:
    """Best-effort normalize for shortlist bias only (not Week 2 taxonomy)."""
    s = skill.strip().lower()
    aliases = {
        "python3": "python",
        "py": "python",
        "js": "javascript",
        "javascript": "javascript",
        "ts": "typescript",
        "typescript": "typescript",
        "node.js": "nodejs",
        "nodejs": "nodejs",
        "node js": "nodejs",
        "node": "nodejs",
        "react.js": "react",
        "reactjs": "react",
        "react": "react",
        "mysql": "sql",
        "postgresql": "sql",
        "sql": "sql",
        "java8": "java",
        "java": "java",
        "docker compose": "docker",
        "docker": "docker",
        "amazon web services": "aws",
        "aws": "aws",
        "github": "git",
        "git": "git",
        "fast api": "fastapi",
        "fastapi": "fastapi",
        "django": "django",
        "flask": "flask",
        "machine learning": "machine learning",
        "ml": "machine learning",
        "data analysis": "data analysis",
        "dataanalytics": "data analysis",
        "analytics": "data analysis",
        "ms excel": "excel",
        "excel": "excel",
        "communication": "communication",
        "comms": "communication",
        "agile": "agile",
        "scrum": "agile",
    }
    return aliases.get(s, s)


def _skill_set(skills: list[str]) -> set[str]:
    return {_normalize_for_overlap(s) for s in skills}


def _build_resume(
    rng: random.Random,
    years_exp: int,
    raw_skills: list[str],
    city: str,
    fresh: bool,
) -> str:
    if fresh:
        if not raw_skills:
            return (
                f"Recent graduate based in {city}. Eager to learn and contribute "
                f"in an entry-level role."
            )
        skills_str = ", ".join(raw_skills)
        return (
            f"Fresh graduate from {city} with exposure to {skills_str}. "
            f"Looking for a first full-time opportunity."
        )

    skills_str = ", ".join(raw_skills) if raw_skills else "general software tools"
    templates = [
        (
            f"Software professional in {city} with {years_exp} years of experience. "
            f"Hands-on with {skills_str}."
        ),
        (
            f"Results-driven engineer ({years_exp}+ yrs) based in {city}. "
            f"Core stack: {skills_str}."
        ),
        (
            f"Experienced candidate from {city}. Specialized in {skills_str} "
            f"over {years_exp} years."
        ),
    ]
    return rng.choice(templates)


def _generate_candidates(rng: random.Random) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for i in range(1, N_CANDIDATES + 1):
        fresh = rng.random() < FRESH_GRAD_RATE
        city = rng.choice(CITIES)

        if fresh:
            years_exp = 0
            n_skills = rng.randint(0, 2)
        else:
            years_exp = rng.randint(1, 12)
            n_skills = rng.randint(2, 6)

        chosen = rng.sample(CANONICAL_SKILLS, k=min(n_skills, len(CANONICAL_SKILLS)))
        raw_skills = [_messy_skill(rng, c) for c in chosen]
        resume_text = _build_resume(rng, years_exp, raw_skills, city, fresh)

        candidates.append(
            {
                "candidate_id": f"C{i:04d}",
                "city": city,
                "years_exp": years_exp,
                "raw_skills": raw_skills,
                "resume_text": resume_text,
            }
        )
    return candidates


def _generate_jobs(rng: random.Random) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for i in range(1, N_JOBS + 1):
        title = rng.choice(JOB_TITLES)
        n_required = rng.randint(2, 5)
        n_preferred = rng.randint(1, 3)

        required_canon = rng.sample(CANONICAL_SKILLS, k=n_required)
        remaining = [s for s in CANONICAL_SKILLS if s not in required_canon]
        preferred_canon = rng.sample(remaining, k=min(n_preferred, len(remaining)))

        created_at = _random_timestamp(rng, WINDOW_START, WINDOW_END)

        jobs.append(
            {
                "job_id": f"J{i:03d}",
                "title": title,
                "required_skills": [_messy_skill(rng, c) for c in required_canon],
                "preferred_skills": [_messy_skill(rng, c) for c in preferred_canon],
                "created_at": _iso(created_at),
            }
        )
    return jobs


def _overlap_score(candidate: dict[str, Any], job: dict[str, Any]) -> float:
    cand = _skill_set(candidate["raw_skills"])
    req = _skill_set(job["required_skills"])
    pref = _skill_set(job["preferred_skills"])
    if not req and not pref:
        return 0.0
    req_hit = len(cand & req) / max(len(req), 1)
    pref_hit = len(cand & pref) / max(len(pref), 1) if pref else 0.0
    return 0.7 * req_hit + 0.3 * pref_hit


def _generate_outcomes(
    rng: random.Random,
    candidates: list[dict[str, Any]],
    jobs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    outcomes: list[dict[str, Any]] = []

    for _ in range(N_OUTCOMES):
        candidate = rng.choice(candidates)
        job = rng.choice(jobs)
        created = datetime.strptime(job["created_at"], "%Y-%m-%dT%H:%M:%S")
        applied_at = _random_timestamp(rng, created, WINDOW_END)

        score = _overlap_score(candidate, job)
        # Skill-overlap biased shortlist probability with residual noise
        p_shortlist = 0.08 + 0.75 * score
        shortlisted = 1 if rng.random() < p_shortlist else 0

        outcomes.append(
            {
                "candidate_id": candidate["candidate_id"],
                "job_id": job["job_id"],
                "applied_at": _iso(applied_at),
                "shortlisted": shortlisted,
            }
        )
    return outcomes


def to_jsonl_bytes(records: list[dict[str, Any]]) -> bytes:
    """Serialize records to deterministic JSONL bytes."""
    lines = [
        json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        for record in records
    ]
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def generate_dataset(seed: int = 42) -> dict[str, list[dict[str, Any]]]:
    """Generate candidates, jobs, and outcomes with a fixed RNG seed."""
    rng = random.Random(seed)
    candidates = _generate_candidates(rng)
    jobs = _generate_jobs(rng)
    outcomes = _generate_outcomes(rng, candidates, jobs)
    return {
        "candidates": candidates,
        "jobs": jobs,
        "outcomes": outcomes,
    }


def write_datasets(out_dir: str | Path, seed: int = 42) -> dict[str, Path]:
    """Write candidates/jobs/outcomes JSONL files under out_dir."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    data = generate_dataset(seed=seed)

    paths: dict[str, Path] = {}
    for name in ("candidates", "jobs", "outcomes"):
        file_path = out_path / f"{name}.jsonl"
        file_path.write_bytes(to_jsonl_bytes(data[name]))
        paths[name] = file_path
    return paths


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    out_dir = repo_root / "data" / "synthetic"
    paths = write_datasets(out_dir, seed=42)
    for name, path in paths.items():
        print(f"Wrote {name} -> {path}")


if __name__ == "__main__":
    main()
