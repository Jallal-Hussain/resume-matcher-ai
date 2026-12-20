# Week 4 Task 3: Latency and LLM Cost Brief

## 1. Measured Local Latency

The benchmark used the repository's `POST /api/v1/match` endpoint and the
sample payload documented in `README.md`. It sent 100 sequential requests to
a local Uvicorn server on `127.0.0.1:8000`. Percentiles are the nearest-rank
value from the 100 samples.

| Timing source | p50 | p95 | p99 |
|---|---:|---:|---:|
| HTTP wall-clock time | 24.10 ms | 32.77 ms | 33.18 ms |
| Endpoint `latency_ms` field | 3.29 ms | 4.23 ms | 4.74 ms |

The wall-clock p95 is approximately 28.54 ms slower than the endpoint p95
(32.77 ms - 4.23 ms). This is consistent with local HTTP/client serialization,
loopback network overhead, and request setup outside the timed endpoint code.
The endpoint's 3.29 ms median and 4.23 ms p95 confirm that the CPU hybrid
matcher is fast enough for a list/search use case.

The benchmark script is reproducible with:

```powershell
$env:PYTHONPATH = "src"
python -m uvicorn matcher.api.main:app --host 127.0.0.1 --port 8000
```

Then run the `100` request loop with wall-clock timing and the response
`latency_ms` field. Local bottlenecks observed or identified as candidates are
HTTP/loopback overhead for total latency and safety validation, skill
normalization, and hybrid score calculation for endpoint processing.

## 2. Monthly Before/After Cost

Assumptions:

- 100,000 candidate match page views per month
- 20 matching jobs shown per view
- 2 job detail clicks per view
- 900 input tokens per LLM call
- 250 output tokens per LLM call
- Input price: `$0.15 / 1M tokens`
- Output price: `$0.60 / 1M tokens`

### Per-call token cost

```text
Input cost  = 900 / 1,000,000 * $0.15 = $0.000135
Output cost = 250 / 1,000,000 * $0.60 = $0.000150
Total       = $0.000285 per call
```

### (A) Naive eager LLM

The eager architecture calls the LLM for all 20 jobs on every page view:

```text
100,000 visits * 20 jobs = 2,000,000 calls/month
2,000,000 * $0.000285 = $570.00/month
```

### (B) Tiered lazy LLM with SHA-256 cache

The lazy architecture calls the LLM only after one of the 2 clicked job
details is opened:

```text
100,000 visits * 2 clicks = 200,000 detail-click opportunities/month
Cache hit rate = 45%
Cache miss rate = 55%
200,000 * 55% = 110,000 actual LLM calls/month
110,000 * $0.000285 = $31.35/month
```

| Architecture | LLM calls/month | Monthly USD |
|---|---:|---:|
| Naive eager: 20 jobs per search | 2,000,000 | $570.00 |
| Tiered lazy: 2 clicked jobs, 45% cache hit | 110,000 | $31.35 |

```text
Monthly savings = $570.00 - $31.35 = $538.65
Percentage reduction = $538.65 / $570.00 * 100 = 94.5%
```

The resulting cost is approximately 94.5% lower than the eager approach.

## 3. Cache Key and Invalidation Rules

### Cache key design

Build the normalized key from canonical candidate skills, the job identifier,
and the complete model/prompt version:

```text
SHA-256(normalized_skills + "\n" + job_id + "\n" + model_version)
```

Recommended normalization:

1. Use the existing canonical skill extraction/normalization behavior.
2. Trim whitespace and lowercase skill names.
3. Sort and deduplicate skills before serialization.
4. Use a stable delimiter and encoding, for example UTF-8 JSON or newline
   separated fields.
5. Include `job_id`, the matching job revision/hash, and `model_version`.
6. Include the LLM prompt-template version in the version component.
7. Prefix the physical cache namespace with tenant or account scope.

The full key must be derived only from canonical, non-sensitive matching
inputs and public job identifiers. The cache may store only the approved
career-tip response, never the original resume or raw candidate text.

### Privacy and safety rules

- Never put names, resumes, emails, user IDs, authorization data, or free-text
  PII into the cache key or cached value.
- Do not share cached personalized career advice across users or tenants.
- Use a private per-tenant/per-user cache namespace for candidate-specific
  results. If the response is truly public and not personalized, a shared
  cache may be used only after security review.
- Enforce the same authentication and authorization checks on cache hits and
  cache misses.
- Enforce application safety/guardrail policies before returning cached data.
- Use TTL-based expiration as a maximum lifetime; it is not a substitute for
  explicit invalidation.

### Required invalidation triggers

Invalidate matching cache entries when any of the following changes:

- LLM model, provider, parameters, prompt template, or model version
- Skill normalizer, ontology, hybrid ranking model, or scoring weights
- Safety policy or guardrail implementation
- Job title, requirements, preferred skills, description, or job revision
- Tenant authorization or privacy rules
- Cached response TTL expires
- Candidate requests deletion or correction of their data
- A corrupted, rejected, or unsafe cached response is detected

If job content changes, prefer `job_id + job_revision_hash` in the key and
delete old entries when the revision is retired. This prevents stale advice
without relying only on TTL expiration.
