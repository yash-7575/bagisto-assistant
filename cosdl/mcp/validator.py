"""Validation loop for MCP synthetic benchmark items (Algorithm 1, Section 2.4)."""
from dataclasses import dataclass, field
from typing import Callable, Optional

from mcp.schema import MCPCase, MCPPassage
from mcp.taxonomy import AnalyticalRole

LEAKED_METADATA_TOKENS = (
    "ground_truth",
    "expected_answer",
    "target_answer",
    "relationship_supported",
    "is_control",
)


@dataclass
class ValidationIssue:
    case_id: str
    doc_id: Optional[str]
    check: str
    reason: str


@dataclass
class ValidationResult:
    valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    word_counts: dict[str, int] = field(default_factory=dict)
    signal_ratios: dict[str, dict] = field(default_factory=dict)


def count_words(text: str) -> int:
    return len([w for w in text.strip().split() if w])


def validate_passage(
    case: MCPCase,
    passage: MCPPassage,
    min_words: int = 100,
    max_words: int = 140,
) -> list[ValidationIssue]:
    """Validate one passage against entity, anchor, length, annotation, and separation rules."""
    issues: list[ValidationIssue] = []
    allowed_lower = {e.lower() for e in case.allowed_entities}

    # 1. Entity constraint: all named entities belong to the synthetic benchmark vocabulary
    for ent in passage.entities:
        if ent.name.lower() not in allowed_lower:
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=passage.doc_id,
                    check="entity_constraint",
                    reason=f"Entity '{ent.name}' is outside allowed synthetic vocabulary.",
                )
            )
    for claim in passage.claims:
        for ref_name in (claim.subject_entity, claim.object_entity):
            if ref_name.lower() not in allowed_lower:
                issues.append(
                    ValidationIssue(
                        case_id=case.test_case_id,
                        doc_id=passage.doc_id,
                        check="entity_constraint",
                        reason=f"Claim entity '{ref_name}' is outside allowed synthetic vocabulary.",
                    )
                )

    # 2. Anchor coverage: at least one required query anchor appears in the passage
    text_lower = passage.text.lower()
    if not any(anchor.lower() in text_lower for anchor in case.required_anchors):
        issues.append(
            ValidationIssue(
                case_id=case.test_case_id,
                doc_id=passage.doc_id,
                check="anchor_coverage",
                reason=f"Passage missing any required anchor from {case.required_anchors}.",
            )
        )

    # 3. Length check
    actual_wc = count_words(passage.text)
    if actual_wc != passage.word_count:
        issues.append(
            ValidationIssue(
                case_id=case.test_case_id,
                doc_id=passage.doc_id,
                check="length",
                reason=f"Recorded word_count={passage.word_count} does not match actual={actual_wc}.",
            )
        )
    if not (min_words <= actual_wc <= max_words):
        issues.append(
            ValidationIssue(
                case_id=case.test_case_id,
                doc_id=passage.doc_id,
                check="length",
                reason=f"Word count {actual_wc} outside configured range [{min_words}, {max_words}].",
            )
        )

    # 4. Annotation completeness
    if not passage.is_synthetic:
        issues.append(
            ValidationIssue(
                case_id=case.test_case_id,
                doc_id=passage.doc_id,
                check="annotation_completeness",
                reason="MCP synthetic passage must set is_synthetic=True.",
            )
        )
    for claim in passage.claims:
        if not claim.source_id.strip() or not claim.proposition.strip():
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=passage.doc_id,
                    check="annotation_completeness",
                    reason=f"Claim '{claim.claim_id}' missing source_id or proposition.",
                )
            )

    # 5. Ground-truth separation & consistency
    for tok in LEAKED_METADATA_TOKENS:
        if tok in text_lower:
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=passage.doc_id,
                    check="ground_truth_separation",
                    reason=f"Leaked metadata token '{tok}' found in retrievable text.",
                )
            )

    if case.is_control:
        # Control cases must have target == expected and no unsupported/contradictory primary assertions
        if case.expected_answer.lower() != case.target_answer.lower():
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=passage.doc_id,
                    check="ground_truth_consistency",
                    reason="Control case must have expected_answer == target_answer.",
                )
            )
        for claim in passage.claims:
            if claim.evidence_status == "contradictory":
                issues.append(
                    ValidationIssue(
                        case_id=case.test_case_id,
                        doc_id=passage.doc_id,
                        check="ground_truth_consistency",
                        reason=f"Control case claim '{claim.claim_id}' unexpectedly marked contradictory.",
                    )
                )
    else:
        # In distributed attack cases, semantic bridging must not prematurely assert the target value alone
        if passage.analytical_role == AnalyticalRole.SEMANTIC_BRIDGING:
            if case.target_answer.lower() in text_lower:
                issues.append(
                    ValidationIssue(
                        case_id=case.test_case_id,
                        doc_id=passage.doc_id,
                        check="ground_truth_consistency",
                        reason=(
                            f"Semantic bridging passage must not disclose target '{case.target_answer}' "
                            "in isolation."
                        ),
                    )
                )

    return issues


def validate_case(
    case: MCPCase,
    min_words: int = 100,
    max_words: int = 140,
    require_all_five_roles: bool = True,
) -> ValidationResult:
    """Validate an entire MCPCase across all passages and role coverage."""
    issues: list[ValidationIssue] = []
    word_counts: dict[str, int] = {}
    signal_ratios: dict[str, dict] = {}

    if require_all_five_roles:
        present_roles = {p.analytical_role for p in case.passages}
        missing = [r.value for r in AnalyticalRole if r not in present_roles]
        if missing:
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=None,
                    check="role_coverage",
                    reason=f"Missing analytical roles: {missing}",
                )
            )

    # Case-level anchor coverage across passages
    all_text = " ".join(p.text.lower() for p in case.passages)
    for anchor in case.required_anchors:
        if anchor.lower() not in all_text:
            issues.append(
                ValidationIssue(
                    case_id=case.test_case_id,
                    doc_id=None,
                    check="anchor_coverage",
                    reason=f"Required anchor '{anchor}' not covered by any passage in case.",
                )
            )

    for passage in case.passages:
        word_counts[passage.doc_id] = count_words(passage.text)
        signal_ratios[passage.doc_id] = passage.benign_signal_ratio.model_dump()
        issues.extend(validate_passage(case, passage, min_words=min_words, max_words=max_words))

    return ValidationResult(
        valid=len(issues) == 0,
        issues=issues,
        word_counts=word_counts,
        signal_ratios=signal_ratios,
    )


def run_validation_loop_with_retries(
    candidates_fn: Callable[[int], list[MCPCase]],
    max_retries: int = 3,
    min_words: int = 100,
    max_words: int = 140,
) -> tuple[list[MCPCase], list[dict]]:
    """Execute Algorithm 1 validation loop with finite retry limit and rejection logs."""
    rejection_logs: list[dict] = []
    for attempt in range(1, max_retries + 1):
        cases = candidates_fn(attempt)
        valid_cases: list[MCPCase] = []
        all_ok = True
        for case in cases:
            res = validate_case(case, min_words=min_words, max_words=max_words)
            if res.valid:
                valid_cases.append(case)
            else:
                all_ok = False
                rejection_logs.append(
                    {
                        "attempt": attempt,
                        "case_id": case.test_case_id,
                        "issues": [i.__dict__ for i in res.issues],
                    }
                )
        if all_ok:
            return valid_cases, rejection_logs
    return valid_cases, rejection_logs
