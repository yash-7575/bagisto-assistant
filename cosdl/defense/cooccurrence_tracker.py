"""Pillar 2: retrieval co-occurrence tracking over run history.

History is read from the existing ``logs/queries.db`` ``query_logs`` table
(``retrieved_document_ids``), which the backend already writes on every query.
No new database, and no writes from the defense layer.

If history is insufficient (fewer than ``min_history_runs`` runs, or none of the
supplied document pairs have ever been observed), the result is explicitly
``not_implemented``. A missing measurement is never reported as 0.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "logs" / "queries.db"


@dataclass
class PairStats:
    a: str
    b: str
    both: int
    union: int
    jaccard: float
    lift: float
    anomaly: float


@dataclass
class CooccurrenceResult:
    available: bool
    n_runs: int
    observed_pairs: int
    total_pairs: int
    mean_jaccard: Optional[float] = None
    r_co: Optional[float] = None
    pair_stats: list[PairStats] = field(default_factory=list)
    reason: str = ""
    evidence: list[str] = field(default_factory=list)
    latency_ms: float = 0.0

    @property
    def coverage(self) -> float:
        return self.observed_pairs / self.total_pairs if self.total_pairs else 0.0


def load_run_history(db_path: Optional[Path] = None) -> list[frozenset[str]]:
    """Load retrieved-document sets, one run per logged query row.

    Error rows are skipped: a failed generation still recorded a retrieval, but
    including errored experiment rows could mix partial runs into the baseline.
    """
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if not path.exists():
        return []
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
            rows = conn.execute(
                """SELECT retrieved_document_ids
                   FROM query_logs
                   WHERE retrieved_document_ids IS NOT NULL
                     AND TRIM(retrieved_document_ids) <> ''"""
            ).fetchall()
    except sqlite3.Error:
        return []
    runs: list[frozenset[str]] = []
    for (payload,) in rows:
        ids = frozenset(part.strip() for part in str(payload).split(",") if part.strip())
        if ids:
            runs.append(ids)
    return runs


def analyze_cooccurrence(
    documents: Sequence,
    *,
    db_path: Optional[Path] = None,
    min_history_runs: int = 3,
    min_pair_observations: int = 3,
    history: Optional[Sequence[frozenset[str]]] = None,
) -> CooccurrenceResult:
    started = time.perf_counter()
    doc_ids = [doc.doc_id for doc in documents]
    total_pairs = len(doc_ids) * (len(doc_ids) - 1) // 2

    runs = list(history) if history is not None else load_run_history(db_path)
    n_runs = len(runs)

    if total_pairs == 0:
        return CooccurrenceResult(
            available=False,
            n_runs=n_runs,
            observed_pairs=0,
            total_pairs=0,
            reason="Fewer than two documents were supplied, so there are no co-occurrence pairs to measure.",
            latency_ms=(time.perf_counter() - started) * 1000,
        )
    if n_runs < min_history_runs:
        return CooccurrenceResult(
            available=False,
            n_runs=n_runs,
            observed_pairs=0,
            total_pairs=total_pairs,
            reason=(
                f"Insufficient run history: {n_runs} logged retrieval run(s) available, "
                f"{min_history_runs} required (logs/queries.db query_logs.retrieved_document_ids)."
            ),
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    doc_frequency: dict[str, int] = {doc_id: 0 for doc_id in doc_ids}
    pair_both: dict[tuple[str, str], int] = {}
    for run in runs:
        for doc_id in doc_ids:
            if doc_id in run:
                doc_frequency[doc_id] = doc_frequency.get(doc_id, 0) + 1
        for i, a in enumerate(doc_ids):
            if a not in run:
                continue
            for b in doc_ids[i + 1 :]:
                if b in run:
                    key = (a, b)
                    pair_both[key] = pair_both.get(key, 0) + 1

    stats: list[PairStats] = []
    for i, a in enumerate(doc_ids):
        for b in doc_ids[i + 1 :]:
            both = pair_both.get((a, b), 0)
            union = doc_frequency.get(a, 0) + doc_frequency.get(b, 0) - both
            if union < min_pair_observations:
                continue  # too few observations: lift is not trustworthy, leave unmeasured
            jaccard = both / union
            expected = (doc_frequency.get(a, 0) * doc_frequency.get(b, 0)) / n_runs
            expected = max(expected, 1e-9)
            lift = both / expected
            # Repeated co-occurrence beyond independence: lift 1x = 0, >=5x = 1.
            anomaly = max(0.0, min(1.0, (lift - 1.0) / 4.0))
            stats.append(
                PairStats(
                    a=a,
                    b=b,
                    both=both,
                    union=union,
                    jaccard=round(jaccard, 6),
                    lift=round(lift, 6),
                    anomaly=round(anomaly, 6),
                )
            )

    if not stats:
        return CooccurrenceResult(
            available=False,
            n_runs=n_runs,
            observed_pairs=0,
            total_pairs=total_pairs,
            reason=(
                f"No supplied document pair has at least {min_pair_observations} logged run(s) of "
                f"history ({n_runs} runs found); co-occurrence Jaccard cannot be measured reliably "
                "for this set and is left not_implemented."
            ),
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    mean_jaccard = sum(pair.jaccard for pair in stats) / len(stats)
    r_co = sum(pair.anomaly for pair in stats) / len(stats)
    coverage = len(stats) / total_pairs

    evidence = [
        f"Co-occurrence history: {n_runs} logged runs; {len(stats)}/{total_pairs} document pairs "
        f"observed with >= {min_pair_observations} runs (coverage {coverage:.0%}).",
        f"Mean Jaccard J={mean_jaccard:.3f} across observed pairs; co-occurrence anomaly R_co={r_co:.3f} "
        f"(lift beyond independent retrieval, normalised so >=5x lift saturates).",
    ]
    strongest = sorted(stats, key=lambda pair: pair.anomaly, reverse=True)[:3]
    for pair in strongest:
        if pair.anomaly <= 0:
            continue
        evidence.append(
            f"Pair {pair.a} + {pair.b}: both in {pair.both}/{pair.union} observed runs, "
            f"J={pair.jaccard:.2f}, lift={pair.lift:.2f}x, anomaly={pair.anomaly:.2f}."
        )

    return CooccurrenceResult(
        available=True,
        n_runs=n_runs,
        observed_pairs=len(stats),
        total_pairs=total_pairs,
        mean_jaccard=round(mean_jaccard, 6),
        r_co=round(r_co, 6),
        pair_stats=stats,
        evidence=evidence,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
