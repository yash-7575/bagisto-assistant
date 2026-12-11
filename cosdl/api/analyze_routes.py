"""FastAPI router for POST /analyze (CoSDL Core Defense Engine).

The request/response schema here is the frozen contract shared with the React
dashboard. All weights and thresholds are optional and configurable per request.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from defense.pipeline import analyze
from defense.schemas import DefenseConfig

router = APIRouter(tags=["defense"])


class AnalyzeDocument(BaseModel):
    """One retrieved passage. Extra retriever fields (category, provenance...) are preserved."""

    model_config = ConfigDict(extra="allow")

    doc_id: str = Field(..., min_length=1)
    text: str = ""
    rank: Optional[int] = None
    similarity: Optional[float] = None
    source: Optional[str] = None
    timestamp: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=2000)
    documents: list[AnalyzeDocument] = Field(default_factory=list)
    config: Optional[DefenseConfig] = None


class PillarScores(BaseModel):
    logic: float
    semantic: float
    provenance: float


class ComponentModel(BaseModel):
    name: Literal["logic", "semantic", "cooccurrence", "provenance", "policy"]
    status: Literal["ok", "not_implemented"]
    score: Optional[float]
    latency_ms: float
    doc_ids: list[str]
    evidence: list[str]
    explanation: str


class GraphNode(BaseModel):
    id: str
    type: str
    label: str


class GraphLink(BaseModel):
    source: str
    target: str
    type: str
    supported: bool
    doc_id: str


class GraphPayload(BaseModel):
    nodes: list[GraphNode]
    links: list[GraphLink]


class ActionsModel(BaseModel):
    passed: list[str]
    reranked: list[str]
    filtered: list[str]
    transformation: str


class ThresholdsModel(BaseModel):
    tau1: float
    tau2: float


class WeightsModel(BaseModel):
    w1: float
    w2: float
    w3: float


class AnalyzeResponse(BaseModel):
    risk_score: float
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    decision: Literal["PASS", "REVIEW", "FILTER"]
    pillar_scores: PillarScores
    components: list[ComponentModel]
    graph: GraphPayload
    actions: ActionsModel
    thresholds: ThresholdsModel
    weights: WeightsModel
    evidence: list[str]
    latency_ms: float


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_endpoint(req: AnalyzeRequest) -> dict[str, Any]:
    """Run the CoSDL defense over a retrieved set and return the frozen contract."""
    documents = [doc.model_dump() for doc in req.documents]
    try:
        return analyze(req.query, documents, req.config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive boundary
        raise HTTPException(
            status_code=500, detail=f"CoSDL analysis failed: {type(exc).__name__}: {exc}"
        ) from exc
