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

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run tests:

   ```bash
   pytest
   ```

## Optional: generate synthetic JSONL

```bash
# Windows PowerShell
$env:PYTHONPATH = "src"; python -m matcher.data_gen

# macOS / Linux
PYTHONPATH=src python -m matcher.data_gen
```

Writes `candidates.jsonl`, `jobs.jsonl`, and `outcomes.jsonl` under `data/synthetic/`.
