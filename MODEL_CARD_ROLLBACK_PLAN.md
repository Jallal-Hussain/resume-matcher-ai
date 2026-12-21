# Write a Clear Model Card & Rollback Plan

## 1. Model Card Completeness

### Model Details

- **Model:** `hybrid-v1.0`
- **Architecture:** Normalized skill matching, preferred-skill coverage,
  TF-IDF text similarity, and experience alignment.
- **Weights:** Defined in [config/weights.json](config/weights.json).
- **Training data:** 100% synthetic candidates, jobs, outcomes, and relevance
  records. No real candidate or protected-class data was used.
- **Implementation:** [hybrid_matcher.py](src/matcher/ranking/hybrid_matcher.py)
  and [guardrails.py](src/matcher/safety/guardrails.py).

### Intended Use

**The Matching Assistant is a human-in-the-loop decision-support tool.** It
orders candidates and explains matched and missing skills for recruiter review.

**It must NEVER automatically reject a candidate without human recruiter
review.**

### Out-of-Scope Uses

- Automatic rejection or blacklisting.
- Final hiring decisions without human review.
- Decisions based on race, ethnicity, age, gender, disability, location, name,
  or other protected attributes.
- Housing, credit, legal, immigration, insurance, or other high-risk decisions.
- Use on real individuals without privacy approval and representative validation.

### Offline Performance

| Metric | Measured Result | Required |
|---|---:|---:|
| `NDCG@10` | 1.0000 | >= 0.80 |
| `Precision@5` | 0.8000 | >= 0.75 |
| Four-Fifths impact ratio | 1.00 | >= 0.80 |

The ranking metrics come from the frozen golden benchmark in
[data/evaluation/golden_relevance_v1.jsonl](data/evaluation/golden_relevance_v1.jsonl).
The fairness ratio comes from the synthetic city cohort in
[tests/test_fairness_gate.py](tests/test_fairness_gate.py).
It does not represent real-world demographic validation.

### Known Failure Slices

- Sparse fresh-graduate resumes may receive lower scores.
- New or niche skills may be unknown and unmapped.
- Misspellings and aliases may reduce skill matches.
- Weak or irregular resume text may reduce text similarity.
- Synthetic performance may not represent real-world candidates.

## 2. Drift & Alerting Thresholds

| Alert | Threshold | Action |
|---|---|---|
| Unknown skills | `unknown_skill_rate > 15%` | Page after one 15-minute window. |
| Score drift | `score_distribution PSI > 0.20` | Page after two 30-minute windows. |
| Latency or fallback | `p95_latency > 200ms` OR `deterministic_fallback_rate > 5%` | Page immediately for latency or after 15 minutes for fallback. |

## 3. Rollback & Incident Readiness

### 30-Second Emergency Rollback

Run these commands from the repository root.

1. Record the incident and find the running process:

   ```powershell
   git rev-parse --short HEAD
   Get-NetTCPConnection -LocalPort 8000 -State Listen |
     Select-Object OwningProcess,LocalAddress,LocalPort
   ```

2. Stop the listener. Replace `PID` with the returned process ID:

   ```powershell
   Stop-Process -Id PID -Force
   ```

3. Enable deterministic matching and restart:

   ```powershell
   $env:PYTHONPATH = "src"
   $env:MATCHER_MODE = "deterministic_only"
   $process = Start-Process `
     -FilePath "$PWD\.venv\Scripts\python.exe" `
     -ArgumentList "-m", "uvicorn", "matcher.api.main:app",
       "--host", "127.0.0.1", "--port", "8000" `
     -PassThru
   ```

4. Verify the service:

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

   Expected: HTTP 200, a score from 0 to 100, and `latency_ms` below 200 ms.

5. Confirm the fallback process is running:

   ```powershell
   Get-Process -Id $process.Id
   ```

### Roll Back to a Previous Release

After triage and approval:

```powershell
$rollbackRef = "<known-good-tag-or-commit>"
git fetch --origin --tags
git switch --detach $rollbackRef
python -m pip install -r requirements.txt
Remove-Item Env:MATCHER_MODE -ErrorAction SilentlyContinue
$env:PYTHONPATH = "src"
Start-Process "$PWD\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "matcher.api.main:app",
    "--host", "127.0.0.1", "--port", "8000"
```

Verify:

```powershell
curl.exe http://127.0.0.1:8000/healthz
python -m pytest -q
```

Restore hybrid mode only after all alert metrics and the full test suite are
passing. Human approval is required before reopening candidate workflows.
