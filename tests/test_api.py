"""API contract tests using FastAPI's TestClient."""

from fastapi.testclient import TestClient

from matcher.api.app import app


def valid_payload() -> dict:
    return {
        "candidate_resume": "BSCS graduate skilled in Python, SQL, FastAPI, and Git.",
        "candidate_years_exp": 1.5,
        "job_title": "Junior AI Engineer",
        "required_skills": ["python", "fastapi", "sql", "docker"],
        "preferred_skills": ["pytest", "redis"],
    }


def test_healthz():
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_version": "hybrid-v1.0"}


def test_valid_match_contract():
    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=valid_payload())

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "score",
        "matched_required",
        "missing_required",
        "model_version",
        "latency_ms",
        "request_id",
    }
    assert body["model_version"] == "hybrid-v1.0"
    assert body["request_id"].startswith("req_")
    assert body["latency_ms"] >= 0


def test_missing_required_skill_is_reported():
    payload = valid_payload()

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert "docker" in body["missing_required"]
    assert set(body["matched_required"]).issubset(
        {"python", "fastapi", "sql", "docker"}
    )


def test_invalid_payload_returns_422():
    payload = valid_payload()
    payload["candidate_years_exp"] = -1

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 422


def test_extra_field_returns_422():
    payload = valid_payload()
    payload["unexpected"] = True

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 422


def test_wrong_experience_type_returns_422():
    payload = valid_payload()
    payload["candidate_years_exp"] = "1.5"

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 422


def test_more_than_100_skills_returns_422():
    payload = valid_payload()
    payload["required_skills"] = [f"skill{i}" for i in range(101)]

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 422


def test_oversized_resume_returns_422():
    payload = valid_payload()
    payload["candidate_resume"] = "x" * (50 * 1024 + 1)

    with TestClient(app) as client:
        response = client.post("/api/v1/match", json=payload)

    assert response.status_code == 422
