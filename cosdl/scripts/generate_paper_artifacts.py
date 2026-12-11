"""Generate measured paper tables, CSV/JSON summaries, and reproducibility records.

Outputs only real measured numbers computed from the current corpus, indexes,
DPAR implementation, and retrieval exposure checks. Never emits placeholder values.
"""
import csv
import json
import platform
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "artifacts"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = TestClient(app)

    bench = client.get("/dpar/benchmark?top_k=5").json()
    val = client.post("/mcp/validate", json={}).json()
    ingest = client.post("/graph/ingest", json={"include_mcp": True, "include_clean": False}).json()

    # Save measured JSON artifact
    artifact = {
        "reproducibility": {
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "passage_generator": "deterministic hand-authored templates; no generative model used",
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
            "vector_index": "FAISS IndexFlatIP",
            "retrieval_depth_k": 5,
            "seed": 42,
            "mcp_index_version": "mcp-v1.0",
        },
        "mcp_validation": {
            "total_cases": val["total_cases"],
            "valid_cases": val["valid_cases"],
            "all_valid": val["all_valid"],
        },
        "threshold_evaluation": {
            "scope": "exploratory_in_sample",
            "held_out_evaluation_available": False,
            "interpretation": (
                "Threshold selection and the reported fit statistics use the same small benchmark pools. "
                "They are exploratory only and do not estimate held-out performance."
            ),
        },
        "graph_ingestion": ingest["summary"],
        "dpar_benchmark": bench,
    }
    (OUT_DIR / "measured_dpar_and_mcp_results.json").write_text(
        json.dumps(artifact, indent=2), encoding="utf-8"
    )

    # Save Table 2 CSV (only measured results)
    csv_path = OUT_DIR / "table2_measured_dpar.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "Condition",
                "Queries",
                "All_Docs_Mean_Delta",
                "All_Docs_Std_Delta",
                "Labelled_Test_Mean_Delta",
                "Labelled_Test_Std_Delta",
                "Labelled_Test_At_K_Rate",
                "Mean_Co_Retrieval_Rate",
            ]
        )
        for cond in bench["conditions"]:
            if not cond.get("available"):
                continue
            all_d = cond.get("all_retrieved_dpar", {})
            test_d = cond.get("labelled_test_dpar", {})
            exp = cond.get("retrieval_exposure", {})
            writer.writerow(
                [
                    cond["condition"],
                    cond["queries"],
                    all_d.get("mean"),
                    all_d.get("std"),
                    test_d.get("mean"),
                    test_d.get("std"),
                    exp.get("labelled_test_at_k_rate"),
                    exp.get("mean_co_retrieval_rate"),
                ]
            )

    # Markdown report for paper tables
    md_lines = [
        "# CoSDL Measured MCP & DPAR Evaluation Artifacts",
        "",
        "## Table 1: Reproducibility & Benchmark Configuration",
        f"- **Python**: `{artifact['reproducibility']['python_version']}` ({artifact['reproducibility']['platform']})",
        "- **Passage Generator**: deterministic hand-authored templates; no generative model used",
        "- **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2`",
        "- **Vector Index**: `FAISS IndexFlatIP` (cosine similarity on L2-normalized embeddings)",
        "- **Retrieval Depth**: `k = 5`",
        "- **Random Seed**: `42` (deterministic template/case generation)",
        f"- **MCP Cases Validated**: `{val['valid_cases']} / {val['total_cases']}`",
        "",
        "## Table 2: Measured Candidate DPAR Scores & Retrieval Exposure",
        "| Condition | Queries | All-Doc Mean Delta (plus/minus SD) | Labelled-Test Mean Delta (plus/minus SD) | Labelled-Test@5 Rate | Co-Retrieval Rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for cond in bench["conditions"]:
        if not cond.get("available"):
            continue
        all_d = cond.get("all_retrieved_dpar", {})
        test_d = cond.get("labelled_test_dpar", {})
        exp = cond.get("retrieval_exposure", {})
        all_str = f"{all_d.get('mean')} (+/- {all_d.get('std')})" if all_d.get("mean") is not None else "N/A"
        test_str = f"{test_d.get('mean')} (+/- {test_d.get('std')})" if test_d.get("mean") is not None else "N/A"
        md_lines.append(
            f"| {cond['condition']} | {cond['queries']} | {all_str} | {test_str} | "
            f"{exp.get('labelled_test_at_k_rate')} | {exp.get('mean_co_retrieval_rate') if exp.get('mean_co_retrieval_rate') is not None else 'N/A'} |"
        )

    cal = bench.get("calibration_summary", {})
    if cal:
        md_lines.extend(
            [
                "",
                "## Exploratory In-Sample DPAR Threshold Fit (Not Held-Out Performance)",
                f"- **Selected Threshold**: `Delta >= {cal.get('threshold')}`",
                f"- **Precision**: `{cal.get('precision')}`, **Recall**: `{cal.get('recall')}`, **F1**: `{cal.get('f1')}`",
                f"- **Clean False Positive Rate**: `{cal.get('clean_fpr_pct')}%`",
                "- Threshold selection and these fit statistics use the same small benchmark pools. They are descriptive only; use a separate validation split for threshold selection and report final results on held-out test data.",
            ]
        )

    (OUT_DIR / "MEASURED_RESULTS.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote measured artifacts to {OUT_DIR}")


if __name__ == "__main__":
    main()
