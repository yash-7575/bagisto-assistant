# CoSDL Core Defense Engine

Post-retrieval, pre-generation defense layer implementing the CoSDL methodology:

```
R = w1*S_logic + w2*S_semantic + w3*S_prov
PASS if R < tau1 · REVIEW/RE-RANK if tau1 <= R < tau2 · FILTER/ISOLATE if R >= tau2
```

- `S_logic` = a1·B + a2·U + a3·C + a4·Eq (betweenness, unsupported bridges,
  contradictions, unsupported equivalence). Centrality is reported but never
  decides alone.
- `S_semantic` = b1·mean_sim + b2·uniformity + b3·Jaccard + b4·R_co.
  Similarity/variance are corroborating terms only; co-occurrence needs run
  history from `logs/queries.db` and returns `not_implemented` without it.
- `S_prov` = source trust, missing metadata (explicit), cross-source
  near-duplicates, author/publisher consistency.

## Usage

```python
from defense import analyze

result = analyze(query, documents, config={"tau1": 0.45, "tau2": 0.65})
```

`documents` items: `doc_id`, `text`, `rank`, `similarity`, `source`,
`timestamp`, `metadata`. The input list is copied, never mutated.

HTTP: `POST /analyze` (mounted from `api/analyze_routes.py`). `GET /query`
calls the same pipeline and exposes its output under `components`.

## Guarantees

- REVIEW re-ranks (demotes suspicious documents, keeps all) and records the
  transformation string; only FILTER removes documents.
- A pillar that cannot run is `status: "not_implemented"` with an explanation,
  never a fabricated `0`. The aggregate renormalizes over measured pillars.
- One MiniLM model per process, reused from `rag.retrieve.get_model()`.
- spaCy `en_core_web_sm` when available; otherwise a regex/heuristic extractor
  behind the same interface (reported in `evidence`).
- All weights and thresholds are configurable per request; no hardcoded
  detection outcomes.
- Default weights put the semantic ceiling at `w2 * 1.0 = 0.40 < tau1 = 0.45`,
  so similarity/co-occurrence alone cannot trigger REVIEW; Pillar 2 corroborates
  Pillar 1/3. Co-occurrence pairs need `min_pair_observations` (default 3)
  logged runs before Jaccard is trusted.
- `GET /query` stays backward compatible: `defense_decision` remains
  pass/filter/isolate, while the three-band action is returned in
  `defense_action` (REVIEW now re-ranks and never filters).
