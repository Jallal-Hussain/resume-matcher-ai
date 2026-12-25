# Resume Matcher AI

Seeded synthetic data, skill normalization, hybrid ranking, and fairness-aware FastAPI routes for AI resume–job matching.

## Setup (3 steps)

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

2. Install dependencies into the venv (use `python -m pip` if `pip` is not on PATH):

   ```bash
   python -m pip install -r requirements.txt
   ```

   In Cursor/VS Code: select interpreter `.venv\Scripts\python.exe` (Command Palette → “Python: Select Interpreter”).

3. Run tests:

   ```bash
   python -m pytest
   ```

> **Note:** On Python 3.14, `scikit-learn` is skipped (no wheel yet); Week 1 tests only need `pytest`.

## Optional: generate synthetic JSONL

```bash
# Windows PowerShell
$env:PYTHONPATH = "src"; python -m matcher.data_gen

# macOS / Linux
PYTHONPATH=src python -m matcher.data_gen
```

Writes `candidates.jsonl`, `jobs.jsonl`, and `outcomes.jsonl` under `data/synthetic/`.

## Sample output counts

The default seed (`42`) creates:

- 300 candidates
- 60 jobs
- 1,200 application outcomes

Candidates include fresh graduates and varied experience levels, with messy skill
spellings and aliases. Jobs include required and preferred skills; outcomes contain
explicit ISO application timestamps and a binary shortlist label.

## PR summary

When opening a pull request, summarize:

1. The implementation or data-generation behavior changed.
2. How reproducibility and realism were verified.
3. The validation commands run and their result.

## Hybrid ranker benchmark

Run the offline baseline comparison against the synthetic Week 2 application
benchmark:

```powershell
$env:PYTHONPATH = "src"
python scripts/compare_rankers.py
```

| Ranker | Precision@5 | NDCG@10 |
|---|---:|---:|
| Baseline (pure keyword overlap) | 0.4000 | 0.5814 |
| Hybrid matcher | 0.4100 | 0.5984 |

The comparison script accepts a frozen JSONL benchmark with `--golden
<path>`. Its output is deterministic and reports macro-averaged metrics over
job or role-family queries.

## Week 5 evaluation gates

The offline and behavioral gates run entirely locally:

```powershell
python -m pytest -v
```

The suite includes the frozen `NDCG@10`/`Precision@5` golden benchmark,
monotonicity and invariance checks, four-fifths fairness validation,
prompt-injection guardrails, and FastAPI `TestClient` contract coverage.

## FastAPI service

Start the API:

```powershell
$env:PYTHONPATH = "src"
python -m uvicorn matcher.api.main:app --reload
```

Swagger UI is available at `http://127.0.0.1:8000/docs`.

Health check:

```powershell
curl.exe http://127.0.0.1:8000/healthz
```

Match example:

```powershell
$body = '{"candidate_resume":"BSCS grad skilled in Python, SQL, FastAPI, Git","candidate_years_exp":1.5,"job_title":"Junior AI Engineer","required_skills":["python","fastapi","sql","docker"],"preferred_skills":["pytest","redis"]}'
$payload = Join-Path $env:TEMP "resume-matcher-match.json"
Set-Content -LiteralPath $payload -Value $body -Encoding ascii -NoNewline
curl.exe -X POST "http://127.0.0.1:8000/api/v1/match" `
  -H "Content-Type: application/json" `
  --data-binary "@$payload"
Remove-Item -LiteralPath $payload
```

Example response:

```json
{
  "score": 55.0,
  "matched_required": ["fastapi", "python", "sql"],
  "missing_required": ["docker"],
  "model_version": "hybrid-v1.0",
  "latency_ms": 11.2,
  "request_id": "req_8f2a1c"
}
```

The ranker loads weights, the mandatory-cap threshold, and TF-IDF options from
[`config/weights.json`](config/weights.json). Match results include
`cap_applied` so callers can explain when the 55.0-point guardrail is active.

## Release v1.0.0

Version `v1.0.0` is the first complete release of the Resume Matcher AI service.
The release combines deterministic and optional hybrid ranking, strict API
validation, offline evaluation gates, fairness auditing, PII redaction, and
prompt-injection protection.

### Release artifacts

- [Changelog](CHANGELOG.md)
- [Model Card](MODEL_CARD.md)
- [Demo recording script](DEMO_SCRIPT.md)
- [Rollback and incident runbook](RUNBOOK.md)
- [CI workflow](.github/workflows/ci.yml)

### Release verification

The release commit must pass the complete suite from the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m pytest -v
```

The suite should report `103 passed` before tagging `v1.0.0`.

### Safety and intended use

Resume Matcher AI is a human-in-the-loop decision-support tool for synthetic
and offline evaluation. It must not automatically reject candidates or make
sole-source hiring decisions. Benchmark values derive from synthetic data and
do not establish real-world fairness or candidate-qualification accuracy.

### Demo

Add the completed 3–5 minute Loom, unlisted YouTube, or Drive link here before
publishing the GitHub Release.
