import { useMemo } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ApiError, get } from "../lib/api";
import type { Project } from "../lib/types";
import { ErrorBox, Icon, Loading, Markdown, ProjectCard, Tags, usePageTitle } from "../components/ui";

export function ProjectsPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["projects"], queryFn: () => get<Project[]>("/api/projects") });
  const [params, setParams] = useSearchParams();
  const tag = params.get("tag");
  usePageTitle("Projects");

  const tags = useMemo(() => {
    const counts = new Map<string, number>();
    data?.forEach((p) => p.tags.forEach((t) => counts.set(t, (counts.get(t) ?? 0) + 1)));
    return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([t]) => t);
  }, [data]);

  const shown = (data ?? []).filter((p) => !tag || p.tags.some((t) => t.toLowerCase() === tag.toLowerCase()));

  return (
    <div className="container">
      <header className="page-head">
        <h1>Projects</h1>
        <p className="muted">Things I&apos;ve built, from AI experiments to full-stack apps.</p>
      </header>
      {tags.length > 0 && (
        <div className="chips" style={{ margin: "20px 0" }} role="group" aria-label="Filter by technology">
          <button className="chip" aria-pressed={!tag} onClick={() => setParams({})}>
            All
          </button>
          {tags.map((t) => (
            <button key={t} className="chip" aria-pressed={tag === t} onClick={() => setParams(tag === t ? {} : { tag: t })}>
              {t}
            </button>
          ))}
        </div>
      )}
      {isLoading && <Loading />}
      {error && <ErrorBox error={error} />}
      <div className="grid cols-3">
        {shown.map((p) => (
          <ProjectCard key={p.id} project={p} />
        ))}
      </div>
      {data && shown.length === 0 && <p className="muted">No projects with that tag.</p>}
    </div>
  );
}

export function ProjectDetailPage() {
  const { slug = "" } = useParams();
  const { data, isLoading, error } = useQuery({
    queryKey: ["project", slug],
    queryFn: () => get<Project>(`/api/projects/${encodeURIComponent(slug)}`),
  });
  usePageTitle(data?.name);

  return (
    <div className="container">
      <p style={{ paddingTop: 32 }}>
        <Link to="/projects">← All projects</Link>
      </p>
      {isLoading && <Loading lines={5} />}
      {error && (
        <ErrorBox>{error instanceof ApiError && error.status === 404 ? "That project doesn't exist." : (error as Error).message}</ErrorBox>
      )}
      {data && (
        <article className="stack" style={{ ["--gap" as string]: "18px" }}>
          <header className="page-head" style={{ paddingTop: 16 }}>
            <h1>{data.name}</h1>
            <p className="muted" style={{ fontSize: "1.15rem" }}>
              {data.summary}
            </p>
          </header>
          <Tags tags={data.tags} />
          {(data.repo_url || data.live_url) && (
            <div className="row">
              {data.repo_url && (
                <a className="btn" href={data.repo_url} target="_blank" rel="noopener noreferrer">
                  <Icon name="github" size={16} /> Source code
                </a>
              )}
              {data.live_url && (
                <a className="btn primary" href={data.live_url} target="_blank" rel="noopener noreferrer">
                  Live demo <Icon name="arrow" size={16} />
                </a>
              )}
            </div>
          )}
          {data.body ? (
            <div className="prose">
              <Markdown>{data.body}</Markdown>
            </div>
          ) : (
            <p className="muted">A full write-up for this project is coming soon.</p>
          )}
        </article>
      )}
    </div>
  );
}
