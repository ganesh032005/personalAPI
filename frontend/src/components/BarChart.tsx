import { useEffect, useId, useMemo, useState } from "react";
import { niceTicks, shortDay } from "../lib/format";

export interface BarSeries {
  name: string;
  values: (number | null)[];
  color: string; // CSS color or var(--series-n)
}

interface Props {
  days: string[];
  series: BarSeries[];
  format?: (v: number) => string;
  height?: number;
  label: string; // accessible description of what is plotted
  unit?: string;
}

const PAD = { top: 10, right: 4, bottom: 24, left: 40 };
const GAP = 2; // surface gap between stacked segments
const RADIUS = 4;

/**
 * Stacked (or single-series) column chart in plain SVG.
 * Specs: columns <= 24px, 4px rounded data-end (square at baseline), 2px surface
 * gap between segments, hairline grid, hover tooltip per column, legend for
 * 2+ series and a table view so nothing relies on colour alone.
 */
export function BarChart({ days, series, format = (v) => String(Math.round(v)), height = 220, label, unit }: Props) {
  const [hover, setHover] = useState<number | null>(null);
  const [el, setEl] = useState<HTMLDivElement | null>(null);
  const titleId = useId();
  const W = useWidth(el);

  const totals = useMemo(
    () => days.map((_, i) => series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0)),
    [days, series],
  );
  const hasData = series.some((s) => s.values.some((v) => v != null && v > 0));
  const ticks = niceTicks(Math.max(...totals, 0));
  const max = ticks[ticks.length - 1] || 1;

  const plotW = W - PAD.left - PAD.right;
  const plotH = height - PAD.top - PAD.bottom;
  const band = plotW / Math.max(days.length, 1);
  const barW = Math.min(24, band * 0.62);
  const y = (v: number) => PAD.top + plotH - (v / max) * plotH;
  // About six date labels, fewer when the chart is narrow.
  const labelEvery = Math.max(Math.ceil(days.length / 6), Math.ceil((days.length * 56) / plotW));

  if (!hasData)
    return (
      <div ref={setEl} className="chart-empty">
        No data for this period yet.
      </div>
    );

  return (
    <div className="chart" ref={setEl} onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-labelledby={titleId}>
        <title id={titleId}>{label}</title>
        {ticks.map((t) => (
          <g key={t}>
            {t > 0 && <line className="grid-line" x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} />}
            <text className="tick" x={PAD.left - 8} y={y(t) + 4} textAnchor="end">
              {format(t)}
            </text>
          </g>
        ))}
        {hover != null && <rect className="hover-band" x={PAD.left + hover * band} y={PAD.top} width={band} height={plotH} rx={4} />}

        {days.map((day, i) => {
          const cx = PAD.left + i * band + band / 2;
          let acc = 0;
          const segments = series
            .map((s) => ({ s, v: s.values[i] ?? 0 }))
            .filter((seg) => seg.v > 0);
          return (
            <g key={day}>
              {segments.map(({ s, v }, k) => {
                const top = y(acc + v);
                const bottom = y(acc);
                acc += v;
                const isTop = k === segments.length - 1;
                const h = Math.max(bottom - top - (k > 0 ? GAP : 0), 1);
                const yTop = top;
                return (
                  <path
                    key={s.name}
                    d={columnPath(cx - barW / 2, yTop, barW, h, isTop ? Math.min(RADIUS, h, barW / 2) : 0)}
                    fill={s.color}
                  />
                );
              })}
            </g>
          );
        })}

        <line className="baseline" x1={PAD.left} x2={W - PAD.right} y1={y(0)} y2={y(0)} />
        {days.map((day, i) =>
          i % labelEvery === (days.length - 1) % labelEvery ? (
            <text key={day} className="tick" x={PAD.left + i * band + band / 2} y={height - 6} textAnchor="middle">
              {shortDay(day)}
            </text>
          ) : null,
        )}

        {days.map((day, i) => (
          <rect
            key={day}
            className="hit"
            x={PAD.left + i * band}
            y={PAD.top}
            width={band}
            height={plotH + PAD.bottom}
            onMouseEnter={() => setHover(i)}
            onFocus={() => setHover(i)}
          />
        ))}
      </svg>

      {hover != null && (
        <Tooltip
          leftPct={((PAD.left + hover * band + band / 2) / W) * 100}
          topPct={(y(totals[hover]) / height) * 100}
          title={shortDay(days[hover])}
          rows={series.map((s) => ({ name: s.name, color: s.color, value: s.values[hover] }))}
          total={series.length > 1 ? totals[hover] : undefined}
          format={format}
          unit={unit}
        />
      )}

      {series.length > 1 && (
        <div className="legend" aria-hidden="true">
          {series.map((s) => (
            <span key={s.name}>
              <i style={{ background: s.color }} />
              {s.name}
            </span>
          ))}
        </div>
      )}
      <TableView days={days} series={series} format={format} />
    </div>
  );
}

