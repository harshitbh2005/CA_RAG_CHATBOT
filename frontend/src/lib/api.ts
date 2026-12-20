export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface Citation {
  index: number;
  doc_id: string;
  title: string;
  filename: string;
  act: string;
  tax_year: string;
  section: string;
  page: number;
  score: number;
  snippet: string;
}

export interface ToolCallResult {
  tool_name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tool_calls: ToolCallResult[];
  feedback?: number | null;
  latency_ms?: number | null;
  created_at?: string;
}

export interface ChatSession {
  id: string;
  title: string;
  tax_year: string;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  title: string;
  act: string;
  tax_year: string;
  total_pages: number;
  chunk_count: number;
  status: string;
  created_at: string;
}

export interface EvalRun {
  id: string;
  run_name: string;
  mode: string;
  dataset_size: number;
  faithfulness: number;
  answer_relevancy: number;
  context_precision: number;
  context_recall: number;
  avg_latency_ms: number;
  details: Array<{
    id: string;
    question: string;
    citations_count: number;
    latency_ms: number;
    context_recall: number;
    context_precision: number;
    answer_relevancy: number;
    faithfulness: number;
    answer_preview: string;
  }>;
  created_at: string;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function streamChat(
  payload: {
    session_id?: string | null;
    message: string;
    tax_year: string;
    act_filter?: string | null;
    top_k?: number;
  },
  handlers: {
    onSession?: (data: { session_id: string; title: string }) => void;
    onStatus?: (stage: string) => void;
    onCitations?: (citations: Citation[]) => void;
    onToolCalls?: (toolCalls: ToolCallResult[]) => void;
    onToken?: (token: string) => void;
    onSaved?: (data: { message_id: string; latency_ms: number }) => void;
    onError?: (err: string) => void;
  }
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    throw new Error(`Streaming request failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      const lines = block.split("\n");
      let eventName = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr);

      if (eventName === "session") handlers.onSession?.(parsed);
      else if (eventName === "status") handlers.onStatus?.(parsed.stage);
      else if (eventName === "citations") handlers.onCitations?.(parsed.citations || []);
      else if (eventName === "tool_calls") handlers.onToolCalls?.(parsed.tool_calls || []);
      else if (eventName === "token") handlers.onToken?.(parsed.token || "");
      else if (eventName === "saved") handlers.onSaved?.(parsed);
      else if (eventName === "error") handlers.onError?.(parsed.error || "Unknown error");
    }
  }
}
