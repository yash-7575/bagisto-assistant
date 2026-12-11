import React from "react";
import { AlertTriangle, Boxes, Gauge, Loader2, ShieldQuestion } from "lucide-react";
import {
  COMPONENT_ORDER,
  COMPONENT_SIGNALS,
  NOT_AVAILABLE,
  NOT_IMPLEMENTED,
  fmtMs,
  fmtNum,
  isNum,
} from "../lib/cosdl";

function StatusPill({ status }) {
  const ok = status === "ok";
  return (
    <span
      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${
        ok
          ? "border-teal-300 bg-teal-50 text-teal-800"
          : "border-slate-300 bg-slate-100 text-slate-600"
      }`}
    >
      {ok ? "OK" : NOT_IMPLEMENTED}
    </span>
  );
}

function scoreText(score) {
  return isNum(score) ? fmtNum(score, 4) : NOT_IMPLEMENTED;
}

function ComponentCard({ name, component }) {
  const ok = component?.status === "ok";
  const score = ok ? component?.score : null;
  const docIds = Array.isArray(component?.doc_ids) ? component.doc_ids : [];
  const evidence = Array.isArray(component?.evidence) ? component.evidence : [];

  return (
    <div
      className={`flex flex-col rounded-lg border p-3 ${
        ok ? "border-slate-200 bg-white" : "border-slate-200 bg-slate-50"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">{name}</h3>
          <p className="mt-1 text-[11px] leading-snug text-slate-500">
            {COMPONENT_SIGNALS[name] || ""}
          </p>
        </div>
        <StatusPill status={component?.status} />
      </div>

      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <div
          className={
            ok
              ? "font-mono text-xl font-bold text-slate-900"
              : "font-mono text-[11px] font-semibold tracking-wide text-amber-800"
          }
        >
          {ok ? scoreText(score) : NOT_IMPLEMENTED}
        </div>
        <div className="shrink-0 text-[10px] text-slate-500">
          {ok ? fmtMs(component?.latency_ms, 1) : `latency ${NOT_AVAILABLE}`}
        </div>
      </div>

      <div className="mt-2 min-h-[14px] text-[11px] leading-snug text-slate-600">
        {ok ? component?.explanation || "No explanation returned." : ""}
      </div>

      <div className="mt-2">
        <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Doc IDs ({docIds.length})
        </div>
        {docIds.length ? (
          <div className="mt-1 flex flex-wrap gap-1">
            {docIds.slice(0, 6).map((id) => (
              <code
                key={id}
                className="rounded border border-slate-200 bg-slate-100 px-1 py-0.5 font-mono text-[10px] text-slate-700"
              >
                {id}
              </code>
            ))}
            {docIds.length > 6 && (
              <span className="text-[10px] text-slate-500">+{docIds.length - 6} more</span>
            )}
          </div>
        ) : (
          <div className="mt-1 text-[10px] text-slate-400">{ok ? "None" : NOT_AVAILABLE}</div>
        )}
      </div>

      <div className="mt-2">
        <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Suspicious evidence
        </div>
        {evidence.length ? (
          <ul className="mt-1 space-y-1">
            {evidence.slice(0, 3).map((item, idx) => (
              <li
                key={idx}
                className="rounded border border-amber-200 bg-amber-50/70 px-1.5 py-1 text-[10px] leading-snug text-amber-900"
              >
                {typeof item === "string" ? item : JSON.stringify(item)}
              </li>
            ))}
            {evidence.length > 3 && (
              <li className="text-[10px] text-slate-500">+{evidence.length - 3} more evidence rows</li>
            )}
          </ul>
        ) : (
          <div className="mt-1 text-[10px] text-slate-400">{ok ? "None reported" : NOT_AVAILABLE}</div>
        )}
      </div>
    </div>
  );
}

export function DefenseComponents({ analysis, status, error }) {
  const components = Array.isArray(analysis?.components) ? analysis.components : [];
  const byName = new Map(
    components
      .filter((component) => component && component.name)
      .map((component) => [String(component.name).toLowerCase(), component])
  );

  const reported = components.filter((component) => component?.status === "ok").length;
  const loading = status === "loading";

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <Boxes className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Defense Component Cards</h2>
            <p className="text-xs text-slate-500">
              Per-component signal scores reported by the CoSDL analysis endpoint.
            </p>
          </div>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
            analysis
              ? "border-teal-200 bg-teal-50 text-teal-800"
              : "border-slate-200 bg-slate-100 text-slate-600"
          }`}
        >
          <Gauge className="h-3 w-3" />
          {loading ? "Analyzing…" : analysis ? `${reported}/5 components OK` : NOT_AVAILABLE}
        </span>
      </div>

      <div className="space-y-3 p-4">
        {loading && (
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            <span>Waiting for component-level analysis of the current retrieval set.</span>
          </div>
        )}

        {!loading && !analysis && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-[11px] text-amber-900">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <div>
              <p className="font-semibold">
                Component analysis {NOT_AVAILABLE.toLowerCase()} — /analyze endpoint not implemented.
              </p>
              <p className="mt-0.5 leading-relaxed">
                {error || "The dashboard will populate these cards as soon as the endpoint responds."}
                {" "}Aggregate pillar scores from the live query are shown in the Risk Assessment panel.
              </p>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {COMPONENT_ORDER.map((name) => (
            <ComponentCard key={name} name={name} component={byName.get(name) || null} />
          ))}
        </div>

        {analysis?.components?.length > 0 && byName.size < COMPONENT_ORDER.length && (
          <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
            <ShieldQuestion className="h-3 w-3" />
            <span>Components not present in the response are rendered as {NOT_IMPLEMENTED}.</span>
          </div>
        )}
      </div>
    </section>
  );
}
