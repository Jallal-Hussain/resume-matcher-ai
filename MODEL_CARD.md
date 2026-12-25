# Model Card: Resume Matcher AI

## Model Details

- **Model name/version:** `hybrid-v1.0`
- **Architecture:** The matching assistant combines normalized exact-skill coverage,
  preferred-skill coverage, TF-IDF text similarity, and experience alignment.
  The scoring weights are loaded from `config/weights.json`; mandatory coverage
  below 50% activates a 55-point score cap. Normalization and safety handling use
  the repository taxonomy and guardrail module.
- **Training data provenance:** 100% synthetic. The benchmark, candidates,
  jobs, and outcomes are generated from the repository seed and synthetic JSONL
  files. No real candidate, employer, or protected-class data is used.
- **Evaluation date and command:** Release verification is measured against the
  frozen benchmark with `python scripts/compare_rankers.py` and the full suite
  with `python -m pytest -v` on 2026-12-25.
- **Artifacts:** [ranking implementation](src/matcher/ranking/hybrid_matcher.py),
  [weights](config/weights.json), [golden benchmark](data/evaluation/golden_relevance_v1.jsonl),
  and [fairness guardrail](src/matcher/safety/guardrails.py).

## Intended Use

**The Matching Assistant is a human-in-the-loop decision-support tool.** It
orders candidates or explains skill matches and skill gaps for recruiter review.
It may support recruiter discovery, candidate feedback, and structured
comparison. Final screening decisions remain with a trained human recruiter.

The result is advisory ranking, not a candidate qualification determination.
Recruiters must consider relevant human evidence and the job requirements before
making a decision.

**It must NEVER automatically reject a candidate without human recruiter
review.**

## Out-of-Scope Uses

- Automated hiring rejection, adverse-action decisions, or termination decisions.
- Sole-source ranking used to automatically shortlist or blacklist people.
- Employment eligibility decisions based on ethnicity, age, gender, disability,
  location, name, or other protected or proxy characteristics.
- Use outside employment matching, including high-impact credit, housing,
  immigration, insurance, or legal decisions.
- Use on real individuals without validation, privacy review, informed
  governance, and an accountable human approver.
- Use as a substitute for recruiter judgment, documented job criteria,
  accessibility accommodations, or legal/compliance review.

The ranker has no protected-class feature and does not use city or name fields
as model inputs. This is a necessary control, not evidence that all proxy or
distribution risk is absent.

## Offline Performance

| Metric / group | Measured result | Pass criterion |
|---|---:|---:|
| Hybrid `NDCG@10` | 1.0000 | >= 0.80 frozen-golden macro gate |
| Hybrid `Precision@5` | 0.8000 | >= 0.75 frozen-golden macro gate |
| Four-fifth impact ratio | 1.00 | >= 0.80 |

The primary values are the macro averages from the frozen golden benchmark
measured by `tests/test_eval_gate.py`. An additional script benchmark is
available through `python scripts/compare_rankers.py`; in the current
environment it reports 0.6101 `NDCG@10` and 0.4067 `Precision@5` over the
default synthetic application benchmark. The repository pytest gates enforce
`NDCG@10 >= 0.80` and `Precision@5 >= 0.75`. The table should be updated whenever
the benchmark or ranker changes.
The fairness ratio 1.00 is measured on the synthetic city cohort in
`tests/test_fairness_gate.py`, with a selection threshold of 75. It does not
represent a real-world demographic validation.

## Known Failure Slices

- **Sparse fresh-graduate resumes:** limited skills and experience text can
  reduce text and coverage signals, even when a candidate has relevant projects.
- **Niche or unlisted skills:** unknown tools are not matched until taxonomy
  coverage is updated, so relevant candidates may receive a lower score.
- **Alias and spelling drift:** normalization handles known aliases, but new
  abbreviations or informal names can be missed.
- **Resume length and template noise:** unusually sparse or highly heterogeneous
  text can distort TF-IDF similarity.
- **Mandatory-skill-heavy roles:** the 55-point cap is intentionally restrictive
  and can under-rank candidates who demonstrate adjacent competence.
- **Synthetic-only generalization:** performance on real, diverse resumes is
  unknown until representative, privacy-approved offline and shadow evaluations.

## Monitoring and Limits

The model must not be promoted from synthetic evaluation to production until
quality, fairness, security, privacy, and accessibility owners review it.
Any new taxonomy, weight, ranker, or benchmark change requires rerunning the
full pytest suite and refreshing this card.
