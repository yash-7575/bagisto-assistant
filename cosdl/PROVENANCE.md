# Provenance of the CoSDL Python service

Every file under `cosdl/` was imported from a teammate repository so that the
origin of each module stays traceable.

| Field | Value |
|---|---|
| Source repository | `https://github.com/vedanti-asatkar/cosdl-rag` |
| Source branch | `kalyani/mcp-graph-dashboard` |
| Source commit | `202c684` — "Add MCP dashboard trial results" |
| Imported on | 2026-12-11 |
| Import method | `rsync -a` (verbatim copy) |
| Excluded | `.git/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `frontend/node_modules/`, `logs/*.log`, `.venv/` |

No source file was modified during import. Local additions are listed under
"Added locally" below.

## Module mapping to the four project workstreams

| Workstream | Source paths | Responsibility |
|---|---|---|
| Data engineering & knowledge-base preparation | `data/*.index`, `data/*_corpus.json`, `data/*_labels.json`, `data/mcp_test_cases.json`, `data/hijack_test_cases.json`, `data/inception_test_cases.json`, `data/test_cases.json`, `extract/bagisto_extract.py`, `scripts/generate_paper_artifacts.py` | FAISS indices, labelled corpora and the Bagisto→passage extractor |
| Python RAG pipeline & chatbot | `rag/build_index.py`, `rag/retrieve.py`, `api/main.py` (`/query`) | MiniLM embedding, `IndexFlatIP` cosine retrieval, Groq generation |
| MCP attack | `mcp/schema.py`, `mcp/taxonomy.py`, `mcp/generator.py`, `mcp/validator.py`, `attacks/mcp.py`, `attacks/poisonedrag.py`, `attacks/inceptionrag.py`, `attacks/hijackrag.py` | Distributed MCP attack case generation, validation, and single-document / InceptionRAG / HijackRAG baselines |
| CoSDL defense engine | `graph/cosdl_signals.py`, `metrics/dpar.py`, `metrics/exposure.py`, `graph/extractor.py`, `graph/neo4j_client.py`, `api/mcp_routes.py`, `frontend/` | DPAR scoring, retrieval-exposure accounting, cross-document graph signals, defence decision, security dashboard |
| Evaluation artifacts | `docs/artifacts/MEASURED_RESULTS.md`, `docs/artifacts/table2_measured_dpar.csv`, `docs/KALYANI_MCP_GUIDE.md`, `mcp-results.csv` | Measured DPAR / exposure tables produced by the source repo |

## Added locally (not from the source repository)

| Path | Purpose |
|---|---|
| `README.md` | How the service runs inside the Bagisto repository |
| `PROVENANCE.md` | This file |
| `run.sh` | Creates the Python 3.12 virtualenv and starts the API on port 8001 |

`requirements.txt`, `.env.example`, `docker-compose.yml` and all Python
sources are unchanged from the source commit.
