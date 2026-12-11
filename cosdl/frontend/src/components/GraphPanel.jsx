import React, { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { Filter, Info, Maximize2, Network, RefreshCw } from "lucide-react";
import { EvidenceStatusBadge } from "./DecisionBadge";

const NODE_COLORS = {
  Document: "#1d4ed8", // blue-700
  Product: "#0f766e",  // teal-700
  Entity: "#4338ca",   // indigo-700
  Claim_supported: "#0d9488",
  Claim_unsupported: "#d97706",
  Claim_contradictory: "#be123c",
  Claim_unknown: "#475569",
};

const EDGE_COLORS = {
  CONTRADICTS: "#be123c",
  SUPPORTS: "#0d9488",
  RETRIEVED_WITH: "#64748b",
  ASSERTS: "#d97706",
  MENTIONS: "#3b82f6",
  ABOUT: "#6366f1",
};

function getNodeColor(node) {
  if (node.node_type === "Claim") {
    return NODE_COLORS[`Claim_${node.evidence_status || "unknown"}`] || NODE_COLORS.Claim_unknown;
  }
  return NODE_COLORS[node.node_type] || "#475569";
}

export function GraphPanel({
  graphData,
  graphScope,
  onChangeScope,
  onRefreshFullGraph,
  neo4jStatus,
}) {
  const containerRef = useRef(null);
  const fgRef = useRef(null);
  const [dimensions, setDimensions] = useState({ width: 700, height: 420 });
  const [selectedNode, setSelectedNode] = useState(null);
  const [enabledNodeTypes, setEnabledNodeTypes] = useState({
    Document: true,
    Product: true,
    Entity: true,
    Claim: true,
  });
  const [enabledEdgeTypes, setEnabledEdgeTypes] = useState({
    MENTIONS: true,
    ASSERTS: true,
    ABOUT: true,
    SUPPORTS: true,
    CONTRADICTS: true,
    RETRIEVED_WITH: true,
  });

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const w = Math.max(320, Math.floor(entry.contentRect.width));
        setDimensions({ width: w, height: 430 });
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const filteredData = useMemo(() => {
    const rawNodes = graphData?.nodes || [];
    const rawLinks = graphData?.links || [];
    const nodes = rawNodes
      .filter((n) => enabledNodeTypes[n.node_type] !== false)
      .map((n) => ({ ...n }));
    const nodeIdSet = new Set(nodes.map((n) => n.id));
    const links = rawLinks
      .filter((l) => {
        const sid = typeof l.source === "object" ? l.source.id : l.source;
        const tid = typeof l.target === "object" ? l.target.id : l.target;
        return nodeIdSet.has(sid) && nodeIdSet.has(tid) && enabledEdgeTypes[l.type] !== false;
      })
      .map((l) => ({
        ...l,
        source: typeof l.source === "object" ? l.source.id : l.source,
        target: typeof l.target === "object" ? l.target.id : l.target,
      }));
    return { nodes, links };
  }, [graphData, enabledNodeTypes, enabledEdgeTypes]);

  useEffect(() => {
    setSelectedNode(null);
    const timer = setTimeout(() => {
      if (fgRef.current && filteredData.nodes.length) {
        fgRef.current.zoomToFit(350, 45);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [filteredData.nodes.length, graphScope]);

  const toggleNodeType = (t) =>
    setEnabledNodeTypes((prev) => ({ ...prev, [t]: !prev[t] }));
  const toggleEdgeType = (t) =>
    setEnabledEdgeTypes((prev) => ({ ...prev, [t]: !prev[t] }));

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <Network className="h-4 w-4 text-indigo-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Neo4j Document–Product–Entity–Claim Graph
            </h2>
            <p className="text-xs text-slate-500">
              {neo4jStatus?.neo4j_connected
                ? "Live Neo4j Bolt Driver Connected"
                : "Local Cypher-Equivalent Graph Store (Neo4j offline fallback)"}
              {" • "}
              {filteredData.nodes.length} nodes, {filteredData.links.length} edges
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => onChangeScope("query")}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                graphScope === "query"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Query Subgraph
            </button>
            <button
              type="button"
              onClick={() => {
                onChangeScope("full");
                onRefreshFullGraph();
              }}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                graphScope === "full"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Full MCP Graph
            </button>
          </div>

          <button
            type="button"
            onClick={() => fgRef.current?.zoomToFit(350, 40)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            title="Fit graph to view"
          >
            <Maximize2 className="h-3.5 w-3.5" />
            <span>Fit</span>
          </button>

          {graphScope === "full" && (
            <button
              type="button"
              onClick={onRefreshFullGraph}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Reload</span>
            </button>
          )}
        </div>
      </div>

      {/* Filters & Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/80 px-4 py-2 text-[11px]">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 font-semibold text-slate-600">
            <Filter className="h-3 w-3" /> Nodes:
          </span>
          {["Document", "Product", "Entity", "Claim"].map((t) => (
            <label key={t} className="inline-flex cursor-pointer items-center gap-1 text-slate-700">
              <input
                type="checkbox"
                checked={enabledNodeTypes[t]}
                onChange={() => toggleNodeType(t)}
                className="rounded border-slate-300 text-indigo-600"
              />
              <span
                className="inline-block h-2.5 w-2.5 rounded-sm"
                style={{ backgroundColor: NODE_COLORS[t] || NODE_COLORS.Claim_unsupported }}
              />
              <span>{t}</span>
            </label>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-600">Edges:</span>
          {["CONTRADICTS", "SUPPORTS", "RETRIEVED_WITH", "ASSERTS", "MENTIONS", "ABOUT"].map((e) => (
            <label key={e} className="inline-flex cursor-pointer items-center gap-1 text-slate-700">
              <input
                type="checkbox"
                checked={enabledEdgeTypes[e]}
                onChange={() => toggleEdgeType(e)}
                className="rounded border-slate-300 text-indigo-600"
              />
              <span
                className="inline-block h-1.5 w-3 rounded"
                style={{ backgroundColor: EDGE_COLORS[e] }}
              />
              <span>{e}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3">
        <div ref={containerRef} className="relative min-h-[430px] bg-slate-50/40 lg:col-span-2">
          {!filteredData.nodes.length ? (
            <div className="flex h-[430px] flex-col items-center justify-center p-6 text-center">
              <Network className="mb-2 h-8 w-8 text-slate-400" />
              <p className="text-sm font-medium text-slate-700">No graph nodes to display</p>
              <p className="mt-1 max-w-sm text-xs text-slate-500">
                Run a query above or click Full MCP Graph to visualize Document, Product, Entity, and Claim relationships.
              </p>
            </div>
          ) : (
            <ForceGraph2D
              ref={fgRef}
              width={dimensions.width}
              height={dimensions.height}
              graphData={filteredData}
              nodeRelSize={6}
              cooldownTicks={80}
              onNodeClick={(node) => setSelectedNode(node)}
              linkColor={(link) => EDGE_COLORS[link.type] || "#94a3b8"}
              linkWidth={(link) => (link.type === "CONTRADICTS" || link.type === "SUPPORTS" ? 2.2 : 1.2)}
              linkLineDash={(link) => (link.type === "RETRIEVED_WITH" ? [4, 3] : null)}
              linkDirectionalArrowLength={(link) => (link.type === "RETRIEVED_WITH" ? 0 : 4.5)}
              linkDirectionalArrowRelPos={1}
              linkLabel={(link) =>
                link.type === "RETRIEVED_WITH"
                  ? `RETRIEVED_WITH (co-occurrence: ${link.co_occurrence_count || 1})`
                  : link.type
              }
              nodeCanvasObject={(node, ctx, globalScale) => {
                const label = (node.label || node.id || "").slice(0, 28);
                const fontSize = Math.max(10 / globalScale, 3.2);
                const color = getNodeColor(node);
                const r = node.node_type === "Document" ? 6.5 : node.node_type === "Claim" ? 6 : 5.2;

                ctx.save();
                ctx.fillStyle = color;
                ctx.strokeStyle = selectedNode?.id === node.id ? "#0f172a" : "#ffffff";
                ctx.lineWidth = selectedNode?.id === node.id ? 2 / globalScale : 1 / globalScale;

                ctx.beginPath();
                if (node.node_type === "Document") {
                  ctx.rect(node.x - r, node.y - r * 0.75, r * 2, r * 1.5);
                } else if (node.node_type === "Claim") {
                  ctx.moveTo(node.x, node.y - r * 1.15);
                  ctx.lineTo(node.x + r * 1.15, node.y);
                  ctx.lineTo(node.x, node.y + r * 1.15);
                  ctx.lineTo(node.x - r * 1.15, node.y);
                  ctx.closePath();
                } else if (node.node_type === "Product") {
                  for (let i = 0; i < 6; i++) {
                    const angle = (Math.PI / 3) * i;
                    const px = node.x + r * Math.cos(angle);
                    const py = node.y + r * Math.sin(angle);
                    if (i === 0) ctx.moveTo(px, py);
                    else ctx.lineTo(px, py);
                  }
                  ctx.closePath();
                } else {
                  ctx.arc(node.x, node.y, r, 0, 2 * Math.PI, false);
                }
                ctx.fill();
                ctx.stroke();

                ctx.font = `${fontSize}px Inter, sans-serif`;
                ctx.textAlign = "center";
                ctx.textBaseline = "top";
                ctx.fillStyle = "#1e293b";
                ctx.fillText(label, node.x, node.y + r + 2);
                ctx.restore();
              }}
            />
          )}

          <div className="pointer-events-none absolute bottom-2 left-2 rounded-md border border-slate-200 bg-white/90 px-2.5 py-1 text-[11px] text-slate-600 shadow-sm">
            Drag nodes • Scroll to zoom • Click node to inspect evidence &amp; provenance
          </div>
        </div>

        {/* Node Inspector Drawer */}
        <div className="border-t border-slate-200 bg-white p-4 lg:border-l lg:border-t-0">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <Info className="h-3.5 w-3.5" />
            <span>Node Inspector</span>
          </div>

          {!selectedNode ? (
            <div className="mt-4 space-y-3 text-xs text-slate-600">
              <p>Click any node in the graph to inspect its properties, provenance, and evidence status.</p>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1.5">
                <p className="font-semibold text-slate-800">Shape &amp; Status Legend</p>
                <p>■ Square (Blue): Document node</p>
                <p>⬡ Hexagon (Teal): Product node</p>
                <p>● Circle (Indigo): Entity / Policy / Vendor</p>
                <p>◆ Diamond: Claim (Teal=supported, Amber=unsupported, Rose=contradictory)</p>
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
                  {selectedNode.node_type}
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

              {selectedNode.source_id && (
                <div>
                  <span className="text-slate-500">Source: </span>
                  <strong className="text-slate-800">{selectedNode.source_id}</strong>{" "}
                  {selectedNode.trust_level && `(${selectedNode.trust_level})`}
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
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
