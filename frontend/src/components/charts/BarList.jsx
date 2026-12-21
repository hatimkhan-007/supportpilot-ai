/** Horizontal ranked bars, e.g. most common questions. */
export default function BarList({ items, label = "Ranked list" }) {
    const max = Math.max(1, ...items.map((i) => i.count));
    return (
        <ol className="bar-list list" aria-label={label} style={{ listStyle: "none" }}>
            {items.map((item) => (
                <li key={item.key} className="bar-row" style={{ padding: 0, border: 0 }}>
                    <span style={{ overflowWrap: "anywhere" }}>{item.label}</span>
                    <strong>{item.count}</strong>
                    <div className="bar-track" aria-hidden="true">
                        <div className="bar-fill" style={{ width: `${(item.count / max) * 100}%` }} />
                    </div>
                    {item.detail && <span className="muted small" style={{ gridColumn: "1 / -1" }}>{item.detail}</span>}
                </li>
            ))}
        </ol>
    );
}
