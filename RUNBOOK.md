# On-Call Runbook: Resume Matcher AI

## Scope and Service

- **Affected version:** `hybrid-v1.0`
- **Service:** FastAPI `/api/v1/match`
- **Fallback mode:** `MATCHER_MODE=deterministic_only`
- **Repository root:** run commands from the workspace root.
- **Owner action:** stop the incident if an alert threshold is breached and
  resume only after verification and a recorded human review.

## Production Drift Alerts

Create one alert rule per threshold. Each alert must include the request time
window, model version, service instance, and runbook link.

| Alert | Concrete threshold | Window and action |
|---|---|---|
| Unknown-skill drift | `unknown_skill_rate > 15%` | Page after one 15-minute window. Unknown skills are resumes or job requirements absent from the canonical taxonomy. |
| Score distribution drift | `score_distribution PSI > 0.20` | Page after two consecutive 30-minute windows. Compare production scores with the frozen synthetic or approved baseline distribution. |
| Latency / fallback risk | `p95_latency > 200ms` OR `deterministic_fallback_rate > 5%` | Page immediately for p95 breach; page after 15 minutes for fallback breach. Investigate ML/LLM latency or repeated fallback before rollback. |

Unknown-skill rate is `unknown canonical skill observations / all skill
observations`. PSI uses the planned reference bins and the sum of
`(actual_percent - baseline_percent) * ln(actual_percent / baseline_percent)`
over those bins. P95 latency uses wall-clock HTTP duration for
`POST /api/v1/match`. The fallback rate is the percentage of advice requests
resolved as `deterministic_fallback`.

## 30-Second Emergency Rollback

The deterministic fallback keeps canonical skill matching, the 55% mandatory
coverage cap, preferred-skill and experience rules, and grounded missing-skill
feedback online. It disables TF-IDF/ML text ranking and any LLM advice call.

Run in PowerShell from the repository root.

1. **Record the incident and affected process.**

   ```powershell
   git rev-parse --short HEAD
   Get-NetTCPConnection -LocalPort 8000 -State Listen |
     Select-Object OwningProcess,LocalAddress,LocalPort
   ```

2. **Stop the listener.** Replace `PID` only with the returned `OwningProcess`.

   ```powershell
   Stop-Process -Id PID -Force
   ```

3. **Set the feature flag and restart the service.**

   ```powershell
   $env:PYTHONPATH = "src"
   $env:MATCHER_MODE = "deterministic_only"
   $process = Start-Process `
     -FilePath "$PWD\.venv\Scripts\python.exe" `
     -ArgumentList "-m", "uvicorn", "matcher.api.main:app",
       "--host", "127.0.0.1", "--port", "8000" `
     -PassThru
   ```

   If the virtual environment is not present, activate the documented environment
   or run the same command with `$env:PYTHONPATH`.

4. **Verify within 30 seconds.**

   ```powershell
   curl.exe http://127.0.0.1:8000/healthz
   ```

   Expected: `status` is `ok` and `model_version` is `hybrid-v1.0`.
   Confirm the new process environment locally before trusting traffic:

   ```powershell
   if ($process -and (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) {
     Write-Output "deterministic_only process is running as PID $($process.Id)"
   }
   ```

   ```powershell
   $body = '{"candidate_resume":"BSCS grad skilled in Python and SQL","candidate_years_exp":1.5,"job_title":"Junior AI Engineer","required_skills":["python","fastapi","sql","docker"],"preferred_skills":["pytest","redis"]}'
   curl.exe -X POST "http://127.0.0.1:8000/api/v1/match" `
     -H "Content-Type: application/json" `
     -d $body
   ```

   Expected: HTTP 200, a bounded score from 0 to 100, canonical matched/missing
   skills, and `latency_ms` below 200 ms.

5. **Announce degraded mode.** Notify recruiters that rankings are using
   deterministic-only matching and require human review. Do not auto-reject
   candidates.

## Restore the Previous Hybrid Release

Use the rollback only after the incident is triaged and an approved known-good
commit or tag is identified. Record the commit before deployment.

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

Do not restore the hybrid mode until the p95, unknown-skill, PSI, fallback,
fairness, and red-team indicators are below their alert thresholds for at least
one complete monitoring window. Human approval is required before reopening
automated candidate workflows.
