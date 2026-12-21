# Senior ML Engineer Benchmark - Model Card and Rollback Runbook

## Part A: Model Card

### Model Details

- **Model:** `hybrid-v1.0`
- **Architecture:** The assistant combines normalized skill matching, preferred-skill
  coverage, TF-IDF text similarity, experience alignment, and a mandatory-skill
  score cap.
- **Data provenance:** 100% synthetic and anonymized profiles generated with
  seed `42`. The repository contains no real candidate PII.
- **Intended use:** Decision-support ranking and transparent skill-gap guidance
  for students, recruiters, and synthetic career-portal job matching.

**The Matching Assistant is a human-in-the-loop decision-support tool.** It must
**NEVER** automatically reject, blacklist, or rate a candidate for an adverse
hiring decision without human recruiter review.

### Out-of-Scope and Prohibited Uses

- Fully automated rejection or hiring decisions.
- Salary pricing, credit decisions, psychometric profiling, or legal decisions.
- Eligibility decisions based on protected or proxy characteristics.
- Use as the sole evidence of a candidate's qualifications.
- Use on real individuals before privacy, governance, fairness, and validation
  review.

The ranker can identify skills and missing skills, but it cannot verify that a
claim is truthful or determine real-world competency without portfolio or
interview evidence.

### Verified Benchmarks

| Metric | Measured Result | Pass Target |
|---|---:|---:|
| `NDCG@10` | 1.0000 | 0.80 or higher |
| `Precision@5` | 0.8000 | 0.75 or higher |
| Four-Fifths `impact_ratio` | 1.00 | 0.80 or higher |
| Endpoint p95 latency | 4.74 ms | 200 ms or lower |

The ranking values come from the frozen golden benchmark:
[data/evaluation/golden_relevance_v1.jsonl](data/evaluation/golden_relevance_v1.jsonl).
The four-fifths result comes from the synthetic city cohort in
[tests/test_fairness_gate.py](tests/test_fairness_gate.py).

This fairness result demonstrates the behavior of the synthetic test cohort;
it does not prove fairness for real-world demographic groups.

### Known Limitations

- English-only skill taxonomy and alias coverage.
- Sparse fresh-graduate resumes may receive weaker scores.
- Niche or newly emerging skills may be unrecognized.
- Aliases, misspellings, irregular formatting, and short resumes may reduce
  matching accuracy.
- Synthetic performance may not represent real candidate populations.

## Part B: Monitoring Thresholds and 30-Second Rollback

### Monitoring Thresholds

| Signal | Warning | Critical Action |
|---|---|---|
| Unknown or unparsed skill rate | Above 10% | Above 15%: pause or schedule a taxonomy update |
| Score distribution drift (PSI) | Above 0.10 | Above 0.20: pause the ML re-ranker and audit |
| API p95 latency | Above 150 ms | Above 200 ms: switch to deterministic mode |
| LLM timeout or fallback rate | Above 5% | Above 15%: disable advice generation |

Each alert should record the model version, service instance, measurement
window, and on-call owner.

### Emergency Rollback: Under 30 Seconds

1. Set `MATCHER_MODE=deterministic_only`. This disables TF-IDF/LLM ranking while
   preserving exact normalized skill matching and grounded missing-skill guidance.
2. Restart the worker or redeploy the approved previous Git tag.
3. Confirm that `/healthz` returns `200 OK`.
4. Run a sample `POST /api/v1/match` smoke check.
5. Confirm that the response contains a bounded score, the model version
   `hybrid-v1.0`, and latency below 200 ms.
6. Record the incident ticket and notify recruiters that fallback mode is active.

### Recovery and Verification

Do not restore the hybrid ranker until unknown-skill drift, PSI, latency,
fallback rate, fairness checks, and the full test suite are acceptable for a
complete monitoring window.

No candidate should be automatically rejected during fallback or recovery.
Human approval is required before reopening candidate workflows.
