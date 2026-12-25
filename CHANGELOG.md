# Changelog

All notable changes to Resume Matcher AI are documented in this file.

## [1.0.0] - 2026-12-25

### Added

- Synthetic resume and job dataset generation with a reproducible seed.
- Skill normalization for aliases, punctuation, abbreviations, and duplicate skills.
- Hybrid matching using exact skill coverage, preferred skills, TF-IDF text
  similarity, and experience alignment.
- FastAPI `/healthz` and `/api/v1/match` endpoints with strict request validation.
- Deterministic fallback mode for ranker and career-advice resilience.
- Offline golden-benchmark gates for NDCG@10 and Precision@5.
- Four-fifth fairness audit and behavioral invariance checks.
- Prompt-injection detection and stripping.
- CNIC, phone, and email PII redaction.
- Grounded career-advice output contracts and fallback responses.
- Model Card, runbook, rollback plan, CI workflow, and frozen evaluation data.
- Release demo script and release packaging documentation.

### Security

- Added strict FastAPI payload limits and extra-field rejection.
- Added PII redaction before matching and feedback handling.
- Added prompt-injection detection and adversarial payload handling.
- Added bounded scores, grounded missing-skill feedback, and human-review limits.
- No real `.env` file or credentials are committed.

### Verified

- Full pytest suite: `103 passed`.
- Frozen golden-benchmark gates pass.
- Fairness, guardrail, red-team, and API suites pass.
