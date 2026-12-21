"""Exact, bounded skill-alias extraction backed by a JSON taxonomy."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TypedDict


DEFAULT_TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"
LEFT_BOUNDARY = r"(?<![A-Za-z0-9_+#])"
RIGHT_BOUNDARY = r"(?![A-Za-z0-9_+#])"
MAX_SKILL_TEXT_BYTES = 50 * 1024


@dataclass(frozen=True)
class SkillTaxonomyEntry:
    canonical: str
    aliases: tuple[str, ...]


class SkillExtractionResult(TypedDict):
    canonical_skills: list[str]
    matched_aliases: list[str]


@lru_cache(maxsize=1)
def load_taxonomy(path: str | Path = DEFAULT_TAXONOMY_PATH) -> dict[str, tuple[str, ...]]:
    """Load and validate the canonical skill-to-alias mapping."""
    taxonomy_path = Path(path)
    with taxonomy_path.open("r", encoding="utf-8") as taxonomy_file:
        raw = json.load(taxonomy_file)

    if not isinstance(raw, dict):
        raise ValueError("Taxonomy must be a JSON object")

    taxonomy: dict[str, tuple[str, ...]] = {}
    for canonical, aliases in raw.items():
        if not isinstance(canonical, str) or not isinstance(aliases, list):
            raise ValueError("Taxonomy entries must contain a string and a list")
        cleaned = tuple(
            alias.strip()
            for alias in aliases
            if isinstance(alias, str) and alias.strip()
        )
        if not cleaned:
            raise ValueError(f"Canonical skill '{canonical}' has no aliases")
        taxonomy[canonical.strip().lower()] = cleaned
    return taxonomy


def _alias_pattern(alias: str) -> re.Pattern[str]:
    return re.compile(
        LEFT_BOUNDARY + re.escape(alias) + RIGHT_BOUNDARY,
        flags=re.IGNORECASE,
    )


def extract_skills(text: str) -> SkillExtractionResult:
    """Extract unique canonical skills and raw, unique matched aliases."""
    if not isinstance(text, str) or not text:
        return {"canonical_skills": [], "matched_aliases": []}

    text_bytes = text.encode("utf-8")
    if len(text_bytes) > MAX_SKILL_TEXT_BYTES:
        text = text_bytes[:MAX_SKILL_TEXT_BYTES].decode("utf-8", errors="ignore")

    canonical_matches: set[str] = set()
    matched_aliases: dict[str, str] = {}

    for canonical, aliases in load_taxonomy().items():
        for alias in aliases:
            for match in _alias_pattern(alias).finditer(text):
                raw_alias = match.group(0)
                key = raw_alias.casefold()
                matched_aliases.setdefault(key, raw_alias)
                canonical_matches.add(canonical)

    return {
        "canonical_skills": sorted(canonical_matches),
        "matched_aliases": sorted(matched_aliases.values(), key=str.casefold),
    }