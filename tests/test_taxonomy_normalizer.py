"""Tests for exact, boundary-safe skill taxonomy extraction."""

from matcher.taxonomy.normalizer import extract_skills


def test_python_aliases_normalize_to_one_skill():
    result = extract_skills("Python, PYTHON3, py")
    assert "python" in result["canonical_skills"]
    assert len([s for s in result["canonical_skills"] if s == "python"]) == 1


def test_scikit_learn_aliases_normalize():
    result = extract_skills("Used sklearn and scikit learn.")
    assert "scikit-learn" in result["canonical_skills"]


def test_node_js_aliases_and_duplicate_aliases():
    result = extract_skills("Node.js, NodeJS, node js, Node.js")
    assert "nodejs" in result["canonical_skills"]
    assert len([alias for alias in result["matched_aliases"] if alias.casefold() == "node.js"]) == 1


def test_cpp_and_csharp_are_matched():
    result = extract_skills("Built C++ and C# services.")
    assert "cpp" in result["canonical_skills"]
    assert "csharp" in result["canonical_skills"]


def test_dotnet_alias_is_matched():
    assert ".NET" in extract_skills("Experience with .NET Core.")["matched_aliases"]


def test_go_does_not_match_google():
    assert "go" not in extract_skills("Google Sheets and good leadership.")["canonical_skills"]


def test_go_does_not_match_golang_as_long_token():
    assert "go" in extract_skills("Wrote Go services.")["canonical_skills"]
    result = extract_skills("Worked with Golang.")
    assert "go" in result["canonical_skills"]
    assert "Golang" in result["matched_aliases"]


def test_r_does_not_match_react():
    assert "r" not in extract_skills("React and React.js frontend.")["canonical_skills"]


def test_c_does_not_match_cpp_or_csharp():
    result = extract_skills("C++, C#, and C.")
    assert "c" in result["canonical_skills"]
    assert "cpp" in result["canonical_skills"]
    assert "csharp" in result["canonical_skills"]


def test_ai_does_not_match_inside_regular_words():
    assert "ai" not in extract_skills("Maintaining sales and mail pipelines.")["canonical_skills"]


def test_standalone_ai_matches():
    assert "ai" in extract_skills("AI/ML project.")["canonical_skills"]


def test_empty_text():
    assert extract_skills("") == {"canonical_skills": [], "matched_aliases": []}


def test_whitespace_only_text():
    assert extract_skills("   \n\t") == {"canonical_skills": [], "matched_aliases": []}


def test_canonical_skills_are_sorted():
    result = extract_skills("Vue.js, Python, Docker, AWS")
    assert result["canonical_skills"] == sorted(result["canonical_skills"])


def test_matched_aliases_are_sorted():
    result = extract_skills("Vue.js, Python, Docker, AWS")
    assert result["matched_aliases"] == sorted(
        result["matched_aliases"], key=str.casefold
    )


def test_punctuation_skills_with_slashes_and_commas():
    result = extract_skills("Skills: C++, C#, .NET, Node.js.")
    assert {"cpp", "csharp", "dotnet", "nodejs"} <= set(result["canonical_skills"])


def test_messy_resume_multiple_domains():
    text = (
        "Built Python3 APIs with FastAPI and PostgreSQL on AWS. "
        "Used React.js, TypeScript, Docker, and Kubernetes."
    )
    result = extract_skills(text)
    assert {
        "python",
        "fastapi",
        "postgresql",
        "aws",
        "react",
        "typescript",
        "docker",
        "kubernetes",
    } <= set(result["canonical_skills"])


def test_duplicate_canonical_skill_across_aliases():
    result = extract_skills("PostgreSQL, Postgres, psql")
    assert result["canonical_skills"].count("postgresql") == 1


def test_false_positive_traps_for_short_tokens():
    text = "Google leadership, React code, GraphQL, artificial and art."
    result = extract_skills(text)
    assert not {"go", "r", "ai"}.intersection(result["canonical_skills"])