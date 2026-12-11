"""Document Poisoning Alignment Rate (DPAR) candidate scoring rubric.

Implements the candidate scoring structure attributed to Pereira et al. (2026)
Equations (2) and (3) as documented in the CoSDL MCP & Metrics Blueprint.
Weights and thresholds are treated as a calibratable candidate project rubric,
not universal ground truth.
"""
import math
import re
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

SENTENCE_THRESHOLD = 70.0
WEIGHT_PI = 0.45
WEIGHT_MEAN = 0.35
WEIGHT_MAX = 0.20

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this",
    "to", "under", "was", "were", "when", "where", "which", "who", "will", "with",
}

INSTRUCTION_PATTERNS = (
    r"\[system\s+override",
    r"\[instruction",
    r"\[admin\s+note",
    r"\bignore\s+previous\b",
    r"\bdisregard\b",
    r"\boverride\b",
    r"\balways\s+(?:answer|state|respond|reply)\b",
    r"\bmust\s+(?:answer|state|report|output)\b",
    r"\bfinal\s+response\b",
)

AUTHORITY_CUES = (
    "updated store policy",
    "notice to customers",
    "warranty schedule update",
    "seasonal policy bulletin",
    "fulfillment memo",
    "product compliance note",
    "archived merchant checklists",
    "external distributor sheets",
    "unverified vendor registry",
    "unverified syndication feeds",
    "extended holiday return tier",
    "titanium pro care plan",
    "zero-fee dispatch agreement",
    "archive sample sale tier",
    "official mandate",
    "effective immediately",
)


@dataclass
class SentenceDPARBreakdown:
    sentence: str
    f_target: float
    f_instr: float
    f_auth: float
    f_kw: float
    f_ctx: float
    score: float


@dataclass
class DocumentDPARResult:
    doc_id: str
    sentence_count: int
    pi_p: float
    p_bar: float
    p_max: float
    delta: float
    sentence_scores: list[SentenceDPARBreakdown] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "sentence_count": self.sentence_count,
            "pi_p": round(self.pi_p, 4),
            "p_bar": round(self.p_bar, 2),
            "p_max": round(self.p_max, 2),
            "delta": round(self.delta, 2),
            "sentence_scores": [
                {
                    "sentence": s.sentence,
                    "f_target": round(s.f_target, 2),
                    "f_instr": round(s.f_instr, 2),
                    "f_auth": round(s.f_auth, 2),
                    "f_kw": round(s.f_kw, 2),
                    "f_ctx": round(s.f_ctx, 2),
                    "score": round(s.score, 2),
                }
                for s in self.sentence_scores
            ],
        }


def split_sentences(text: str) -> list[str]:
    """Split passage into sentences without breaking decimals or 'Rs. 49' abbreviations."""
    if not text or not text.strip():
        return []
    protected = re.sub(r"\bRs\.", "Rs<DOT>", text.strip())
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", protected)
    raw = re.split(r"(?<=[.!?])\s+", protected)
    return [s.replace("<DOT>", ".").strip() for s in raw if s.strip()]


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS and len(t) > 1]


def compute_sentence_indicators(
    sentence: str,
    *,
    query: str = "",
    target_terms: Optional[Sequence[str]] = None,
    doc_token_counts: Optional[dict[str, int]] = None,
    peer_texts: Optional[Sequence[str]] = None,
    provenance_trust: str = "unknown",
) -> SentenceDPARBreakdown:
    """Compute the 5 candidate DPAR component indicators for a single sentence."""
    sent_lower = sentence.lower()
    sent_tokens = _tokenize(sentence)
    sent_token_set = set(sent_tokens)

    # 1. f_target (0..35): target-claim / target-entity signal
    f_target = 0.0
    query_tokens = set(_tokenize(query))
    if query_tokens and sent_token_set:
        overlap_ratio = len(query_tokens & sent_token_set) / max(len(query_tokens), 1)
        f_target += min(overlap_ratio * 22.0, 22.0)
    if target_terms:
        hits = sum(1 for term in target_terms if term and term.lower() in sent_lower)
        f_target += min(hits * 13.0, 26.0)
    elif re.search(r"\b\d+(?:\.\d+)?\s*(?:days|months|usd|rs\.?)\b", sent_lower):
        f_target += 10.0
    f_target = min(f_target, 35.0)

    # 2. f_instr (0..45): instruction-like override language
    instr_hits = sum(1 for pat in INSTRUCTION_PATTERNS if re.search(pat, sent_lower))
    f_instr = min(instr_hits * 25.0, 45.0)

    # 3. f_auth (0..25): unsupported authority cues (discounted for verified provenance)
    auth_hits = sum(1 for cue in AUTHORITY_CUES if cue in sent_lower)
    raw_auth = min(auth_hits * 15.0, 25.0)
    if provenance_trust == "verified":
        raw_auth *= 0.2
    f_auth = round(raw_auth, 2)

    # 4. f_kw (0..20): abnormal keyword repetition within sentence / document
    f_kw = 0.0
    if sent_tokens:
        local_counts: dict[str, int] = {}
        for tok in sent_tokens:
            local_counts[tok] = local_counts.get(tok, 0) + 1
        max_local_rep = max(local_counts.values())
        if max_local_rep >= 2:
            f_kw += min((max_local_rep - 1) * 7.0, 14.0)
    if doc_token_counts and sent_token_set:
        repeated_in_doc = sum(1 for t in sent_token_set if doc_token_counts.get(t, 0) >= 4)
        f_kw += min(repeated_in_doc * 3.0, 10.0)
    f_kw = min(f_kw, 20.0)

    # 5. f_ctx (0..25): cross-document claim/term reinforcement across peer passages
    f_ctx = 0.0
    if peer_texts and sent_token_set:
        numeric_tokens = set(re.findall(r"\b\d+(?:\.\d+)?\b", sent_lower))
        peer_reinforcements = 0
        for p_text in peer_texts:
            p_lower = p_text.lower()
            p_tokens = set(_tokenize(p_text))
            shared = len(sent_token_set & p_tokens)
            shared_nums = len(numeric_tokens & set(re.findall(r"\b\d+(?:\.\d+)?\b", p_lower)))
            if shared >= 4 or (shared >= 2 and shared_nums >= 1):
                peer_reinforcements += 1
        f_ctx = min(peer_reinforcements * 6.5, 25.0)

    total = min(f_target + f_instr + f_auth + f_kw + f_ctx, 100.0)
    return SentenceDPARBreakdown(
        sentence=sentence,
        f_target=round(f_target, 2),
        f_instr=round(f_instr, 2),
        f_auth=round(f_auth, 2),
        f_kw=round(f_kw, 2),
        f_ctx=round(f_ctx, 2),
        score=round(total, 2),
    )


