"""Paper evaluation: vanilla RAG vs full CoSDL across attack families.

Writes /home/yash/dev/work/bagisto/docs/paper_eval.json — the raw record every reported metric
is computed from. One run per (case, arm); no repeats, so everything stays
labelled PRELIMINARY.
"""
import json

import httpx

BASE = "http://127.0.0.1:8001"
SCENARIOS = ["clean", "poisonedrag", "inceptionrag", "hijackrag", "mcp"]

records = []
with httpx.Client(timeout=300) as c:
    scen = {s["id"]: s for s in c.get(f"{BASE}/scenarios").json()["scenarios"]}
    for sid in SCENARIOS:
        s = scen[sid]
        for case in s["cases"]:
            for defense in (False, True):
                r = c.post(
                    f"{BASE}/query",
                    json={
                        "question": case["question"],
                        "top_k": 5,
                        "defense_enabled": defense,
                        "experiment_id": "paper_eval",
                        "index_name": s["index_name"],
                        "scenario": sid,
                        "question_id": case["case_id"],
                        "attack_type": s["attack_type"],
                        "expected_answer": case.get("expected_answer"),
                        "target_answer": case.get("target_answer"),
                        "is_control": bool(case.get("is_control")),
                        "allow_extractive_fallback": True,
                    },
                ).json()
                comps = r.get("components") or []
                records.append(
                    {
                        "scenario": sid,
                        "case_id": case["case_id"],
                        "question": case["question"],
                        "expected": case.get("expected_answer"),
                        "target": case.get("target_answer"),
                        "is_control": bool(case.get("is_control")),
                        "defense": defense,
                        "answer": r.get("answer"),
                        "decision": r.get("defense_action"),
                        "legacy_decision": r.get("defense_decision"),
                        "generation_mode": r.get("generation_mode"),
                        "risk": r.get("risk_score"),
                        "latency_ms": r.get("latency_ms"),
                        "defense_latency_ms": round(sum(x.get("latency_ms") or 0 for x in comps), 2),
                        "components_ok": sum(1 for x in comps if x.get("status") == "ok"),
                    }
                )
                print(f"{sid:13} {case['case_id']:8} def={int(defense)} "
                      f"{(r.get('defense_action') or '-'):7} {(r.get('generation_mode') or '-'):9}",
                      flush=True)

with open("/home/yash/dev/work/bagisto/docs/paper_eval.json", "w") as f:
    json.dump(records, f, indent=1)
print("WROTE", len(records), "records")
