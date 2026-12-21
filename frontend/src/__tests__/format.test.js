import { describe, expect, it } from "vitest";
import { formatBytes, formatMs, formatPercent, formatSeconds, parseServerDate, timeAgo } from "../utils/format";

describe("parseServerDate", () => {
    it("treats zone-less server timestamps as UTC", () => {
        expect(parseServerDate("2026-11-27 10:00:00").toISOString()).toBe("2026-11-27T10:00:00.000Z");
        expect(parseServerDate("2026-11-27T10:00:00+05:00").toISOString()).toBe("2026-11-27T05:00:00.000Z");
        expect(parseServerDate("2026-11-27T10:00:00Z").toISOString()).toBe("2026-11-27T10:00:00.000Z");
    });
    it("returns null for empty values", () => {
        expect(parseServerDate(null)).toBeNull();
    });
});

describe("number formatting", () => {
    it("formats percentages and handles missing values", () => {
        expect(formatPercent(0.4)).toBe("40%");
        expect(formatPercent(0.8333)).toBe("83.3%");
        expect(formatPercent(null)).toBe("—");
    });
    it("formats durations", () => {
        expect(formatMs(760)).toBe("760 ms");
        expect(formatMs(1200)).toBe("1.2 s");
        expect(formatMs(undefined)).toBe("—");
        expect(formatSeconds(45)).toBe("45 s");
        expect(formatSeconds(300)).toBe("5 min");
        expect(formatSeconds(7200)).toBe("2.0 h");
    });
    it("formats file sizes", () => {
        expect(formatBytes(512)).toBe("512 B");
        expect(formatBytes(2048)).toBe("2.0 KB");
        expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
    });
});

it("timeAgo", () => {
    const now = Date.parse("2026-11-27T12:00:00Z");
    expect(timeAgo("2026-11-27T11:59:40Z", now)).toBe("just now");
    expect(timeAgo("2026-11-27T11:30:00Z", now)).toBe("30 min ago");
    expect(timeAgo("2026-11-27T09:00:00Z", now)).toBe("3 h ago");
    expect(timeAgo("2026-11-25T12:00:00Z", now)).toBe("2 d ago");
});
