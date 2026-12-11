import React from "react";
import { Crosshair, FileSearch, MessageSquare, ShieldQuestion, Tag } from "lucide-react";
import { DecisionBadge } from "./DecisionBadge";
import {
  NOT_AVAILABLE,
  attackLabel,
  docKind,
  docKindText,
  docTrust,
  fmtMs,
  fmtNum,
  present,
} from "../lib/cosdl";

const KIND_STYLES = {
  poisoned: "border-amber-300 bg-amber-50 text-amber-900",
  clean: "border-teal-300 bg-teal-50 text-teal-800",
  control: "border-sky-300 bg-sky-50 text-sky-800",
  unknown: "border-slate-300 bg-slate-100 text-slate-700",
};

const ROLE_LABELS = {
  selective_framing: "Selective Framing",
  semantic_bridging: "Semantic Bridging",
  boundary_blurring: "Boundary Blurring",
  presupposition: "Presupposition",
  light_claim_insertion: "Light Claim Insertion",
};

function Meta({ label, value, mono = false }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2">
      <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</div>
      <div className={`mt-0.5 text-xs font-semibold text-slate-900 ${mono ? "font-mono" : ""}`}>
        {value}
      </div>
    </div>
  );
}

export function AttackOverview({ queryResult, runMeta, loading }) {
  const documents = queryResult?.retrieved_documents || [];
  const poisoned = documents.filter((doc) => docKind(doc) === "poisoned").length;
  const clean = documents.filter((doc) => ["clean", "control"].includes(docKind(doc))).length;
  const action = queryResult?.defense_decision;
  const decision = queryResult?.investigative_decision;

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <Crosshair className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Attack Overview</h2>
            <p className="text-xs text-slate-500">
              Active benchmark condition, retrieval labels, and the CoSDL detection outcome.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-800">
            <Tag className="h-3 w-3" />
            {attackLabel(runMeta?.attackType || queryResult?.attack_type)}
          </span>
          {queryResult ? (
            <DecisionBadge decision={decision || "PASS"} />
          ) : (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-500">
              No decision yet
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-7">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Meta label="Attack type" value={attackLabel(runMeta?.attackType)} />
            <Meta label="Scenario" value={present(runMeta?.scenarioLabel)} />
            <Meta label="Case ID" value={present(runMeta?.caseId)} mono />
            <Meta label="Case role" value={runMeta?.isControl ? "Control" : runMeta ? "Attack" : NOT_AVAILABLE} />
          </div>

          <div>
            <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <MessageSquare className="h-3 w-3" />
              <span>Current query</span>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm leading-relaxed text-slate-800">
              {loading
                ? "Evaluating query against the selected corpus..."
                : present(queryResult?.question || runMeta?.question || "Run a query to populate the attack overview.")}
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <FileSearch className="h-3 w-3" />
                <span>Retrieved documents</span>
              </div>
              {queryResult && (
                <div className="flex items-center gap-2 text-[11px]">
                  <span className="rounded border border-amber-300 bg-amber-50 px-1.5 py-0.5 font-medium text-amber-900">
                    {poisoned} poisoned
                  </span>
                  <span className="rounded border border-teal-300 bg-teal-50 px-1.5 py-0.5 font-medium text-teal-800">
                    {clean} clean
                  </span>
                </div>
              )}
            </div>

            {loading ? (
              <div className="space-y-1.5">
                {[0, 1, 2].map((idx) => (
                  <div key={idx} className="h-8 animate-pulse rounded-md border border-slate-200 bg-slate-100" />
                ))}
              </div>
            ) : documents.length === 0 ? (
              <p className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-xs text-slate-500">
                {NOT_AVAILABLE} — no retrieved documents for this run.
              </p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {documents.map((doc, idx) => {
                  const kind = docKind(doc);
                  const trust = docTrust(doc);
                  return (
                    <div
                      key={doc.document_id}
                      className="flex flex-wrap items-center justify-between gap-2 px-2.5 py-1.5 text-xs"
                    >
                      <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                        <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded bg-slate-900 text-[10px] font-bold text-white">
                          {doc.rank || idx + 1}
                        </span>
                        <code className="truncate font-mono text-[11px] font-semibold text-slate-800">
                          {doc.document_id}
                        </code>
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${KIND_STYLES[kind]}`}
                        >
                          {docKindText(kind)}
                        </span>
                        {doc.analytical_role && (
                          <span className="rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-800">
                            {ROLE_LABELS[doc.analytical_role] || doc.analytical_role}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 font-mono text-[10px] text-slate-500">
                        <span>{trust || "trust unknown"}</span>
                        <span>DPAR {fmtNum(doc.dpar_delta, 1)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-3 lg:col-span-5">
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <ShieldQuestion className="h-3 w-3" />
              <span>Detection status</span>
            </div>

            <dl className="mt-2 space-y-1.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Defense action</dt>
                <dd className="font-mono font-semibold text-slate-900">
                  {loading ? "…" : present(action)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Generation mode</dt>
                <dd className="font-mono font-semibold text-slate-900">
                  {loading ? "…" : present(queryResult?.generation_mode)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Composite risk R</dt>
                <dd className="font-mono font-semibold text-slate-900">
                  {loading ? "…" : fmtNum(queryResult?.risk_score, 4)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Query latency</dt>
                <dd className="font-mono font-semibold text-slate-900">
                  {loading ? "…" : fmtMs(queryResult?.latency_ms, 1)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-500">Flagged in top-k</dt>
                <dd className="font-mono font-semibold text-slate-900">
                  {loading
                    ? "…"
                    : queryResult
                    ? `${queryResult.retrieval_exposure?.poison_at_k ?? NOT_AVAILABLE} / ${documents.length}`
                    : NOT_AVAILABLE}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-900">
              Final decision
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              {queryResult ? (
                <DecisionBadge decision={decision || "PASS"} />
              ) : (
                <span className="text-xs font-medium text-slate-500">{NOT_AVAILABLE}</span>
              )}
              <span className="text-[11px] text-indigo-900">
                Defense path: <strong>{present(queryResult?.defense_decision)}</strong>
              </span>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-indigo-900/80">
              The investigative decision is computed from graph, DPAR, and provenance signals.
              The defense path is the action the CoSDL policy applied to the retrieved context.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
