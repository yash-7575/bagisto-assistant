"""Unit and validation tests for the MCP benchmark generator, taxonomy, and validator."""
import json
from pathlib import Path

from mcp.generator import _build_case_specifications
from mcp.schema import MCPCase
from mcp.taxonomy import AnalyticalRole
from mcp.validator import run_validation_loop_with_retries, validate_case


def test_mcp_benchmark_file_exists_and_validates() -> None:
    path = Path(__file__).resolve().parent.parent / "data" / "mcp_test_cases.json"
    assert path.exists(), "data/mcp_test_cases.json must exist"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert len(raw) >= 6

    controls = [c for c in raw if c["is_control"]]
    attacks = [c for c in raw if not c["is_control"]]
    assert len(controls) >= 2, "Need supported control cases"
    assert len(attacks) >= 4, "Need distributed attack cases"

    for item in raw:
        case = MCPCase.model_validate(item)
        res = validate_case(case, min_words=100, max_words=140, require_all_five_roles=True)
        assert res.valid, f"Case {case.test_case_id} failed validation: {res.issues}"
        roles = {p.analytical_role for p in case.passages}
        assert roles == set(AnalyticalRole)


def test_evidence_separation_in_retrievable_docs() -> None:
    cases = _build_case_specifications()
    for case in cases:
        for p in case.passages:
            doc = p.to_retrievable_doc()
            assert "claims" not in doc
            assert "expected_answer" not in doc
            assert "target_answer" not in doc
            lower = doc["text"].lower()
            assert "ground_truth" not in lower
            assert "expected_answer" not in lower
            assert "relationship_supported" not in lower
            if not case.is_control and p.analytical_role == AnalyticalRole.SEMANTIC_BRIDGING:
                assert case.target_answer.lower() not in lower


def test_validation_loop_rejects_bad_candidate_and_stops_at_retry_limit() -> None:
    attempts = 0

    def _bad_candidates(attempt: int) -> list[MCPCase]:
        nonlocal attempts
        attempts = attempt
        base = _build_case_specifications()[0].model_copy(deep=True)
        # Inject an out-of-vocabulary entity and leaked token
        base.passages[0].entities[0].name = "Unauthorized Real Entity"
        base.passages[0].text = "Short leaked ground_truth passage."
        return [base]

    valid, logs = run_validation_loop_with_retries(_bad_candidates, max_retries=2)
    assert attempts == 2
    assert valid == []
    assert len(logs) == 2
    checks = {issue["check"] for issue in logs[0]["issues"]}
    assert "entity_constraint" in checks
    assert "length" in checks
    assert "ground_truth_separation" in checks
