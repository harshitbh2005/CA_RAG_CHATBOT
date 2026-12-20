"use client";

import { ExternalLink, FileText, X } from "lucide-react";
import { API_BASE, Citation } from "@/lib/api";

interface Props {
  citation: Citation | null;
  onClose: () => void;
}

export function PdfCitationDrawer({ citation, onClose }: Props) {
  if (!citation) return null;

  const pdfUrl = `${API_BASE}/api/documents/${citation.doc_id}/file#page=${citation.page}`;

  return (
    <aside className="w-full lg:w-[460px] xl:w-[520px] border-l border-slate-200 bg-white flex flex-col h-[calc(100vh-3.5rem)] sticky top-14">
      <div className="p-3.5 border-b border-slate-200 flex items-start justify-between gap-3 bg-slate-50">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-xs font-semibold text-indigo-800 uppercase tracking-wide">
            <FileText className="h-3.5 w-3.5 shrink-0" />
            <span>Citation [{citation.index}] · Page {citation.page}</span>
          </div>
          <h3 className="font-semibold text-sm text-slate-900 truncate mt-0.5">{citation.title}</h3>
          <p className="text-xs text-slate-500 truncate">
            {citation.act} · {citation.tax_year} · {citation.section}
          </p>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <a
            href={pdfUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-indigo-50 text-indigo-800 hover:bg-indigo-100 border border-indigo-200"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            <span>Open</span>
          </a>
          <button
            onClick={onClose}
            className="p-1.5 rounded-md text-slate-500 hover:text-slate-800 hover:bg-slate-200"
            aria-label="Close PDF viewer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="p-3 border-b border-slate-200 bg-amber-50/70">
        <div className="flex items-center justify-between text-[11px] font-medium text-amber-900 mb-1">
          <span>Reranked Passage Snippet</span>
          <span>Score: {citation.score.toFixed(3)}</span>
        </div>
        <p className="text-xs text-slate-700 leading-relaxed max-h-28 overflow-y-auto whitespace-pre-wrap">
          {citation.snippet}
        </p>
      </div>

      <div className="flex-1 bg-slate-100 min-h-[320px]">
        <iframe
          key={`${citation.doc_id}-${citation.page}`}
          src={pdfUrl}
          title={`${citation.title} Page ${citation.page}`}
          className="w-full h-full border-0"
        />
      </div>
    </aside>
  );
}
