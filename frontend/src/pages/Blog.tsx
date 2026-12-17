import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ApiError, get } from "../lib/api";
import { formatDate } from "../lib/format";
import type { Post, PostSummary } from "../lib/types";
import { ErrorBox, Loading, Markdown, Tags, usePageTitle } from "../components/ui";

export function BlogPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["posts"], queryFn: () => get<PostSummary[]>("/api/posts") });
  usePageTitle("Blog");

  return (
    <div className="container">
      <header className="page-head">
        <h1>Blog</h1>
        <p className="muted">Notes on what I&apos;m building and learning.</p>
      </header>
      <div style={{ marginTop: 24 }}>
        {isLoading && <Loading />}
        {error && <ErrorBox error={error} />}
        {data && data.length === 0 && <p className="muted">No posts yet. Check back soon.</p>}
        {data && data.length > 0 && (
          <ul className="list">
            {data.map((p) => (
              <li key={p.id} className="post-item">
                <div className="meta">
                  <span>{formatDate(p.published_at)}</span>
                  <span>·</span>
                  <span>{p.reading_minutes} min read</span>
                </div>
                <Link className="title" to={`/blog/${p.slug}`} style={{ display: "inline-block", marginTop: 4 }}>
                  {p.title}
                </Link>
                {p.summary && <p>{p.summary}</p>}
                <div style={{ marginTop: 8 }}>
                  <Tags tags={p.tags} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export function PostPage() {
  const { slug = "" } = useParams();
  const { data, isLoading, error } = useQuery({
    queryKey: ["post", slug],
    queryFn: () => get<Post>(`/api/posts/${encodeURIComponent(slug)}`),
  });
  usePageTitle(data?.title);

  return (
    <div className="container">
      <p style={{ paddingTop: 32 }}>
        <Link to="/blog">← All posts</Link>
      </p>
      {isLoading && <Loading lines={6} />}
      {error && (
        <ErrorBox>{error instanceof ApiError && error.status === 404 ? "That post doesn't exist." : (error as Error).message}</ErrorBox>
      )}
      {data && (
        <article>
          <header className="page-head" style={{ paddingTop: 16 }}>
            <h1>{data.title}</h1>
            <div className="meta" style={{ marginTop: 12 }}>
              <span>{formatDate(data.published_at)}</span>
              <span>·</span>
              <span>{data.reading_minutes} min read</span>
            </div>
          </header>
          <div className="prose" style={{ marginTop: 24 }}>
            <Markdown>{data.body}</Markdown>
          </div>
          <div style={{ marginTop: 32 }}>
            <Tags tags={data.tags} />
          </div>
        </article>
      )}
    </div>
  );
}
