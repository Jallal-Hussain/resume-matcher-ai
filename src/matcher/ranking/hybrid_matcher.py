"""Config-driven hybrid ranking for candidate-job matching."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from matcher.taxonomy.normalizer import extract_skills
from matcher.safety.guardrails import strip_prompt_injection

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError:
    TfidfVectorizer = None
    cosine_similarity = None


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = REPOSITORY_ROOT / "config" / "weights.json"


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def _canonical_skills(values: Iterable[str] | None) -> list[str]:
    if not values:
        return []
    extracted = extract_skills(" ".join(str(value) for value in values))
    return sorted(set(extracted["canonical_skills"]), key=str.casefold)


def _coverage(matched: set[str], required: list[str]) -> float:
    if not required:
        return 0.0
    return len(matched.intersection(required)) / len(set(required))


class HybridMatcher:
    """Rank a candidate against a job using skill and text signals."""

    def __init__(
        self,
        config_path: str | Path = DEFAULT_CONFIG_PATH,
        *,
        deterministic_only: bool = False,
    ) -> None:
        path = Path(config_path)
        with path.open("r", encoding="utf-8") as config_file:
            config = json.load(config_file)

        self.deterministic_only = deterministic_only
        weights = config["weights"]
        mandatory_cap = config["mandatory_cap"]
        tfidf = config["tfidf"]

        self.weights = {
            name: float(weight)
            for name, weight in weights.items()
        }
        self.mandatory_cap_threshold = float(mandatory_cap["threshold"])
        self.mandatory_cap_score = float(mandatory_cap["score"])
        self.tfidf_options = tfidf

    def text_similarity(self, resume_text: str, job_text: str) -> float:
        if not resume_text.strip() or not job_text.strip():
            return 0.0
        if self.deterministic_only:
            resume_tokens = set(resume_text.lower().split())
            job_tokens = set(job_text.lower().split())
            if not resume_tokens or not job_tokens:
                return 0.0
            return len(resume_tokens & job_tokens) / (
                len(resume_tokens) * len(job_tokens)
            ) ** 0.5
        if TfidfVectorizer is None or cosine_similarity is None:
            resume_tokens = set(resume_text.lower().split())
            job_tokens = set(job_text.lower().split())
            if not resume_tokens or not job_tokens:
                return 0.0
            return len(resume_tokens & job_tokens) / (
                len(resume_tokens) * len(job_tokens)
            ) ** 0.5

        vectorizer = TfidfVectorizer(
            sublinear_tf=bool(self.tfidf_options["sublinear_tf"]),
            ngram_range=tuple(self.tfidf_options["ngram_range"]),
            stop_words=self.tfidf_options["stop_words"],
        )
        try:
            matrix = vectorizer.fit_transform([resume_text, job_text])
            return _clamp(float(cosine_similarity(matrix[0], matrix[1])[0, 0]))
        except ValueError:
            return 0.0

    @staticmethod
    def experience_alignment(candidate: dict[str, Any], job: dict[str, Any]) -> float:
        years_exp = candidate.get("years_exp")
        if years_exp is None:
            years_exp = candidate.get("experience_years")
        if years_exp is None:
            return 1.0

        try:
            candidate_years = max(0.0, float(years_exp))
        except (TypeError, ValueError):
            return 1.0

        target = job.get("required_years")
        if target is None:
            target = job.get("required_experience_years")
        if target is None:
            target = job.get("experience_years")
        if target is None:
            target = job.get("years_experience")

        if target is None:
            title = str(job.get("title", "")).lower()
            if any(word in title for word in ("principal", "staff", "lead")):
                target = 8.0
            elif "senior" in title:
                target = 6.0
            elif "junior" in title or "graduate" in title:
                target = 1.0
            else:
                target = 2.0

        try:
            target_years = max(0.0, float(target))
        except (TypeError, ValueError):
            return 1.0

        if target_years == 0:
            return 1.0
        if candidate_years <= target_years:
            return candidate_years / target_years
        return max(0.5, 1.0 - (candidate_years - target_years) / (target_years * 2))

    def match(
        self,
        candidate: dict[str, Any] | str,
        job: dict[str, Any] | str,
    ) -> dict[str, Any]:
        candidate_dict = (
            {"resume_text": candidate}
            if isinstance(candidate, str)
            else dict(candidate)
        )
        job_dict = (
            {"title": job}
            if isinstance(job, str)
            else dict(job)
        )

        resume_text = str(
            candidate_dict.get("resume_text")
            or candidate_dict.get("resume")
            or candidate_dict.get("text")
            or ""
        )
        resume_text = " ".join(strip_prompt_injection(resume_text).split())
        resume_skills = candidate_dict.get("raw_skills")
        candidate_skill_text = " ".join(
            [resume_text, *(str(skill) for skill in (resume_skills or []))]
        )
        candidate_skills = set(_canonical_skills([candidate_skill_text]))

        required_values = job_dict.get("required_skills") or []
        preferred_values = job_dict.get("preferred_skills") or []
        required = _canonical_skills(required_values)
        preferred = _canonical_skills(preferred_values)

        matched_required = sorted(candidate_skills & set(required), key=str.casefold)
        missing_required = sorted(set(required) - candidate_skills, key=str.casefold)
        matched_preferred = sorted(candidate_skills & set(preferred), key=str.casefold)

        mandatory_coverage = _coverage(candidate_skills, required)
        preferred_coverage = _coverage(candidate_skills, preferred)

        job_text = " ".join(
            [
                str(job_dict.get("title", "") or ""),
                str(job_dict.get("description", "") or ""),
                str(job_dict.get("job_text", "") or ""),
            ]
        ).strip()
        text_similarity = self.text_similarity(resume_text, job_text)
        experience_alignment = _clamp(
            self.experience_alignment(candidate_dict, job_dict)
        )

        mandatory_contribution = (
            mandatory_coverage
            * self.weights["mandatory_skill_coverage"]
            * 100.0
        )
        preferred_contribution = (
            preferred_coverage
            * self.weights["preferred_skill_coverage"]
            * 100.0
        )
        text_contribution = (
            text_similarity
            * self.weights["text_similarity_cosine"]
            * 100.0
        )
        experience_contribution = (
            experience_alignment
            * self.weights["experience_alignment"]
            * 100.0
        )

        final_score = (
            mandatory_contribution
            + preferred_contribution
            + text_contribution
            + experience_contribution
        )
        cap_applied = mandatory_coverage < self.mandatory_cap_threshold
        if cap_applied:
            final_score = min(final_score, self.mandatory_cap_score)
        final_score = _clamp(final_score, 0.0, 100.0)

        return {
            "score": round(final_score, 2),
            "cap_applied": cap_applied,
            "matched_required": matched_required,
            "missing_required": missing_required,
            "matched_preferred": matched_preferred,
            "score_breakdown": {
                "mandatory_skill_coverage": round(mandatory_coverage * 100.0, 2),
                "preferred_skill_coverage": round(preferred_coverage * 100.0, 2),
                "text_similarity_cosine": round(text_similarity * 100.0, 2),
                "experience_alignment": round(experience_alignment * 100.0, 2),
                "mandatory_contribution": round(mandatory_contribution, 2),
                "preferred_contribution": round(preferred_contribution, 2),
                "text_similarity_contribution": round(text_contribution, 2),
                "experience_contribution": round(experience_contribution, 2),
                "required_skills": round(mandatory_contribution, 2),
                "preferred_skills": round(preferred_contribution, 2),
                "text_similarity": round(text_contribution, 2),
                "experience_fit": round(experience_contribution, 2),
            },
        }

    def rank_candidates(
        self,
        candidates: Iterable[dict[str, Any] | str],
        job: dict[str, Any] | str,
    ) -> list[dict[str, Any]]:
        ranked = []
        for candidate in candidates:
            result = self.match(candidate, job)
            ranked.append({
                "candidate": candidate,
                "score": result["score"],
                "matched_required": result["matched_required"],
                "missing_required": result["missing_required"],
                "score_breakdown": result["score_breakdown"],
            })
        return sorted(ranked, key=lambda item: (-item["score"], str(item["candidate"])))


def match_candidate_job(
    candidate: dict[str, Any] | str,
    job: dict[str, Any] | str,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
) -> dict[str, Any]:
    return HybridMatcher(config_path).match(candidate, job)
