"""FastAPI application for resume-job matching."""

from __future__ import annotations

import time
import uuid
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from matcher.ranking.hybrid_matcher import HybridMatcher
from matcher.safety.guardrails import apply_safety_pipeline
from matcher.taxonomy.normalizer import load_taxonomy


MODEL_VERSION = "hybrid-v1.0"
MAX_TEXT_BYTES = 50 * 1024
MAX_SKILLS = 100


def _validate_text_bytes(value: str, field_name: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} must not be empty")
    if not any(char.isalnum() for char in value):
        raise ValueError(f"{field_name} must contain text")
    if len(value.encode("utf-8")) > MAX_TEXT_BYTES:
        raise ValueError(f"{field_name} must not exceed 50KB")
    return value


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    candidate_resume: str = Field(min_length=1)
    candidate_years_exp: float = Field(ge=0.0, le=100.0)
    job_title: str = Field(min_length=1)
    required_skills: list[str] = Field(default_factory=list, max_length=MAX_SKILLS)
    preferred_skills: list[str] = Field(default_factory=list, max_length=MAX_SKILLS)

    @field_validator("candidate_resume")
    @classmethod
    def validate_candidate_resume(cls, value: str) -> str:
        return _validate_text_bytes(value, "candidate_resume")

    @field_validator("job_title")
    @classmethod
    def validate_job_title(cls, value: str) -> str:
        return _validate_text_bytes(value, "job_title")

    @field_validator("required_skills", "preferred_skills")
    @classmethod
    def validate_skills(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for skill in value:
            skill = skill.strip()
            if not skill:
                raise ValueError("skills must not contain empty strings")
            if len(skill.encode("utf-8")) > 200:
                raise ValueError("skill names must not exceed 200 bytes")
            cleaned.append(skill)
        return cleaned

    @model_validator(mode="after")
    def validate_skill_count(self) -> "MatchRequest":
        if len(self.required_skills) + len(self.preferred_skills) > MAX_SKILLS:
            raise ValueError("required_skills and preferred_skills must contain at most 100 skills")
        if len((self.candidate_resume + self.job_title).encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError("combined text fields must not exceed 50KB")
        return self


class MatchResponse(BaseModel):
    score: float
    matched_required: list[str]
    missing_required: list[str]
    model_version: str
    latency_ms: float
    request_id: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.normalizer = load_taxonomy()
    mode = os.getenv("MATCHER_MODE", "hybrid").strip().lower()
    app.state.matcher_mode = mode
    app.state.matcher = HybridMatcher(
        deterministic_only=(mode == "deterministic_only")
    )
    yield
    app.state.normalizer = None
    app.state.matcher = None


app = FastAPI(
    title="Resume Matcher AI",
    version=MODEL_VERSION,
    lifespan=lifespan,
)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "model_version": MODEL_VERSION}


@app.post("/api/v1/match", response_model=MatchResponse)
async def match(payload: MatchRequest, request: Request) -> MatchResponse:
    started = time.perf_counter()
    matcher: HybridMatcher = request.app.state.matcher
    safety_result, _feedback = apply_safety_pipeline(
        payload.candidate_resume,
        payload.required_skills,
    )
    result = matcher.match(
        {
            "resume_text": safety_result.text,
            "years_exp": payload.candidate_years_exp,
        },
        {
            "title": payload.job_title,
            "required_skills": payload.required_skills,
            "preferred_skills": payload.preferred_skills,
        },
    )
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    return MatchResponse(
        score=result["score"],
        matched_required=result["matched_required"],
        missing_required=result["missing_required"],
        model_version=MODEL_VERSION,
        latency_ms=elapsed_ms,
        request_id=f"req_{uuid.uuid4().hex[:6]}",
    )
