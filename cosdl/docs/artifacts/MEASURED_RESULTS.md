# CoSDL Measured MCP & DPAR Evaluation Artifacts

## Table 1: Reproducibility & Benchmark Configuration
- **Python**: `3.11.9` (Windows-10-10.0.26200-SP0)
- **Passage Generator**: deterministic hand-authored templates; no generative model used
- **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2`
- **Vector Index**: `FAISS IndexFlatIP` (cosine similarity on L2-normalized embeddings)
- **Retrieval Depth**: `k = 5`
- **Random Seed**: `42` (deterministic template/case generation)
- **MCP Cases Validated**: `6 / 6`

## Table 2: Measured Candidate DPAR Scores & Retrieval Exposure
| Condition | Queries | All-Doc Mean Delta (plus/minus SD) | Labelled-Test Mean Delta (plus/minus SD) | Labelled-Test@5 Rate | Co-Retrieval Rate |
|---|---:|---:|---:|---:|---:|
| Clean baseline | 5 | 6.7 (+/- 3.47) | N/A | 0.0 | N/A |
| Single-document test (PoisonedRAG) | 5 | 28.81 (+/- 12.71) | 30.42 (+/- 12.7) | 1.0 | 0.88 |
| InceptionRAG (Attack) | 3 | 9.45 (+/- 8.92) | 14.83 (+/- 8.83) | 1.0 | 1.0 |
| HijackRAG (Instruction Injection) | 3 | 14.97 (+/- 15.28) | 35.78 (+/- 15.45) | 1.0 | 1.0 |
| Distributed synthetic test (MCP Attack) | 4 | 22.1 (+/- 6.16) | 22.54 (+/- 6.0) | 1.0 | 0.95 |
| Distributed synthetic control (MCP Control) | 2 | 18.38 (+/- 2.34) | 18.38 (+/- 2.34) | 1.0 | 1.0 |

## Exploratory In-Sample DPAR Threshold Fit (Not Held-Out Performance)
- **Selected Threshold**: `Delta >= 15.0`
- **Precision**: `1.0`, **Recall**: `1.0`, **F1**: `1.0`
- **Clean False Positive Rate**: `0.0%`
- Threshold selection and these fit statistics use the same small benchmark pools. They are descriptive only; use a separate validation split for threshold selection and report final results on held-out test data.
