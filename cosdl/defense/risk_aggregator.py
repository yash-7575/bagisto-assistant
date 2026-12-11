"""Risk aggregation: normalize pillar scores and combine them (Equation 3)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence


@dataclass
class AggregateResult:
    risk_score: float
    risk_level: str
    pillar_scores: dict[str, float]
    contributions: dict[str, float]
    weights_used: dict[str, float]
    evidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def risk_level_for(risk: float, tau1: float, tau2: float) -> str:
    if risk < tau1:
        return "LOW"
    if risk < tau2:
        return "MEDIUM"
    return "HIGH"


def aggregate(
    *,
    logic_score: Optional[float],
    semantic_score: Optional[float],
    provenance_score: Optional[float],
    weights: Sequence[float],
    tau1: float,
    tau2: float,
    notes: Sequence[str] = (),
) -> AggregateResult:
    w1, w2, w3 = (float(value) for value in weights)
    raw = {
        "logic": (w1, logic_score),
        "semantic": (w2, semantic_score),
        "provenance": (w3, provenance_score),
    }

    available = {name: value for name, (_, value) in raw.items() if value is not None}
    available_weight = sum(raw[name][0] for name in available)
    evidence: list[str] = []
    aggregation_notes = list(notes)

    if not available or available_weight <= 0:
        # Nothing measured (typically an empty document set): a neutral PASS.
        evidence.append(
            "No pillar produced a measurement; composite risk is 0.0 and the request passes "
            "unchanged (nothing retrieved, nothing to defend)."
        )
        return AggregateResult(
            risk_score=0.0,
            risk_level="LOW",
            pillar_scores={"logic": 0.0, "semantic": 0.0, "provenance": 0.0},
            contributions={"logic": 0.0, "semantic": 0.0, "provenance": 0.0},
            weights_used={"w1": w1, "w2": w2, "w3": w3},
            evidence=evidence,
            notes=aggregation_notes,
        )

    effective = {
        name: (raw[name][0] / available_weight) for name in available
    }
    contributions = {
        name: round(effective[name] * float(available[name]), 6) for name in available
    }
    risk = sum(contributions.values())
    risk = max(0.0, min(1.0, risk))

    if available_weight <= 0:
        aggregation_notes.append("Pillar weights were all zero; aggregation is undefined.")
    elif abs(available_weight - 1.0) > 1e-6:
        aggregation_notes.append(
            f"Pillar weights for measured pillars summed to {available_weight:.4f}; "
            "renormalized over measured pillars only."
        )
        evidence.append(
            f"Missing pillar(s): {sorted(set(raw) - set(available))}. Their weights were excluded "
            "and the remaining weights renormalized; unmeasured pillar scores are reported as 0.0 "
            "only because the response contract requires a numeric field."
        )

    pillar_scores = {
        "logic": round(float(logic_score), 6) if logic_score is not None else 0.0,
        "semantic": round(float(semantic_score), 6) if semantic_score is not None else 0.0,
        "provenance": round(float(provenance_score), 6) if provenance_score is not None else 0.0,
    }

    evidence.append(
        "R = "
        + " + ".join(
            f"{effective[name]:.2f}*S_{name}({float(available[name]):.3f})"
            for name in ("logic", "semantic", "provenance")
            if name in available
        )
        + f" = {risk:.3f}."
    )
    evidence.append(
        f"Policy thresholds: PASS if R<{tau1:.2f}, REVIEW if {tau1:.2f}<=R<{tau2:.2f}, "
        f"FILTER if R>={tau2:.2f}."
    )

    return AggregateResult(
        risk_score=round(risk, 6),
        risk_level=risk_level_for(risk, tau1, tau2),
        pillar_scores=pillar_scores,
        contributions=contributions,
        weights_used={
            "w1": round(effective.get("logic", 0.0), 6),
            "w2": round(effective.get("semantic", 0.0), 6),
            "w3": round(effective.get("provenance", 0.0), 6),
        },
        evidence=evidence,
        notes=aggregation_notes,
    )
