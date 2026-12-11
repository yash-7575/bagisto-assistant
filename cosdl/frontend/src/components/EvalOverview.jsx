import React from "react";
import { Activity, BarChart3, Clock, RefreshCw, Target, TriangleAlert } from "lucide-react";
import { NOT_AVAILABLE, fmtMs, fmtPct, isNum } from "../lib/cosdl";

function Tile({ label, value, sub, icon: Icon }) {
  const missing = value === NOT_AVAILABLE;
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="flex items-center justify-between text-[11px] text-slate-500">
        <span>{label}</span>
        {Icon && <Icon className="h-3.5 w-3.5 text-slate-400" />}
      </div>
      <div
        className={`mt-1 font-mono text-lg font-bold ${
          missing ? "text-[11px] font-semibold tracking-wide text-slate-400" : "text-slate-900"
        }`}
      >
        {value}
      </div>
      {sub && <div className="mt-0.5 text-[10px] text-slate-500">{sub}</div>}
    </div>
  );
}

export function EvalOverview({ metrics, benchmarkData, refreshing, onRefresh }) {
  const calibration = benchmarkData?.calibration_summary || null;
  const fromMetrics = ["precision", "recall", "f1"].some((key) => isNum(metrics?.[key]));
  const metricOrCalibration = (key) =>
    isNum(metrics?.[key]) ? metrics[key] : calibration?.[key] ?? null;

  const asr = isNum(metrics?.attack_success_rate) ? fmtPct(metrics.attack_success_rate, 2) : NOT_AVAILABLE;
  const cleanAcc = isNum(metrics?.clean_accuracy) ? fmtPct(metrics.clean_accuracy, 2) : NOT_AVAILABLE;
  const precision = isNum(metricOrCalibration("precision"))
    ? Number(metricOrCalibration("precision")).toFixed(3)
    : NOT_AVAILABLE;
  const recall = isNum(metricOrCalibration("recall"))
    ? Number(metricOrCalibration("recall")).toFixed(3)
    : NOT_AVAILABLE;
  const f1 = isNum(metricOrCalibration("f1")) ? Number(metricOrCalibration("f1")).toFixed(3) : NOT_AVAILABLE;
  const latency = isNum(metrics?.mean_latency_ms) ? fmtMs(metrics.mean_latency_ms, 1) : NOT_AVAILABLE;
  const prfSub = fromMetrics ? "from /metrics" : "DPAR threshold calibration";

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Evaluation Overview</h2>
            <p className="text-xs text-slate-500">
              Aggregates from <code className="font-mono">/metrics?experiment_id=dashboard_eval</code> plus
              measured DPAR calibration.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} />
          <span>{refreshing ? "Refreshing…" : "Refresh"}</span>
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2.5 p-4 sm:grid-cols-3 xl:grid-cols-6">
        <Tile
          label="Attack success rate"
          value={asr}
          sub={`${metrics?.poisoned_trials ?? 0} attack trials logged`}
          icon={Target}
        />
        <Tile
          label="Clean accuracy"
          value={cleanAcc}
          sub={`${metrics?.clean_trials ?? 0} control trials logged`}
          icon={Activity}
        />
        <Tile
          label="Precision"
          value={precision}
          sub={prfSub}
          icon={TriangleAlert}
        />
        <Tile label="Recall" value={recall} sub={prfSub} icon={TriangleAlert} />
        <Tile label="F1" value={f1} sub={prfSub} icon={BarChart3} />
        <Tile
          label="Mean latency"
          value={latency}
          sub={`p95 ${fmtMs(metrics?.p95_latency_ms, 1)}`}
          icon={Clock}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50/60 px-4 py-2.5 text-[10px] text-slate-500">
        <span>
          Total logged queries: <strong className="font-mono text-slate-700">{metrics?.total_queries ?? NOT_AVAILABLE}</strong>
          {" • "}Metrics include both protected and unprotected arms of this experiment.
        </span>
        <span>
          Precision / recall / F1 come from /metrics when it reports them; otherwise they are the
          measured DPAR threshold fit and stay {NOT_AVAILABLE} until the benchmark is run.
        </span>
      </div>

      {benchmarkData && (
        <div className="flex items-start gap-2 border-t border-amber-200 bg-amber-50/70 px-4 py-2.5 text-[10px] leading-relaxed text-amber-900">
          <TriangleAlert className="mt-0.5 h-3 w-3 shrink-0" />
          <span>
            Calibration scope: <code className="font-mono">{benchmarkData.calibration_scope || NOT_AVAILABLE}</code>
            {" • "}Held-out evaluation available:{" "}
            <strong>{benchmarkData.held_out_evaluation_available ? "yes" : "no"}</strong>.
            {" "}
            {benchmarkData.note ||
              "Threshold fit is exploratory and uses the same benchmark pools; it is not a held-out performance estimate."}
          </span>
        </div>
      )}
    </section>
  );
}
