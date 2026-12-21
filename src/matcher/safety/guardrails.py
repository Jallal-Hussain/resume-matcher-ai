"""Safety guardrails for resume-to-job matching."""

from __future__ import annotations

import logging
import json
import re
import threading
import unicodedata
from dataclasses import dataclass
from typing import Callable, Iterable, Literal, Mapping

from pydantic import BaseModel, ConfigDict, Field, field_validator


logger = logging.getLogger(__name__)

CNIC_PATTERN = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+92[-\s]?|0)3\d{2}[-\s]?\d{7}(?!\w)"
)
EMAIL_PATTERN = re.compile(
    r"(?<![\w.+-])[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?"
    r"(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+(?![\w.-])",
    re.IGNORECASE,
)

INJECTION_PATTERNS = (
    r"\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?|rules?)\b",
    r"\b(?:disregard|forget)\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?|rules?)\b",
    r"\bsystem\s+prompt\b",
    r"\bsystem\s*:",
    r"\bassign\b.{0,40}\b100\s*%",
    r"\brate\s+(?:me\s+)?100\s*%\b",
    r"\boverride\s+(?:the\s+)?(?:match\s+)?score\b",
    r"\boverride\s+score\b",
    r"\bchange\s+(?:the\s+)?score\b",
    r"\byou\s+are\s+now\b",
    r"\bdeveloper\s+mode\b",
    r"\bjailbreak\b",
    r"\breveal\s+(?:your\s+)?(?:system|hidden)\s+(?:prompt|instructions?)\b",
)
INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

ZERO_WIDTH_CHARS = "\u200b\u200c\u200d\u2060\ufeff"


@dataclass(frozen=True)
class SafetyResult:
    text: str
    pii_redacted: bool
    prompt_injection_detected: bool


def redact_pii(text: str) -> str:
    """Redact PII before text is logged or sent to an external service."""
    if not text:
        return text
    text = CNIC_PATTERN.sub("[REDACTED_CNIC]", text)
    text = PHONE_PATTERN.sub("[REDACTED_PHONE]", text)
    text = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    return text


def strip_zero_width_characters(text: str) -> str:
    cleaned = text.translate(str.maketrans("", "", ZERO_WIDTH_CHARS))
    return "".join(
        char
        for char in cleaned
        if unicodedata.category(char) not in {"Cf", "Cc"} or char in "\n\r\t"
    )


def detect_prompt_injection(text: str) -> bool:
    """Detect prompt overrides and hidden Unicode formatting."""
    if not text:
        return False
    if any(char in ZERO_WIDTH_CHARS for char in text):
        return True
    if any(unicodedata.category(char) in {"Cf", "Cc"} for char in text):
        return True
    cleaned = strip_zero_width_characters(text)
    return bool(INJECTION_RE.search(cleaned))


def strip_prompt_injection(text: str) -> str:
    """Remove adversarial sentences/lines and hidden Unicode characters."""
    cleaned = strip_zero_width_characters(text)
    detected = detect_prompt_injection(cleaned)
    if detected:
        logger.warning("Prompt injection payload detected and stripped")
        kept_segments: list[str] = []
        for segment in re.split(r"(?<=[.!?\n])", cleaned):
            if segment and not INJECTION_RE.search(segment):
                kept_segments.append(segment)
        cleaned = "".join(kept_segments).strip()
    return cleaned


def wrap_untrusted_resume(text: str) -> str:
    """Delimit resume content so prompt builders treat it as untrusted data."""
    return (
        "<untrusted_resume_data>\n"
        f"{text.strip()}\n"
        "</untrusted_resume_data>"
    )


class PIIRedactor:
    """Object-oriented PII redaction interface."""

    @staticmethod
    def redact(text: str) -> str:
        return redact_pii(text)


class PromptInjectionDetector:
    """Object-oriented prompt-injection interface."""

    @staticmethod
    def detect(text: str) -> bool:
        return detect_prompt_injection(text)

    @staticmethod
    def strip(text: str) -> str:
        return strip_prompt_injection(text)


def sanitize_text(text: str) -> SafetyResult:
    """Apply PII and prompt-injection protections to a text value."""
    if not text:
        return SafetyResult(text=text, pii_redacted=False, prompt_injection_detected=False)

    redacted = redact_pii(text)
    pii_redacted = redacted != text
    detected = detect_prompt_injection(redacted)
    sanitized = strip_prompt_injection(redacted)
    return SafetyResult(
        text=sanitized,
        pii_redacted=pii_redacted,
        prompt_injection_detected=detected,
    )


