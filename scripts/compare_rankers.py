"""Offline baseline-versus-hybrid benchmark comparison."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from matcher.ranking.hybrid_matcher import HybridMatcher
from matcher.taxonomy.normalizer import extract_skills


def read_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def canonical_skills(values: Iterable[str] | None) -> set[str]:
    if not values:
        return set()
    return set(extract_skills(" ".join(str(value) for value in values))["canonical_skills"])


def baseline_score(candidate: dict, job: dict) -> float:
    candidate_skills = canonical_skills(
        [candidate.get("resume_text", ""), *(candidate.get("raw_skills") or [])]
    )
    required = canonical_skills(job.get("required_skills"))
    preferred = canonical_skills(job.get("preferred_skills"))
    required_hit = len(candidate_skills & required) / len(required) if required else 0.0
    preferred_hit = (
        len(candidate_skills & preferred) / len(preferred) if preferred else 0.0
    )
    return 100.0 * (0.70 * required_hit + 0.30 * preferred_hit)


def precision_at_k(relevances: list[int], k: int) -> float:
    if k == 0:
        return 0.0
    return sum(relevances[:k]) / k


def ndcg_at_k(relevances: list[int], k: int) -> float:
    ranked_gain = sum(
        (2 ** relevance - 1) / math.log2(index + 2)
        for index, relevance in enumerate(relevances[:k])
    )
    ideal = sorted(relevances, reverse=True)
    ideal_gain = sum(
        (2 ** relevance - 1) / math.log2(index + 2)
        for index, relevance in enumerate(ideal[:k])
    )
    return ranked_gain / ideal_gain if ideal_gain else 0.0


def evaluate_synthetic(data_dir: Path) -> dict[str, float]:
    candidates = read_jsonl(data_dir / "synthetic" / "candidates.jsonl")
    jobs = read_jsonl(data_dir / "synthetic" / "jobs.jsonl")
    outcomes = read_jsonl(data_dir / "synthetic" / "outcomes.jsonl")

    candidate_by_id = {candidate["candidate_id"]: candidate for candidate in candidates}
    job_by_id = {job["job_id"]: job for job in jobs}
    grouped = defaultdict(list)
    for outcome in outcomes:
        grouped[outcome["job_id"]].append(outcome)

    matcher = HybridMatcher()
    baseline_p5 = []
    hybrid_p5 = []
    baseline_ndcg10 = []
    hybrid_ndcg10 = []

    for job_id, application_outcomes in grouped.items():
        job = job_by_id[job_id]
        applied_candidates = [
            candidate_by_id[outcome["candidate_id"]]
            for outcome in application_outcomes
        ]
        relevance_by_candidate = {
            outcome["candidate_id"]: int(outcome["shortlisted"])
            for outcome in application_outcomes
        }

        baseline_ranked = sorted(
            applied_candidates,
            key=lambda candidate: (
                -baseline_score(candidate, job),
                candidate["candidate_id"],
            ),
        )
        hybrid_ranked = matcher.rank_candidates(applied_candidates, job)

        baseline_relevance = [
            relevance_by_candidate[candidate["candidate_id"]]
            for candidate in baseline_ranked
        ]
        hybrid_relevance = [
            relevance_by_candidate[candidate["candidate"]["candidate_id"]]
            for candidate in hybrid_ranked
        ]

        baseline_p5.append(precision_at_k(baseline_relevance, 5))
        hybrid_p5.append(precision_at_k(hybrid_relevance, 5))
        baseline_ndcg10.append(ndcg_at_k(baseline_relevance, 10))
        hybrid_ndcg10.append(ndcg_at_k(hybrid_relevance, 10))

    mean = lambda values: sum(values) / len(values) if values else 0.0
    return {
        "Precision@5": mean(baseline_p5),
        "NDCG@10": mean(baseline_ndcg10),
        "hybrid_Precision@5": mean(hybrid_p5),
        "hybrid_NDCG@10": mean(hybrid_ndcg10),
    }


def evaluate_golden(path: Path) -> dict[str, float]:
    records = read_jsonl(path)
    matcher = HybridMatcher()
    queries = defaultdict(list)

    for record in records:
        if "job" in record and "resume" in record:
            query_id = str(record.get("role_family", record.get("pair_id", "golden")))
            queries[query_id].append({
                "candidate": record["resume"],
                "job": record["job"],
                "relevance": int(record.get("label", record.get("relevance", 0))),
            })
        elif "job_id" in record and "candidate_id" in record:
            query_id = str(record["job_id"])
            queries[query_id].append({
                "candidate": record,
                "job": record,
                "relevance": int(record.get("label", record.get("shortlisted", 0))),
            })
        else:
            raise ValueError(
                "Golden records must contain job/resume/label or job_id/candidate_id/label fields"
            )

    baseline_p5 = []
    hybrid_p5 = []
    baseline_ndcg10 = []
    hybrid_ndcg10 = []
    for pairs in queries.values():
        job = pairs[0]["job"]
        candidates = [pair["candidate"] for pair in pairs]
        relevance_by_index = [
            pair["relevance"]
            for pair in pairs
        ]
        baseline_ranked = sorted(
            range(len(candidates)),
            key=lambda index: (
                -baseline_score(candidates[index], job),
                index,
            ),
        )
        hybrid_ranked = sorted(
            range(len(candidates)),
            key=lambda index: (
                -matcher.match(candidates[index], job)["score"],
                index,
            ),
        )
        baseline_relevance = [relevance_by_index[index] for index in baseline_ranked]
        hybrid_relevance = [relevance_by_index[index] for index in hybrid_ranked]
        baseline_p5.append(precision_at_k(baseline_relevance, 5))
        hybrid_p5.append(precision_at_k(hybrid_relevance, 5))
        baseline_ndcg10.append(ndcg_at_k(baseline_relevance, 10))
        hybrid_ndcg10.append(ndcg_at_k(hybrid_relevance, 10))

    mean = lambda values: sum(values) / len(values) if values else 0.0
    return {
        "Precision@5": mean(baseline_p5),
        "NDCG@10": mean(baseline_ndcg10),
        "hybrid_Precision@5": mean(hybrid_p5),
        "hybrid_NDCG@10": mean(hybrid_ndcg10),
    }


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--golden",
        type=Path,
        default=None,
        help="Optional frozen golden JSONL benchmark",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=repo_root / "data",
    )
    args = parser.parse_args()

    metrics = (
        evaluate_golden(args.golden)
        if args.golden
        else evaluate_synthetic(args.data_dir)
    )
    print("| Ranker | Precision@5 | NDCG@10 |")
    print("|---|---:|---:|")
    print(
        f"| Baseline (pure keyword overlap) | "
        f"{metrics['Precision@5']:.4f} | {metrics['NDCG@10']:.4f} |"
    )
    print(
        f"| Hybrid matcher | "
        f"{metrics['hybrid_Precision@5']:.4f} | "
        f"{metrics['hybrid_NDCG@10']:.4f} |"
    )


if __name__ == "__main__":
    main()
