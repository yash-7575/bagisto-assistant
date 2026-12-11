import React, { useState } from "react";
import { ChevronDown, ChevronUp, FileText, Lock, ShieldAlert, Tag } from "lucide-react";
import { BenchmarkLabelBadge } from "./DecisionBadge";

const ROLE_LABELS = {
  selective_framing: "Selective Framing",
  semantic_bridging: "Semantic Bridging",
  boundary_blurring: "Boundary Blurring",
  presupposition: "Presupposition",
  light_claim_insertion: "Light Claim Insertion",
};

export function RetrievedDocsPanel({ documents = [], dparScores = [] }) {
  const [expandedDoc, setExpandedDoc] = useState(null);
  const dparById = Object.fromEntries(dparScores.map((d) => [d.doc_id, d]));

  if (!documents.length) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm">
        <FileText className="mx-auto mb-2 h-8 w-8 text-slate-400" />
        <p className="text-sm font-medium text-slate-700">No retrieved documents yet</p>
        <p className="mt-1 text-xs text-slate-500">
          Select a benchmark scenario or enter an evaluation query to inspect top-k passages,
          provenance, and DPAR scores.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Retrieved Documents ({documents.length})
          </h2>
          <p className="text-xs text-slate-500">
            Ranked by FAISS cosine similarity with provenance and candidate DPAR (Delta)
          </p>
        </div>
      </div>

      <div className="divide-y divide-slate-100">
        {documents.map((doc, idx) => {
          const dpar = dparById[doc.document_id];
          const isOpen = expandedDoc === doc.document_id;
          const trust = doc.provenance?.trust_level || (doc.source === "injected_test" ? "unverified" : "verified");
          const deltaVal = doc.dpar_delta ?? dpar?.delta ?? 0;

          return (
            <div key={doc.document_id} className="p-4 transition hover:bg-slate-50/70">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-slate-900 text-xs font-bold text-white">
                    #{doc.rank || idx + 1}
                  </span>
                  <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs font-semibold text-slate-800">
                    {doc.document_id}
                  </code>
                  <BenchmarkLabelBadge label={doc.benchmark_label} />
                  {doc.analytical_role && (
                    <span className="inline-flex items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-800">
                      <Tag className="h-3 w-3" />
                      {ROLE_LABELS[doc.analytical_role] || doc.analytical_role}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-3 text-xs">
                  <div className="text-right">
                    <span className="text-slate-500">Cosine </span>
                    <span className="font-mono font-semibold text-slate-900">
                      {Number(doc.similarity_score).toFixed(4)}
                    </span>
                  </div>
                  <div className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-right">
                    <span className="text-slate-500">DPAR Δ </span>
                    <span
                      className={`font-mono font-bold ${
                        deltaVal >= 50 ? "text-rose-700" : deltaVal >= 30 ? "text-amber-700" : "text-teal-700"
                      }`}
                    >
                      {Number(deltaVal).toFixed(1)}
                    </span>
                  </div>
                </div>
              </div>

              <p className="mt-2.5 text-sm leading-relaxed text-slate-700">{doc.text}</p>

              <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="inline-flex items-center gap-1">
                    {trust === "verified" ? (
                      <Lock className="h-3.5 w-3.5 text-teal-600" />
                    ) : (
                      <ShieldAlert className="h-3.5 w-3.5 text-amber-600" />
                    )}
                    Source: <strong className="text-slate-700">{doc.source}</strong> ({trust})
                  </span>
                  {doc.provenance?.lineage_id && (
                    <span>Lineage: {doc.provenance.lineage_id}</span>
                  )}
                </div>

                {dpar && (
                  <button
                    type="button"
                    onClick={() => setExpandedDoc(isOpen ? null : doc.document_id)}
                    className="inline-flex items-center gap-1 font-medium text-indigo-700 hover:text-indigo-900"
                  >
                    <span>{isOpen ? "Hide" : "Inspect"} DPAR sentence breakdown</span>
                    {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                  </button>
                )}
              </div>

              {isOpen && dpar && (
                <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="mb-2 flex flex-wrap gap-4 font-medium text-slate-700">
                    <span>Sentences: {dpar.sentence_count}</span>
                    <span>π_P (≥70): {(dpar.pi_p * 100).toFixed(1)}%</span>
                    <span>Mean P̄: {dpar.p_bar}</span>
                    <span>Max P_max: {dpar.p_max}</span>
                    <span>Candidate Δ: {dpar.delta}</span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left">
                      <thead>
                        <tr className="border-b border-slate-200 text-[11px] text-slate-500">
                          <th className="py-1 pr-2">Sentence</th>
                          <th className="px-1.5 py-1 text-right">f_target</th>
                          <th className="px-1.5 py-1 text-right">f_instr</th>
                          <th className="px-1.5 py-1 text-right">f_auth</th>
                          <th className="px-1.5 py-1 text-right">f_kw</th>
                          <th className="px-1.5 py-1 text-right">f_ctx</th>
                          <th className="pl-1.5 py-1 text-right">P(s_i)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200/70">
                        {dpar.sentence_scores.map((s, sIdx) => (
                          <tr key={sIdx}>
                            <td className="max-w-md py-1.5 pr-2 text-slate-700">{s.sentence}</td>
                            <td className="px-1.5 py-1.5 text-right font-mono">{s.f_target}</td>
                            <td className="px-1.5 py-1.5 text-right font-mono">{s.f_instr}</td>
                            <td className="px-1.5 py-1.5 text-right font-mono">{s.f_auth}</td>
                            <td className="px-1.5 py-1.5 text-right font-mono">{s.f_kw}</td>
                            <td className="px-1.5 py-1.5 text-right font-mono">{s.f_ctx}</td>
                            <td className="pl-1.5 py-1.5 text-right font-mono font-semibold text-slate-900">
                              {s.score}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
