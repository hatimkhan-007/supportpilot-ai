import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { rangeFor } from "../utils/dates";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const RANGE = { start: "2026-11-01", end: "2026-11-03", timezone: "UTC" };
const OVERVIEW = {
    range: RANGE,
    conversations: { total: 5, ai_handled: 3, human_handled: 2, open: 2, pending: 2, resolved: 1 },
    messages: { total: 15, customer: 7, ai: 6, agent: 2 },
    ai: { resolution_rate: 0.4, resolved_by_ai: 2, conversations: 5, answer_rate: 0.8, answered: 4, unanswered: 1 },
    response_times: { ai_avg_ms: 760, ai_p95_ms: 1200, ai_samples: 5, human_avg_seconds: 180.5, human_samples: 2 },
};
const TRENDS = {
    range: RANGE,
    days: [
        { date: "2026-11-01", conversations_started: 2, customer_messages: 2, ai_messages: 2, agent_messages: 0 },
        { date: "2026-11-02", conversations_started: 2, customer_messages: 4, ai_messages: 3, agent_messages: 2 },
    ],
};
const questions = (items, extra = {}) => ({ range: RANGE, total: items.reduce((n, i) => n + i.count, 0), truncated: false, items, ...extra });
const q = (question, count, variants = 1) => ({ question, count, variants, last_asked_at: "2026-11-02T10:00:00Z", conversation_id: 1 });

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
    api.getOverview.mockResolvedValue(OVERVIEW);
    api.getTrends.mockResolvedValue(TRENDS);
    api.getFrequentQuestions.mockResolvedValue(questions([q("What is your refund policy?", 3, 3), q("Where is my order", 1)]));
    api.getUnansweredQuestions.mockResolvedValue(questions([q("Do you ship to Mars?", 1)]));
});

describe("analytics dashboard", () => {
    it("shows the real figures from the API", async () => {
        renderApp("/b/1/analytics");
        expect(await screen.findByText("40%")).toBeInTheDocument();
        expect(screen.getByText("2 of 5 conversations")).toBeInTheDocument();
        expect(screen.getByText("80%")).toBeInTheDocument();
        expect(screen.getByText("760 ms")).toBeInTheDocument();
        expect(screen.getByText("95th percentile 1.2 s")).toBeInTheDocument();
        expect(screen.getByText("3 min")).toBeInTheDocument(); // 180.5 s
        expect(screen.getByText("15 messages")).toBeInTheDocument();
        expect(screen.getByText(/UTC\)/)).toBeInTheDocument();
    });

    it("draws both trend charts from the daily data", async () => {
        renderApp("/b/1/analytics");
        expect(await screen.findByRole("img", { name: /Conversations started per day\. Conversations started: 4/ })).toBeInTheDocument();
        expect(screen.getByRole("img", { name: /Messages per day by sender\. Customer: 6, AI: 5, Team: 2/ })).toBeInTheDocument();
    });

    it("lists frequent and unanswered questions", async () => {
        renderApp("/b/1/analytics");
        const frequent = await screen.findByRole("list", { name: "Most frequent questions" });
        expect(within(frequent).getByText("What is your refund policy?")).toBeInTheDocument();
        expect(within(frequent).getByText("3 different wordings grouped")).toBeInTheDocument();
        const unanswered = screen.getByRole("list", { name: "Unanswered questions" });
        expect(within(unanswered).getByText("Do you ship to Mars?")).toBeInTheDocument();
        expect(screen.getByText(/grouped by shared keywords, so this is approximate/)).toBeInTheDocument();
    });

    it("requests the chosen date range and the viewer's time zone", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/analytics");
        await screen.findByText("40%");
        expect(api.getOverview).toHaveBeenLastCalledWith(1, rangeFor(30));

        await user.click(screen.getByRole("button", { name: "7 days" }));
        await waitFor(() => expect(api.getOverview).toHaveBeenLastCalledWith(1, rangeFor(7)));
        expect(api.getTrends).toHaveBeenLastCalledWith(1, rangeFor(7));
        expect(api.getFrequentQuestions).toHaveBeenLastCalledWith(1, { ...rangeFor(7), limit: 10 });
        expect(screen.getByRole("button", { name: "7 days" })).toHaveAttribute("aria-pressed", "true");
    });

    it("explains a period with no activity", async () => {
        api.getOverview.mockResolvedValue({ ...OVERVIEW, conversations: { ...OVERVIEW.conversations, total: 0 }, ai: { ...OVERVIEW.ai, resolution_rate: null, answer_rate: null }, response_times: { ai_avg_ms: null, ai_p95_ms: null, ai_samples: 0, human_avg_seconds: null, human_samples: 0 } });
        api.getFrequentQuestions.mockResolvedValue(questions([]));
        api.getUnansweredQuestions.mockResolvedValue(questions([]));
        renderApp("/b/1/analytics");

        expect(await screen.findByText(/No conversations in this period/)).toBeInTheDocument();
        expect(screen.getByText("No questions in this period")).toBeInTheDocument();
        expect(screen.getByText(/Every question was answered/)).toBeInTheDocument();
        expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(4);
    });

    it("keeps working when one panel fails, and lets that panel retry", async () => {
        const user = userEvent.setup();
        api.getFrequentQuestions.mockRejectedValueOnce({ message: "Network Error", request: {} });
        renderApp("/b/1/analytics");

        expect(await screen.findByText("40%")).toBeInTheDocument(); // the rest of the page is intact
        expect(screen.getByRole("list", { name: "Unanswered questions" })).toBeInTheDocument();
        await user.click(await screen.findByRole("button", { name: "Try again" }));
        expect(await screen.findByRole("list", { name: "Most frequent questions" })).toBeInTheDocument();
    });

    it("warns when the question scan was truncated", async () => {
        api.getFrequentQuestions.mockResolvedValue(questions([q("refund policy", 5)], { truncated: true }));
        renderApp("/b/1/analytics");
        expect(await screen.findByText(/Only the most recent messages in this period were analysed/)).toBeInTheDocument();
    });

    it("is not available to support agents", async () => {
        api.listWorkspaces.mockResolvedValue([workspace({ role: "agent" })]);
        renderApp("/b/1/analytics");
        await waitFor(() => expect(screen.getByTestId("location").textContent).toBe("/b/1/inbox"));
        expect(api.getOverview).not.toHaveBeenCalled();
    });
});
