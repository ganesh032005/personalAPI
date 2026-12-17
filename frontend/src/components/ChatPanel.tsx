import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, streamChat } from "../lib/api";
import type { ChatSource, ChatTurn } from "../lib/types";
import { Icon, Markdown } from "./ui";

interface Message extends ChatTurn {
  sources?: ChatSource[];
  pending?: boolean;
  error?: string;
}

export const SAMPLE_QUESTIONS = [
  "What projects has Ganesh built?",
  "Which AI tools does he know?",
  "Where does Ganesh study?",
  "How does this site's AI work?",
];

export default function ChatPanel({ name, initialQuestion }: { name: string; initialQuestion?: string }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"llm" | "retrieval" | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const abort = useRef<AbortController | null>(null);
  const asked = useRef(false);

  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [messages]);

  const update = (fn: (last: Message) => Message) =>
    setMessages((ms) => [...ms.slice(0, -1), fn(ms[ms.length - 1])]);

  async function ask(question: string) {
    question = question.trim();
    if (!question || busy) return;
    const history: ChatTurn[] = messages
      .filter((m) => !m.error && m.content)
      .map(({ role, content }) => ({ role, content }));
    setMessages((ms) => [...ms, { role: "user", content: question }, { role: "assistant", content: "", pending: true }]);
    setInput("");
    setBusy(true);
    abort.current = new AbortController();
    try {
      await streamChat(
        question,
        history.slice(-10),
        {
          onSources: (sources) => update((m) => ({ ...m, sources })),
          onDelta: (text) => update((m) => ({ ...m, content: m.content + text, pending: false })),
          onDone: (md) => setMode(md),
          onError: (message) => update((m) => ({ ...m, error: message })),
        },
        abort.current.signal,
      );
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      const msg =
        e instanceof ApiError && e.status === 429
          ? "You're asking quickly! Please wait a bit and try again."
          : "Sorry, I couldn't reach the server. Please try again.";
      update((m) => ({ ...m, pending: false, error: msg }));
    } finally {
      update((m) => ({ ...m, pending: false }));
      setBusy(false);
    }
  }

  useEffect(() => {
    if (initialQuestion && !asked.current) {
      asked.current = true;
      void ask(initialQuestion);
    }
  }, [initialQuestion]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void ask(input);
  };

  return (
    <div className="card chat">
      <div className="chat-log" ref={log} aria-live="polite">
        {messages.length === 0 && (
          <div className="stack" style={{ margin: "auto 0", textAlign: "center" }}>
            <p className="muted">
              Ask anything about {name}: projects, skills, studies, or what&apos;s on the dashboard.
            </p>
            <div className="chips" style={{ justifyContent: "center" }}>
              {SAMPLE_QUESTIONS.map((q) => (
                <button key={q} className="chip" onClick={() => void ask(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="bubble user">
              {m.content}
            </div>
          ) : (
            <div key={i} className="bubble assistant">
              {m.pending ? (
                <span className="typing" aria-label="Thinking">
                  <span />
                  <span />
                  <span />
                </span>
              ) : (
                <div>
                  <Markdown>{m.content}</Markdown>
                </div>
              )}
              {m.error && <div className="alert error small" style={{ marginTop: 8 }}>{m.error}</div>}
              {!m.pending && m.sources && m.sources.length > 0 && (
                <div className="sources">
                  <span className="muted">Sources:</span>
                  {m.sources.slice(0, 4).map((s) =>
                    s.url ? (
                      <Link key={s.title} to={s.url}>
                        {s.title}
                      </Link>
                    ) : (
                      <span key={s.title}>{s.title}</span>
                    ),
                  )}
                </div>
              )}
            </div>
          ),
        )}
      </div>
      <form className="chat-form" onSubmit={submit}>
        <label htmlFor="chat-input" className="sr-only">
          Your question
        </label>
        <input
          id="chat-input"
          className="input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={`Ask about ${name}…`}
          maxLength={500}
          autoComplete="off"
        />
        <button className="btn primary" disabled={busy || !input.trim()} aria-label="Send">
          <Icon name="send" size={16} />
        </button>
      </form>
      {mode && (
        <div className="muted small" style={{ padding: "0 14px 12px", background: "var(--surface)" }}>
          {mode === "llm"
            ? "Answers are generated by Claude from this site's content and may be imperfect."
            : "Retrieval mode: answers are assembled from the site's content (no AI model connected)."}
        </div>
      )}
    </div>
  );
}
