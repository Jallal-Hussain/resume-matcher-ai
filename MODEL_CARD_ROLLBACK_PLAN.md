# Write a Clear Model Card & Rollback Plan

## 1. Model Card Completeness
- Covers intended use, explicit out-of-scope boundaries, synthetic data provenance, offline metrics, and fairness results.

### Model Details

- **Model name/version:** `hybrid-v1.0`
- **Architecture:** The matching assistant combines normalized exact-skill coverage,
  preferred-skill coverage, TF-IDF text similarity, and experience alignment.
  Scoring weights are loaded from [config/weights.json](config/weights.json).
  Mandatory skill coverage below 50% activates a 55-point score cap.
- **Training data provenance:** 100% synthetic. Candidates, jobs, outcomes,
  and the frozen golden relevance set are generated or stored from the seeded
  repository datasets. No real candidate, employer, or protected-class data is
  used.
- **Implementation:** [hybrid_matcher.py](src/matcher/ranking/hybrid_matcher.py),
  [guardrails.py](src/matcher/safety/guardrails.py), and
  [golden_relevance_v1.jsonl](data/evaluation/golden_relevance_v1.jsonl).

### Intended Use

**The Matching Assistant is a human-in-the-loop decision-support tool.** It
orders candidates and explains skill matches and skill gaps for recruiter
review. It may support candidate discovery, structured comparison, and
candidate feedback. A trained human recruiter retains final decision authority.

The output is advisory ranking, not a qualification determination.

**It must NEVER automatically reject a candidate without human recruiter
review.**

### Out-of-Scope Uses

- Automated hiring rejection, adverse-action decisions, or termination decisions.
- Sole-source ranking that automatically shortlists or blacklists people.
- Employment eligibility decisions based on ethnicity, age, gender, disability,
  location, name, or other protected or proxy characteristics.
- Credit, housing, immigration, insurance, legal, or other high-impact decisions.
- Use on real individuals without privacy review, representative validation,
  governance approval, and an accountable human approver.
- Replacing recruiter judgment, accessibility accommodations, documented job
  criteria, or legal/compliance review.

The ranker has no protected-class feature and does not use city or name fields
as model inputs. This control reduces direct or obvious proxy use, but does not
eliminate all distribution or proxy risk.

### Offline Performance and Fairness

| Metric / group | Measured result | Pass criterion |
|---|---:|---:|
| Hybrid `NDCG@10` | 1.0000 | >= 0.80 frozen-golden macro gate |
| Hybrid `Precision@5` | 0.8000 | >= 0.75 frozen-golden macro gate |
| Four-Fifths impact ratio | 1.00 | >= 0.80 |

The primary values are the role-family macro averages measured by
`tests/test_eval_gate.py` on the frozen golden benchmark. The separate
`python scripts/compare_rankers.py` benchmark reports 0.6101 `NDCG@10` and
0.4067 `Precision@5` in the current environment. The pytest macro gates are
`NDCG@10 >= 0.80` and `Precision@5 >= 0.75`.

The impact ratio 1.00 comes from the synthetic city cohort in
`tests/test_fairness_gate.py`, using a score threshold of 75. It is not a
real-world demographic result. The fairness implementation calculates each
group's selection rate, takes the lowest rate divided by the highest rate, and
requires a ratio of at least 0.80.

### Known Failure Slices

- **Sparse fresh-graduate resumes:** limited skills and experience text can
  reduce coverage and text-similarity signals despite relevant projects.
- **Niche or unlisted skills:** unknown tools are not matched until taxonomy
  coverage is updated, so relevant candidates may receive lower scores.
- **Alias and spelling drift:** known aliases are normalized, but new
  abbreviations or informal names can be missed.
- **Resume length and template noise:** sparse or heterogeneous text can distort
  TF-IDF similarity.
- **Mandatory-skill-heavy roles:** the 55-point cap is intentionally restrictive
  and can under-rank candidates with adjacent competence.
- **Synthetic-only generalization:** real-world quality is unknown until
  privacy-approved, representative offline and shadow evaluations.

## 2. Drift & Alerting Thresholds
- Defines 3 concrete measurable alerts (unknown-skill drift, score PSI, latency/fallback rate).

Each alert includes the request time window, model version, service instance,
and runbook link.

