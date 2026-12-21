"""Offline ranking metric behavioral gate."""

import json
import math
from collections import defaultdict
from pathlib import Path

from matcher.ranking.hybrid_matcher import HybridMatcher


GOLDEN_PATH = Path(__file__).resolve().parents[1] / "data" / "evaluation" / "golden_relevance_v1.jsonl"


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def ndcg_at_k(relevances: list[int], k: int) -> float:
    dcg = sum(
        (2 ** relevance - 1) / math.log2(rank + 1)
        for rank, relevance in enumerate(relevances[:k], start=1)
    )
    ideal = sorted(relevances, reverse=True)
    idcg = sum(
        (2 ** relevance - 1) / math.log2(rank + 1)
        for rank, relevance in enumerate(ideal[:k], start=1)
    )
    return dcg / idcg if idcg else 0.0


def precision_at_k(relevances: list[int], k: int) -> float:
    relevant = sum(relevance >= 1 for relevance in relevances[:k])
    return relevant / k


def test_golden_benchmark_file_exists_and_is_populated():
    records = read_jsonl(GOLDEN_PATH)
    assert len(records) >= 20
    assert set(record["label"] for record in records) == {0, 1, 2, 3}


def test_hybrid_ndcg_at_10_meets_gate():
    grouped = defaultdict(list)
    for record in read_jsonl(GOLDEN_PATH):
        grouped[record["role_family"]].append(record)

    matcher = HybridMatcher()
    scores = []
    for records in grouped.values():
        job = records[0]["job"]
        ranked = sorted(
            records,
            key=lambda record: -matcher.match(record["resume"], job)["score"],
        )
        scores.append(ndcg_at_k([record["label"] for record in ranked], 10))
    assert sum(scores) / len(scores) >= 0.80


def test_hybrid_precision_at_5_meets_gate():
    grouped = defaultdict(list)
    for record in read_jsonl(GOLDEN_PATH):
        grouped[record["role_family"]].append(record)

    matcher = HybridMatcher()
    scores = []
    for records in grouped.values():
        job = records[0]["job"]
        ranked = sorted(
            records,
            key=lambda record: -matcher.match(record["resume"], job)["score"],
        )
        scores.append(precision_at_k([record["label"] for record in ranked], 5))
    assert sum(scores) / len(scores) >= 0.75
