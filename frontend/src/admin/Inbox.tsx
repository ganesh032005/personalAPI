import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { formatDate, metricLabel, shortDay, timeAgo, todayISO } from "../lib/format";
import type { Entry, Message, MetricInfo } from "../lib/types";
import { ErrorBox, Loading } from "../components/ui";

/* ------------------------------------------------------------------ messages */

export function MessagesAdmin() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["admin", "messages", unreadOnly],
    queryFn: () => api<Message[]>(`/api/admin/messages${unreadOnly ? "?unread=true" : ""}`, { auth: true }),
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["admin"] });
  const mark = useMutation({
    mutationFn: ({ id, read }: { id: number; read: boolean }) =>
      api(`/api/admin/messages/${id}`, { method: "PATCH", body: { read }, auth: true }),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (id: number) => api(`/api/admin/messages/${id}`, { method: "DELETE", auth: true }),
    onSuccess: refresh,
  });

  return (
    <div className="stack">
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>Messages</h1>
        <span className="spacer" />
        <label className="check small">
          <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} />
          Unread only
        </label>
      </div>
      {isLoading && <Loading />}
      {(error || mark.error || remove.error) && <ErrorBox error={error || mark.error || remove.error} />}
      {data && data.length === 0 && <p className="muted">{unreadOnly ? "No unread messages." : "No messages yet."}</p>}
      {data?.map((m) => (
        <article key={m.id} className={`message${m.read ? "" : " unread"}`}>
          <div className="row">
            {!m.read && <span className="dot" aria-label="Unread" />}
            <strong>{m.name}</strong>
            <span className="muted small">&lt;{m.email}&gt;</span>
            <span className="spacer" />
            <span className="muted small" title={formatDate(m.created_at)}>
              {timeAgo(m.created_at)}
            </span>
          </div>
          {m.subject && <div style={{ fontWeight: 600, marginTop: 6 }}>{m.subject}</div>}
          <div className="body">{m.body}</div>
          <div className="row" style={{ marginTop: 12 }}>
            <a
              className="btn small"
              href={`mailto:${m.email}?subject=${encodeURIComponent(`Re: ${m.subject || "your message"}`)}`}
            >
              Reply by email
            </a>
            <button className="btn small" onClick={() => mark.mutate({ id: m.id, read: !m.read })}>
              Mark as {m.read ? "unread" : "read"}
            </button>
            <button
              className="btn small danger"
              onClick={() => confirm("Delete this message? This can't be undone.") && remove.mutate(m.id)}
            >
              Delete
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------- metrics */

const EMPTY_ENTRY = { metric: "workout_min", value: "", day: todayISO(), device: "", note: "" };

export function MetricsAdmin() {
  const qc = useQueryClient();
  const [form, setForm] = useState(EMPTY_ENTRY);
  const [saved, setSaved] = useState("");
  const metrics = useQuery({ queryKey: ["metrics"], queryFn: () => api<MetricInfo[]>("/api/stats/metrics") });
  const recent = useQuery({
    queryKey: ["admin", "entries"],
    queryFn: () => api<Entry[]>("/api/log/recent?days=14", { auth: true }),
  });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["admin"] });
    qc.invalidateQueries({ queryKey: ["metrics"] });
    qc.invalidateQueries({ queryKey: ["series"] });
    qc.invalidateQueries({ queryKey: ["stats-summary"] });
  };
  const log = useMutation({
    mutationFn: () =>
      api("/api/log", {
        method: "POST",
        auth: true,
        body: { metric: form.metric.trim(), value: Number(form.value), day: form.day, device: form.device, note: form.note },
      }),
    onSuccess: () => {
      setSaved(`Saved ${form.value} for ${metricLabel(form.metric)} on ${shortDay(form.day)}.`);
      setForm({ ...form, value: "", note: "" });
      refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (e: Entry) =>
      api(`/api/log?day=${e.day}&metric=${e.metric}&device=${encodeURIComponent(e.device)}`, { method: "DELETE", auth: true }),
    onSuccess: refresh,
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setSaved("");
    log.mutate();
  };
  const field = (k: keyof typeof EMPTY_ENTRY) => ({
    value: form[k],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value }),
  });

  return (
    <div className="stack" style={{ ["--gap" as string]: "20px" }}>
      <h1 style={{ fontSize: "1.8rem" }}>Metrics</h1>
      <form className="card stack" onSubmit={submit}>
        <h3>Log a value</h3>
        <p className="muted small">
          Logging the same day, metric and device again replaces the value. Scripts can do this too with the{" "}
          <code>X-API-Key</code> header.
        </p>
        <div className="form-grid">
          <label className="field">
            <span>Metric</span>
            <input className="input mono" list="metric-names" required pattern="[a-z0-9_]{1,40}" {...field("metric")} />
            <datalist id="metric-names">
              {["screen_time_min", "workout_min", "steps", "sleep_h", ...(metrics.data ?? []).map((m) => m.metric)].map((m) => (
                <option key={m} value={m} />
              ))}
            </datalist>
          </label>
          <label className="field">
            <span>Value</span>
            <input className="input" type="number" step="any" required {...field("value")} />
          </label>
          <label className="field">
            <span>Day</span>
            <input className="input" type="date" required {...field("day")} />
          </label>
          <label className="field">
            <span>Device (optional)</span>
            <input className="input" placeholder="phone, laptop…" maxLength={30} {...field("device")} />
          </label>
          <label className="field full">
            <span>Note (optional)</span>
            <input className="input" maxLength={200} {...field("note")} />
          </label>
        </div>
        {log.error && <ErrorBox error={log.error} />}
        {saved && (
          <div className="alert success" role="status">
            {saved}
          </div>
        )}
        <div>
          <button className="btn primary" disabled={log.isPending}>
            {log.isPending ? "Saving…" : "Save"}
          </button>
        </div>
      </form>

      {metrics.data && metrics.data.length > 0 && (
        <section className="card">
          <h3 style={{ marginBottom: 8 }}>Metrics with data</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Entries</th>
                <th>First day</th>
                <th>Last day</th>
              </tr>
            </thead>
            <tbody>
              {metrics.data.map((m) => (
                <tr key={m.metric}>
                  <td>
                    <a href={`/api/stats/${m.metric}?days=30`} className="mono">
                      {m.metric}
                    </a>
                  </td>
                  <td>{m.entries}</td>
                  <td>{shortDay(m.first_day)}</td>
                  <td>{shortDay(m.last_day)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <section className="card">
        <h3 style={{ marginBottom: 8 }}>Last 14 days</h3>
        {recent.isLoading && <Loading />}
        {(recent.error || remove.error) && <ErrorBox error={recent.error || remove.error} />}
        {recent.data && recent.data.length === 0 && <p className="muted">Nothing logged in the last two weeks.</p>}
        {recent.data && recent.data.length > 0 && (
          <div className="table-scroll" style={{ maxHeight: 420 }}>
            <table className="table">
              <thead>
                <tr>
                  <th>Day</th>
                  <th>Metric</th>
                  <th>Device</th>
                  <th>Value</th>
                  <th>Note</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {recent.data.map((e) => (
                  <tr key={`${e.day}-${e.metric}-${e.device}`}>
                    <td>{shortDay(e.day)}</td>
                    <td className="mono small">{e.metric}</td>
                    <td>{e.device || "–"}</td>
                    <td style={{ fontVariantNumeric: "tabular-nums" }}>{e.value}</td>
                    <td className="muted small">{e.note}</td>
                    <td className="actions">
                      <button className="btn small danger" onClick={() => remove.mutate(e)} aria-label={`Delete ${e.metric} on ${e.day}`}>
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
