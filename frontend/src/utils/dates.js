const pad = (n) => String(n).padStart(2, "0");

/** YYYY-MM-DD for a Date, in the viewer's local calendar. */
export function toISODate(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** Inclusive range covering the last `days` days, ending today (local). */
export function rangeFor(days, today = new Date()) {
    const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (days - 1));
    return { start: toISODate(start), end: toISODate(today) };
}

/** "Nov 27" from a YYYY-MM-DD string, without time-zone shifting. */
export function shortDate(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(new Date(y, m - 1, d));
}
