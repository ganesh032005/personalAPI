import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { get } from "../lib/api";
import type { Health } from "../lib/types";
import ChatPanel from "../components/ChatPanel";
import { useProfile } from "../components/Layout";
import { usePageTitle } from "../components/ui";

export function AskPage() {
  const [params] = useSearchParams();
  const { data: profile } = useProfile();
  const health = useQuery({ queryKey: ["health"], queryFn: () => get<Health>("/api/health") });
  const name = profile?.about.name ?? "Ganesh";
  usePageTitle("Ask my AI");

  return (
    <div className="container" style={{ maxWidth: 820 }}>
      <header className="page-head">
        <div className="row">
          <h1>Ask my AI</h1>
          {health.data && (
            <span className="badge accent">{health.data.assistant === "llm" ? "Claude + RAG" : "Retrieval mode"}</span>
          )}
        </div>
        <p className="muted">
          A retrieval-augmented assistant that knows what&apos;s on this site: my profile, projects, blog posts and live stats.
          It cites its sources and says so when it doesn&apos;t know.
        </p>
      </header>
      <div style={{ marginTop: 24 }}>
        <ChatPanel name={name} initialQuestion={params.get("q") ?? undefined} />
      </div>
      <details className="card" style={{ marginTop: 16 }}>
        <summary style={{ cursor: "pointer", fontWeight: 600 }}>How does it work?</summary>
        <ol className="muted" style={{ marginBottom: 0 }}>
          <li>Your question is matched against every chunk of this site&apos;s content with TF-IDF retrieval.</li>
          <li>The five best chunks are sent to Claude with instructions to answer only from them.</li>
          <li>The answer streams back over Server-Sent Events, with links to the pages it used.</li>
          <li>Without an API key, the server answers with the best-matching sentences instead.</li>
        </ol>
        <p className="small" style={{ marginTop: 10 }}>
          Read more in <Link to="/blog/how-this-site-works">How this site works</Link>.
        </p>
      </details>
    </div>
  );
}

export function NotFound() {
  usePageTitle("Not found");
  return (
    <div className="container center-card" style={{ textAlign: "center" }}>
      <h1>404</h1>
      <p className="muted" style={{ marginTop: 12 }}>
        That page doesn&apos;t exist. Maybe the AI knows where it went?
      </p>
      <div className="row" style={{ justifyContent: "center", marginTop: 24 }}>
        <Link className="btn primary" to="/">
          Go home
        </Link>
        <Link className="btn" to="/ask">
          Ask my AI
        </Link>
      </div>
    </div>
  );
}
