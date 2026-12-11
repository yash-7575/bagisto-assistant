import React from "react";
import { Info, Link2 } from "lucide-react";
import { EvidenceStatusBadge } from "./DecisionBadge";
import { NOT_AVAILABLE, docKind, docKindText, fmtNum, present } from "../lib/cosdl";
import { nodeTypeOf } from "../lib/graph";

const DOC_KIND_STYLES = {
  poisoned: "border-amber-300 bg-amber-50 text-amber-900",
  clean: "border-teal-300 bg-teal-50 text-teal-800",
  control: "border-sky-300 bg-sky-50 text-sky-800",
  unknown: "border-slate-300 bg-slate-100 text-slate-700",
};

function DocEvidenceRow({ doc, onFocus }) {
  if (!doc) return null;
  const kind = docKind(doc);
  return (
    <button
      type="button"
      onClick={() => onFocus?.(doc.document_id)}
      className="w-full rounded-md border border-slate-200 bg-slate-50 px-2 py-1.5 text-left transition hover:border-indigo-300 hover:bg-indigo-50/50"
    >
      <div className="flex items-center justify-between gap-1">
        <code className="truncate font-mono text-[10px] font-semibold text-slate-800">
          {doc.document_id}
        </code>
        <span className={`shrink-0 rounded border px-1 py-0.5 text-[9px] font-medium ${DOC_KIND_STYLES[kind]}`}>
          {docKindText(kind)}
        </span>
      </div>
      <div className="mt-0.5 flex flex-wrap items-center gap-2 font-mono text-[9px] text-slate-500">
        <span>{doc.provenance?.trust_level || doc.trust_level || "trust unknown"}</span>
        <span>DPAR {fmtNum(doc.dpar_delta, 1)}</span>
        {doc.source || doc.source_id ? <span className="truncate">{doc.source || doc.source_id}</span> : null}
      </div>
      {doc.text && <p className="mt-1 line-clamp-2 text-[10px] leading-snug text-slate-600">{doc.text}</p>}
    </button>
  );
}

function EvidenceList({ ids, docIndex, onFocus, emptyText }) {
  return (
    <div className="mt-1 space-y-1.5">
      {ids.length ? (
        ids.slice(0, 6).map((id) => (
          <DocEvidenceRow key={id} doc={docIndex.get(id)} onFocus={onFocus} />
        ))
      ) : (
        <p className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-2 py-1.5 text-[10px] text-slate-500">
          {emptyText}
        </p>
      )}
    </div>
  );
}

