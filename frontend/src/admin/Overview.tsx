import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, get } from "../lib/api";
import type { Analytics, Health, Overview } from "../lib/types";
import { BarChart } from "../components/BarChart";
import { ErrorBox, Loading, StatTile } from "../components/ui";

export default function AdminOverview() {
  const overview = useQuery({ queryKey: ["admin", "overview"], queryFn: () => api<Overview>("/api/admin/overview", { auth: true }) });
  const analytics = useQuery({
    queryKey: ["admin", "analytics"],
    queryFn: () => api<Analytics>("/api/admin/analytics?days=30", { auth: true }),
  });
  const health = useQuery({ queryKey: ["health"], queryFn: () => get<Health>("/api/health") });
  const o = overview.data;

  return (
    <div className="stack" style={{ ["--gap" as string]: "20px" }}>
      <div className="row">
        <h1 style={{ fontSize: "1.8rem" }}>Overview</h1>
        {health.data && (
          <span className="badge">
            v{health.data.version} · database {health.data.database} · assistant: {health.data.assistant}
          </span>
        )}
      </div>
      {overview.error && <ErrorBox error={overview.error} />}
      <div className="grid stats">
        <StatTile label="Page views, 30 days" value={o?.views_30d ?? "–"} />
        <StatTile label="Unread messages" value={o?.unread_messages ?? "–"} hint={o ? `${o.messages} total` : undefined} />
        <StatTile label="Projects" value={o?.projects ?? "–"} />
        <StatTile label="Published posts" value={o?.posts ?? "–"} hint={o ? `${o.drafts} drafts` : undefined} />
        <StatTile label="Metric entries" value={o?.metric_entries ?? "–"} />
      </div>

      <section className="card chart-card">
        <h3>Page views</h3>
        <div className="sub">Views per day, last 30 days. Counted without cookies or IP addresses.</div>
        {analytics.isLoading ? (
          <Loading />
        ) : analytics.data ? (
          <BarChart
            label="Page views per day over the last 30 days"
            days={analytics.data.days}
            series={[{ name: "Views", color: "var(--series-1)", values: analytics.data.views }]}
          />
        ) : (
          <ErrorBox error={analytics.error} />
        )}
      </section>

      {analytics.data && analytics.data.top_paths.length > 0 && (
        <section className="card">
          <h3 style={{ marginBottom: 8 }}>Top pages</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Page</th>
                <th style={{ textAlign: "right" }}>Views</th>
              </tr>
            </thead>
            <tbody>
              {analytics.data.top_paths.map((p) => (
                <tr key={p.path}>
                  <td>
                    <Link to={p.path}>{p.path}</Link>
                  </td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{p.views}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}
