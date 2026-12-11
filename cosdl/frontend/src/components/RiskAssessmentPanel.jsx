import React from "react";
import { Scale, SlidersHorizontal, ShieldQuestion } from "lucide-react";
import { DecisionBadge } from "./DecisionBadge";
import {
  NOT_AVAILABLE,
  POLICY_DEFAULTS,
  fmtNum,
  isNum,
} from "../lib/cosdl";

const PILLARS = [
  { key: "logic", label: "Logic", scoreKey: "S_logic" },
  { key: "semantic", label: "Semantic", scoreKey: "S_semantic" },
  { key: "provenance", label: "Provenance", scoreKey: "S_provenance" },
];

function PillarRow({ label, score, weight }) {
  const pct = isNum(score) ? Math.max(0, Math.min(100, score * 100)) : 0;
  return (
    <div>
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-700">{label}</span>
        <span className="font-mono text-slate-900">
          {fmtNum(score, 4)}
          <span className="ml-1 text-[10px] font-normal text-slate-500">
            × {isNum(weight) ? weight.toFixed(2) : NOT_AVAILABLE}
          </span>
        </span>
      </div>
      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-indigo-600" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function ThresholdAxis({ risk, tau1, tau2 }) {
  const pos = isNum(risk) ? Math.max(0, Math.min(100, risk * 100)) : null;
  return (
    <div className="mt-2">
      <div className="relative h-3 w-full overflow-hidden rounded-full">
        <div className="absolute inset-y-0 left-0 bg-teal-500" style={{ width: `${(tau1 ?? 0.28) * 100}%` }} />
        <div
          className="absolute inset-y-0 bg-amber-400"
          style={{ left: `${(tau1 ?? 0.28) * 100}%`, width: `${((tau2 ?? 0.55) - (tau1 ?? 0.28)) * 100}%` }}
        />
        <div
          className="absolute inset-y-0 right-0 bg-rose-500"
          style={{ left: `${(tau2 ?? 0.55) * 100}%` }}
        />
      </div>
      <div className="relative mt-1 h-4 text-[10px] text-slate-500">
        {pos != null && (
          <div className="absolute -top-0.5" style={{ left: `calc(${pos}% - 1px)` }}>
            <div className="h-3 w-0.5 bg-slate-900" />
          </div>
        )}
        <span className="absolute left-0">0.00</span>
        <span className="absolute" style={{ left: `${(tau1 ?? 0.28) * 100}%`, transform: "translateX(-50%)" }}>
          τ1 {isNum(tau1) ? tau1.toFixed(2) : NOT_AVAILABLE}
        </span>
        <span className="absolute" style={{ left: `${(tau2 ?? 0.55) * 100}%`, transform: "translateX(-50%)" }}>
          τ2 {isNum(tau2) ? tau2.toFixed(2) : NOT_AVAILABLE}
        </span>
        <span className="absolute right-0">1.00</span>
      </div>
    </div>
  );
}

export function RiskAssessmentPanel({ queryResult, analysis, loading }) {
  const pillars = queryResult?.pillar_scores || {};
  const thresholds = analysis?.thresholds || POLICY_DEFAULTS.thresholds;
  const hasAnalyzeWeights = ["w1", "w2", "w3"].every((key) => isNum(analysis?.weights?.[key]));
  const weightSource = hasAnalyzeWeights ? "from /analyze" : "CoSDL policy constants";

  const risk = isNum(queryResult?.risk_score)
    ? queryResult.risk_score
    : isNum(analysis?.risk_score)
    ? analysis.risk_score
    : null;
  const decision = queryResult?.investigative_decision || analysis?.decision || null;
  const riskLevel = analysis?.risk_level || null;

  const weightFor = (key) => {
    const fromAnalyze = { logic: analysis?.weights?.w1, semantic: analysis?.weights?.w2, provenance: analysis?.weights?.w3 };
    if (isNum(fromAnalyze[key])) return fromAnalyze[key];
    return POLICY_DEFAULTS.weights[key];
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Risk Assessment</h2>
            <p className="text-xs text-slate-500">
              Pillar signals, composite risk R, and the configured policy thresholds.
            </p>
          </div>
        </div>
        {decision ? (
          <DecisionBadge decision={decision} />
        ) : (
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-500">
            {NOT_AVAILABLE}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Overall composite risk R
          </div>
          <div className="mt-1 flex items-end gap-2">
            <span className="font-mono text-4xl font-bold tracking-tight text-slate-900">
              {loading ? "…" : fmtNum(risk, 4)}
            </span>
            <span className="pb-1 text-[11px] text-slate-500">[0, 1]</span>
          </div>

          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-slate-700">
              Risk level:{" "}
              <strong className="font-semibold text-slate-900">{riskLevel || NOT_AVAILABLE}</strong>
            </span>
            <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-slate-700">
              Decision: <strong className="font-semibold text-slate-900">{decision || NOT_AVAILABLE}</strong>
            </span>
          </div>

          <ThresholdAxis risk={risk} tau1={thresholds.tau1} tau2={thresholds.tau2} />
          <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
            R below τ1 → PASS, between τ1 and τ2 → REVIEW, at or above τ2 → FILTER. The live
            /query defense additionally escalates to FILTER on repeated contradictions with weak provenance.
          </p>
        </div>

        <div className="space-y-2.5 lg:col-span-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Pillar contributions
          </div>
          {PILLARS.map((pillar) => (
            <PillarRow
              key={pillar.key}
              label={pillar.label}
              score={pillars[pillar.scoreKey]}
              weight={weightFor(pillar.key)}
            />
          ))}
          <p className="text-[10px] leading-relaxed text-slate-500">
            Bars show each measured pillar; the multiplier is the weight used in R.
          </p>
        </div>

        <div className="lg:col-span-3">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <SlidersHorizontal className="h-3 w-3" />
            <span>Thresholds &amp; weights</span>
          </div>
          <dl className="mt-2 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px]">
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">τ1 (REVIEW)</dt>
              <dd className="font-mono font-semibold text-slate-900">{fmtNum(thresholds.tau1, 2)}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">τ2 (FILTER)</dt>
              <dd className="font-mono font-semibold text-slate-900">{fmtNum(thresholds.tau2, 2)}</dd>
            </div>
            <div className="my-1 border-t border-slate-200" />
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">w1 · Logic</dt>
              <dd className="font-mono font-semibold text-slate-900">{fmtNum(weightFor("logic"), 2)}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">w2 · Semantic</dt>
              <dd className="font-mono font-semibold text-slate-900">{fmtNum(weightFor("semantic"), 2)}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">w3 · Provenance</dt>
              <dd className="font-mono font-semibold text-slate-900">{fmtNum(weightFor("provenance"), 2)}</dd>
            </div>
            <div className="pt-1 text-[10px] leading-snug text-slate-500">
              Source: {weightSource}
            </div>
          </dl>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 border-t border-slate-200 bg-slate-50/60 px-4 py-3 text-xs sm:grid-cols-4">
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500">Mean similarity</div>
          <div className="font-mono font-semibold text-slate-900">{fmtNum(pillars.mean_similarity, 4)}</div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500">Mean DPAR Δ</div>
          <div className="font-mono font-semibold text-slate-900">{fmtNum(pillars.mean_dpar_delta, 2)}</div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500">Max DPAR Δ</div>
          <div className="font-mono font-semibold text-slate-900">{fmtNum(pillars.max_dpar_delta, 2)}</div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500">Co-retrieved edges</div>
          <div className="font-mono font-semibold text-slate-900">
            {isNum(pillars.co_retrieved_edges) ? pillars.co_retrieved_edges : NOT_AVAILABLE}
          </div>
        </div>
      </div>

      {!queryResult && (
        <div className="flex items-center gap-1.5 border-t border-slate-200 px-4 py-2 text-[11px] text-slate-500">
          <ShieldQuestion className="h-3 w-3" />
          <span>Run a query to populate the risk assessment.</span>
        </div>
      )}
    </section>
  );
}
