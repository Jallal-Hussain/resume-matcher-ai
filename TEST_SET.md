# Create a Test Set for Measuring Match Quality

## 1. Graded Relevance Rubric Clarity

Rate one resume against one job only. Read the resume evidence and use the
job's required skills, role family, and seniority as the decision basis.
Labels describe suitability for the role, not resume formatting or writing
quality.

| Label | Meaning | Boundary rule | Concrete examples |
|---|---|---|---|
| **3 - Ideal / ready-to-shortlist** | Substantially satisfies the role and is immediately credible. | Covers at least 80% of the role's required skills; covers all core, non-negotiable skills; and has work or project evidence. Seniority is within one level. | For a Junior Python/FastAPI role: Python, FastAPI, SQL, and Pytest, plus a deployed REST API project. Backend equivalent: Java/Spring plus PostgreSQL and Docker for a Java Backend role. |
| **2 - Strong / easy ramp-up** | Strong transfer to the role, with limited but solvable gaps. | Covers 60-79% of required skills or all core skills; at least one concrete related project or role; no missing core stack. The likely retraining path is a few months or less. | Python and SQL, with Flask/Django instead of FastAPI, for the Junior Python/FastAPI role. React and TypeScript with some Node.js for a Frontend role requiring React/Node. |
| **1 - Adjacent / stretch** | Some transferable evidence, but material role gaps. | Shares the role family or relevant fundamentals, but covers fewer than 60% of required skills or has no evidence in at least one core skill. Placement would require substantial on-the-job or learning time. | Python data analysis with Pandas/NumPy, but no backend or API experience for the Python/FastAPI role. HTML/CSS with no JavaScript framework for a React role. |
| **0 - Hard negative / mismatch** | Fundamentally unsuitable under the stated role requirements. | Wrong core stack or role family, a major seniority gap, or less than 60% overlap where the overlap is only title or domain language. Generic skill mentions without project/role evidence do not count. | A Backend Engineer resume using Java/Spring/Oracle for a Python/FastAPI role. A five-year ML lead for a Junior Frontend role, or a Java-only candidate for a React role. |

**Applied boundary rules**

- Job-title and role-family similarity alone never exceeds label 1.
- A named skill in an education or interests section is not experience
  evidence. Count a skill as demonstrated only in experience, projects,
  coursework with implementation, or a deployable artifact.
- Missing seniority alone reduces a strong skill match by at most one level:
  a skill-perfect candidate at senior level for a junior role can be label 2
  rather than 3, while a hard two-level mismatch may be label 0.
- A project must demonstrate an alternative stack before a missing primary
  framework is treated as an easy ramp-up. State that the 60-79% range is
  based on required skills, not optional skills.
- For every pair, labelers record a one-sentence evidence rationale listing
  matched core skills and the principal gap.

**Calibration and agreement**

- Two trained reviewers independently label a 20-pair calibration subset
  (five from each role family).
- They resolve disagreements and publish a reconciliation log. The target is
  exact agreement of at least 85%, plus a second independent pass on 20% of
  the full set.
- Use the majority or adjudicated label only after reconciliation. Never
  change or add final labels after freezing the benchmark.

## 2. Hard-Negative & Slice Coverage

### Dataset size and composition

Create 120 synthetic resume-job pairs: 30 AI/ML, 30 Backend, 30 Frontend, and
30 Data. Each pair is a JSON object with `pair_id`, `role_family`, `job`,
`resume`, `seniority`, `resume_length`, `label`, `evidence_rationale`,
`is_hard_negative`, and `dataset_split`.

The 120 pairs are divided across relevance levels so relevance does not merely
encode title matching:

| Label | Target pairs | Target share |
|---|---:|---:|
| 3 | 30 | 25% |
| 2 | 30 | 25% |
| 1 | 30 | 25% |
| 0 | 30 | 25% |

Each role family contains at least 7 label 0/1 mismatches and at least 7 label
2/3 suitable matches. The benchmark contains at least 24 hard negatives
(20%). Hard negatives intentionally share an attractive title or role family
but mismatch the core stack or seniority.

**Required composition examples**

- **AI/ML:** PyTorch or TensorFlow vs. Spark/Pandas-only data roles; at least
  six Java, SQL, or general software candidates with ML in the title but no
  model implementation.
