"""Normalizer boundary and safety tests."""

from matcher.taxonomy.normalizer import MAX_SKILL_TEXT_BYTES, extract_skills


def test_go_does_not_match_google():
    assert "go" not in extract_skills("Google announced a good result.")["canonical_skills"]


def test_cplusplus_aliases_are_distinct_from_c_and_csharp():
    result = extract_skills("C++, C#, C")
    assert {"cpp", "csharp", "c"} <= set(result["canonical_skills"])
    assert "go" not in result["canonical_skills"]


def test_node_js_aliases_deduplicate_canonical_skill():
    result = extract_skills("Node.js NodeJS node js")
    assert result["canonical_skills"].count("nodejs") == 1


def test_python_aliases_deduplicate():
    result = extract_skills("Python Python3 py")
    assert result["canonical_skills"].count("python") == 1


def test_ai_does_not_match_inside_regular_words():
    assert "ai" not in extract_skills("Maintaining sales and mail pipelines.")["canonical_skills"]


def test_standalone_r_does_not_match_react():
    assert "r" not in extract_skills("React and React.js frontend.")["canonical_skills"]


def test_duplicate_aliases_are_removed():
    result = extract_skills("PostgreSQL, Postgres, psql")
    assert result["canonical_skills"].count("postgresql") == 1


def test_empty_input_is_safe():
    assert extract_skills("") == {"canonical_skills": [], "matched_aliases": []}


def test_output_lists_are_sorted():
    result = extract_skills("Vue.js, Python, Docker, AWS")
    assert result["canonical_skills"] == sorted(result["canonical_skills"])
    assert result["matched_aliases"] == sorted(result["matched_aliases"], key=str.casefold)


def test_overlong_text_is_bounded_at_50kb():
    text = ("Python " * 8000) + "Docker"
    assert len(text.encode("utf-8")) > MAX_SKILL_TEXT_BYTES
    result = extract_skills(text)
    assert "python" in result["canonical_skills"]
