import { getToken, clearToken } from "./auth";
import { createSSEParser, type SSEEvent } from "./sse";
import type { ChatSource, ChatTurn } from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function detailMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const d = (body as { detail: unknown }).detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d[0]?.msg) {
      const field = Array.isArray(d[0].loc) ? d[0].loc.slice(1).join(".") : "";
      return field ? `${field}: ${d[0].msg}` : d[0].msg;
    }
  }
  return `Request failed (${status})`;
}

type Options = { method?: string; body?: unknown; auth?: boolean; signal?: AbortSignal };

export async function api<T>(path: string, { method = "GET", body, auth = false, signal }: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (res.status === 401 && auth) clearToken(); // expired session: back to the login screen
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, detailMessage(data, res.status));
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const get = <T,>(path: string, auth = false) => api<T>(path, { auth });

export type ChatHandlers = {
  onSources?: (sources: ChatSource[]) => void;
  onDelta: (text: string) => void;
  onDone?: (mode: "llm" | "retrieval") => void;
  onError?: (message: string) => void;
};

/** Ask the assistant and stream the answer (Server-Sent Events over a POST). */
export async function streamChat(
  question: string,
  history: ChatTurn[],
  handlers: ChatHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
    signal,
  });
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, detailMessage(data, res.status));
  }

  const dispatch = (e: SSEEvent) => {
    const data = JSON.parse(e.data);
    if (e.event === "sources") handlers.onSources?.(data.sources);
    else if (e.event === "delta") handlers.onDelta(data.text);
    else if (e.event === "done") handlers.onDone?.(data.mode);
    else if (e.event === "error") handlers.onError?.(data.message);
  };
  const parser = createSSEParser(dispatch);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parser.push(decoder.decode(value, { stream: true }));
  }
  parser.push(decoder.decode());
  parser.flush();
}

/** Fire-and-forget page-view counter (no cookies, no personal data). */
export function trackView(path: string) {
  if (path.startsWith("/admin")) return;
  const body = JSON.stringify({ path });
  try {
    if (navigator.sendBeacon?.("/api/analytics/view", new Blob([body], { type: "application/json" }))) return;
  } catch {
    /* fall through to fetch */
  }
  fetch("/api/analytics/view", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(
    () => {},
  );
}
