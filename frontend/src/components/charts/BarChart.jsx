import { shortDate } from "../../utils/dates";

const WIDTH = 720;
const HEIGHT = 220;
const PAD = { top: 12, right: 8, bottom: 26, left: 34 };

/** A tick step (1, 2, 5 x 10^n) giving about four gridlines up to `max`. */
function niceStep(max) {
    const raw = Math.max(max, 1) / 4;
    const magnitude = 10 ** Math.floor(Math.log10(raw));
    const fraction = raw / magnitude;
    return (fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10) * magnitude;
}

/**
 * Stacked bar chart of daily values.
 * `days` is [{date, ...numbers}], `series` is [{key, label, color}].
 */
export default function BarChart({ days, series, title }) {
    const totals = days.map((d) => series.reduce((sum, s) => sum + (d[s.key] ?? 0), 0));
    const step = niceStep(Math.max(0, ...totals));
    const top = Math.max(step * Math.ceil(Math.max(0, ...totals) / step), step);
    const innerW = WIDTH - PAD.left - PAD.right;
    const innerH = HEIGHT - PAD.top - PAD.bottom;
    const slot = innerW / Math.max(days.length, 1);
    const barW = Math.max(2, slot * 0.7);
    const y = (value) => PAD.top + innerH - (value / top) * innerH;
    const labelEvery = Math.max(1, Math.ceil(days.length / 8));
    const ticks = Array.from({ length: Math.floor(top / step) + 1 }, (_, i) => i * step);

    const summary = `${title}. ${series.map((s) => `${s.label}: ${days.reduce((n, d) => n + (d[s.key] ?? 0), 0)}`).join(", ")} over ${days.length} days.`;

    return (
        <figure style={{ margin: 0 }}>
            <svg className="chart" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary}>
                {ticks.map((t) => (
                    <g key={t}>
                        <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(t)} y2={y(t)} style={{ stroke: "var(--border)" }} />
                        <text x={PAD.left - 6} y={y(t) + 4} textAnchor="end">{t}</text>
                    </g>
                ))}
                {days.map((d, i) => {
                    const x = PAD.left + i * slot + (slot - barW) / 2;
                    let acc = 0;
                    return (
                        <g key={d.date}>
                            {series.map((s) => {
                                const value = d[s.key] ?? 0;
                                if (!value) return null;
                                const rect = (
                                    <rect key={s.key} x={x} width={barW} y={y(acc + value)} height={(value / top) * innerH} rx="1.5" style={{ fill: s.color }}>
                                        <title>{`${shortDate(d.date)} · ${s.label}: ${value}`}</title>
                                    </rect>
                                );
                                acc += value;
                                return rect;
                            })}
                            {i % labelEvery === 0 && (
                                <text x={x + barW / 2} y={HEIGHT - 8} textAnchor="middle">{shortDate(d.date)}</text>
                            )}
                        </g>
                    );
                })}
            </svg>
            <figcaption className="legend">
                {series.map((s) => (
                    <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>
                ))}
            </figcaption>
        </figure>
    );
}
