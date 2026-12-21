const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const dateOnly = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });

/** Server timestamps are UTC; SQLite may omit the zone, so assume UTC then. */
export function parseServerDate(value) {
    if (!value) return null;
    const text = String(value);
    return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(text) ? text : `${text}Z`);
}

export function formatDateTime(value) {
    const d = parseServerDate(value);
    return d && !Number.isNaN(d.getTime()) ? dateTime.format(d) : "—";
}

export function formatDate(value) {
    const d = value instanceof Date ? value : parseServerDate(value);
    return d && !Number.isNaN(d.getTime()) ? dateOnly.format(d) : "—";
}

/** "5 min ago" style label. */
export function timeAgo(value, now = Date.now()) {
    const d = parseServerDate(value);
    if (!d) return "";
    const seconds = Math.max(0, Math.round((now - d.getTime()) / 1000));
    if (seconds < 60) return "just now";
    const minutes = Math.round(seconds / 60);
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.round(minutes / 60);
    if (hours < 24) return `${hours} h ago`;
    const days = Math.round(hours / 24);
    return `${days} d ago`;
}

export function formatPercent(value) {
    return value === null || value === undefined ? "—" : `${Math.round(value * 1000) / 10}%`;
}

export function formatMs(value) {
    if (value === null || value === undefined) return "—";
    return value >= 1000 ? `${(value / 1000).toFixed(1)} s` : `${Math.round(value)} ms`;
}

export function formatSeconds(value) {
    if (value === null || value === undefined) return "—";
    if (value < 90) return `${Math.round(value)} s`;
    if (value < 5400) return `${Math.round(value / 60)} min`;
    return `${(value / 3600).toFixed(1)} h`;
}

export function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function statusTone(status) {
    return { open: "info", pending: "warning", resolved: "success", ready: "success", processing: "info", failed: "danger", pending_doc: "" }[status] ?? "";
}
