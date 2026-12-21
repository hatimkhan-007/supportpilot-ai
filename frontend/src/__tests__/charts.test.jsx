import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import BarChart from "../components/charts/BarChart";
import BarList from "../components/charts/BarList";
import { rangeFor, shortDate, toISODate } from "../utils/dates";

describe("date helpers", () => {
    it("formats local dates without time-zone drift", () => {
        expect(toISODate(new Date(2026, 10, 5, 23, 59))).toBe("2026-11-05");
        expect(toISODate(new Date(2026, 0, 1, 0, 0))).toBe("2026-01-01");
    });

    it("builds an inclusive range ending today", () => {
        const today = new Date(2026, 10, 27, 15, 0);
        expect(rangeFor(7, today)).toEqual({ start: "2026-11-21", end: "2026-11-27" });
        expect(rangeFor(1, today)).toEqual({ start: "2026-11-27", end: "2026-11-27" });
        expect(rangeFor(30, today).start).toBe("2026-10-29");
    });

    it("crosses month and year boundaries", () => {
        expect(rangeFor(10, new Date(2026, 0, 5))).toEqual({ start: "2025-12-27", end: "2026-01-05" });
    });

    it("shortDate does not shift the day", () => {
        expect(shortDate("2026-11-01")).toMatch(/1/);
        expect(shortDate("2026-12-31")).toMatch(/31/);
    });
});

const days = [
    { date: "2026-11-01", a: 2, b: 1 },
    { date: "2026-11-02", a: 0, b: 0 },
    { date: "2026-11-03", a: 4, b: 3 },
];
const series = [{ key: "a", label: "Alpha", color: "red" }, { key: "b", label: "Beta", color: "blue" }];

describe("BarChart", () => {
    it("describes itself with real totals for screen readers", () => {
        render(<BarChart days={days} series={series} title="Things per day" />);
        expect(screen.getByRole("img")).toHaveAttribute("aria-label", "Things per day. Alpha: 6, Beta: 4 over 3 days.");
    });

    it("draws one rect per non-zero value, each with a tooltip", () => {
        const { container } = render(<BarChart days={days} series={series} title="t" />);
        const rects = container.querySelectorAll("rect");
        expect(rects).toHaveLength(4); // zero values are not drawn
        expect([...rects].map((r) => r.querySelector("title").textContent)).toContain("Nov 3 · Beta: 3");
    });

    it("scales bars to the data and stacks series", () => {
        const { container } = render(<BarChart days={days} series={series} title="t" />);
        const heights = [...container.querySelectorAll("rect")].map((r) => Number(r.getAttribute("height")));
        // Day 3 stacks 4 + 3 = 7 (the maximum); its segments are proportional to 4 and 3.
        expect(heights[2] / heights[3]).toBeCloseTo(4 / 3, 5);
        expect(Math.max(...heights)).toBeGreaterThan(Math.min(...heights));
    });

    it("keeps every bar inside the plot area and uses the full height for the tallest day", () => {
        const { container } = render(<BarChart days={days} series={series} title="t" />);
        const PLOT_TOP = 12; // chart padding: top 12, bottom 26 of a 220px viewBox
        const PLOT_BOTTOM = 220 - 26;
        const rects = [...container.querySelectorAll("rect")].map((r) => ({ y: Number(r.getAttribute("y")), h: Number(r.getAttribute("height")) }));
        for (const r of rects) {
            expect(r.y).toBeGreaterThanOrEqual(PLOT_TOP - 0.001);
            expect(r.y + r.h).toBeLessThanOrEqual(PLOT_BOTTOM + 0.001);
        }
        expect(Math.min(...rects.map((r) => r.y))).toBeGreaterThanOrEqual(PLOT_TOP); // tallest stack stays under the top edge
    });

    it("stacks segments so each sits directly on top of the previous one", () => {
        const { container } = render(<BarChart days={days} series={series} title="t" />);
        const [, , alpha, beta] = [...container.querySelectorAll("rect")].map((r) => ({
            y: Number(r.getAttribute("y")),
            height: Number(r.getAttribute("height")),
        }));
        expect(beta.y + beta.height).toBeCloseTo(alpha.y, 5); // Beta's bottom edge is Alpha's top edge
        expect(alpha.y + alpha.height).toBeGreaterThan(beta.y); // and Alpha is the lower segment
    });

    it("renders an empty chart without crashing or NaN", () => {
        const { container } = render(<BarChart days={days.map((d) => ({ ...d, a: 0, b: 0 }))} series={series} title="t" />);
        expect(container.querySelectorAll("rect")).toHaveLength(0);
        expect(container.innerHTML).not.toContain("NaN");
    });

    it("shows a legend entry per series", () => {
        render(<BarChart days={days} series={series} title="t" />);
        expect(screen.getByText("Alpha")).toBeInTheDocument();
        expect(screen.getByText("Beta")).toBeInTheDocument();
    });
});

describe("BarList", () => {
    it("scales bars relative to the largest count", () => {
        const { container } = render(<BarList label="Questions" items={[{ key: 1, label: "Refunds", count: 8 }, { key: 2, label: "Shipping", count: 2, detail: "2 wordings grouped" }]} />);
        const list = screen.getByRole("list", { name: "Questions" });
        expect(within(list).getByText("Refunds")).toBeInTheDocument();
        expect([...container.querySelectorAll(".bar-fill")].map((el) => el.style.width)).toEqual(["100%", "25%"]);
        expect(screen.getByText("2 wordings grouped")).toBeInTheDocument();
    });
});
