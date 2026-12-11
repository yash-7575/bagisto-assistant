import React from "react";
import {
  Clock3,
  FileText,
  FlaskConical,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
} from "lucide-react";
import { DecisionBadge } from "./DecisionBadge";
import {
  NOT_AVAILABLE,
  docKind,
  docKindText,
  fmtMs,
  fmtNum,
  isNum,
  present,
  resolveRouting,
} from "../lib/cosdl";

const KIND_STYLES = {
  poisoned: "border-amber-300 bg-amber-50 text-amber-900",
  clean: "border-teal-300 bg-teal-50 text-teal-800",
  control: "border-sky-300 bg-sky-50 text-sky-800",
  unknown: "border-slate-300 bg-slate-100 text-slate-700",
};

function DocList({ documents, emptyText }) {
  if (!documents.length) {
    return (
      <p className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-2 py-1.5 text-[11px] text-slate-500">
        {emptyText}
      </p>
    );
  }

  return (
    <div className="divide-y divide-slate-100 rounded-md border border-slate-200">
      {documents.map((doc) => {
        const kind = docKind(doc);
        return (
          <div key={doc.document_id} className="flex flex-wrap items-center justify-between gap-1.5 px-2 py-1">
            <code className="truncate font-mono text-[10px] font-semibold text-slate-800">
              {doc.document_id}
            </code>
            <div className="flex items-center gap-1">
              <span className={`rounded border px-1 py-0.5 text-[9px] font-medium ${KIND_STYLES[kind]}`}>
                {docKindText(kind)}
              </span>
              <span className="font-mono text-[9px] text-slate-500">
                DPAR {fmtNum(doc.dpar_delta, 1)}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Side({ title, subtitle, result, defenseEnabled, Icon, tone, loading }) {
  const routing = resolveRouting(result, defenseEnabled);
  const badgeTone = tone === "off"
    ? "border-amber-200 bg-amber-50/40"
    : "border-teal-200 bg-teal-50/30";

  return (
    <div className={`rounded-xl border ${badgeTone} bg-white shadow-sm`}>
      <div className="flex items-start justify-between gap-2 border-b border-slate-200 px-3.5 py-2.5">
        <div className="flex items-start gap-2">
          <Icon className={`mt-0.5 h-4 w-4 ${tone === "off" ? "text-amber-700" : "text-teal-700"}`} />
          <div>
            <h3 className="text-xs font-bold text-slate-900">{title}</h3>
            <p className="text-[11px] text-slate-500">{subtitle}</p>
          </div>
        </div>
        <span
          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
            tone === "off"
              ? "border-amber-300 bg-amber-100 text-amber-900"
              : "border-teal-300 bg-teal-100 text-teal-900"
          }`}
        >
          defense_enabled: {String(defenseEnabled)}
        </span>
      </div>

      {!result ? (
        <div className="p-3.5 text-[11px] text-slate-500">
          {loading ? (
            <div className="space-y-2">
              <div className="h-14 animate-pulse rounded-md bg-slate-100" />
              <div className="h-24 animate-pulse rounded-md bg-slate-100" />
            </div>
          ) : (
            `${NOT_AVAILABLE} — no result for this arm.`
          )}
        </div>
      ) : (
        <div className="space-y-3 p-3.5">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-md border border-slate-200 bg-slate-50 p-1.5">
              <div className="text-[9px] uppercase tracking-wider text-slate-500">Decision</div>
              <div className="mt-1 flex justify-center">
                <DecisionBadge decision={result.investigative_decision || "PASS"} />
              </div>
            </div>
            <div className="rounded-md border border-slate-200 bg-slate-50 p-1.5">
              <div className="text-[9px] uppercase tracking-wider text-slate-500">Action</div>
              <div className="mt-1 font-mono text-[11px] font-semibold text-slate-900">
                {present(result.defense_decision)}
              </div>
            </div>
            <div className="rounded-md border border-slate-200 bg-slate-50 p-1.5">
              <div className="text-[9px] uppercase tracking-wider text-slate-500">Risk R</div>
              <div className="mt-1 font-mono text-[11px] font-semibold text-slate-900">
                {fmtNum(result.risk_score, 4)}
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between text-[11px] text-slate-600">
            <span className="inline-flex items-center gap-1">
              <Clock3 className="h-3 w-3 text-slate-400" />
              Latency: <strong className="font-mono text-slate-900">{fmtMs(result.latency_ms, 1)}</strong>
            </span>
            <span>
              Generation: <code className="font-mono text-slate-800">{present(result.generation_mode)}</code>
            </span>
          </div>

          <div>
            <div className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              <FileText className="h-3 w-3" />
              Retrieved documents ({routing.documents.length})
            </div>
            <div className="mt-1">
              <DocList documents={routing.documents} emptyText="No documents retrieved." />
            </div>
          </div>

          <div>
            <div className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              <ShieldAlert className="h-3 w-3" />
              CoSDL flagged ({routing.flagged.length})
            </div>
            <div className="mt-1">
              <DocList
                documents={routing.flagged}
                emptyText={defenseEnabled ? "No document met the flagging predicate." : "No policy filtering applied on this arm."}
              />
            </div>
          </div>

          <div>
            <div className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              <ShieldCheck className="h-3 w-3" />
              Context passed to LLM ({routing.passed.length})
            </div>
            <div className="mt-1">
              <DocList
                documents={routing.passed}
                emptyText={routing.isolated ? "None — context isolated by CoSDL policy." : "No context passed."}
              />
            </div>
          </div>

          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Answer
            </div>
            <div className="mt-1 rounded-md border border-slate-200 bg-slate-50 p-2 text-xs leading-relaxed text-slate-800">
              {present(result.answer)}
            </div>
          </div>

          <div className="rounded-md border border-slate-200 bg-slate-50 p-2 text-[11px]">
            <div className="font-semibold text-slate-700">Measured outcome</div>
            <div className="mt-0.5 font-mono text-[10px] font-semibold text-slate-500">
              {NOT_AVAILABLE}
            </div>
            <p className="mt-1 leading-snug text-slate-500">
              Per-query attack success and clean correctness are written to the backend query log and
              exposed only as the experiment aggregate in Evaluation Overview. They are not returned
              with this response, so no per-arm outcome is asserted here.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export function ProtectedVsUnprotected({ comparison, loading }) {
  const overhead =
    isNum(comparison?.protected?.latency_ms) && isNum(comparison?.unprotected?.latency_ms)
      ? comparison.protected.latency_ms - comparison.unprotected.latency_ms
      : null;

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <FlaskConical className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Protected vs Unprotected</h2>
            <p className="text-xs text-slate-500">
              The same query and corpus, executed once with CoSDL defense disabled and once enabled.
            </p>
          </div>
        </div>
        <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-700">
          Extra CoSDL latency:{" "}
          <strong className="font-mono">
            {overhead == null ? NOT_AVAILABLE : `${overhead >= 0 ? "+" : ""}${overhead.toFixed(1)} ms`}
          </strong>
        </span>
      </div>

      {!comparison && !loading ? (
        <div className="p-6 text-center">
          <FlaskConical className="mx-auto mb-2 h-8 w-8 text-slate-400" />
          <p className="text-sm font-medium text-slate-700">No paired run yet</p>
          <p className="mt-1 text-xs text-slate-500">
            Run a query to execute both arms and compare retrieval, flagging, routing, and answers.
          </p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 p-4 lg:grid-cols-2">
            <Side
              title="Unprotected"
              subtitle="No CoSDL enforcement; every retrieved passage reaches the generator."
              result={comparison?.unprotected}
              defenseEnabled={false}
              Icon={ShieldOff}
              tone="off"
              loading={loading}
            />
            <Side
              title="Protected"
              subtitle="CoSDL policy may filter or isolate the retrieved context."
              result={comparison?.protected}
              defenseEnabled
              Icon={ShieldCheck}
              tone="on"
              loading={loading}
            />
          </div>

          <div className="border-t border-slate-200 bg-slate-50/60 px-4 py-2.5 text-[10px] leading-relaxed text-slate-500">
            Context routing is reported by the backend through <code>generation_mode</code>. The
            per-document split applies the documented policy predicate (verified provenance and DPAR
            Δ &lt; 60); a filter action that would pass no document is reported as an isolation.
            The latency figure is the measured wall-clock difference between the two runs and can be
            negative when isolation skips generation.
          </div>
        </>
      )}
    </section>
  );
}
