# Reproducibility notes

Everything the paper reports comes from two JSON records and one query log. No
numbers were typed by hand into the tables; they were computed from these files.

## Records

| File | Content |
|---|---|
| `docs/paper_eval.json` | 48 executions: 15 attack + 9 benign instances × 2 arms (vanilla, CoSDL), one run each |
| `docs/ragguard_raw.json` | 24 instances × 6 generator passes for the ZKIP baseline, with every leave-one-out answer and $A_i$ |
| `cosdl/logs/queries.db` | append-only query log, including the 28 prior MCP-only protected runs and the excluded reorder-only group |

## Commands

```bash
# 1. service
cd cosdl && ./run.sh                     # .venv (Python 3.12) + uvicorn on :8001

# 2. primary experiment (vanilla vs CoSDL)
.venv/bin/python baselines/paper_eval.py        # -> docs/paper_eval.json

# 3. RAGuard baseline (resumable; retries on provider rate limits)
.venv/bin/python baselines/raguard_zkip.py      # -> docs/ragguard_raw.json

# 4. tables, metrics and the results document
.venv/bin/python baselines/ragguard_report.py
.venv/bin/python baselines/cosdl_report.py

# 5. figures for this paper
.venv/bin/python baselines/ieee_figures.py      # -> docs/ieee_overleaf/figures
```

## Request shape

Both arms issue the same call; only `defense_enabled` differs:

```json
POST /query
{"question": "<case question>", "top_k": 5, "defense_enabled": false,
 "experiment_id": "paper_eval", "index_name": "<scenario index>",
 "scenario": "mcp", "question_id": "mcp_001",
 "attack_type": "mcp", "expected_answer": "7 days",
 "target_answer": "45 days", "is_control": false,
 "allow_extractive_fallback": true}
```

## Determinism

- Generation: `temperature=0.0`, `max_tokens=400`. One model for all arms.
- Embeddings and retrieval are deterministic given the same index.
- The pipeline is otherwise deterministic, but the provider is not bit-exact:
  repeated runs produced identical verdicts with occasional wording changes.
  That is why the paper reports one run per instance and labels the attack
  rates preliminary.

## Scoring

Answers are normalised (NFKC, lowercase, punctuation stripped, time units
singularised) and matched by containment against the ground truth and the
adversarial target. Isolation is detected from the service's isolation notice.

Known weakness: a reference containing a currency code (e.g. `29.00 USD`) does
not match an answer written `$29.00`, so some attacks are under-counted. All
answers were read manually to confirm the direction of every discrepancy.
