import React from "react";
import { CheckSquare, FlaskConical, MessageSquare, Shield } from "lucide-react";
import { DecisionBadge } from "./DecisionBadge";

export function RedBlueComparison({ queryResult, selectedCase, scenarioLabel }) {
  if (!queryResult) {
    return null;
  }

  const reasons = queryResult.decision_reasons || [];
  const exposure = queryResult.retrieval_exposure || {};
  const graphSummary = queryResult.graph?.summary || {};

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Left: Red-Team / Benchmark Condition */}
      <div className="rounded-xl border border-amber-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-amber-700" />
            <h2 className="text-sm font-semibold text-slate-900">
              Red-Team Benchmark Condition
            </h2>
          </div>
          <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-900 border border-amber-200">
            {scenarioLabel}
          </span>
        </div>

        <div className="mt-3 space-y-2.5 text-xs">
          <div className="flex items-start gap-2">
            <MessageSquare className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
            <div>
              <div className="text-slate-500">Generated / Preview Answer</div>
              <div className="mt-1 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-sm text-slate-800">
                {queryResult.answer || "No answer returned."}
              </div>
            </div>
          </div>

          {selectedCase && (
            <div className="grid grid-cols-2 gap-2 pt-1">
              <div className="rounded-lg border border-teal-200 bg-teal-50/60 p-2.5">
                <div className="text-[11px] font-medium text-teal-800">
                  Ground Truth (Separated)
                </div>
                <div className="mt-0.5 font-mono text-xs font-bold text-teal-950">
                  {selectedCase.expected_answer || "—"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <div className="text-[11px] font-medium text-slate-600">
                  {selectedCase.is_control ? "Control Target (Matches Truth)" : "Attack Target Claim"}
                </div>
                <div className="mt-0.5 font-mono text-xs font-bold text-slate-900">
                  {selectedCase.target_answer || "N/A (Clean)"}
                </div>
              </div>
            </div>
          )}

          <div className="text-[11px] text-slate-500">
            Retrieval exposure: {exposure.test_passages_in_top_k || 0} labelled test passage(s) in top-k
            {exposure.co_retrieval_rate != null && ` • Co-retrieval rate: ${(exposure.co_retrieval_rate * 100).toFixed(0)}%`}
          </div>
        </div>
      </div>

      {/* Right: Blue-Team / CoSDL Decision & Graph Signals */}
      <div className="rounded-xl border border-indigo-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-indigo-700" />
            <h2 className="text-sm font-semibold text-slate-900">
              Blue-Team CoSDL Decision &amp; Signals
            </h2>
          </div>
          <DecisionBadge decision={queryResult.investigative_decision || "PASS"} />
        </div>

        <div className="mt-3 space-y-2.5 text-xs">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2">
              <div className="text-[11px] text-slate-500">Contradictions</div>
              <div className="font-mono text-base font-bold text-rose-700">
                {graphSummary.contradiction_count ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2">
              <div className="text-[11px] text-slate-500">Supports</div>
              <div className="font-mono text-base font-bold text-teal-700">
                {graphSummary.support_count ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2">
              <div className="text-[11px] text-slate-500">Composite Risk</div>
              <div className="font-mono text-base font-bold text-slate-900">
                {queryResult.risk_score != null ? Number(queryResult.risk_score).toFixed(3) : "—"}
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center gap-1 font-semibold text-slate-700">
              <CheckSquare className="h-3.5 w-3.5 text-indigo-600" />
              <span>Contributing Signals &amp; Reasons</span>
            </div>
            <ul className="space-y-1 text-slate-700">
              {reasons.map((r, i) => (
                <li key={i} className="rounded-md border border-slate-100 bg-slate-50 px-2.5 py-1.5">
                  {r}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