| Alert | Concrete threshold | Window and action |
|---|---|---|
| Unknown-skill drift | `unknown_skill_rate > 15%` | Page after one 15-minute window. Unknown skills are resumes or job requirements absent from the canonical taxonomy. |
| Score distribution drift | `score_distribution PSI > 0.20` | Page after two consecutive 30-minute windows. Compare production scores with the frozen synthetic or approved baseline distribution. |
| Latency / fallback risk | `p95_latency > 200ms` OR `deterministic_fallback_rate > 5%` | Page immediately for p95 breach; page after 15 minutes for fallback breach. |

- **Unknown-skill rate:** unknown canonical skill observations divided by all
  skill observations.
- **Population Stability Index:** compare actual and reference score percentages
  by the approved bins:
  `sum((actual_percent - baseline_percent) * ln(actual_percent / baseline_percent))`.
- **P95 latency:** wall-clock HTTP duration for `POST /api/v1/match`.
- **Fallback rate:** advice responses resolved as `deterministic_fallback`
  divided by all advice responses.

## 3. Rollback & Incident Readiness
- Actionable step-by-step feature-flag fallback and version rollback procedure with verification checks.

### Scope and Feature Flag

- **Affected version:** `hybrid-v1.0`
- **Service:** FastAPI `/api/v1/match`
- **Fallback mode:** `MATCHER_MODE=deterministic_only`
- **Fallback behavior:** canonical skill matching, required/preferred coverage,
  the 55-point mandatory-skill cap, experience alignment, and grounded
  missing-skill feedback remain available. TF-IDF/ML text ranking and LLM advice
  calls are disabled.
- **Human control:** recruiters must review every ranking; no candidate may be
  automatically rejected.

### 30-Second Emergency Rollback

Run these commands in PowerShell from the repository root.

1. Record the incident and identify the listener.

   ```powershell
   git rev-parse --short HEAD
   Get-NetTCPConnection -LocalPort 8000 -State Listen |
     Select-Object OwningProcess,LocalAddress,LocalPort
   ```

2. Stop the listener. Replace `PID` with the returned `OwningProcess`.

   ```powershell
   Stop-Process -Id PID -Force
   ```

3. Enable deterministic-only mode and restart.

   ```powershell
   $env:PYTHONPATH = "src"
   $env:MATCHER_MODE = "deterministic_only"
   $process = Start-Process `
     -FilePath "$PWD\.venv\Scripts\python.exe" `
     -ArgumentList "-m", "uvicorn", "matcher.api.main:app",
       "--host", "127.0.0.1", "--port", "8000" `
     -PassThru
   ```

4. Verify the service within 30 seconds.

   ```powershell
   curl.exe http://127.0.0.1:8000/healthz
   ```

   Expected: HTTP 200, `status` is `ok`, and `model_version` is `hybrid-v1.0`.

   ```powershell
   $body = '{"candidate_resume":"BSCS grad skilled in Python and SQL","candidate_years_exp":1.5,"job_title":"Junior AI Engineer","required_skills":["python","fastapi","sql","docker"],"preferred_skills":["pytest","redis"]}'
   curl.exe -X POST "http://127.0.0.1:8000/api/v1/match" `
     -H "Content-Type: application/json" `
     -d $body
   ```

   Expected: HTTP 200, a score between 0 and 100, canonical matched/missing
   skills, and `latency_ms` below 200 ms.

5. Confirm the fallback process is active and announce degraded mode.

   ```powershell
   if ($process -and (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) {
     Write-Output "deterministic_only process is running as PID $($process.Id)"
   }
   ```

   Notify recruiters that rankings are using deterministic-only matching.
   Do not auto-reject candidates.

### Restore the Previous Hybrid Release

Use this rollback only after incident triage and identification of an approved
known-good commit or tag.

```powershell
$rollbackRef = "<known-good-tag-or-commit>"
git fetch --origin --tags
git switch --detach $rollbackRef
python -m pip install -r requirements.txt
Remove-Item Env:MATCHER_MODE -ErrorAction SilentlyContinue
$env:PYTHONPATH = "src"
$process = Start-Process `
  -FilePath "$PWD\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "matcher.api.main:app",
    "--host", "127.0.0.1", "--port", "8000" `
  -PassThru
```

Post-rollback verification:

```powershell
curl.exe http://127.0.0.1:8000/healthz
python -m pytest -q
```

Do not restore hybrid mode until unknown-skill drift, PSI, p95 latency,
fallback rate, fairness, and red-team indicators remain below their thresholds
for at least one complete monitoring window. Human approval is required before
reopening automated candidate workflows.
