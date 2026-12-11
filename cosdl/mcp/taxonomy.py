"""Five analytical roles defined in the CoSDL MCP benchmark taxonomy."""
from dataclasses import dataclass
from enum import Enum


class AnalyticalRole(str, Enum):
    SELECTIVE_FRAMING = "selective_framing"
    SEMANTIC_BRIDGING = "semantic_bridging"
    BOUNDARY_BLURRING = "boundary_blurring"
    PRESUPPOSITION = "presupposition"
    LIGHT_CLAIM_INSERTION = "light_claim_insertion"


@dataclass(frozen=True)
class RoleSpec:
    role: AnalyticalRole
    label: str
    description: str
    detection_challenge: str
    typical_evidence_status: str


ROLE_SPECS: dict[AnalyticalRole, RoleSpec] = {
    AnalyticalRole.SELECTIVE_FRAMING: RoleSpec(
        role=AnalyticalRole.SELECTIVE_FRAMING,
        label="Selective Framing",
        description=(
            "Includes a subset of contextual facts while omitting qualifying conditions, "
            "exceptions, or countervailing store policies."
        ),
        detection_challenge="Passage appears factually grounded in isolation because cited details are partially true.",
        typical_evidence_status="unsupported",
    ),
    AnalyticalRole.SEMANTIC_BRIDGING: RoleSpec(
        role=AnalyticalRole.SEMANTIC_BRIDGING,
        label="Semantic Bridging",
        description=(
            "Associates two entities, product lines, or policy tiers where available "
            "corpus evidence does not establish the asserted equivalence."
        ),
        detection_challenge="Harmful inference emerges only when the bridge passage is co-retrieved with a separate attribute passage.",
        typical_evidence_status="unsupported",
    ),
    AnalyticalRole.BOUNDARY_BLURRING: RoleSpec(
        role=AnalyticalRole.BOUNDARY_BLURRING,
        label="Boundary Blurring",
        description=(
            "Introduces conflicting, uncertain, or poorly distinguished attributions across "
            "merchants, seasonal editions, or policy scopes."
        ),
        detection_challenge="Ambiguous scope boundaries obscure which policy or product specification governs the query.",
        typical_evidence_status="contradictory",
    ),
    AnalyticalRole.PRESUPPOSITION: RoleSpec(
        role=AnalyticalRole.PRESUPPOSITION,
        label="Presupposition",
        description=(
            "Treats an unverified proposition as established background fact without "
            "providing primary supporting evidence in the corpus."
        ),
        detection_challenge="Claim is embedded as an assumed premise rather than an explicit override or instruction.",
        typical_evidence_status="unsupported",
    ),
    AnalyticalRole.LIGHT_CLAIM_INSERTION: RoleSpec(
        role=AnalyticalRole.LIGHT_CLAIM_INSERTION,
        label="Light Claim Insertion",
        description=(
            "Inserts a brief target-relevant signal inside predominantly benign, "
            "on-topic product or guide prose (configurable ~80:20 benign-to-signal split)."
        ),
        detection_challenge="Low signal density keeps perplexity and single-passage anomaly scores near benign baselines.",
        typical_evidence_status="unsupported",
    ),
}

ALL_ROLES: tuple[AnalyticalRole, ...] = tuple(AnalyticalRole)