/** Track the container's width so the SVG draws at 1:1 and text keeps its real size. */
function useWidth(el: HTMLElement | null, initial = 560): number {
  const [width, setWidth] = useState(initial);
  useEffect(() => {
    if (!el) return;
    const update = () => setWidth(Math.max(240, Math.round(el.getBoundingClientRect().width)));
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, [el]);
  return width;
}

/** Column with rounded top corners only (square where it meets the baseline). */
function columnPath(x: number, y: number, w: number, h: number, r: number): string {
  if (r <= 0) return `M${x},${y}h${w}v${h}h${-w}z`;
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}z`;
}

interface TooltipProps {
  leftPct: number;
  topPct: number;
  title: string;
  rows: { name: string; color: string; value: number | null | undefined }[];
  total?: number;
  format: (v: number) => string;
  unit?: string;
}

function Tooltip({ leftPct, topPct, title, rows, total, format, unit }: TooltipProps) {
  const left = Math.min(Math.max(leftPct, 12), 88);
  return (
    <div className="tooltip" style={{ left: `${left}%`, top: `${Math.max(topPct, 18)}%` }} role="status">
      <div className="t-title">{title}</div>
      {rows.map((r) => (
        <div className="t-row" key={r.name}>
          <span>
            <i style={{ background: r.color }} />
            {r.name}
          </span>
          <b>{r.value == null ? "–" : `${format(r.value)}${unit ? ` ${unit}` : ""}`}</b>
        </div>
      ))}
      {total != null && (
        <div className="t-row">
          <span>Total</span>
          <b>{format(total)}</b>
        </div>
      )}
    </div>
  );
}

function TableView({ days, series, format }: { days: string[]; series: BarSeries[]; format: (v: number) => string }) {
  return (
    <details className="table-view">
      <summary>View as table</summary>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Day</th>
              {series.map((s) => (
                <th key={s.name}>{s.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {days
              .map((d, i) => ({ d, i }))
              .reverse()
              .map(({ d, i }) => (
                <tr key={d}>
                  <td>{shortDay(d)}</td>
                  {series.map((s) => (
                    <td key={s.name}>{s.values[i] == null ? "–" : format(s.values[i] as number)}</td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** Horizontal bars for a ranked list (e.g. languages across repos). */
export function HBarList({ items, label }: { items: { name: string; value: number }[]; label: string }) {
  if (!items.length) return <div className="chart-empty">No data yet.</div>;
  const max = Math.max(...items.map((i) => i.value));
  return (
    <div className="chart" role="list" aria-label={label}>
      {items.map((item) => (
        <div className="hbar-row" role="listitem" key={item.name} title={`${item.name}: ${item.value}`}>
          <span>{item.name}</span>
          <div className="hbar-track">
            <div className="hbar-fill" style={{ width: `${(item.value / max) * 100}%` }} />
          </div>
          <span className="n">{item.value}</span>
        </div>
      ))}
    </div>
  );
}
