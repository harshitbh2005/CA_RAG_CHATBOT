"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  Calculator,
  FileSearch,
  Loader2,
  Plus,
  Send,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  User,
} from "lucide-react";
import {
  apiFetch,
  ChatMessage,
  ChatSession,
  Citation,
  streamChat,
} from "@/lib/api";
import { PdfCitationDrawer } from "@/components/PdfCitationDrawer";

const TAX_YEARS = ["AY 2026-27", "AY 2025-26", "Tax Year 2026-27"];
const ACTS = ["All", "Income-tax Act", "CGST Act"];

const STARTER_PROMPTS = [
  "Compare Old vs New Tax Regime on ₹18 lakh salary with ₹1.5L 80C and ₹50k NPS.",
  "How is HRA exemption calculated u/s 10(13A) for metro vs non-metro cities?",
  "What is the LTCG and STCG tax rate on listed equity & mutual funds after July 2024?",
  "Explain Section 44ADA presumptive taxation for freelance software consultants earning ₹45 lakh.",
  "When is GST registration mandatory for SaaS / IT service exporters?",
];

export default function ChatWorkspacePage() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [taxYear, setTaxYear] = useState("AY 2026-27");
  const [actFilter, setActFilter] = useState("All");
  const [isStreaming, setIsStreaming] = useState(false);
  const [statusStage, setStatusStage] = useState("");
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadSessions = useCallback(async () => {
    try {
      const data = await apiFetch<ChatSession[]>("/api/sessions");
      setSessions(data);
    } catch {
      // Backend might still be booting
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, statusStage]);

  const selectSession = async (session: ChatSession) => {
    setActiveSessionId(session.id);
    setTaxYear(session.tax_year);
    setSelectedCitation(null);
    const msgs = await apiFetch<ChatMessage[]>(`/api/sessions/${session.id}/messages`);
    setMessages(msgs);
  };

  const handleNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setSelectedCitation(null);
  };

  const handleDeleteSession = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    await apiFetch(`/api/sessions/${id}`, { method: "DELETE" });
    if (activeSessionId === id) handleNewChat();
    loadSessions();
  };

  const handleFeedback = async (msgId: string, val: 1 | -1) => {
    await apiFetch(`/api/messages/${msgId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ feedback: val }),
    });
    setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, feedback: val } : m)));
  };

  const sendMessage = async (promptText?: string) => {
    const text = (promptText ?? input).trim();
    if (!text || isStreaming) return;
    if (!promptText) setInput("");

    const tempUserId = `user-${Date.now()}`;
    const tempAssistantId = `assistant-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      {
        id: tempUserId,
        session_id: activeSessionId || "",
        role: "user",
        content: text,
        citations: [],
        tool_calls: [],
      },
      {
        id: tempAssistantId,
        session_id: activeSessionId || "",
        role: "assistant",
        content: "",
        citations: [],
        tool_calls: [],
      },
    ]);

    setIsStreaming(true);
    setStatusStage("Connecting to ArthaCA pipeline...");

    try {
      await streamChat(
        {
          session_id: activeSessionId,
          message: text,
          tax_year: taxYear,
          act_filter: actFilter === "All" ? null : actFilter,
          top_k: 5,
        },
        {
          onSession: (data) => {
            setActiveSessionId(data.session_id);
            loadSessions();
          },
          onStatus: (stage) => setStatusStage(stage),
          onCitations: (citations) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAssistantId ? { ...m, citations } : m))
            );
          },
          onToolCalls: (toolCalls) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAssistantId ? { ...m, tool_calls: toolCalls } : m))
            );
          },
          onToken: (token) => {
            setStatusStage("");
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + token } : m
              )
            );
          },
          onSaved: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? { ...m, id: meta.message_id, latency_ms: meta.latency_ms }
                  : m
              )
            );
          },
          onError: (err) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? { ...m, content: `**Error:** ${err}` }
                  : m
              )
            );
          },
        }
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === tempAssistantId
            ? {
                ...m,
                content: `Unable to reach backend API (${err instanceof Error ? err.message : "Network error"}). Ensure FastAPI is running on port 8000.`,
              }
            : m
        )
      );
    } finally {
      setIsStreaming(false);
      setStatusStage("");
    }
  };

  return (
    <div className="flex flex-1 min-h-[calc(100vh-3.5rem)]">
      {/* Left Sidebar: Sessions & Filters */}
      <aside className="hidden md:flex w-68 border-r border-slate-200 bg-white flex-col">
        <div className="p-3 border-b border-slate-200">
          <button
            onClick={handleNewChat}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg bg-indigo-900 hover:bg-indigo-800 text-white text-sm font-medium transition-colors"
          >
            <Plus className="h-4 w-4" />
            <span>New Tax Consultation</span>
          </button>
        </div>

        <div className="p-3 border-b border-slate-200 space-y-2.5 bg-slate-50/70">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
              Assessment / Tax Year
            </label>
            <select
              value={taxYear}
              onChange={(e) => setTaxYear(e.target.value)}
              className="w-full text-sm rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-800"
            >
              {TAX_YEARS.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
              Statute Scope
            </label>
            <select
              value={actFilter}
              onChange={(e) => setActFilter(e.target.value)}
              className="w-full text-sm rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-800"
            >
              {ACTS.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          <p className="px-2 py-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Recent Consultations
          </p>
          {sessions.length === 0 ? (
            <p className="px-2 py-3 text-xs text-slate-400">No saved consultations yet.</p>
          ) : (
            sessions.map((s) => (
              <div
                key={s.id}
                onClick={() => selectSession(s)}
                className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-sm cursor-pointer transition-colors ${
                  activeSessionId === s.id
                    ? "bg-indigo-50 text-indigo-900 font-medium"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                <span className="truncate">{s.title}</span>
                <button
                  onClick={(e) => handleDeleteSession(e, s.id)}
                  className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-red-600"
                  aria-label="Delete session"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </aside>

      {/* Center: Chat Stream */}
      <section className="flex-1 flex flex-col min-w-0 bg-slate-50">
        {/* Mobile Controls */}
        <div className="md:hidden flex items-center gap-2 p-2.5 bg-white border-b border-slate-200">
          <select
            value={taxYear}
            onChange={(e) => setTaxYear(e.target.value)}
            className="text-xs rounded-md border border-slate-300 px-2 py-1.5 bg-white"
          >
            {TAX_YEARS.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <select
            value={actFilter}
            onChange={(e) => setActFilter(e.target.value)}
            className="text-xs rounded-md border border-slate-300 px-2 py-1.5 bg-white"
          >
            {ACTS.map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>
          <button
            onClick={handleNewChat}
            className="ml-auto text-xs px-2.5 py-1.5 rounded-md bg-indigo-900 text-white font-medium"
          >
            + New
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6">
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.length === 0 ? (
              <div className="py-10 space-y-6">
                <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-xs">
                  <div className="flex items-center gap-3 mb-2">
                    <div className="h-10 w-10 rounded-xl bg-indigo-900 text-white flex items-center justify-center">
                      <Bot className="h-5 w-5" />
                    </div>
                    <div>
                      <h1 className="text-lg font-bold text-slate-900">
                        ArthaCA — Chartered Accountant Tax Advisor
                      </h1>
                      <p className="text-xs text-slate-500">
                        Hybrid Search (Dense + BM25) · Cross-Encoder Reranking · Deterministic Tax Calculators · Page-Level PDF Citations
                      </p>
                    </div>
                  </div>
                  <p className="text-sm text-slate-600 mt-3 leading-relaxed">
                    Ask about Indian Income Tax slabs, Chapter VI-A deductions (80C/80D/NPS), HRA exemptions,
                    capital gains, Section 44ADA presumptive taxation, or GST compliance. Click any citation pill
                    to inspect the exact page in the reference PDF.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {STARTER_PROMPTS.map((q) => (
                    <button
                      key={q}
                      onClick={() => sendMessage(q)}
                      className="text-left p-3.5 rounded-xl bg-white border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50/40 text-sm text-slate-700 transition-all shadow-2xs"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {msg.role === "assistant" && (
                    <div className="h-8 w-8 rounded-lg bg-indigo-900 text-white flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 ${
                      msg.role === "user"
                        ? "bg-indigo-900 text-white text-sm"
                        : "bg-white border border-slate-200 text-slate-800 shadow-2xs w-full"
                    }`}
                  >
                    {msg.role === "user" ? (
                      <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    ) : (
                      <div className="space-y-3">
                        {/* Deterministic Tool Call Badges */}
                        {msg.tool_calls && msg.tool_calls.length > 0 && (
                          <div className="space-y-2">
                            {msg.tool_calls.map((tc, i) => (
                              <div
                                key={`${tc.tool_name}-${i}`}
                                className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 text-xs"
                              >
                                <div className="flex items-center gap-1.5 font-semibold text-emerald-900 mb-1.5">
                                  <Calculator className="h-3.5 w-3.5" />
                                  <span>Verified Calculation: {tc.tool_name}</span>
                                </div>
                                <pre className="overflow-x-auto text-[11px] text-emerald-950 font-mono whitespace-pre-wrap">
                                  {JSON.stringify(tc.result, null, 2)}
                                </pre>
                              </div>
                            ))}
                          </div>
                        )}

                        {/* Streamed Answer */}
                        <div className="prose-ca text-sm">
                          {msg.content ? (
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                          ) : (
                            <span className="inline-flex items-center gap-2 text-slate-500 text-xs">
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              <span>{statusStage || "Thinking..."}</span>
                            </span>
                          )}
                        </div>

                        {/* Interactive Citations */}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="pt-2 border-t border-slate-100">
                            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 mb-1.5">
                              <FileSearch className="h-3.5 w-3.5" />
                              <span>Sources (Click to inspect PDF page)</span>
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {msg.citations.map((c) => (
                                <button
                                  key={`${c.doc_id}-${c.page}-${c.index}`}
                                  onClick={() => setSelectedCitation(c)}
                                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors ${
                                    selectedCitation?.doc_id === c.doc_id &&
                                    selectedCitation?.page === c.page
                                      ? "bg-indigo-900 text-white border-indigo-900"
                                      : "bg-indigo-50 text-indigo-800 border-indigo-200 hover:bg-indigo-100"
                                  }`}
                                >
                                  <span>[{c.index}]</span>
                                  <span className="max-w-[160px] truncate">{c.section || c.title}</span>
                                  <span className="opacity-75">· p.{c.page}</span>
                                </button>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Feedback & Latency */}
                        {msg.content && !msg.id.startsWith("assistant-") && (
                          <div className="flex items-center justify-between pt-1 text-[11px] text-slate-400">
                            <span>{msg.latency_ms ? `${msg.latency_ms} ms` : ""}</span>
                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => handleFeedback(msg.id, 1)}
                                className={`p-1 rounded hover:bg-slate-100 ${
                                  msg.feedback === 1 ? "text-emerald-600" : "text-slate-400"
                                }`}
                                aria-label="Helpful"
                              >
                                <ThumbsUp className="h-3.5 w-3.5" />
                              </button>
                              <button
                                onClick={() => handleFeedback(msg.id, -1)}
                                className={`p-1 rounded hover:bg-slate-100 ${
                                  msg.feedback === -1 ? "text-red-600" : "text-slate-400"
                                }`}
                                aria-label="Not helpful"
                              >
                                <ThumbsDown className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {msg.role === "user" && (
                    <div className="h-8 w-8 rounded-lg bg-slate-200 text-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        {/* Input Bar */}
        <div className="border-t border-slate-200 bg-white p-3 sm:p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="max-w-3xl mx-auto flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Ask a Chartered Accountant about ${taxYear} taxes, deductions, or GST...`}
              className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-600"
              disabled={isStreaming}
            />
            <button
              type="submit"
              disabled={isStreaming || !input.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-indigo-900 hover:bg-indigo-800 disabled:opacity-50 text-white text-sm font-medium transition-colors"
            >
              {isStreaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              <span className="hidden sm:inline">Ask CA</span>
            </button>
          </form>
        </div>
      </section>

      {/* Right Split Pane: PDF Citation Viewer */}
      <PdfCitationDrawer
        citation={selectedCitation}
        onClose={() => setSelectedCitation(null)}
      />
    </div>
  );
}