- **Backend:** Python/FastAPI vs. Java/Spring/Oracle, Node.js-only candidates
  for Python roles, and senior platform engineers for junior API vacancies.
- **Frontend:** React/TypeScript vs. Angular, Vue, or WordPress-only candidates;
  senior full-stack engineers for junior UI roles and sparse React fresher
  resumes.
- **Data:** Python/Pandas/SQL vs. Excel/reporting-only or R/BI-only candidates;
  title-similar business analyst, data engineer, and ML candidates with
  unrelated stacks.

**Sparse fresh-grad and seniority slices**

- Include at least 30 fresh-graduate or junior profiles: 15-20 sparse
  resumes with only two to five skills and one small project or internship,
  evenly distributed across all four role families.
- Include at least 24 experienced profiles (four-plus years) and at least 15
  seniority-mismatch pairs such as a senior lead for a junior vacancy.
- Experienced profiles must not dominate or dilute label 0 and label 1 counts.
- For pair length, classify a resume as short at 300 words or fewer and long at
  more than 300 words. Include both lengths in every role family and label.

### Evaluation slices

Report aggregate metrics for the full 120-pair set, then separately report:

1. `fresh_grad_vs_experienced`
2. `short_vs_long_resume`
3. `ai_ml`, `backend`, `frontend`, and `data`
4. `hard_negative` vs. `non_hard_negative`
5. `seniority_match` vs. `seniority_mismatch`
6. Label-stratum slices for `0`, `1`, `2`, and `3`

Primary metrics are NDCG@10 and MAP, with Recall@10 and weighted/ordered
pairwise accuracy reported as supporting metrics. For ranked-list evaluation,
labels are used as graded gains; the ranker must not receive labels, rationale
text, or slice metadata as features.

## 3. Governance & Anti-Leakage Versioning

### Freeze and checksum

Store the benchmark in `data/evaluation/golden_relevance_v1.jsonl` with UTF-8
encoding and Unix newline separators. Each record is one JSON object on one
line. No blank lines are permitted. Store `data/evaluation/golden_relevance_v1.sha256`
with the checksum first and the file name second, for example:

```text
<64-character SHA-256>  golden_relevance_v1.jsonl
```

Freeze order by `pair_id`, sort JSON object keys before serialization or keep
the serializer deterministic, and verify the manifest before every experiment:

```powershell
$hash = (Get-FileHash .\data\evaluation\golden_relevance_v1.jsonl -Algorithm SHA256).Hash.ToLower()
Write-Output "$hash  golden_relevance_v1.jsonl"
Get-Content .\data\evaluation\golden_relevance_v1.sha256
```

The benchmark version, schema version, file SHA-256, creation date, label
rubric version, reviewer IDs or pseudonyms, and reconciliation method are
recorded in `data/evaluation/golden_relevance_v1.manifest.json`.

### Leakage prevention

- The golden set is never used for ranker training, embedding fine-tuning,
  taxonomy tuning, prompt optimization, or threshold selection.
- A separate 70-pair synthetic tuning set may be used during development.
  It has no overlapping resume templates, job templates, pair IDs, or
  near-duplicate text with the golden set.
- Synthetic source scripts and generated candidates/jobs/outcomes in
  `data/synthetic/` are excluded from final holdout generation.
- The test set is split once into development and final holdout partitions
  only after pair construction; 70-80 pairs are used for validation during
  development and 40-50 pairs for the final holdout. The holdout label file
  and expected NDCG/MAP targets remain unopenable by the ranker team until
  implementation freeze.
- Random splitting is not used. Stratify by role family, seniority, resume
  length, label, and hard-negative status while keeping each pair in exactly
  one partition.
- Do not tune hyperparameters from a holdout slice. Any tuning change requires
  rerunning a logged, immutable development set and final holdout test only
  once for release verification.
- The golden file and manifest are read-only in the release repository. A
  change to any pair, label, rationale, or serialization creates a new version
  (for example, `v2`) and a new SHA-256. Do not silently edit `v1`.

### Reproducibility record

Every reported run records: ranker/model version, taxonomy version,
embedding model identifier, query/prompt hash, run timestamp, split hash,
development set hash, golden-set hash, and container or package versions.
The release report compares each ranker only against the same frozen golden
file and reports exact pass/fail for all slices.
