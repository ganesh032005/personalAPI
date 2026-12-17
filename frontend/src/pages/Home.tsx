import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { get } from "../lib/api";
import { formatDate, formatMinutes, plural } from "../lib/format";
import type { GitHubActivity, GitHubSummary, PostSummary, Project, StatsSummary } from "../lib/types";
import { useProfile } from "../components/Layout";
import ContactForm from "../components/ContactForm";
import { SAMPLE_QUESTIONS } from "../components/ChatPanel";
import { ErrorBox, Icon, Loading, ProjectCard, StatTile, Tags, usePageTitle } from "../components/ui";

const SKILL_LABELS: Record<string, string> = { ai: "AI & ML", languages: "Languages" };

export default function Home() {
  const profile = useProfile();
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => get<Project[]>("/api/projects") });
  const posts = useQuery({ queryKey: ["posts"], queryFn: () => get<PostSummary[]>("/api/posts") });
  const stats = useQuery({ queryKey: ["stats-summary"], queryFn: () => get<StatsSummary>("/api/stats/summary") });
  const gh = useQuery({ queryKey: ["github"], queryFn: () => get<GitHubSummary>("/api/github"), retry: false });
  const activity = useQuery({
    queryKey: ["github-activity", 30],
    queryFn: () => get<GitHubActivity>("/api/github/activity?days=30"),
    retry: false,
  });
  const navigate = useNavigate();
  usePageTitle("Home");

  if (profile.isLoading) {
    return (
      <div className="container" style={{ paddingTop: 72 }}>
        <Loading lines={4} />
      </div>
    );
  }
  if (profile.error || !profile.data) {
    return (
      <div className="container" style={{ paddingTop: 72 }}>
        <ErrorBox error={profile.error}>The API isn&apos;t reachable right now. Is the backend running?</ErrorBox>
      </div>
    );
  }

  const { about, skills, links, interests } = profile.data;
  const featured = (projects.data ?? []).filter((p) => p.featured);
  const commits30 = activity.data?.commits.reduce((a, b) => a + b, 0);

  return (
    <div className="container">
      <section className="hero">
        <div>
          <div className="eyebrow">Hi, I&apos;m</div>
          <h1>
            {about.name}
            <span>.</span>
          </h1>
          <p className="lead">{about.tagline}</p>
          <div className="facts">
            {about.location && <span className="chip">📍 {about.location}</span>}
            {about.education && <span className="chip">🎓 {about.education}</span>}
          </div>
          <div className="actions">
            <Link to="/ask" className="btn primary">
              <Icon name="spark" size={16} /> Ask my AI about me
            </Link>
            <Link to="/projects" className="btn">
              See projects
            </Link>
            {links.github && (
              <a href={links.github} className="btn ghost" target="_blank" rel="noopener noreferrer">
                <Icon name="github" size={16} /> GitHub
              </a>
            )}
          </div>
        </div>
        <div className="hero-card stack" style={{ ["--gap" as string]: "12px" }}>
          <div className="row">
            <strong>Ask my AI</strong>
            <span className="badge accent">RAG</span>
          </div>
          <p className="muted small">
            An assistant that answers questions about me from this site&apos;s content: retrieval over my profile, projects and
            posts, with answers streamed from Claude.
          </p>
          <div className="chips">
            {SAMPLE_QUESTIONS.slice(0, 3).map((q) => (
              <button key={q} className="chip" onClick={() => navigate(`/ask?q=${encodeURIComponent(q)}`)}>
                {q}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="section" aria-label="Live numbers">
        <div className="grid stats">
          <StatTile label="Public repos" value={gh.data?.public_repos ?? "–"} hint={gh.data ? `${gh.data.total_stars} stars` : "GitHub"} />
          <StatTile label="Commits, last 30 days" value={commits30 ?? "–"} hint="public pushes" />
          <StatTile
            label="Workout streak"
            value={stats.data ? plural(stats.data.workout_streak, "day") : "–"}
            hint={stats.data ? `${stats.data.workout_days_30d} workout days this month` : undefined}
          />
          <StatTile label="Screen time, 7-day avg" value={formatMinutes(stats.data?.screen_time_7d_avg_min)} hint="phone + laptop" />
        </div>
        <p className="small muted" style={{ marginTop: 10 }}>
          Updated automatically by small scripts. <Link to="/dashboard">See the dashboard →</Link>
        </p>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2>Featured projects</h2>
          </div>
          <Link to="/projects">All projects →</Link>
        </div>
        {projects.isLoading ? (
          <Loading />
        ) : (
          <div className="grid cols-3">
            {featured.map((p) => (
              <ProjectCard key={p.id} project={p} />
            ))}
          </div>
        )}
      </section>

      <section className="section" id="skills">
        <div className="section-head">
          <h2>Skills</h2>
        </div>
        <div className="grid cols-2">
          {Object.entries(skills).map(([group, items]) => (
            <div className="card" key={group}>
              <h3 style={{ marginBottom: 12 }}>{SKILL_LABELS[group] ?? group.replace(/_/g, " ")}</h3>
              <Tags tags={items} />
            </div>
          ))}
          {interests.length > 0 && (
            <div className="card">
              <h3 style={{ marginBottom: 12 }}>Interests</h3>
              <Tags tags={interests} />
            </div>
          )}
        </div>
      </section>

      {(posts.data?.length ?? 0) > 0 && (
        <section className="section">
          <div className="section-head">
            <h2>Latest writing</h2>
            <Link to="/blog">All posts →</Link>
          </div>
          <ul className="list card">
            {posts.data!.slice(0, 3).map((p) => (
              <li key={p.id} className="post-item">
                <Link className="title" to={`/blog/${p.slug}`}>
                  {p.title}
                </Link>
                <p>{p.summary}</p>
                <div className="meta" style={{ marginTop: 6 }}>
                  <span>{formatDate(p.published_at)}</span>
                  <span>·</span>
                  <span>{p.reading_minutes} min read</span>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="section" id="contact">
        <div className="grid cols-2" style={{ alignItems: "start" }}>
          <div className="stack">
            <h2>Get in touch</h2>
            <p className="muted">
              Have an internship, a project idea or a question? Send a message and it lands straight in my inbox.
            </p>
            {links.github && (
              <p>
                Or find me on{" "}
                <a href={links.github} target="_blank" rel="noopener noreferrer">
                  GitHub
                </a>
                .
              </p>
            )}
          </div>
          <div className="card">
            <ContactForm />
          </div>
        </div>
      </section>
    </div>
  );
}
