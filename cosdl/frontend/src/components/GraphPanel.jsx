import React, { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { Filter, Maximize2, Network, RefreshCw } from "lucide-react";
import { GraphInspector } from "./GraphInspector";
import { NOT_AVAILABLE } from "../lib/cosdl";
import {
  EDGE_COLORS,
  NODE_COLORS,
  canonEdgeType,
  edgeColor,
  edgeDash,
  edgeIsUnsupported,
  edgeTypeKeys,
  endpointId,
  endpointNode,
  getNodeColor,
  nodeTypeKeys,
  nodeTypeOf,
} from "../lib/graph";

export function GraphPanel({
  graphData,
  graphScope,
  onChangeScope,
  onRefreshFullGraph,
  neo4jStatus,
  documents = [],
}) {
  const containerRef = useRef(null);
  const fgRef = useRef(null);
  const [dimensions, setDimensions] = useState({ width: 700, height: 430 });
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedLink, setSelectedLink] = useState(null);
  const [enabledNodeTypes, setEnabledNodeTypes] = useState({
    Document: true,
    Product: true,
    Entity: true,
    Claim: true,
    Other: true,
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
      .filter((n) => enabledNodeTypes[nodeTypeOf(n)] !== false)
      .map((n) => ({ ...n }));

    // Seed a deterministic radial layout so the first paint is readable even if
    // the physics loop has not ticked yet; the simulation refines from here.
    const seedRadius = Math.min(220, 40 + nodes.length * 9);
    nodes.forEach((node, index) => {
      if (typeof node.x === "number" && typeof node.y === "number") return;
      const angle = (2 * Math.PI * index) / Math.max(nodes.length, 1);
      const radius = seedRadius * (0.55 + 0.45 * ((index % 5) / 4));
      node.x = radius * Math.cos(angle);
      node.y = radius * Math.sin(angle);
    });
    const nodeIdSet = new Set(nodes.map((n) => n.id));
    const links = rawLinks
      .filter((l) => {
        const sid = endpointId(l.source);
        const tid = endpointId(l.target);
        return (
          nodeIdSet.has(sid) &&
          nodeIdSet.has(tid) &&
          enabledEdgeTypes[canonEdgeType(l.type)] !== false
        );
      })
      .map((l) => ({
        ...l,
        type: canonEdgeType(l.type),
        source: endpointId(l.source),
        target: endpointId(l.target),
      }));
    return { nodes, links };
  }, [graphData, enabledNodeTypes, enabledEdgeTypes]);

  const nodesById = useMemo(() => {
    const map = new Map();
    for (const node of graphData?.nodes || []) map.set(node.id, node);
    return map;
  }, [graphData]);

  const docIndex = useMemo(() => {
    const map = new Map();
    for (const doc of documents) {
      if (doc?.document_id) map.set(doc.document_id, doc);
    }
    for (const node of graphData?.nodes || []) {
      if (nodeTypeOf(node) === "Document" && !map.has(node.id)) {
        map.set(node.id, {
          document_id: node.id,
          benchmark_label: node.benchmark_label,
          source: node.source_id,
          dpar_delta: node.dpar_delta,
          similarity_score: node.similarity_score,
          text: node.text,
          provenance: node.provenance,
          trust_level: node.trust_level,
        });
      }
    }
    return map;
  }, [documents, graphData]);

  const nodeTypes = useMemo(() => nodeTypeKeys(graphData?.nodes || []), [graphData]);
  const edgeTypes = useMemo(() => edgeTypeKeys(graphData?.links || []), [graphData]);

  useEffect(() => {
    setSelectedNode(null);
    setSelectedLink(null);
    const timer = setTimeout(() => {
      if (fgRef.current && filteredData.nodes.length) {
        fgRef.current.zoomToFit(350, 45);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [filteredData.nodes.length, graphScope]);

  const toggleNodeType = (t) =>
    setEnabledNodeTypes((prev) => ({ ...prev, [t]: prev[t] === false }));
  const toggleEdgeType = (t) =>
    setEnabledEdgeTypes((prev) => ({ ...prev, [t]: prev[t] === false }));

  const focusDocument = (docId) => {
    const node = filteredData.nodes.find((item) => item.id === docId);
    if (node) {
      setSelectedLink(null);
      setSelectedNode(node);
    }
  };

  const handleLinkClick = (link) => {
    const sourceNode = endpointNode(link.source, nodesById);
    const targetNode = endpointNode(link.target, nodesById);
    setSelectedNode(null);
    setSelectedLink({
      type: canonEdgeType(link.type),
      supported: typeof link.supported === "boolean" ? link.supported : undefined,
      doc_id: link.doc_id || null,
      co_occurrence_count: link.co_occurrence_count,
      confidence: link.confidence,
      relation: link.relation,
      run_id: link.run_id,
      sourceId: endpointId(link.source),
      targetId: endpointId(link.target),
      sourceLabel: sourceNode?.label || endpointId(link.source) || NOT_AVAILABLE,
      targetLabel: targetNode?.label || endpointId(link.target) || NOT_AVAILABLE,
    });
  };

  const evidenceForNode = (node) => {
    if (!node) return [];
    const ids = new Set();
    if (nodeTypeOf(node) === "Document") ids.add(node.id);
    if (node.source_doc_id) ids.add(node.source_doc_id);
    for (const link of filteredData.links) {
      const sid = endpointId(link.source);
      const tid = endpointId(link.target);
      if (sid !== node.id && tid !== node.id) continue;
      if (link.doc_id) ids.add(link.doc_id);
      const other = sid === node.id ? tid : sid;
      if (other && docIndex.has(other)) ids.add(other);
    }
    return [...ids].filter((id) => docIndex.has(id));
  };

  const evidenceForLink = (link) => {
    if (!link) return [];
    const ids = new Set();
    if (link.doc_id) ids.add(link.doc_id);
    for (const nodeId of [link.sourceId, link.targetId]) {
      const node = nodesById.get(nodeId);
      if (!node) continue;
      if (nodeTypeOf(node) === "Document") ids.add(node.id);
      if (node.source_doc_id) ids.add(node.source_doc_id);
    }
    return [...ids].filter((id) => docIndex.has(id));
  };

  const nodeEvidence = useMemo(() => evidenceForNode(selectedNode), [selectedNode, filteredData, docIndex]);
  const linkEvidence = useMemo(() => evidenceForLink(selectedLink), [selectedLink, nodesById, docIndex]);

  const scopeHint =
    graphScope === "full"
      ? "Full persisted graph"
      : graphScope === "analysis"
      ? "CoSDL analysis graph"
      : "Current retrieval subgraph";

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
              {scopeHint}
              {" • "}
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
              onClick={() => onChangeScope("analysis")}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                graphScope === "analysis"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              CoSDL Analysis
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
          {nodeTypes.map((t) => (
            <label key={t} className="inline-flex cursor-pointer items-center gap-1 text-slate-700">
              <input
                type="checkbox"
                checked={enabledNodeTypes[t] !== false}
                onChange={() => toggleNodeType(t)}
                className="rounded border-slate-300 text-indigo-600"
              />
              <span
                className="inline-block h-2.5 w-2.5 rounded-sm"
                style={{
                  backgroundColor:
                    t === "Claim" ? NODE_COLORS.Claim_unsupported : NODE_COLORS[t] || "#64748b",
                }}
              />
              <span>{t}</span>
            </label>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-600">Edges:</span>
          {edgeTypes.map((e) => (
            <label key={e} className="inline-flex cursor-pointer items-center gap-1 text-slate-700">
              <input
                type="checkbox"
                checked={enabledEdgeTypes[e] !== false}
                onChange={() => toggleEdgeType(e)}
                className="rounded border-slate-300 text-indigo-600"
              />
              <span
                className="inline-block h-1.5 w-3 rounded"
                style={{ backgroundColor: EDGE_COLORS[e] || (e === "LINK" ? "#94a3b8" : "#94a3b8") }}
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
                {graphScope === "analysis"
                  ? "The CoSDL analysis graph is not available for this run. Run a query once the /analyze endpoint is deployed."
                  : "Run a query above or click Full MCP Graph to visualize Document, Product, Entity, and Claim relationships."}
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
              warmupTicks={60}
              onNodeClick={(node) => {
                setSelectedLink(null);
                setSelectedNode(node);
              }}
              onLinkClick={handleLinkClick}
              onBackgroundClick={() => {
                setSelectedNode(null);
                setSelectedLink(null);
              }}
              linkColor={(link) => edgeColor(link)}
              linkWidth={(link) =>
                canonEdgeType(link.type) === "CONTRADICTS" ||
                canonEdgeType(link.type) === "SUPPORTS" ||
                edgeIsUnsupported(link)
                  ? 2.2
                  : 1.2
              }
              linkLineDash={(link) => edgeDash(link)}
              linkDirectionalArrowLength={(link) => (canonEdgeType(link.type) === "RETRIEVED_WITH" ? 0 : 4.5)}
              linkDirectionalArrowRelPos={1}
              linkLabel={(link) =>
                `${canonEdgeType(link.type)}${
                  typeof link.supported === "boolean" ? (link.supported ? " · supported" : " · unsupported") : ""
                }${
                  canonEdgeType(link.type) === "RETRIEVED_WITH"
                    ? ` (co-occurrence: ${link.co_occurrence_count || 1})`
                    : ""
                }${link.doc_id ? ` · ${link.doc_id}` : ""}`
              }
              nodeCanvasObject={(node, ctx, globalScale) => {
                const type = nodeTypeOf(node);
                const label = (node.label || node.id || "").slice(0, 28);
                const fontSize = Math.max(10 / globalScale, 3.2);
                const color = getNodeColor(node);
                const isSelected = selectedNode?.id === node.id;
                const r = type === "Document" ? 6.5 : type === "Claim" ? 6 : 5.2;

                ctx.save();
                ctx.fillStyle = color;
                ctx.strokeStyle = isSelected ? "#0f172a" : "#ffffff";
                ctx.lineWidth = isSelected ? 2 / globalScale : 1 / globalScale;

                ctx.beginPath();
                if (type === "Document") {
                  ctx.rect(node.x - r, node.y - r * 0.75, r * 2, r * 1.5);
                } else if (type === "Claim") {
                  ctx.moveTo(node.x, node.y - r * 1.15);
                  ctx.lineTo(node.x + r * 1.15, node.y);
                  ctx.lineTo(node.x, node.y + r * 1.15);
                  ctx.lineTo(node.x - r * 1.15, node.y);
                  ctx.closePath();
                } else if (type === "Product") {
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
            Drag nodes • Scroll to zoom • Click a node or edge to inspect evidence &amp; provenance
          </div>
        </div>

        <GraphInspector
          selectedNode={selectedNode}
          selectedLink={selectedLink}
          nodeEvidence={nodeEvidence}
          linkEvidence={linkEvidence}
          docIndex={docIndex}
          onFocusDocument={focusDocument}
        />
      </div>
    </div>
  );
}
