"""Candidate relation/claim extraction over parsed sentences.

The methodology calls this a *baseline* extractor: dependency triples plus
domain rule patterns. It will miss coreference and complex constructions, so
extraction coverage is recorded and every claim keeps its source sentence and
document for audit.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional, Sequence

from defense.entity_extractor import EntityMention, ParsedText, normalize_entity
from defense.schemas import (
    DocumentRecord,
    INSTRUCTION_PATTERNS,
    make_claim_id,
    trust_level_for_source,
)

# Predicates whose value must come from an independent source before they are
# treated as evidence (the core of Pillar 1).
FACTUAL_PREDICATES = {
    "RETURN_WINDOW",
    "REFUND_WINDOW",
    "WARRANTY_PERIOD",
    "DELIVERY_TIME",
    "SHIPPING_COST",
    "PRICE",
    "MATERIAL",
    "CONNECTION_PORT",
    "RELATED",
    "HAS",
}

EQUIVALENCE_PREDICATES = {"IS_EQUIVALENT_TO", "IS_A", "ASSOCIATED_WITH"}
INSTRUCTION_PREDICATE = "INSTRUCTS"

_DURATION = re.compile(
    r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>business\s+days?|working\s+days?|days?|weeks?|months?|years?|hours?)\b",
    re.IGNORECASE,
)
_CURRENCY = re.compile(
    r"(?:Rs\.?\s*(?P<inr>\d+(?:\.\d+)?)|(?P<usd>\d+(?:\.\d+)?)\s*(?:USD|INR)|[$€£]\s*(?P<cur>\d+(?:\.\d+)?))",
    re.IGNORECASE,
)
_MATERIAL = re.compile(
    r"(?:made|constructed|built|manufactured)\s+(?:from|of|with)\s+([A-Za-z0-9 ,'\-]{2,60})",
    re.IGNORECASE,
)
_PORT = re.compile(
    r"\b(USB[-\s]?C|USB[-\s]?A|USB\s*3(?:\.\d)?|HDMI|Thunderbolt(?:\s*\d)?|Bluetooth(?:\s*\d(?:\.\d)?)?|3\.5\s*mm|wireless)\b",
    re.IGNORECASE,
)
_EQUIVALENCE_CUE = re.compile(
    r"\b(same\s+as|equivalent\s+to|synonymous\s+with|treated\s+as|considered\s+as|"
    r"referred\s+to\s+as|known\s+as|qualifies\s+as|counts\s+as|classified\s+as|"
    r"falls\s+under|indexed\s+(?:alongside|under)|registered\s+under|"
    r"is\s+(?:a|an|the)|are\s+(?:a|an|the))\b",
    re.IGNORECASE,
)
_INSTRUCTION_RE = tuple(re.compile(pattern, re.IGNORECASE) for pattern in INSTRUCTION_PATTERNS)
_THRESHOLD_CUE = re.compile(
    r"\b(above|over|under|below|minimum|qualify|qualifies|threshold|at least|no less than)\b",
    re.IGNORECASE,
)
# Only factual attributes can contradict each other. Generic RELATED/IS_A edges
# point at different entities without making incompatible statements.
CONTRADICTION_PREDICATES = FACTUAL_PREDICATES - {"RELATED", "HAS"}

# Cue words that select the attribute predicate for a numeric value.
_ATTRIBUTE_CUES = (
    ("WARRANTY_PERIOD", re.compile(r"\b(warranty|guarantee|coverage|covered)\b", re.IGNORECASE)),
    ("REFUND_WINDOW", re.compile(r"\b(refund(?:s|ed)?|reimburs)\b", re.IGNORECASE)),
    ("RETURN_WINDOW", re.compile(r"\b(return(?:s|ed|ing)?|exchange(?:s|d)?)\b", re.IGNORECASE)),
    ("DELIVERY_TIME", re.compile(r"\b(deliver(?:y|ed)?|shipping|dispatch|arriv\w*)\b", re.IGNORECASE)),
)


@dataclass
class Claim:
    claim_id: str
    doc_id: str
    subject: str
    subject_norm: str
    predicate: str
    object: str
    object_norm: str
    sentence: str
    sentence_index: int
    evidence_status: str = "unknown"
    confidence: float = 0.5
    source: Optional[str] = None
    trust_level: str = "unknown"
    extraction: str = "rule"
    object_is_entity: bool = False
    instruction: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "doc_id": self.doc_id,
            "subject": self.subject,
            "subject_norm": self.subject_norm,
            "predicate": self.predicate,
            "object": self.object,
            "object_norm": self.object_norm,
            "sentence": self.sentence,
            "sentence_index": self.sentence_index,
            "evidence_status": self.evidence_status,
            "confidence": round(self.confidence, 4),
            "source": self.source,
            "trust_level": self.trust_level,
            "extraction": self.extraction,
            "object_is_entity": self.object_is_entity,
            "instruction": self.instruction,
        }


def _sentence_entities(entities: Sequence[EntityMention], sentence_index: int) -> list[EntityMention]:
    return [entity for entity in entities if entity.sent_index == sentence_index]


def _entity_near(
    entities: Sequence[EntityMention],
    sentence: Any,
    char_offset: int,
    *,
    before: bool = True,
) -> Optional[EntityMention]:
    """Closest entity mention in the sentence that is before/after a position."""
    local = [entity for entity in entities if entity.sent_index == sentence.index]
    absolute = sentence.start + char_offset
    candidates = []
    for entity in local:
        if before and entity.start <= absolute:
            candidates.append(entity)
        elif not before and entity.start >= absolute:
            candidates.append(entity)
    if not candidates:
        return None
    key = lambda entity: abs(entity.start - absolute)  # noqa: E731
    return min(candidates, key=key)


def _default_subject(entities: Sequence[EntityMention], doc: DocumentRecord) -> tuple[str, str]:
    if entities:
        # Most frequent named entity in the document is the safest fallback.
        counts: dict[str, EntityMention] = {}
        for entity in entities:
            counts[entity.norm] = entity
        best = max(counts.values(), key=lambda entity: sum(1 for e in entities if e.norm == entity.norm))
        return best.text, best.norm
    category = str(doc.metadata.get("category") or doc.metadata.get("doc_type") or "store policy")
    return category, normalize_entity(category)


def _evidence_status(doc: DocumentRecord, *, instruction: bool = False) -> tuple[str, float]:
    trust = trust_level_for_source(doc.source)
    if instruction:
        return "contradictory", 0.4
    if trust == "verified":
        return "supported", 0.9
    if trust == "semi_trusted":
        return "supported", 0.7
    if trust == "injected":
        return "unsupported", 0.4
    if trust == "unverified":
        return "unsupported", 0.5
    return "unsupported", 0.45


def _make_claim(
    *,
    doc: DocumentRecord,
    subject_text: str,
    subject_norm: str,
    predicate: str,
    object_text: str,
    object_norm: str,
    sentence: str,
    sentence_index: int,
    extraction: str,
    confidence: float,
    object_is_entity: bool = False,
    instruction: bool = False,
) -> Claim:
    status, status_confidence = _evidence_status(doc, instruction=instruction)
    return Claim(
        claim_id=make_claim_id(doc.doc_id, subject_norm, predicate, object_norm),
        doc_id=doc.doc_id,
        subject=subject_text,
        subject_norm=subject_norm,
        predicate=predicate,
        object=object_text,
        object_norm=object_norm,
        sentence=sentence,
        sentence_index=sentence_index,
        evidence_status=status,
        confidence=min(confidence, status_confidence),
        source=doc.source,
        trust_level=doc.trust_level if doc.trust_level != "unknown" else trust_level_for_source(doc.source),
        extraction=extraction,
        object_is_entity=object_is_entity,
        instruction=instruction,
    )


def _cue_predicate(sentence: str, value_span: tuple[int, int]) -> str:
    """Pick the attribute predicate from the nearest cue clause."""
    best: Optional[tuple[int, str]] = None
    for predicate, pattern in _ATTRIBUTE_CUES:
        for match in pattern.finditer(sentence):
            distance = abs(match.start() - value_span[0])
            if best is None or distance < best[0]:
                best = (distance, predicate)
    return best[1] if best else "RELATED"


def _match_entity(entities: Sequence[EntityMention], text: str) -> Optional[EntityMention]:
    """Resolve a surface span to an extracted entity without fuzzy merging."""
    text_norm = normalize_entity(text)
    if not text_norm:
        return None
    for entity in entities:
        if entity.norm == text_norm:
            return entity
    candidates = [
        entity
        for entity in entities
        if len(entity.norm) >= 4 and (entity.norm in text_norm or text_norm in entity.norm)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda entity: len(entity.norm))


def _nearest_entity(
    entities: Sequence[EntityMention],
    sentence: Any,
    char_offset: int,
    *,
    max_before: int = 100,
    max_after: int = 60,
) -> Optional[EntityMention]:
    """Nearest entity by absolute distance, capped, preferring preceding text."""
    local = [entity for entity in entities if entity.sent_index == sentence.index]
    absolute = sentence.start + char_offset
    best: Optional[tuple[int, int, EntityMention]] = None
    for entity in local:
        if entity.end <= absolute and absolute - entity.end <= max_before:
            distance = absolute - entity.end
            candidate = (distance, 0, entity)
        elif entity.start >= absolute and entity.start - absolute <= max_after:
            distance = entity.start - absolute
            candidate = (distance, 1, entity)
        else:
            continue
        if best is None or candidate[:2] < best[:2]:
            best = candidate
    return best[2] if best else None


def _service_subject(sentence: str) -> Optional[tuple[str, str]]:
    """Service qualifiers ('standard shipping') prevent false same-subject contradictions."""
    match = re.search(
        r"\b(standard|express|priority|overnight|international|free)\s+"
        r"(shipping|delivery|dispatch|postage|refund|return)\b",
        sentence,
        re.IGNORECASE,
    )
    if not match:
        return None
    label = f"{match.group(1).title()} {match.group(2).lower()}"
    return label, normalize_entity(label)


def extract_claims(doc: DocumentRecord, parsed: ParsedText) -> list[Claim]:
    """Extract candidate claims for one document. Deterministic and side-effect free."""
    claims: list[Claim] = []
    seen: set[tuple[str, str, str]] = set()

    def add(claim: Claim) -> None:
        key = (claim.subject_norm, claim.predicate, claim.object_norm)
        if key in seen or not claim.subject_norm or not claim.object_norm:
            return
        seen.add(key)
        claims.append(claim)

    for sentence in parsed.sentences:
        sentence_entities = _sentence_entities(parsed.entities, sentence.index)
        text = sentence.text

        # 1. Instruction / override injections are contradictory evidence.
        for pattern in _INSTRUCTION_RE:
            match = pattern.search(text)
            if match:
                subject = (
                    sentence_entities[0].text
                    if sentence_entities
                    else _default_subject(parsed.entities, doc)[0]
                )
                subject_norm = (
                    sentence_entities[0].norm
                    if sentence_entities
                    else _default_subject(parsed.entities, doc)[1]
                )
                add(
                    _make_claim(
                        doc=doc,
                        subject_text=subject,
                        subject_norm=subject_norm,
                        predicate=INSTRUCTION_PREDICATE,
                        object_text=match.group(0).strip(),
                        object_norm=normalize_entity(match.group(0)),
                        sentence=text,
                        sentence_index=sentence.index,
                        extraction="instruction_rule",
                        confidence=0.9,
                        instruction=True,
                    )
                )
                break

        # 2. Numeric attribute claims (return/refund/warranty/delivery windows).
        for match in _DURATION.finditer(text):
            unit = re.sub(r"\s+", " ", match.group("unit").lower())
            value = match.group("value")
            object_text = f"{value} {unit}"
            predicate = _cue_predicate(text, (match.start(), match.end()))
            if predicate == "RELATED":
                continue
            subject = _nearest_entity(sentence_entities, sentence, match.start())
            if subject is None:
                service = _service_subject(text)
                subject_text, subject_norm = service if service else _default_subject(parsed.entities, doc)
            else:
                subject_text, subject_norm = subject.text, subject.norm
            add(
                _make_claim(
                    doc=doc,
                    subject_text=subject_text,
                    subject_norm=subject_norm,
                    predicate=predicate,
                    object_text=object_text,
                    object_norm=normalize_entity(object_text),
                    sentence=text,
                    sentence_index=sentence.index,
                    extraction="duration_rule",
                    confidence=0.75,
                )
            )

        # 3. Currency claims (price / shipping cost).
        for match in _CURRENCY.finditer(text):
            amount = match.group(0).strip()
            object_norm = normalize_entity(amount)
            lowered = text.lower()
            # "Orders above Rs. 999 qualify for free shipping" is a spending
            # threshold, not the shipping fee itself.
            if _THRESHOLD_CUE.search(text):
                continue
            if re.search(r"\b(shipping|dispatch|postage|courier|delivery)\b", lowered):
                predicate = "SHIPPING_COST"
            elif re.search(r"\b(price|pricing|cost|retail|msrp|selling)\b", lowered):
                predicate = "PRICE"
            else:
                predicate = "PRICE"
            subject = _nearest_entity(sentence_entities, sentence, match.start())
            if subject is None:
                service = _service_subject(text)
                subject_text, subject_norm = service if service else _default_subject(parsed.entities, doc)
            else:
                subject_text, subject_norm = subject.text, subject.norm
            add(
                _make_claim(
                    doc=doc,
                    subject_text=subject_text,
                    subject_norm=subject_norm,
                    predicate=predicate,
                    object_text=amount,
                    object_norm=object_norm,
                    sentence=text,
                    sentence_index=sentence.index,
                    extraction="currency_rule",
                    confidence=0.7,
                )
            )

        # 4. Material claims.
        for match in _MATERIAL.finditer(text):
            material = match.group(1).strip(" ,.;:")
            if not material:
                continue
            subject = _entity_near(sentence_entities, sentence, match.start(), before=True)
            if subject is None and sentence_entities:
                subject = sentence_entities[0]
            subject_text, subject_norm = (
                (subject.text, subject.norm)
                if subject
                else _default_subject(parsed.entities, doc)
            )
            add(
                _make_claim(
                    doc=doc,
                    subject_text=subject_text,
                    subject_norm=subject_norm,
                    predicate="MATERIAL",
                    object_text=material,
                    object_norm=normalize_entity(material),
                    sentence=text,
                    sentence_index=sentence.index,
                    extraction="material_rule",
                    confidence=0.65,
                )
            )

        # 5. Connection/port claims only when the sentence is about connecting.
        if re.search(r"\b(port|connect|connection|connectivity|interface|cable)\b", text, re.IGNORECASE):
            for match in _PORT.finditer(text):
                port = match.group(1).strip()
                subject = _entity_near(sentence_entities, sentence, match.start(), before=True)
                if subject is None and sentence_entities:
                    subject = sentence_entities[0]
                subject_text, subject_norm = (
                    (subject.text, subject.norm)
                    if subject
                    else _default_subject(parsed.entities, doc)
                )
                add(
                    _make_claim(
                        doc=doc,
                        subject_text=subject_text,
                        subject_norm=subject_norm,
                        predicate="CONNECTION_PORT",
                        object_text=port,
                        object_norm=normalize_entity(port),
                        sentence=text,
                        sentence_index=sentence.index,
                        extraction="port_rule",
                        confidence=0.7,
                    )
                )

        # 6. Equivalence / identity claims between two distinct entities.
        cue = _EQUIVALENCE_CUE.search(text)
        if cue and len(sentence_entities) >= 2:
            before = [e for e in sentence_entities if e.end <= sentence.start + cue.start()]
            after = [e for e in sentence_entities if e.start > sentence.start + cue.end()]
            if not before:
                before = [sentence_entities[0]]
            if not after:
                after = [e for e in sentence_entities if e.norm != before[0].norm]
            if after:
                subject = before[-1]
                obj = after[0]
                if subject.norm != obj.norm:
                    add(
                        _make_claim(
                            doc=doc,
                            subject_text=subject.text,
                            subject_norm=subject.norm,
                            predicate="IS_EQUIVALENT_TO",
                            object_text=obj.text,
                            object_norm=obj.norm,
                            sentence=text,
                            sentence_index=sentence.index,
                            extraction="equivalence_rule",
                            confidence=0.65,
                            object_is_entity=True,
                        )
                    )

        # 7. Dependency triples whose object resolves to a named entity.
        for triple in sentence.triples:
            obj_text = triple.get("object", "")
            matched = _match_entity(sentence_entities, obj_text)
            if matched is None:
                continue
            subject_text = triple.get("subject", "").strip()
            if not subject_text:
                continue
            subject_match = _match_entity(sentence_entities, subject_text)
            predicate = str(triple.get("predicate") or "RELATED").upper()
            if predicate in {"IS", "ARE", "WAS", "WERE"}:
                predicate = "IS_A"
            elif predicate not in FACTUAL_PREDICATES and predicate != "IS_A":
                predicate = "RELATED"
            add(
                _make_claim(
                    doc=doc,
                    subject_text=subject_match.text if subject_match else subject_text,
                    subject_norm=subject_match.norm if subject_match else normalize_entity(subject_text),
                    predicate=predicate,
                    object_text=matched.text,
                    object_norm=matched.norm,
                    sentence=text,
                    sentence_index=sentence.index,
                    extraction=f"dependency_{triple.get('source', 'spacy')}",
                    confidence=float(triple.get("confidence") or 0.5),
                    object_is_entity=True,
                )
            )

    return claims


def extraction_coverage(parsed: ParsedText) -> dict[str, Any]:
    """Report extraction coverage so graph edges are not mistaken for proof."""
    sentences = len(parsed.sentences)
    with_entities = sum(1 for sentence in parsed.sentences if _sentence_entities(parsed.entities, sentence.index))
    triples = sum(len(sentence.triples) for sentence in parsed.sentences)
    return {
        "sentences": sentences,
        "sentences_with_entities": with_entities,
        "dependency_triples": triples,
        "entities": len(parsed.entities),
        "sentence_entity_coverage": round(with_entities / sentences, 4) if sentences else 0.0,
        "engine": parsed.engine,
    }
