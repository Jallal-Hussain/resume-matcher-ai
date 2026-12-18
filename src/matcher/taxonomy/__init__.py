"""Taxonomy package."""

from .normalizer import (
    DEFAULT_TAXONOMY_PATH,
    SkillExtractionResult,
    SkillTaxonomyEntry,
    extract_skills,
    load_taxonomy,
)

__all__ = [
    "DEFAULT_TAXONOMY_PATH",
    "SkillExtractionResult",
    "SkillTaxonomyEntry",
    "extract_skills",
    "load_taxonomy",
]
