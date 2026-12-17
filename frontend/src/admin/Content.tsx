import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { formatDate } from "../lib/format";
import type { Post, PostInput, PostSummary, Project, ProjectInput } from "../lib/types";
import { ErrorBox, Loading, Markdown } from "../components/ui";

const toTags = (s: string) =>
  s
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);

function useInvalidate() {
  const qc = useQueryClient();
  return (...keys: string[]) => keys.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
}

/* ------------------------------------------------------------------ projects */

export function ProjectsAdmin() {
  const { data, isLoading, error } = useQuery({ queryKey: ["projects"], queryFn: () => api<Project[]>("/api/projects") });
  const invalidate = useInvalidate();
  const remove = useMutation({
    mutationFn: (slug: string) => api(`/api/projects/${slug}`, { method: "DELETE", auth: true }),
    onSuccess: () => invalidate("projects", "admin"),
  });

  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>Projects</h1>
        <span className="spacer" />
        <Link className="btn primary" to="/admin/projects/new">
          New project
        </Link>
      </div>
      {isLoading && <Loading />}
      {(error || remove.error) && <ErrorBox error={error || remove.error} />}
      {data && (
        <div className="card" style={{ padding: "8px 16px" }}>
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Tags</th>
                <th>Order</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.map((p) => (
                <tr key={p.id}>
                  <td>
                    <Link to={`/projects/${p.slug}`}>{p.name}</Link> {p.featured && <span className="badge accent">Featured</span>}
                    <div className="muted small">{p.summary}</div>
                  </td>
                  <td className="small muted">{p.tags.join(", ")}</td>
                  <td>{p.sort_order}</td>
                  <td className="actions">
                    <Link className="btn small" to={`/admin/projects/${p.slug}`}>
                      Edit
                    </Link>{" "}
                    <button
                      className="btn small danger"
                      onClick={() => confirm(`Delete "${p.name}"? This can't be undone.`) && remove.mutate(p.slug)}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const EMPTY_PROJECT = { name: "", slug: "", summary: "", body: "", tags: "", repo_url: "", live_url: "", featured: false, sort_order: 0 };

export function ProjectEditor() {
  const { slug } = useParams();
  const isNew = !slug || slug === "new";
  const navigate = useNavigate();
  const invalidate = useInvalidate();
  const [form, setForm] = useState(EMPTY_PROJECT);
  const existing = useQuery({
    queryKey: ["project", slug],
    queryFn: () => api<Project>(`/api/projects/${slug}`),
    enabled: !isNew,
  });

  useEffect(() => {
    const p = existing.data;
    if (p) setForm({ ...p, tags: p.tags.join(", "), repo_url: p.repo_url ?? "", live_url: p.live_url ?? "" });
  }, [existing.data]);

  const save = useMutation({
    mutationFn: (body: ProjectInput) =>
      api<Project>(isNew ? "/api/projects" : `/api/projects/${slug}`, { method: isNew ? "POST" : "PUT", body, auth: true }),
    onSuccess: () => {
      invalidate("projects", "project", "admin");
      navigate("/admin/projects");
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({
      name: form.name,
      slug: form.slug || undefined,
      summary: form.summary,
      body: form.body,
      tags: toTags(form.tags),
      repo_url: form.repo_url || null,
      live_url: form.live_url || null,
      featured: form.featured,
      sort_order: Number(form.sort_order) || 0,
    });
  };

  const field = (k: keyof typeof EMPTY_PROJECT) => ({
    value: form[k] as string,
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value }),
  });

  if (!isNew && existing.isLoading) return <Loading />;
  if (existing.error) return <ErrorBox error={existing.error} />;

  return (
    <form className="stack" onSubmit={submit}>
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>{isNew ? "New project" : `Edit ${existing.data?.name}`}</h1>
        <span className="spacer" />
        <Link className="btn" to="/admin/projects">
          Cancel
        </Link>
        <button className="btn primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </button>
      </div>
      {save.error && <ErrorBox error={save.error} />}
      <div className="form-grid">
        <label className="field">
          <span>Name</span>
          <input className="input" required maxLength={120} {...field("name")} />
        </label>
        <label className="field">
          <span>Slug (optional, from the name)</span>
          <input className="input mono" pattern="[a-z0-9]+(-[a-z0-9]+)*" maxLength={80} {...field("slug")} />
        </label>
        <label className="field full">
          <span>Summary</span>
          <input className="input" maxLength={300} {...field("summary")} />
        </label>
        <label className="field">
          <span>Tags (comma separated)</span>
          <input className="input" {...field("tags")} />
        </label>
        <label className="field">
          <span>Sort order</span>
          <input className="input" type="number" {...field("sort_order")} />
        </label>
        <label className="field">
          <span>Repository URL</span>
          <input className="input" type="url" {...field("repo_url")} />
        </label>
        <label className="field">
          <span>Live URL</span>
          <input className="input" type="url" {...field("live_url")} />
        </label>
        <label className="check full">
          <input type="checkbox" checked={form.featured} onChange={(e) => setForm({ ...form, featured: e.target.checked })} />
          Featured on the home page
        </label>
      </div>
      <MarkdownEditor value={form.body} onChange={(body) => setForm({ ...form, body })} />
    </form>
  );
}

/* --------------------------------------------------------------------- posts */

export function PostsAdmin() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["posts", "all"],
    queryFn: () => api<PostSummary[]>("/api/posts?include_drafts=true", { auth: true }),
  });
  const invalidate = useInvalidate();
  const remove = useMutation({
    mutationFn: (slug: string) => api(`/api/posts/${slug}`, { method: "DELETE", auth: true }),
    onSuccess: () => invalidate("posts", "admin"),
  });

  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>Posts</h1>
        <span className="spacer" />
        <Link className="btn primary" to="/admin/posts/new">
          New post
        </Link>
      </div>
      {isLoading && <Loading />}
      {(error || remove.error) && <ErrorBox error={error || remove.error} />}
      {data && data.length === 0 && <p className="muted">No posts yet.</p>}
      {data && data.length > 0 && (
        <div className="card" style={{ padding: "8px 16px" }}>
          <table className="table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>Updated</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.map((p) => (
                <tr key={p.id}>
                  <td>
                    {p.published ? <Link to={`/blog/${p.slug}`}>{p.title}</Link> : p.title}
                    <div className="muted small">{p.reading_minutes} min read</div>
                  </td>
                  <td>{p.published ? <span className="badge accent">Published</span> : <span className="badge">Draft</span>}</td>
                  <td className="small muted">{formatDate(p.updated_at)}</td>
                  <td className="actions">
                    <Link className="btn small" to={`/admin/posts/${p.slug}`}>
                      Edit
                    </Link>{" "}
                    <button
                      className="btn small danger"
                      onClick={() => confirm(`Delete "${p.title}"? This can't be undone.`) && remove.mutate(p.slug)}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const EMPTY_POST = { title: "", slug: "", summary: "", body: "", tags: "", published: false };

export function PostEditor() {
  const { slug } = useParams();
  const isNew = !slug || slug === "new";
  const navigate = useNavigate();
  const invalidate = useInvalidate();
  const [form, setForm] = useState(EMPTY_POST);
  const existing = useQuery({
    queryKey: ["post", slug, "admin"],
    queryFn: () => api<Post>(`/api/posts/${slug}`, { auth: true }),
    enabled: !isNew,
  });

  useEffect(() => {
    const p = existing.data;
    if (p) setForm({ ...p, tags: p.tags.join(", ") });
  }, [existing.data]);

  const save = useMutation({
    mutationFn: (body: PostInput) =>
      api<Post>(isNew ? "/api/posts" : `/api/posts/${slug}`, { method: isNew ? "POST" : "PUT", body, auth: true }),
    onSuccess: () => {
      invalidate("posts", "post", "admin");
      navigate("/admin/posts");
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({ ...form, slug: form.slug || undefined, tags: toTags(form.tags) });
  };

  const field = (k: "title" | "slug" | "summary" | "tags") => ({
    value: form[k],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value }),
  });

  if (!isNew && existing.isLoading) return <Loading />;
  if (existing.error) return <ErrorBox error={existing.error} />;

  return (
    <form className="stack" onSubmit={submit}>
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>{isNew ? "New post" : "Edit post"}</h1>
        <span className="spacer" />
        <Link className="btn" to="/admin/posts">
          Cancel
        </Link>
        <button className="btn primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : form.published ? "Save & publish" : "Save draft"}
        </button>
      </div>
      {save.error && <ErrorBox error={save.error} />}
      <div className="form-grid">
        <label className="field">
          <span>Title</span>
          <input className="input" required maxLength={200} {...field("title")} />
        </label>
        <label className="field">
          <span>Slug (optional, from the title)</span>
          <input className="input mono" pattern="[a-z0-9]+(-[a-z0-9]+)*" maxLength={120} {...field("slug")} />
        </label>
        <label className="field full">
          <span>Summary</span>
          <input className="input" maxLength={400} {...field("summary")} />
        </label>
        <label className="field">
          <span>Tags (comma separated)</span>
          <input className="input" {...field("tags")} />
        </label>
        <label className="check" style={{ alignSelf: "end", paddingBottom: 10 }}>
          <input type="checkbox" checked={form.published} onChange={(e) => setForm({ ...form, published: e.target.checked })} />
          Published (visible to everyone)
        </label>
      </div>
      <MarkdownEditor value={form.body} onChange={(body) => setForm({ ...form, body })} rows={22} />
    </form>
  );
}

function MarkdownEditor({ value, onChange, rows = 14 }: { value: string; onChange: (v: string) => void; rows?: number }) {
  return (
    <div className="editor">
      <label className="field">
        <span>Body (Markdown)</span>
        <textarea className="input mono" rows={rows} value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
      <div className="field">
        <span style={{ display: "block", fontSize: "0.85rem", fontWeight: 600, marginBottom: 6 }}>Preview</span>
        <div className="preview prose">{value ? <Markdown>{value}</Markdown> : <p className="muted">Nothing to preview yet.</p>}</div>
      </div>
    </div>
  );
}
