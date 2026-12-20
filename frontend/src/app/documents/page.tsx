"use client";

import { useCallback, useEffect, useState } from "react";
import { Database, ExternalLink, FileText, Loader2, Trash2, Upload } from "lucide-react";
import { API_BASE, apiFetch, DocumentItem } from "@/lib/api";

export default function DocumentsPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [act, setAct] = useState("Income-tax Act");
  const [taxYear, setTaxYear] = useState("AY 2026-27");
  const [statusMsg, setStatusMsg] = useState("");

  const loadDocs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<DocumentItem[]>("/api/documents");
      setDocs(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setStatusMsg("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("title", title);
      form.append("act", act);
      form.append("tax_year", taxYear);

      await apiFetch<DocumentItem>("/api/documents/upload", {
        method: "POST",
        body: form,
      });
      setFile(null);
      setTitle("");
      setStatusMsg("PDF parsed, chunked (dense + BM25), and indexed in Qdrant.");
      await loadDocs();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleSeed = async () => {
    setSeeding(true);
    setStatusMsg("");
    try {
      const created = await apiFetch<DocumentItem[]>("/api/documents/seed", { method: "POST" });
      setStatusMsg(
        created.length > 0
          ? `Indexed ${created.length} sample Indian Tax PDFs.`
          : "All sample Indian Tax PDFs are already indexed."
      );
      await loadDocs();
    } finally {
      setSeeding(false);
    }
  };

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/documents/${id}`, { method: "DELETE" });
    await loadDocs();
  };

  return (
    <div className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Database className="h-6 w-6 text-indigo-800" />
            <span>Tax Knowledge Base (Qdrant Hybrid Index)</span>
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Upload CBDT circulars, Finance Act PDFs, or GST manuals. Every page is indexed with Dense + BM25 vectors.
          </p>
        </div>

        <button
          onClick={handleSeed}
          disabled={seeding}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-50 text-indigo-900 border border-indigo-200 hover:bg-indigo-100 text-sm font-medium shrink-0"
        >
          {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
          <span>Seed Sample Tax Corpus</span>
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2.5 text-sm text-emerald-900">
          {statusMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleUpload} className="lg:col-span-4 bg-white border border-slate-200 rounded-2xl p-5 space-y-3.5 h-fit">
          <h2 className="font-semibold text-slate-900 flex items-center gap-2">
            <Upload className="h-4 w-4 text-indigo-800" />
            <span>Ingest New Tax PDF</span>
          </h2>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">PDF File</label>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-700 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-800 file:font-medium"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Document Title (optional)</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Finance Act 2025 Highlights"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Statute / Act</label>
            <select
              value={act}
              onChange={(e) => setAct(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="Income-tax Act">Income-tax Act</option>
              <option value="CGST Act">CGST Act</option>
              <option value="CBDT Circular">CBDT Circular</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Assessment / Tax Year</label>
            <select
              value={taxYear}
              onChange={(e) => setTaxYear(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="AY 2026-27">AY 2026-27</option>
              <option value="AY 2025-26">AY 2025-26</option>
              <option value="Tax Year 2026-27">Tax Year 2026-27</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={uploading || !file}
            className="w-full py-2.5 rounded-xl bg-indigo-900 hover:bg-indigo-800 disabled:opacity-50 text-white text-sm font-medium inline-flex items-center justify-center gap-2"
          >
            {uploading && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{uploading ? "Indexing Vectors..." : "Upload & Index PDF"}</span>
          </button>
        </form>

        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
            <h2 className="font-semibold text-sm text-slate-900">Indexed Documents ({docs.length})</h2>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading knowledge base...</div>
          ) : docs.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No PDFs indexed yet. Click <strong>Seed Sample Tax Corpus</strong> or upload your own PDF.
            </div>
          ) : (
            <div className="divide-y divide-slate-200">
              {docs.map((doc) => (
                <div key={doc.id} className="p-4 flex items-center justify-between gap-4 hover:bg-slate-50">
                  <div className="min-w-0">
                    <h3 className="font-semibold text-sm text-slate-900 truncate">{doc.title}</h3>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 mt-1">
                      <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-800 font-medium">
                        {doc.act}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                        {doc.tax_year}
                      </span>
                      <span>{doc.total_pages} pages</span>
                      <span>·</span>
                      <span>{doc.chunk_count} hybrid chunks</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <a
                      href={`${API_BASE}/api/documents/${doc.id}/file`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-2 rounded-lg text-slate-600 hover:text-indigo-900 hover:bg-indigo-50"
                      title="Open PDF"
                    >
                      <ExternalLink className="h-4 w-4" />
                    </a>
                    <button
                      onClick={() => handleDelete(doc.id)}
                      className="p-2 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50"
                      title="Delete from Knowledge Base"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
