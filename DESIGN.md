# Design the Matching Pipeline & Skill List

## 1. Two-Stage Architecture Clarity

**Request flow.** A matching request contains a candidate resume and, when ranking a
single vacancy, a job ID. The API normalizes both documents into canonical skills,
relevant experience, and an industry-independent text profile. Indexing is offline:
an inverted index maps each canonical skill to candidate/job IDs, while a vector
index supplies semantic recall for paraphrases. The system serves 50,000 candidates
against 5,000 active jobs.

**Stage 1 — fast recall (p95 <25 ms).** For a candidate, Stage 1 retrieves at most
100 relevant jobs; for an employer review, the same flow retrieves at most 100
candidate profiles for a job. Boolean inverted-index union/intersection rules find
exact or alias-matched skills, and ANN vector search finds semantically similar jobs
or resumes. Recall candidates are deduplicated and scored only by lightweight
pre-rank signals (skill overlap, title similarity, and experience fit). The top 100
advance to Stage 2. The two indexes are cached in memory, and shard/filtering is
used to keep recall independent of corpus growth.

**Stage 2 — explainable re-ranking (p95 <125 ms).** Stage 2 reloads only the 100
candidate records and computes calibrated sub-scores: mandatory skill coverage
(55%), preferred skill coverage (15%), experience/level fit (15%), role/text
similarity (10%), and role-specific evidence (5%). It does not use city, gender,
age, university name, or other protected or proxy attributes. The final score is
an integer in `0..100`.

If a candidate lacks at least 50% of mandatory skills, the result is capped at 49.
The remaining formula is `penalized_score = 49` or `rounded(weighted_score)`,
whichever is lower. Missing and matched skills are returned explicitly; an optional
top result can include short evidence spans from the resume, but not hidden model
features.

**Latency and scale.** The API target is p95 end-to-end latency below 150 ms:
normalization <20 ms, Stage 1 <25 ms, Stage 2 <125 ms, and JSON serialization below
5 ms. The deployment precomputes normalized candidates and embeddings, and can scale
read replicas horizontally. Batch indexing refreshes nightly; newly posted jobs are
indexed within five minutes.

## 2. Explainability & Skill Taxonomy Rigor

**Canonical taxonomy.** Every extracted alias is lowercased and matched through a
versioned taxonomy table. At least these mappings are required:

| Canonical skill | Accepted aliases |
|---|---|
| `vue` | `Vue3`, `Vue.js`, `VueJS` |
| `scikit-learn` | `sklearn`, `scikit learn`, `sci-kit learn` |
| `postgresql` | `Postgres`, `PostgreSQL`, `psql` |
| `javascript` | `JS`, `ECMAScript`, `JavaScript ES6` |
| `amazon-web-services` | `AWS`, `Amazon Web Services` |
| `node.js` | `Node`, `NodeJS`, `Node.js` |
| `continuous-integration` | `CI`, `continuous integration`, `CI/CD` |
| `natural-language-processing` | `NLP`, `natural language processing` |
| `c-plus-plus` | `C++`, `Cpp`, `cpp` |
| `microsoft-excel` | `Excel`, `MS Excel`, `Microsoft Excel` |

The taxonomy stores canonical IDs, aliases, parent categories, and a
`taxonomy_version`. Extraction runs exact alias matching first, then bounded
embeddings for unknown phrases, with low-confidence extractions marked for
verification. A canonical skill that is absent from a document is not inferred
from an unrelated parent skill.

**Mandatory versus preferred.** Jobs mark skills explicitly as `required` or
`preferred`; the API does not infer the label. Required skills contribute up to
55 points according to weighted coverage. Preferred skills contribute up to 15
points. For example, if all 4 required skills match, `required = 55`; 2 matches
produce `27.5` and missing 2 triggers no automatic hard cap because 50% is still
present. Missing 50% or more (at least 50%) activates the 49-point cap. Preferred
skills improve ranking only after mandatory and experience requirements are
considered, and missing preferred skills are never added to `missing_required`.

**Explainable API contract.** The Week 3 FastAPI endpoint
`POST /v1/match/candidate-job` returns this exact top-level JSON shape:

```json
{
  "score": 82,
  "matched_required": ["python", "sql", "postgresql"],
  "missing_required": ["docker"],
  "score_breakdown": {
    "required_skills": 55,
    "preferred_skills": 12,
    "experience_fit": 10,
    "text_similarity": 5
  },
  "model_version": "resume-matcher-ranker-v1.0",
  "upskilling_tip": "Add a Docker project demonstrating containerized deployment."
}
```

`matched_required` and `missing_required` contain canonical skill IDs. Numeric
breakdown values sum to no more than 100, with each value also rounded consistently
to two decimal places or represented as an integer. The tip is derived from the
highest-impact missing skill; it is omitted as an empty string only when no
required skill is missing. The response never exposes protected attributes or raw
model weights.

## 3. Leakage & Fairness Prevention Design

**Chronological split.** Historical applications are split by application time:
January-April for training, May for validation, and June for testing. Random
splitting is prohibited because it places future outcomes and identical employers,
job postings, or near-duplicate resumes into multiple partitions. Chronological
separation measures forward generalization and prevents a model from learning
leakage from later hiring decisions. Candidate-ID, resume-ID, job-ID, employer-ID,
and outcome timestamps are checked for cross-split duplication. Retraining moves
the windows forward (new month train; final month test) while preserving at least
one month of validation.

**Protected attributes and proxies.** City, postal code, neighborhood, age or
graduation year, gender, marital status, photo, name, nationality, language
accent, university name, and sponsor/salary-history fields are excluded from model
features and ranking text. Features must pass a source allowlist and a proxy audit;
city and university embeddings are rejected even if names are not directly listed.
Only business-necessary attributes such as demonstrated skills and relevant years
of experience enter the score.

**Fairness controls.** We report recall and false-shortlist rates by coarse
candidate group where lawful and with privacy approval, but not for decisions made
from protected attributes. Disparate errors trigger threshold or label-policy
review rather than tuning the model to protected labels. Human recruiters retain
override authority, and every match stores audit fields including `job_id`,
`candidate_id`, taxonomy version, model version, and timestamp.

## 4. Operational SLO & Failure Modes

**SLO.** The production target is p95 latency below 150 ms and p99 below 300 ms.
Availability is 99.9% for matching reads. Stage-1 and Stage-2 work runs under
independent circuit breakers, and both timeout and malformed records are measured.

**Deterministic fallback.** If the embedding model fails to load or times out,
the service disables ANN recall and uses the skill inverted index plus exact title
and normalized text matching. If ML ranker weights fail, become corrupt, or exceed
validation thresholds, Stage 2 uses deterministic weighted rules:
55 mandatory skill coverage, 15 preferred skill coverage, 15 experience fit,
10 role/text overlap, and 5 explicit role evidence. Missing at least 50% of
mandatory skills always activates the 49-point cap, including under fallback.

If the LLM is unavailable, `upskilling_tip` uses the deterministic first missing
mandatory skill with a fixed template, for example
`"Add hands-on experience with <skill> to a project or portfolio."`. The API always
returns a 0–100 score, no error-shaped score, and a degraded-mode indicator in
service logs, not in the public response contract.
