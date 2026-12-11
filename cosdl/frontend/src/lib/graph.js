export const NODE_COLORS = {
  Document: "#1d4ed8",
  Product: "#0f766e",
  Entity: "#4338ca",
  Claim_supported: "#0d9488",
  Claim_unsupported: "#d97706",
  Claim_contradictory: "#be123c",
  Claim_unknown: "#475569",
};

export const EDGE_COLORS = {
  CONTRADICTS: "#be123c",
  SUPPORTS: "#0d9488",
  RETRIEVED_WITH: "#64748b",
  ASSERTS: "#d97706",
  MENTIONS: "#3b82f6",
  ABOUT: "#6366f1",
};

export const NODE_TYPE_ORDER = ["Document", "Product", "Entity", "Claim", "Other"];
export const EDGE_TYPE_ORDER = [
  "CONTRADICTS",
  "SUPPORTS",
  "RETRIEVED_WITH",
  "ASSERTS",
  "MENTIONS",
  "ABOUT",
];

export function canonNodeType(raw) {
  const value = String(raw ?? "").trim().toLowerCase();
  if (value === "document" || value === "doc") return "Document";
  if (value === "product") return "Product";
  if (value === "entity") return "Entity";
  if (value === "claim") return "Claim";
  return raw ? String(raw) : "Other";
}

export function nodeTypeOf(node) {
  return canonNodeType(node?.node_type ?? node?.type);
}

export function canonEdgeType(raw) {
  return String(raw ?? "LINK").toUpperCase();
}

export function endpointId(end) {
  if (end && typeof end === "object") return end.id;
  return end ?? null;
}

export function endpointNode(end, nodesById) {
  if (end && typeof end === "object" && end.id) return end;
  return nodesById.get(end) || null;
}

export function getNodeColor(node) {
  const type = nodeTypeOf(node);
  if (type === "Claim") {
    return NODE_COLORS[`Claim_${node.evidence_status || "unknown"}`] || NODE_COLORS.Claim_unknown;
  }
  return NODE_COLORS[type] || "#64748b";
}

export function edgeIsUnsupported(link) {
  return link?.supported === false;
}

export function edgeIsSupported(link) {
  return link?.supported === true;
}

export function edgeColor(link) {
  const type = canonEdgeType(link?.type);
  if (type === "CONTRADICTS") return EDGE_COLORS.CONTRADICTS;
  if (edgeIsUnsupported(link)) return "#d97706";
  if (edgeIsSupported(link)) return "#0d9488";
  return EDGE_COLORS[type] || "#94a3b8";
}

export function edgeDash(link) {
  const type = canonEdgeType(link?.type);
  if (edgeIsUnsupported(link)) return [5, 3];
  if (type === "RETRIEVED_WITH") return [4, 3];
  return null;
}

export function edgeTypeKeys(links = []) {
  const present = new Set(links.map((link) => canonEdgeType(link.type)));
  const ordered = EDGE_TYPE_ORDER.filter((type) => present.has(type));
  const extra = [...present].filter((type) => !EDGE_TYPE_ORDER.includes(type)).sort();
  return [...ordered, ...extra];
}

export function nodeTypeKeys(nodes = []) {
  const present = new Set(nodes.map((node) => nodeTypeOf(node)));
  const ordered = NODE_TYPE_ORDER.filter((type) => present.has(type));
  const extra = [...present].filter((type) => !NODE_TYPE_ORDER.includes(type)).sort();
  return [...ordered, ...extra];
}
