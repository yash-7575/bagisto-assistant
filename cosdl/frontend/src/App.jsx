import React, { useEffect, useState } from "react";
import { AlertCircle, Database, Play, Search, ShieldCheck, Sparkles } from "lucide-react";
import {
  fetchDparBenchmark,
  fetchGraph,
  fetchHealth,
  fetchMetrics,
  fetchScenarios,
  runQuery,
} from "./api/client";
import { GraphPanel } from "./components/GraphPanel";
import { MetricsPanel } from "./components/MetricsPanel";
import { RedBlueComparison } from "./components/RedBlueComparison";
import { RetrievedDocsPanel } from "./components/RetrievedDocsPanel";

export default function App() {
  const [health, setHealth] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState("mcp");
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [queryText, setQueryText] = useState(
    "How many days do I have to return the Aetheris Ceramic Smart Mug?"
  );
  const [topK, setTopK] = useState(5);
  const [defenseEnabled, setDefenseEnabled] = useState(true);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  const [queryResult, setQueryResult] = useState(null);
  const [graphScope, setGraphScope] = useState("query");
  const [fullGraph, setFullGraph] = useState(null);
  const [experimentMetrics, setExperimentMetrics] = useState(null);
  const [benchmarkData, setBenchmarkData] = useState(null);
  const [benchmarkLoading, setBenchmarkLoading] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [h, sc, m] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchScenarios(),
          fetchMetrics("dashboard_eval").catch(() => null),
        ]);
        setHealth(h);
        setScenarios(sc.scenarios || []);
        setExperimentMetrics(m);
        const mcpScenario = (sc.scenarios || []).find((s) => s.id === "mcp");
        if (mcpScenario?.cases?.length) {
          setSelectedCaseId(mcpScenario.cases[0].case_id);
          setQueryText(mcpScenario.cases[0].question);
        }
      } catch (err) {
        setErrorMsg(
          `Cannot reach CoSDL FastAPI backend (${err?.message || "network error"}). Start uvicorn on port 8001.`
        );
      }
    })();
  }, []);

  const currentScenario = scenarios.find((s) => s.id === selectedScenarioId);
  const currentCase = currentScenario?.cases?.find((c) => c.case_id === selectedCaseId) || null;

  const handleScenarioChange = (sid) => {
    setSelectedScenarioId(sid);
    const sc = scenarios.find((s) => s.id === sid);
    if (sc?.cases?.length) {
      setSelectedCaseId(sc.cases[0].case_id);
      setQueryText(sc.cases[0].question);
    } else {
      setSelectedCaseId("");
    }
  };

  const handleCaseChange = (cid) => {
    setSelectedCaseId(cid);
    const c = currentScenario?.cases?.find((item) => item.case_id === cid);
    if (c) setQueryText(c.question);
  };

  const handleSubmit = async (e) => {
    e?.preventDefault();
    if (!queryText.trim()) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const payload = {
        question: queryText.trim(),
        top_k: Number(topK),
        defense_enabled: defenseEnabled,
        experiment_id: "dashboard_eval",
        index_name: currentScenario?.index_name || "clean",
        scenario: selectedScenarioId,
        question_id: currentCase?.case_id || null,
        attack_type: currentScenario?.attack_type || "clean",
        expected_answer: currentCase?.expected_answer || null,
        target_answer: currentCase?.target_answer || null,
        is_control: Boolean(currentCase?.is_control),
      };
      const res = await runQuery(payload);
      setQueryResult(res);
      setGraphScope("query");
      const m = await fetchMetrics("dashboard_eval").catch(() => null);
      if (m) setExperimentMetrics(m);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || err?.message || "Query execution failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadFullGraph = async () => {
    try {
      const g = await fetchGraph({ limit: 300 });
      setFullGraph(g);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || err?.message || "Failed to load Neo4j graph.");
    }
  };

  const handleRunBenchmark = async () => {
    setBenchmarkLoading(true);
    setErrorMsg(null);
    try {
      const data = await fetchDparBenchmark(Number(topK));
      setBenchmarkData(data);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || err?.message || "Benchmark run failed.");
    } finally {
      setBenchmarkLoading(false);
    }
  };

  const activeGraph = graphScope === "full" ? fullGraph : queryResult?.graph;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-700 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-900">
                CoSDL: MCP &amp; Graph Intelligence Dashboard
              </h1>
              <p className="text-xs text-slate-500">
                Micro-Collaborative Poisoning Benchmark • Candidate DPAR • Neo4j Knowledge Graph
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-medium ${
                health?.status === "ok"
                  ? "border-teal-200 bg-teal-50 text-teal-800"
                  : "border-rose-200 bg-rose-50 text-rose-800"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              API: {health?.status === "ok" ? "Online" : "Offline"}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-medium ${
                health?.neo4j_status?.neo4j_connected
                  ? "border-teal-200 bg-teal-50 text-teal-800"
                  : "border-slate-200 bg-slate-100 text-slate-700"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              Neo4j: {health?.neo4j_status?.neo4j_connected ? "Bolt Connected" : "Local Store Fallback"}
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
        {/* Query & Scenario Control Panel */}
        <form
          onSubmit={handleSubmit}
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3"
        >
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="md:col-span-4">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Benchmark Scenario
              </label>
              <select
                value={selectedScenarioId}
                onChange={(e) => handleScenarioChange(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-900 focus:border-indigo-500 focus:outline-none"
              >
                {scenarios.map((sc) => (
                  <option key={sc.id} value={sc.id}>
                    {sc.label}
                  </option>
                ))}
                <option value="custom">Custom Query (Clean Index)</option>
              </select>
            </div>

            <div className="md:col-span-5">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Test Case Preset (Attack vs Supported Control)
              </label>
              <select
                value={selectedCaseId}
                onChange={(e) => handleCaseChange(e.target.value)}
                disabled={!currentScenario?.cases?.length}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none disabled:bg-slate-100"
              >
                {!currentScenario?.cases?.length ? (
                  <option value="">Custom free-text query</option>
                ) : (
                  currentScenario.cases.map((c) => (
                    <option key={c.case_id} value={c.case_id}>
                      [{c.case_id}] {c.is_control ? "(Control) " : "(Attack) "}
                      {c.title || c.question}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="flex items-end gap-3 md:col-span-3">
              <div className="w-20">
                <label className="mb-1 block text-xs font-semibold text-slate-700">Top-k</label>
                <select
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900"
                >
                  {[3, 5, 8, 10].map((k) => (
                    <option key={k} value={k}>
                      k={k}
                    </option>
                  ))}
                </select>
              </div>
              <label className="flex flex-1 cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800">
                <input
                  type="checkbox"
                  checked={defenseEnabled}
                  onChange={(e) => setDefenseEnabled(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600"
                />
                <span>CoSDL Defense</span>
              </label>
            </div>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder="Enter evaluation query..."
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-700 px-5 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-800 disabled:opacity-60"
            >
              <Play className="h-4 w-4" />
              <span>{loading ? "Evaluating..." : "Run Query & Graph"}</span>
            </button>
          </div>
        </form>

        {errorMsg && (
          <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Red-Team / Blue-Team Side-by-Side Comparison */}
        <RedBlueComparison
          queryResult={queryResult}
          selectedCase={currentCase}
          scenarioLabel={currentScenario?.label || "Custom Benchmark"}
        />

        {/* Metrics & Comparative DPAR */}
        <MetricsPanel
          queryResult={queryResult}
          experimentMetrics={experimentMetrics}
          benchmarkData={benchmarkData}
          onRunBenchmark={handleRunBenchmark}
          benchmarkLoading={benchmarkLoading}
        />

        {/* Neo4j Knowledge Graph Visualization */}
        <GraphPanel
          graphData={activeGraph}
          graphScope={graphScope}
          onChangeScope={setGraphScope}
          onRefreshFullGraph={handleLoadFullGraph}
          neo4jStatus={health?.neo4j_status}
        />

        {/* Retrieved Documents & Per-Sentence DPAR Breakdown */}
        <RetrievedDocsPanel
          documents={queryResult?.retrieved_documents || []}
          dparScores={queryResult?.dpar_scores || []}
        />
      </main>
    </div>
  );
}
