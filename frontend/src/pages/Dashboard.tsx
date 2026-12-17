import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { get } from "../lib/api";
import { formatDate, formatMinutes, plural } from "../lib/format";
import type { GitHubActivity, GitHubSummary, MetricSeries, StatsSummary } from "../lib/types";
import { BarChart, HBarList } from "../components/BarChart";
import { ErrorBox, Loading, StatTile, usePageTitle } from "../components/ui";

const RANGES = [7, 30, 90] as const;
const DEVICE_COLORS = ["var(--series-1)", "var(--series-2)"];

export default function Dashboard() {
  const [days, setDays] = useState<(typeof RANGES)[number]>(30);
  usePageTitle("Dashboard");

  const summary = useQuery({ queryKey: ["stats-summary"], queryFn: () => get<StatsSummary>("/api/stats/summary") });
  const screen = useQuery({
    queryKey: ["series", "screen_time_min", days],
    queryFn: () => get<MetricSeries>(`/api/stats/screen_time_min?days=${days}`),
  });
  const workout = useQuery({
    queryKey: ["series", "workout_min", days],
    queryFn: () => get<MetricSeries>(`/api/stats/workout_min?days=${days}`),
  });
  const gh = useQuery({ queryKey: ["github"], queryFn: () => get<GitHubSummary>("/api/github"), retry: false });
  const activity = useQuery({
    queryKey: ["github-activity", days],
    queryFn: () => get<GitHubActivity>(`/api/github/activity?days=${Math.min(days, 90)}`),
    retry: false,
  });

  const s = summary.data;
  const commits = activity.data?.commits.reduce((a, b) => a + b, 0);

  return (
    <div className="container">
      <header className="page-head">
        <h1>Dashboard</h1>
        <p className="muted">
          Live numbers from my laptop, phone and GitHub, sent to this site&apos;s API by small scripts and served from the same
          endpoints anyone can call.
        </p>
      </header>

      <div className="row" style={{ margin: "24px 0 16px" }} role="group" aria-label="Time range">
        {RANGES.map((r) => (
          <button key={r} className="chip" aria-pressed={days === r} onClick={() => setDays(r)}>
            Last {r} days
          </button>
        ))}
      </div>

      {summary.error && <ErrorBox error={summary.error} />}
      <div className="grid stats">
        <StatTile label="Screen time today" value={formatMinutes(s?.today.screen_time_min)} />
        <StatTile label="Screen time, 7-day avg" value={formatMinutes(s?.screen_time_7d_avg_min)} />
        <StatTile label="Workout streak" value={s ? plural(s.workout_streak, "day") : "–"} />
        <StatTile label="Workout days, last 30" value={s?.workout_days_30d ?? "–"} hint={s ? `${s.workout_minutes_30d} minutes total` : undefined} />
        <StatTile label={`Commits, last ${days} days`} value={commits ?? "–"} hint="public pushes" />
      </div>

      <div className="grid cols-2" style={{ marginTop: 16 }}>
        <ChartCard title="Screen time" sub="Hours per day, by device">
          {screen.isLoading ? (
            <Loading />
          ) : screen.data ? (
            <BarChart
              label={`Screen time in hours per day over the last ${days} days, stacked by device`}
              days={screen.data.days}
              series={Object.entries(screen.data.series).map(([device, values], i) => ({
                name: device,
                color: DEVICE_COLORS[i % DEVICE_COLORS.length],
                values: values.map((v) => (v == null ? null : v / 60)),
              }))}
              format={(v) => (Number.isInteger(v) ? String(v) : v.toFixed(1))}
              unit="h"
            />
          ) : (
            <ErrorBox error={screen.error} />
          )}
        </ChartCard>

        <ChartCard title="Workouts" sub="Minutes per day">
          {workout.isLoading ? (
            <Loading />
          ) : workout.data ? (
            <BarChart
              label={`Workout minutes per day over the last ${days} days`}
              days={workout.data.days}
              series={Object.entries(workout.data.series).map(([device, values]) => ({
                name: device === "all" ? "Workout" : device,
                color: "var(--series-1)",
                values,
              }))}
              unit="min"
            />
          ) : (
            <ErrorBox error={workout.error} />
          )}
        </ChartCard>

        <ChartCard title="GitHub commits" sub="Commits per day from public pushes">
          {activity.isLoading ? (
            <Loading />
          ) : activity.data ? (
            <BarChart
              label={`GitHub commits per day over the last ${days} days`}
              days={activity.data.days}
              series={[{ name: "Commits", color: "var(--series-1)", values: activity.data.commits }]}
            />
          ) : (
            <div className="chart-empty">GitHub data is unavailable right now (rate limit?). Try again soon.</div>
          )}
        </ChartCard>

        <ChartCard title="Languages" sub="Primary language of my own (non-fork) repos">
          {gh.isLoading ? (
            <Loading />
          ) : gh.data ? (
            <HBarList
              label="Number of repositories per primary language"
              items={Object.entries(gh.data.languages).map(([name, value]) => ({ name, value }))}
            />
          ) : (
            <div className="chart-empty">GitHub data is unavailable right now.</div>
          )}
        </ChartCard>
      </div>

      {gh.data && gh.data.recent_repos.length > 0 && (
        <section className="section">
          <div className="section-head">
            <h2>Recently pushed repos</h2>
            <a href={gh.data.url} target="_blank" rel="noopener noreferrer">
              @{gh.data.username} on GitHub →
            </a>
          </div>
          <ul className="list card">
            {gh.data.recent_repos.map((r) => (
              <li key={r.name} className="repo">
                <div>
                  <a href={r.url} target="_blank" rel="noopener noreferrer">
                    <strong>{r.name}</strong>
                  </a>
                  <div className="desc">{r.description || "No description"}</div>
                </div>
                <div className="side">
                  {r.language ?? ""}
                  {r.stars > 0 && ` · ★ ${r.stars}`}
                  <br />
                  {formatDate(r.pushed_at)}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function ChartCard({ title, sub, children }: { title: string; sub: string; children: React.ReactNode }) {
  return (
    <section className="card chart-card">
      <h3>{title}</h3>
      <div className="sub">{sub}</div>
      {children}
    </section>
  );
}
