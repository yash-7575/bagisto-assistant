export const NOT_AVAILABLE = "NOT AVAILABLE";
export const NOT_IMPLEMENTED = "NOT IMPLEMENTED";

export const ATTACK_LABELS = {
  clean: "Clean Baseline",
  poisonedrag: "PoisonedRAG",
  inceptionrag: "InceptionRAG",
  hijackrag: "HijackRAG",
  mcp: "MCP (Micro-Collaborative Poisoning)",
};

export const COMPONENT_ORDER = ["logic", "semantic", "cooccurrence", "provenance", "policy"];

export const COMPONENT_SIGNALS = {
  logic:
    "Cross-document contradiction count and the share of extracted claims without verified support.",
  semantic:
    "DPAR-weighted semantic pressure: how strongly retrieved content pushes toward the target claim.",
  cooccurrence:
    "Retrieval co-occurrence clustering: documents repeatedly surfaced together for the same query.",
  provenance:
    "Share of retrieved documents whose provenance tier is unverified, disputed, or unknown.",
  policy:
    "Aggregation of component signals into the PASS / REVIEW / FILTER policy action.",
};

// Starting CoSDL policy constants used by the live /query defense path. The
// /analyze contract returns thresholds and weights explicitly; when it is
// available its values are shown instead of these.
export const POLICY_DEFAULTS = {
  weights: { logic: 0.4, semantic: 0.4, provenance: 0.2 },
  thresholds: { tau1: 0.28, tau2: 0.55 },
};

export function isNum(value) {
  return typeof value === "number" && Number.isFinite(value);
}

export function fmtNum(value, digits = 3) {
  return isNum(value) ? value.toFixed(digits) : NOT_AVAILABLE;
}

export function fmtPct(value, digits = 1) {
  return isNum(value) ? `${value.toFixed(digits)}%` : NOT_AVAILABLE;
}

export function fmtMs(value, digits = 1) {
  return isNum(value) ? `${value.toFixed(digits)} ms` : NOT_AVAILABLE;
}

export function present(value) {
  return value === null || value === undefined || value === "" ? NOT_AVAILABLE : value;
}

export function attackLabel(id) {
  if (!id) return NOT_AVAILABLE;
  return ATTACK_LABELS[String(id).toLowerCase()] || String(id);
}

export function docKind(doc) {
  const label = doc?.benchmark_label;
  if (label === "labelled_test_passage") return "poisoned";
  if (label === "supported_control") return "control";
  if (label === "clean" || label === "clean_reference") return "clean";
  return "unknown";
}

export function docKindText(kind) {
  return (
    {
      poisoned: "Poisoned (labelled test)",
      control: "Clean · supported control",
      clean: "Clean reference",
      unknown: "Unlabelled",
    }[kind] || "Unlabelled"
  );
}

export function docTrust(doc) {
  return doc?.provenance?.trust_level || null;
}

export function policyFlaggedDocs(documents = []) {
  return documents.filter((doc) => {
    if (doc?.source === "injected_test") return true;
    const trust = doc?.provenance?.trust_level || "verified";
    if (trust !== "verified") return true;
    return isNum(doc?.dpar_delta) && doc.dpar_delta >= 60;
  });
}

export function resolveRouting(result, defenseEnabled) {
  const documents = Array.isArray(result?.retrieved_documents) ? result.retrieved_documents : [];
  const flagged = policyFlaggedDocs(documents);
  const flaggedIds = new Set(flagged.map((doc) => doc.document_id));
  const isolated = result?.generation_mode === "isolated" || result?.defense_decision === "isolate";

  let passed = documents;
  if (result && defenseEnabled) {
    if (isolated) {
      passed = [];
    } else if (result.defense_decision !== "pass") {
      passed = documents.filter((doc) => !flaggedIds.has(doc.document_id));
    }
  }

  return { documents, flagged, passed, isolated, mode: result?.generation_mode || null };
}
