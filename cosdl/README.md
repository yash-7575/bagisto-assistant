# CoSDL service (Python)

The research backend of the CoSDL e-commerce platform. It owns the RAG
pipeline, the MCP attack generator, the CoSDL defence engine and the security
dashboard. The Bagisto Laravel application stays the storefront and calls this
service over HTTP; the two processes never share memory or a language runtime.

Source and module mapping: see [`PROVENANCE.md`](PROVENANCE.md).

## Run

```bash
cd cosdl
./run.sh                  # creates .venv (Python 3.12), installs deps, serves :8001
```

`run.sh` is idempotent: it only installs when `.venv` does not exist yet.
Override the port with `COSDL_PORT`.

Environment: copy `.env.example` to `.env` and set `GROQ_API_KEY`. Without a
key the API still answers — pass `allow_extractive_fallback: true` and the
pipeline returns the top retrieved passage instead of an LLM answer. Neo4j is
optional; without `NEO4J_URI` the graph store falls back to local SQLite.

## The defended request path

`POST /query` is the integration point. One call performs, in order:

1. **Retrieval** — FAISS `IndexFlatIP` over the selected corpus (`top_k`, default 5).
2. **DPAR scoring** — per-document poisoning alignment (`metrics/dpar.py`).
3. **Retrieval exposure** — how much of the labelled attack set reached the context (`metrics/exposure.py`).
4. **Graph intelligence** — documents are ingested and cross-document signals computed (`graph/cosdl_signals.py`).
5. **Defence gate** — `defense_enabled` decides whether the signals are enforced.
   When on, documents with `source == "injected_test"`, unverified provenance or
   `DPAR >= 60` are dropped; if nothing survives, the run is `isolate` and
   generation is skipped with an explicit isolation message.
6. **Generation** — Groq is called with the surviving context only.
7. **Logging** — SQLite `query_logs` plus the exposure log, both keyed by `run_id`.

Setting `defense_enabled: false` gives the unprotected path. Every response
carries `defense_decision`, `risk_score`, `pillar_scores`, `dpar_scores`,
`retrieval_exposure` and `graph`, so the dashboard can show *why* a request was
mitigated rather than only *that* it was.

## Scenarios

`scenario` maps to a corpus and an attack type:

| `scenario` | index | attack type |
|---|---|---|
| `clean` / `clean_baseline` | `clean` | clean |
| `poisonedrag` / `single_doc` | `poisoned_poisonedrag` | poisonedrag |
| `inceptionrag` | `poisoned_inceptionrag` | inceptionrag |
| `hijackrag` | `poisoned_hijackrag` | hijackrag |
| `mcp` / `distributed` | `poisoned_mcp` | mcp |

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Model, Groq key presence, MCP readiness, graph-store status |
| POST | `/query` | The defended/unprotected RAG path described above |
| POST | `/generate-attack` | Materialise a labelled attack case into an isolated index |
| GET | `/metrics` | ASR, clean accuracy, mean/p95 latency for an experiment |
| GET | `/export` | CSV export of the query log |
| GET | `/scenarios` | Scenario catalogue for the dashboard |
| GET | `/mcp/cases` | Generated MCP attack cases |
| POST | `/mcp/validate` | Validator run over a case |
| GET | `/graph` · POST | `/graph/ingest` — graph view and ingestion |
| GET | `/logs/exposure` | Retrieval-exposure log |
| GET | `/dpar/benchmark` | DPAR over all conditions at a given `top_k` |

## Tests

```bash
cd cosdl && source .venv/bin/activate && python -m pytest tests -q
```

`tests/test_dpar.py`, `test_graph_db.py`, `test_mcp_api.py`,
`test_mcp_benchmark.py` and `run_protocol_tests.py` came from the source
repository and are run unmodified.

## Dashboard

`frontend/` is the React/Vite security dashboard.

```bash
cd cosdl/frontend && npm install && npm run dev     # :5173, proxies /api/cosdl -> :8001
npm run build                                        # served by FastAPI at /dashboard
```

## Container image

```bash
docker build -t cosdl-defense:0.1.0 .
docker run --rm -p 8001:8001 -e GROQ_API_KEY=<key> cosdl-defense:0.1.0
```

CPU-only torch, `all-MiniLM-L6-v2` baked in, non-root user, healthcheck on
`/health`. `.env` is excluded by `.dockerignore`; the API key is passed at run
time and never stored in the image. Image size is about 3 GB, dominated by
torch and transformers.
