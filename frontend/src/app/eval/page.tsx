"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Loader2, Play } from "lucide-react";
import { apiFetch, EvalRun } from "@/lib/api";

export default function EvalDashboardPage() {
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const [runName, setRunName] = useState("Hybrid BM25+Vector + Reranker");
  const [taxYear, setTaxYear] = useState("AY 2026-27");
  const [maxSamples, setMaxSamples] = useState(5);
  const [useLlmJudge, setUseLlmJudge] = useState(true);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    setErrorMsg("");
    try {
      const data = await apiFetch<EvalRun[]>("/api/eval/runs");
      setRuns(data);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? `${err.message} — Ensure the FastAPI backend is running on port 8000.`
          : "Unable to reach backend API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  const handleRunEval = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setErrorMsg("");
    try {
      await apiFetch<EvalRun>("/api/eval/run", {
        method: "POST",
        body: JSON.stringify({
          run_name: runName,
          tax_year: taxYear,
          use_llm_judge: useLlmJudge,
          max_samples: maxSamples,
        }),
      });
      await loadRuns();
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? `Evaluation failed: ${err.message}. Check that the backend is running on port 8000.`
          : "Evaluation failed."
      );
    } finally {
      setRunning(false);
    }
  };

  const latest = runs[0];
  const chartData = runs
    .slice(0, 6)
    .reverse()
    .map((r) => ({
      name: r.run_name.slice(0, 18),
      Faithfulness: Math.round(r.faithfulness * 100),
      Relevancy: Math.round(r.answer_relevancy * 100),
      Precision: Math.round(r.context_precision * 100),
      Recall: Math.round(r.context_recall * 100),
    }));

  return (
    <div className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <BarChart3 className="h-6 w-6 text-indigo-800" />
          <span>RAGAS Evaluation & Retrieval Diagnostics</span>
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Benchmark Faithfulness, Answer Relevancy, Context Precision, and Context Recall across a 12-question Indian Tax Golden Dataset.
        </p>
      </div>

      {errorMsg && (
        <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-800">
          {errorMsg}
        </div>
      )}

      {/* Trigger Form */}
      <form onSubmit={handleRunEval} className="bg-white border border-slate-200 rounded-2xl p-4 grid grid-cols-1 sm:grid-cols-5 gap-3 items-end">
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-slate-600 mb-1">Run Label</label>
          <input
            type="text"
            value={runName}
            onChange={(e) => setRunName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Tax Year</label>
          <select
            value={taxYear}
            onChange={(e) => setTaxYear(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="AY 2026-27">AY 2026-27</option>
            <option value="AY 2025-26">AY 2025-26</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Samples (1–12)</label>
          <input
            type="number"
            min={1}
            max={12}
            value={maxSamples}
            onChange={(e) => setMaxSamples(Number(e.target.value) || 6)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center justify-center gap-2 py-2 px-4 rounded-xl bg-indigo-900 hover:bg-indigo-800 disabled:opacity-50 text-white text-sm font-medium"
        >
          {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          <span>{running ? "Evaluating..." : "Run Eval"}</span>
        </button>
        <label className="sm:col-span-5 flex items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={useLlmJudge} onChange={(e) => setUseLlmJudge(e.target.checked)} />
          <span>Use RAGAS LLM-as-Judge when Gemini API key is configured (automatically falls back to deterministic retrieval eval offline)</span>
        </label>
      </form>

      {/* Latest KPI Cards */}
      {latest && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <KpiCard label="Faithfulness" value={`${(latest.faithfulness * 100).toFixed(1)}%`} />
          <KpiCard label="Answer Relevancy" value={`${(latest.answer_relevancy * 100).toFixed(1)}%`} />
          <KpiCard label="Context Precision" value={`${(latest.context_precision * 100).toFixed(1)}%`} />
          <KpiCard label="Context Recall" value={`${(latest.context_recall * 100).toFixed(1)}%`} />
          <KpiCard label="Avg Latency" value={`${latest.avg_latency_ms} ms`} />
        </div>
      )}

      {/* Comparison Chart */}
      {chartData.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Evaluation Runs Comparison (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Faithfulness" fill="#1e3a8a" />
                <Bar dataKey="Relevancy" fill="#0d9488" />
                <Bar dataKey="Precision" fill="#6366f1" />
                <Bar dataKey="Recall" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Per-Question Diagnostics */}
      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading evaluation history...</div>
      ) : latest ? (
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              Latest Run Diagnostics: {latest.run_name} ({latest.mode})
            </h2>
            <span className="text-xs text-slate-500">{latest.dataset_size} questions</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-100 text-slate-700">
                <tr>
                  <th className="p-3">ID</th>
                  <th className="p-3">Question</th>
                  <th className="p-3">Recall</th>
                  <th className="p-3">Precision</th>
                  <th className="p-3">Faithfulness</th>
                  <th className="p-3">Citations</th>
                  <th className="p-3">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {latest.details.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className="p-3 font-mono text-slate-600">{row.id}</td>
                    <td className="p-3 text-slate-900 max-w-md">{row.question}</td>
                    <td className="p-3 font-medium">{(row.context_recall * 100).toFixed(0)}%</td>
                    <td className="p-3 font-medium">{(row.context_precision * 100).toFixed(0)}%</td>
                    <td className="p-3 font-medium">{(row.faithfulness * 100).toFixed(0)}%</td>
                    <td className="p-3">{row.citations_count}</td>
                    <td className="p-3 text-slate-500">{row.latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="bg-white border border-dashed border-slate-300 rounded-2xl p-10 text-center text-sm text-slate-500">
          No evaluation runs recorded yet. Click <strong>Run Eval</strong> above to benchmark the RAG pipeline.
        </div>
      )}
    </div>
  );
}

function KpiCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-4">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="text-2xl font-bold text-indigo-900 mt-1">{value}</p>
    </div>
  );
}