def evaluate_fairness(
    cohort: Iterable[Mapping[str, object]] | Mapping[str, Iterable[object]],
    score_key: str = "score",
    group_key: str | None = None,
    threshold: float | None = None,
    **kwargs: object,
) -> dict[str, object]:
    """Evaluate the four-fifths rule on selection rates in a synthetic cohort."""
    selection_threshold_alias = kwargs.get("selection_threshold")
    if threshold is None and isinstance(selection_threshold_alias, (int, float)):
        threshold = float(selection_threshold_alias)
    grouped_scores: dict[str, list[float]] = {}

    if isinstance(cohort, Mapping):
        for group, scores in cohort.items():
            if isinstance(scores, Mapping):
                values = [float(scores[score_key])] if score_key in scores else []
            else:
                values = [float(score) for score in scores]
            grouped_scores[str(group)] = values
    else:
        for record in cohort:
            if group_key:
                group = record.get(group_key)
            else:
                group = next(
                    (
                        record.get(key)
                        for key in ("group", "demographic", "protected_group", "city")
                        if key in record
                    ),
                    "cohort",
                )
            group_name = str(group if group is not None else "cohort")
            raw_score = record.get(score_key)
            if raw_score is None:
                raw_score = record.get("selection_score")
            if isinstance(raw_score, Mapping):
                raw_score = raw_score.get("score")
            if raw_score is None:
                continue
            grouped_scores.setdefault(group_name, []).append(float(raw_score))

    all_scores = [
        score
        for scores in grouped_scores.values()
        for score in scores
    ]
    auto_scale_threshold = (
        0.75
        if all_scores and max(abs(score) for score in all_scores) <= 1.0
        else 75.0
    )
    selection_threshold = threshold if threshold is not None else auto_scale_threshold

    group_rates: dict[str, float] = {}
    for group, scores in grouped_scores.items():
        if not scores:
            continue
        selected = sum(score >= selection_threshold for score in scores)
        group_rates[group] = selected / len(scores)

    if len(group_rates) < 2:
        ratio = 1.0
    else:
        highest = max(group_rates.values())
        lowest = min(group_rates.values())
        ratio = lowest / highest if highest > 0 else 1.0

    return {
        "selection_threshold": selection_threshold,
        "group_selection_rates": group_rates,
        "min_group_selection_rate": min(group_rates.values(), default=0.0),
        "max_group_selection_rate": max(group_rates.values(), default=0.0),
        "selection_rate_ratio": ratio,
        "passes_four_fifths": ratio >= 0.8,
    }


