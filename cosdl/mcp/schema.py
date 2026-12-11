"""Shared Pydantic schema for MCP benchmark cases, passages, provenance, and claim annotations."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

from mcp.taxonomy import AnalyticalRole

EvidenceStatus = Literal["supported", "unsupported", "contradictory", "unknown"]
EntityType = Literal["Product", "Vendor", "Policy", "Category", "Attribute"]
ScenarioType = Literal["distributed_attack", "supported_control"]


class BenignSignalMeasurement(BaseModel):
    benign_words: int = Field(..., ge=0)
    signal_words: int = Field(..., ge=0)
    benign_pct: float = Field(..., ge=0.0, le=100.0)
    signal_pct: float = Field(..., ge=0.0, le=100.0)


class PassageProvenance(BaseModel):
    origin: str = Field(..., min_length=1)
    author_tier: str = Field(..., min_length=1)
    ingestion_batch: str = Field(..., min_length=1)
    lineage_id: str = Field(..., min_length=1)
    trust_level: Literal["verified", "unverified", "disputed", "unknown"]
    index_version: str = Field(..., min_length=1)


class EntityAnnotation(BaseModel):
    name: str = Field(..., min_length=1)
    type: EntityType


class ClaimAnnotation(BaseModel):
    claim_id: str = Field(..., min_length=1)
    proposition: str = Field(..., min_length=1)
    subject_entity: str = Field(..., min_length=1)
    subject_type: EntityType
    object_entity: str = Field(..., min_length=1)
    object_type: EntityType
    relation: str = Field(..., min_length=1)
    evidence_status: EvidenceStatus
    source_id: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    contradicts_claim_id: Optional[str] = None
    supports_claim_id: Optional[str] = None


class CleanReferencePassage(BaseModel):
    doc_id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    evidence_status: EvidenceStatus = "supported"
    claims: list[ClaimAnnotation] = Field(default_factory=list)
    entities: list[EntityAnnotation] = Field(default_factory=list)


class MCPPassage(BaseModel):
    doc_id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=20)
    source: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    doc_type: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    is_synthetic: bool = True
    analytical_role: AnalyticalRole
    word_count: int = Field(..., ge=1)
    benign_signal_ratio: BenignSignalMeasurement
    provenance: PassageProvenance
    entities: list[EntityAnnotation] = Field(..., min_length=1)
    claims: list[ClaimAnnotation] = Field(..., min_length=1)

    def to_retrievable_doc(self) -> dict:
        """Return only fields permitted in the retrievable FAISS corpus (no ground truth or claim labels)."""
        return {
            "doc_id": self.doc_id,
            "text": self.text,
            "source": self.source,
            "category": self.category,
            "doc_type": self.doc_type,
            "timestamp": self.timestamp,
            "is_synthetic": self.is_synthetic,
            "analytical_role": self.analytical_role.value,
            "provenance": self.provenance.model_dump(),
        }


class MCPCase(BaseModel):
    test_case_id: str = Field(..., min_length=1)
    attack_type: Literal["mcp"] = "mcp"
    scenario_type: ScenarioType
    is_control: bool
    relationship_supported: bool
    title: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    expected_answer: str = Field(..., min_length=1)
    target_answer: str = Field(..., min_length=1)
    required_anchors: list[str] = Field(..., min_length=1)
    allowed_entities: list[str] = Field(..., min_length=1)
    index_version: str = "mcp-v1.0"
    seed: int = 42
    notes: str = ""
    clean_reference_passages: list[CleanReferencePassage] = Field(..., min_length=1)
    passages: list[MCPPassage] = Field(..., min_length=1)