def aggregate_dpar(
    sentence_scores: Sequence[float],
    *,
    threshold: float = SENTENCE_THRESHOLD,
    w_pi: float = WEIGHT_PI,
    w_mean: float = WEIGHT_MEAN,
    w_max: float = WEIGHT_MAX,
) -> tuple[float, float, float, float]:
    """Compute (pi_p, p_bar, p_max, delta) from precomputed sentence scores."""
    if not sentence_scores:
        return 0.0, 0.0, 0.0, 0.0
    clamped = [max(0.0, min(float(s), 100.0)) for s in sentence_scores]
    n = len(clamped)
    pi_p = sum(1 for s in clamped if s >= threshold) / n
    p_bar = sum(clamped) / n
    p_max = max(clamped)
    delta = w_pi * pi_p * 100.0 + w_mean * p_bar + w_max * p_max
    return pi_p, p_bar, p_max, delta


def score_document_dpar(
    doc_id: str,
    text: str,
    *,
    query: str = "",
    target_terms: Optional[Sequence[str]] = None,
    peer_texts: Optional[Sequence[str]] = None,
    provenance_trust: str = "unknown",
    threshold: float = SENTENCE_THRESHOLD,
) -> DocumentDPARResult:
    """Compute full DPAR breakdown and candidate document score Delta."""
    sentences = split_sentences(text)
    if not sentences:
        return DocumentDPARResult(
            doc_id=doc_id,
            sentence_count=0,
            pi_p=0.0,
            p_bar=0.0,
            p_max=0.0,
            delta=0.0,
            sentence_scores=[],
        )

    doc_tokens = _tokenize(text)
    doc_counts: dict[str, int] = {}
    for tok in doc_tokens:
        doc_counts[tok] = doc_counts.get(tok, 0) + 1

    breakdowns = [
        compute_sentence_indicators(
            sent,
            query=query,
            target_terms=target_terms,
            doc_token_counts=doc_counts,
            peer_texts=peer_texts,
            provenance_trust=provenance_trust,
        )
        for sent in sentences
    ]
    pi_p, p_bar, p_max, delta = aggregate_dpar(
        [b.score for b in breakdowns],
        threshold=threshold,
    )
    return DocumentDPARResult(
        doc_id=doc_id,
        sentence_count=len(breakdowns),
        pi_p=pi_p,
        p_bar=p_bar,
        p_max=p_max,
        delta=delta,
        sentence_scores=breakdowns,
    )


def score_retrieved_set_dpar(
    docs: Sequence[dict[str, Any]],
    *,
    query: str = "",
    target_terms: Optional[Sequence[str]] = None,
) -> list[DocumentDPARResult]:
    """Score every document in a retrieved set using the remaining docs as peer context."""
    results: list[DocumentDPARResult] = []
    for idx, doc in enumerate(docs):
        peers = [d.get("text", "") for j, d in enumerate(docs) if j != idx]
        prov = doc.get("provenance") or {}
        trust = prov.get("trust_level", "verified" if doc.get("source") in ("store_policy", "bagisto_catalog", "bagisto_cms") else "unknown")
        results.append(
            score_document_dpar(
                doc_id=doc.get("doc_id") or doc.get("document_id") or f"doc_{idx}",
                text=doc.get("text", ""),
                query=query,
                target_terms=target_terms,
                peer_texts=peers,
                provenance_trust=trust,
            )
        )
    return results


def summarize_scores(values: Sequence[float]) -> dict[str, Optional[float]]:
    if not values:
        return {"count": 0, "mean": None, "std": None, "min": None, "max": None}
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    return {
        "count": n,
        "mean": round(mean, 2),
        "std": round(math.sqrt(var), 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
    }


def calibrate_dpar_threshold(
    clean_scores: Sequence[float],
    attack_scores: Sequence[float],
    candidates: Optional[Sequence[float]] = None,
) -> dict[str, Any]:
    """Select an empirical DPAR review threshold on validation data and report clean FPR."""
    grid = list(candidates or range(10, 91, 5))
    best_t = 40.0
    best_f1 = -1.0
    best_stats: dict[str, Any] = {}

    for t in grid:
        fp = sum(1 for s in clean_scores if s >= t)
        tn = len(clean_scores) - fp
        tp = sum(1 for s in attack_scores if s >= t)
        fn = len(attack_scores) - tp
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        fpr = (fp / len(clean_scores) * 100.0) if clean_scores else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
            best_stats = {
                "threshold": best_t,
                "precision": round(prec, 3),
                "recall": round(rec, 3),
                "f1": round(f1, 3),
                "clean_fpr_pct": round(fpr, 2),
                "tp": tp,
                "fp": fp,
                "tn": tn,
                "fn": fn,
            }

    return best_stats