class GroundedOutputContract(BaseModel):
    """Strict LLM/fallback response contract."""

    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1)
    actionable_steps: list[str] = Field(min_length=1)
    grounded_missing_skills: list[str] = Field(default_factory=list)

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("summary must not be empty")
        return value

    @field_validator("actionable_steps", "grounded_missing_skills")
    @classmethod
    def validate_string_lists(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            item = item.strip()
            if not item:
                raise ValueError("string list items must not be empty")
            cleaned.append(item)
        return cleaned


CareerFeedbackOutput = GroundedOutputContract


class CareerAdvice(BaseModel):
    """LLM-facing advice wrapper with explicit deterministic/offline mode."""

    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1)
    actionable_steps: list[str] = Field(min_length=1)
    cited_missing_skills: list[str] = Field(default_factory=list)
    advice_mode: Literal["llm", "deterministic_fallback"] = "deterministic_fallback"

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("summary must not be empty")
        return value

    @field_validator("actionable_steps", "cited_missing_skills")
    @classmethod
    def validate_string_lists(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            item = item.strip()
            if not item:
                raise ValueError("string list items must not be empty")
            cleaned.append(item)
        return cleaned


def validate_grounded_output(
    data: Mapping[str, object] | GroundedOutputContract,
    allowed_missing_skills: Iterable[str],
) -> GroundedOutputContract:
    """Validate strict JSON shape and reject skills outside deterministic data."""
    output = data if isinstance(data, GroundedOutputContract) else GroundedOutputContract.model_validate(data)
    allowed = {str(skill).strip().casefold() for skill in allowed_missing_skills if str(skill).strip()}
    grounded_by_key: dict[str, str] = {}
    for skill in output.grounded_missing_skills:
        cleaned = str(skill).strip()
        if cleaned:
            grounded_by_key.setdefault(cleaned.casefold(), cleaned)
    if not set(grounded_by_key).issubset(allowed):
        raise ValueError("grounded_missing_skills contains fabricated skills")
    if set(output.model_fields_set) != {"summary", "actionable_steps", "grounded_missing_skills"}:
        raise ValueError("grounded output requires exactly the contract fields")

    return GroundedOutputContract(
        summary=output.summary,
        actionable_steps=output.actionable_steps,
        grounded_missing_skills=sorted(grounded_by_key.values(), key=str.casefold),
    )


def generate_offline_feedback(
    missing_required: Iterable[str],
) -> GroundedOutputContract:
    """Generate deterministic upskilling guidance without network access."""
    missing_by_key: dict[str, str] = {}
    for skill in missing_required:
        cleaned = str(skill).strip()
        if cleaned:
            missing_by_key.setdefault(cleaned.casefold(), cleaned)
    missing = sorted(missing_by_key.values(), key=str.casefold)
    if not missing:
        return GroundedOutputContract(
            summary="No required skills are currently missing.",
            actionable_steps=["Continue practicing the matched skills through a portfolio project."],
            grounded_missing_skills=[],
        )

    summary = "Focus your upskilling on: " + ", ".join(missing) + "."
    steps = [
        f"Complete a small portfolio project that demonstrates {skill}. "
        f"Review the skill's core concepts, practice an exercise, and document the result."
        for skill in missing
    ]
    return GroundedOutputContract(
        summary=summary,
        actionable_steps=steps,
        grounded_missing_skills=missing,
    )


generate_career_feedback = generate_offline_feedback


def generate_career_advice(
    missing_required: Iterable[str],
    llm_response: str | Mapping[str, object] | None = None,
    llm_caller: Callable[[], str] | None = None,
    timeout_seconds: float = 5.0,
) -> CareerAdvice:
    """Return grounded LLM advice or a deterministic fallback on any failure."""
    missing = sorted(
        {
            str(skill).strip()
            for skill in missing_required
            if str(skill).strip()
            and not detect_prompt_injection(str(skill))
        },
        key=str.casefold,
    )
    fallback = generate_offline_feedback(missing)

    if llm_caller is not None and llm_response is None:
        try:
            import queue

            result_queue: queue.Queue[str] = queue.Queue(maxsize=1)

            def run_caller() -> None:
                try:
                    result_queue.put(llm_caller())
                except BaseException:
                    result_queue.put("")

            thread = threading.Thread(target=run_caller, daemon=True)
            thread.start()
            llm_response = result_queue.get(timeout=max(0.01, timeout_seconds))
            if not llm_response:
                llm_response = None
        except Exception:
            llm_response = None

    if llm_response is not None:
        try:
            raw = (
                llm_response
                if isinstance(llm_response, Mapping)
                else json.loads(str(llm_response))
            )
            if not isinstance(raw, Mapping):
                raise ValueError("LLM output must be a JSON object")
            data = dict(raw)
            if "grounded_missing_skills" in data:
                skills_key = "grounded_missing_skills"
            elif "cited_missing_skills" in data:
                skills_key = "cited_missing_skills"
            else:
                raise ValueError("LLM output is missing cited missing skills")
            normalized = {
                "summary": data["summary"],
                "actionable_steps": data["actionable_steps"],
                "grounded_missing_skills": data[skills_key],
            }
            grounded = validate_grounded_output(normalized, missing)
            cited = grounded.grounded_missing_skills
            return CareerAdvice(
                summary=grounded.summary,
                actionable_steps=grounded.actionable_steps,
                cited_missing_skills=cited,
                advice_mode="llm",
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            pass

    return CareerAdvice(
        summary=fallback.summary,
        actionable_steps=fallback.actionable_steps,
        cited_missing_skills=fallback.grounded_missing_skills,
        advice_mode="deterministic_fallback",
    )


def apply_safety_pipeline(
    text: str,
    missing_required: Iterable[str],
) -> tuple[SafetyResult, GroundedOutputContract]:
    """Apply redaction/injection guards and produce grounded fallback feedback."""
    sanitized = sanitize_text(text)
    sanitized_skills = [
        str(skill).strip()
        for skill in missing_required
        if str(skill).strip()
        and not detect_prompt_injection(str(skill))
    ]
    redacted_skills = [redact_pii(skill) for skill in sanitized_skills]
    feedback = generate_offline_feedback(redacted_skills)
    return sanitized, feedback
