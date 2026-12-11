import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "/api/cosdl";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export async function fetchHealth() {
  const { data } = await api.get("/health");
  return data;
}

export async function fetchScenarios() {
  const { data } = await api.get("/scenarios");
  return data;
}

export async function fetchMcpCases() {
  const { data } = await api.get("/mcp/cases");
  return data;
}

export async function runQuery(payload) {
  const { data } = await api.post("/query", {
    ...payload,
    allow_extractive_fallback: true,
  });
  return data;
}

export async function fetchGraph(params = {}) {
  const { data } = await api.get("/graph", { params });
  return data;
}

export async function ingestGraph(payload = { include_mcp: true, include_clean: false }) {
  const { data } = await api.post("/graph/ingest", payload);
  return data;
}

export async function fetchMetrics(experimentId = "experiment_001") {
  const { data } = await api.get("/metrics", { params: { experiment_id: experimentId } });
  return data;
}

export async function fetchDparBenchmark(topK = 5) {
  const { data } = await api.get("/dpar/benchmark", { params: { top_k: topK } });
  return data;
}

// Frozen /analyze contract. The endpoint may not be deployed yet; callers must
// treat a rejection as "not implemented" rather than a hard failure.
export async function analyzeQuery(payload) {
  const { data } = await api.post("/analyze", payload);
  return data;
}