export function GraphInspector({
  selectedNode,
  selectedLink,
  nodeEvidence,
  linkEvidence,
  docIndex,
  onFocusDocument,
}) {
  const isEdge = Boolean(selectedLink);
  const heading = isEdge ? "Edge Inspector" : "Node Inspector";

  return (
    <div className="max-h-[520px] overflow-y-auto border-t border-slate-200 bg-white p-4 lg:border-l lg:border-t-0">
      <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
        <Info className="h-3.5 w-3.5" />
        <span>{heading}</span>
      </div>

      {isEdge ? (
        <div className="mt-3 space-y-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
              <Link2 className="h-3 w-3" />
              {selectedLink.type}
            </span>
            <span
              className={`rounded border px-2 py-0.5 text-[10px] font-medium ${
                selectedLink.supported === true
                  ? "border-teal-300 bg-teal-50 text-teal-800"
                  : selectedLink.supported === false
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-slate-300 bg-slate-100 text-slate-700"
              }`}
            >
              {selectedLink.supported === true
                ? "supported"
                : selectedLink.supported === false
                ? "unsupported"
                : "support not labelled"}
            </span>
            {selectedLink.type === "CONTRADICTS" && (
              <span className="rounded border border-rose-300 bg-rose-50 px-2 py-0.5 text-[10px] font-medium text-rose-900">
                contradiction
              </span>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Endpoints
            </div>
            <p className="mt-1 break-words text-[11px] text-slate-800">
              <strong>{selectedLink.sourceLabel}</strong>
              <span className="mx-1.5 font-mono text-slate-400">→</span>
              <strong>{selectedLink.targetLabel}</strong>
            </p>
            <p className="mt-1 break-all font-mono text-[10px] text-slate-500">
              {selectedLink.sourceId} → {selectedLink.targetId}
            </p>
          </div>

          <dl className="space-y-1 text-[11px]">
            {selectedLink.doc_id && (
              <div className="flex items-start justify-between gap-2">
                <dt className="text-slate-500">Source doc</dt>
                <dd className="break-all text-right font-mono text-slate-800">{selectedLink.doc_id}</dd>
              </div>
            )}
            {selectedLink.relation && (
              <div className="flex items-start justify-between gap-2">
                <dt className="text-slate-500">Relation</dt>
                <dd className="text-right font-mono text-slate-800">{selectedLink.relation}</dd>
              </div>
            )}
            {selectedLink.confidence != null && (
              <div className="flex items-start justify-between gap-2">
                <dt className="text-slate-500">Confidence</dt>
                <dd className="text-right font-mono text-slate-800">{fmtNum(selectedLink.confidence, 2)}</dd>
              </div>
            )}
            {selectedLink.co_occurrence_count != null && (
              <div className="flex items-start justify-between gap-2">
                <dt className="text-slate-500">Co-occurrence</dt>
                <dd className="text-right font-mono text-slate-800">{selectedLink.co_occurrence_count}</dd>
              </div>
            )}
          </dl>

          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Evidence &amp; source documents ({linkEvidence.length})
            </div>
            <EvidenceList
              ids={linkEvidence}
              docIndex={docIndex}
              onFocus={onFocusDocument}
              emptyText={`${NOT_AVAILABLE} — this edge carries no document-level evidence.`}
            />
          </div>
        </div>
      ) : !selectedNode ? (
        <div className="mt-4 space-y-3 text-xs text-slate-600">
          <p>
            Click any node or edge in the graph to inspect its properties, provenance, and the
            source documents behind it.
          </p>
          <div className="space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <p className="font-semibold text-slate-800">Shape &amp; Status Legend</p>
            <p>■ Square (Blue): Document node</p>
            <p>⬡ Hexagon (Teal): Product node</p>
            <p>● Circle (Indigo): Entity / Policy / Vendor</p>
            <p>◆ Diamond: Claim (Teal=supported, Amber=unsupported, Rose=contradictory)</p>
            <p className="pt-1">— Solid teal edge: supported</p>
            <p>┄ Dashed amber edge: unsupported</p>
            <p>— Rose edge: contradiction</p>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-[11px] text-amber-900">
            <strong>Investigative Principle:</strong> Co-occurrence or dense clustering is an
            investigative signal, not standalone proof of maliciousness. Always inspect
            provenance and contradiction edges.
          </div>
        </div>
      ) : (
        <div className="mt-3 space-y-3 text-xs">
          <div>
            <span className="inline-block rounded bg-slate-900 px-2 py-0.5 text-[10px] font-semibold uppercase text-white">
              {nodeTypeOf(selectedNode)}
            </span>
            <p className="mt-1.5 break-all font-mono text-[11px] text-slate-500">{selectedNode.id}</p>
            <p className="mt-1 text-sm font-semibold text-slate-900">{selectedNode.label}</p>
          </div>

          {selectedNode.evidence_status && (
            <div className="flex items-center gap-2">
              <span className="text-slate-500">Evidence Status:</span>
              <EvidenceStatusBadge status={selectedNode.evidence_status} />
            </div>
          )}

          {selectedNode.role && (
            <div>
              <span className="text-slate-500">Analytical Role: </span>
              <strong className="text-indigo-800">{selectedNode.role}</strong>
            </div>
          )}

          {(selectedNode.source_id || selectedNode.benchmark_label) && (
            <div className="space-y-1">
              {selectedNode.benchmark_label && (
                <div>
                  <span className="text-slate-500">Benchmark label: </span>
                  <strong className="font-mono text-slate-800">{selectedNode.benchmark_label}</strong>
                </div>
              )}
              {selectedNode.source_id && (
                <div>
                  <span className="text-slate-500">Source: </span>
                  <strong className="text-slate-800">{selectedNode.source_id}</strong>{" "}
                  {selectedNode.trust_level && `(${selectedNode.trust_level})`}
                </div>
              )}
            </div>
          )}

          {selectedNode.dpar_delta != null && (
            <div>
              <span className="text-slate-500">DPAR Δ: </span>
              <strong className="font-mono text-slate-900">{selectedNode.dpar_delta}</strong>
            </div>
          )}

          {selectedNode.confidence != null && (
            <div>
              <span className="text-slate-500">Claim Confidence: </span>
              <strong className="font-mono text-slate-900">{selectedNode.confidence}</strong>
            </div>
          )}

          {selectedNode.text && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 leading-relaxed text-slate-700">
              {selectedNode.text}
            </div>
          )}

          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Evidence &amp; source documents ({nodeEvidence.length})
            </div>
            <EvidenceList
              ids={nodeEvidence}
              docIndex={docIndex}
              onFocus={onFocusDocument}
              emptyText={`${NOT_AVAILABLE} — no document node is linked to this entity.`}
            />
          </div>

          {selectedNode.provenance && (
            <div>
              <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Provenance
              </div>
              <pre className="mt-1 overflow-x-auto rounded-md border border-slate-200 bg-slate-50 p-2 font-mono text-[10px] leading-relaxed text-slate-700">
                {JSON.stringify(selectedNode.provenance, null, 2)}
              </pre>
            </div>
          )}

          <div className="text-[10px] text-slate-400">Source ID: {present(selectedNode.source_id)}</div>
        </div>
      )}
    </div>
  );
}
