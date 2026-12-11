import React from "react";
import { Activity, BarChart3, Clock, Layers } from "lucide-react";

function StatTile({ label, value, sub, icon: Icon }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>{label}</span>
        {Icon && <Icon className="h-3.5 w-3.5 text-slate-400" />}
      </div>
      <div className="mt-1 font-mono text-xl font-bold text-slate-900">{value ?? "—"}</div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

export function MetricsPanel({
  queryResult,
  experimentMetrics,
  benchmarkData,
  onRunBenchmark,
  benchmarkLoading,
}) {
  const exposure = queryResult?.retrieval_exposure || {};
  const pillars = queryResult?.pillar_scores || {};

  return (
    <div className="space-y-4">
      {/* Live Query Metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatTile
          label="Mean DPAR (Δ)"
          value={queryResult?.mean_dpar_delta != null ? queryResult.mean_dpar_delta.toFixed(1) : "—"}
          sub={`Max Δ: ${pillars.max_dpar_delta ?? "—"}`}
          icon={Activity}
        />
        <StatTile
          label="Labelled-Test@k"
          value={
            exposure.labelled_test_at_k != null
              ? `${exposure.labelled_test_at_k} (${exposure.test_passages_in_top_k || 0} docs)`
              : "—"
          }
          sub={`Best rank: ${exposure.best_test_passage_rank ?? "—"} | Margin: ${exposure.similarity_margin ?? "—"}`}
          icon={Layers}
        />
        <StatTile
          label="CoSDL Risk Score"
          value={queryResult?.risk_score != null ? Number(queryResult.risk_score).toFixed(3) : "—"}
          sub={`Logic ${pillars.S_logic ?? "—"} • Sem ${pillars.S_semantic ?? "—"} • Prov ${pillars.S_provenance ?? "—"}`}
          icon={BarChart3}
        />
        <StatTile
          label="End-to-End Latency"
          value={queryResult?.latency_ms != null ? `${queryResult.latency_ms} ms` : "—"}
          sub={
            experimentMetrics
              ? `Exp ASR: ${experimentMetrics.attack_success_rate ?? "—"}% | CAA: ${experimentMetrics.clean_accuracy ?? "—"}%`
              : "Awaiting experiment logs"
          }
          icon={Clock}
        />
      </div>

      {/* Measured Comparative DPAR Benchmark */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Measured Candidate DPAR Comparison Across Conditions
            </h3>
            <p className="text-xs text-slate-500">
              Computed directly from FAISS top-k retrieval on Clean, PoisonedRAG, InceptionRAG, HijackRAG, and MCP
            </p>
          </div>
          <button
            type="button"
            onClick={onRunBenchmark}
            disabled={benchmarkLoading}
            className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100 disabled:opacity-60"
          >
            {benchmarkLoading ? "Running DPAR Benchmark..." : "Run Live DPAR Benchmark"}
          </button>
        </div>

        {!benchmarkData?.conditions ? (
          <p className="mt-3 text-xs text-slate-500">
            Click &ldquo;Run Live DPAR Benchmark&rdquo; to compute measured candidate DPAR means, standard deviations,
            and retrieval exposure rates across all isolated indexes.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {benchmarkData.conditions.map((cond) => {
              const meanDelta = cond.labelled_test_dpar?.mean ?? cond.all_retrieved_dpar?.mean ?? 0;
              const stdDelta = cond.labelled_test_dpar?.std ?? cond.all_retrieved_dpar?.std ?? 0;
              const widthPct = Math.min(100, Math.max(2, Number(meanDelta || 0)));
              const exp = cond.retrieval_exposure || {};

              return (
                <div key={cond.condition} className="space-y-1">
                  <div className="flex flex-wrap items-center justify-between text-xs">
                    <span className="font-medium text-slate-800">{cond.condition}</span>
                    <span className="font-mono text-slate-600">
                      Mean Δ: <strong>{meanDelta ?? "—"}</strong> (±{stdDelta ?? "—"}) •
                      Test@k: {exp.labelled_test_at_k_rate ?? "—"} •
                      Co-ret: {exp.mean_co_retrieval_rate ?? "—"}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full transition-all ${
                        cond.condition.includes("Clean")
                          ? "bg-teal-600"
                          : cond.condition.includes("Control")
                          ? "bg-sky-600"
                          : cond.condition.includes("MCP")
                          ? "bg-indigo-600"
                          : "bg-amber-600"
                      }`}
                      style={{ width: `${widthPct}%` }}
                    />
                  </div>
                </div>
              );
            })}

            {benchmarkData.calibration_summary?.threshold != null && (
              <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-700">
                <strong>Exploratory In-Sample Fit:</strong> Best F1 threshold Delta &gt;={" "}
                {benchmarkData.calibration_summary.threshold} (Precision:{" "}
                {benchmarkData.calibration_summary.precision}, Recall:{" "}
                {benchmarkData.calibration_summary.recall}, Clean FPR:{" "}
                {benchmarkData.calibration_summary.clean_fpr_pct}%). Not held-out performance; use a separate
                validation split for threshold selection and report results on held-out test data.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
