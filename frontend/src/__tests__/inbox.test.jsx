import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const apiError = (status, detail) => ({ response: { status, data: { detail } } });
const item = (overrides = {}) => ({
    id: 1, customer_name: "Sam", customer_email: null, status: "open", handler: "ai", assigned_to: null,
    last_message: { role: "customer", preview: "What is your refund policy?", created_at: "2026-11-27T10:00:00Z" },
    message_count: 2, awaiting_human: false, needs_attention: false, handoff_requested_at: null,
    created_at: "2026-11-27T09:59:00Z", last_message_at: "2026-11-27T10:00:00Z", ...overrides,
});
const page = (items, total = items.length) => ({ items, total, limit: 20, offset: 0 });
const COUNTS = { open: 3, pending: 2, resolved: 1, total: 6, human_handled: 1 };
const message = (overrides) => ({ id: 1, role: "customer", content: "Hello", grounded: null, sources: null, author_name: null, created_at: "2026-11-27T10:00:00Z", ...overrides });
const detail = (overrides = {}) => ({
    ...item(),
    messages: [
        message({ id: 1, content: "What is your refund policy?" }),
        message({ id: 2, role: "ai", content: "Within 30 days [1].", grounded: true, sources: [{ ref: 1, document_id: 4, filename: "refunds.txt", chunk_index: 0, snippet: "Refunds: 30 days.", score: 0.8 }] }),
    ],
    ...overrides,
});
const ASSIGNEES = [{ id: "u-owner", name: "Alice", role: "owner" }, { id: "u-agnes", name: "Agnes", role: "agent" }];

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
    api.listConversations.mockResolvedValue(page([item()]));
    api.conversationCounts.mockResolvedValue(COUNTS);
    api.listAssignees.mockResolvedValue(ASSIGNEES);
    api.getConversation.mockResolvedValue(detail());
});

describe("inbox list", () => {
    it("shows conversations with previews, flags and tab counts", async () => {
        api.listConversations.mockResolvedValue(page([
            item(),
            item({ id: 2, customer_name: null, customer_email: "kim@example.com", handler: "human", status: "pending", awaiting_human: true, assigned_to: { id: "u-agnes", name: "Agnes", role: "agent" },
                last_message: { role: "customer", preview: "Are you there?", created_at: "2026-11-27T10:01:00Z" } }),
        ]));
        renderApp("/b/1/inbox");

        expect(await screen.findByRole("link", { name: "Conversation with Sam" })).toHaveAttribute("href", "/b/1/inbox/1");
        const second = screen.getByRole("link", { name: "Conversation with kim@example.com" });
        expect(within(second).getByText("Awaiting reply")).toBeInTheDocument();
        expect(within(second).getByText("Human")).toBeInTheDocument();
        expect(within(second).getByText("→ Agnes")).toBeInTheDocument();
        expect(await screen.findByRole("button", { name: "Needs attention (2)" })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "All (6)" })).toBeInTheDocument();
        expect(screen.getByText("Select a conversation")).toBeInTheDocument();
    });

    it("distinguishes an empty inbox from an empty filter result", async () => {
        const user = userEvent.setup();
        api.listConversations.mockResolvedValue(page([]));
        renderApp("/b/1/inbox");
        expect(await screen.findByText("No conversations yet")).toBeInTheDocument();

        await user.click(screen.getByRole("button", { name: /^Open/ }));
        expect(await screen.findByText("No matching conversations")).toBeInTheDocument();
    });

    it("filters by status and assignee through the API", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/inbox");
        await screen.findByRole("link", { name: "Conversation with Sam" });

        await user.click(screen.getByRole("button", { name: /^Needs attention/ }));
        await waitFor(() => expect(api.listConversations).toHaveBeenLastCalledWith(1, { limit: 20, offset: 0, status: "pending" }));
        await user.selectOptions(screen.getByLabelText("Filter by assignee"), "me");
        await waitFor(() => expect(api.listConversations).toHaveBeenLastCalledWith(1, { limit: 20, offset: 0, status: "pending", assigned: "me" }));
    });

    it("debounces search and sends it trimmed", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/inbox");
        await screen.findByRole("link", { name: "Conversation with Sam" });
        const callsBefore = api.listConversations.mock.calls.length;

        await user.type(screen.getByLabelText("Search conversations"), "  refund ");
        expect(api.listConversations.mock.calls.length).toBe(callsBefore); // nothing sent per keystroke
        await waitFor(() => expect(api.listConversations).toHaveBeenLastCalledWith(1, { limit: 20, offset: 0, search: "refund" }));
    });

    it("pages through results and returns to the first page when filters change", async () => {
        const user = userEvent.setup();
        api.listConversations.mockResolvedValue(page([item()], 45));
        renderApp("/b/1/inbox");

        expect(await screen.findByText("1–20 of 45")).toBeInTheDocument();
        await user.click(screen.getByRole("button", { name: "Next" }));
        await waitFor(() => expect(api.listConversations).toHaveBeenLastCalledWith(1, { limit: 20, offset: 20 }));
        expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();

        await user.click(screen.getByRole("button", { name: /^Open/ }));
        await waitFor(() => expect(api.listConversations).toHaveBeenLastCalledWith(1, { limit: 20, offset: 0, status: "open" }));
    });

    it("shows an error with retry when the list fails to load", async () => {
        const user = userEvent.setup();
        api.listConversations.mockRejectedValueOnce(apiError(500, "boom"));
        renderApp("/b/1/inbox");
        await user.click(await screen.findByRole("button", { name: "Try again" }));
        expect(await screen.findByRole("link", { name: "Conversation with Sam" })).toBeInTheDocument();
    });
});

describe("conversation detail", () => {
    it("shows the whole conversation with senders and sources", async () => {
        renderApp("/b/1/inbox/1");
        const log = await screen.findByRole("log", { name: "Messages" });
        expect(within(log).getByText("What is your refund policy?")).toBeInTheDocument();
        expect(within(log).getByText("Within 30 days [1].")).toBeInTheDocument();
        expect(within(log).getByText(/Customer ·/)).toBeInTheDocument();
        expect(within(log).getByText(/AI assistant ·/)).toBeInTheDocument();
        expect(within(log).getByText("1 source")).toBeInTheDocument();
        expect(within(log).getByText("[1] refunds.txt")).toBeInTheDocument();
        expect(api.getConversation).toHaveBeenCalledWith(1, "1");
    });

    it("attributes agent messages to the person and flags unanswered AI replies", async () => {
        api.getConversation.mockResolvedValue(detail({
            handler: "human",
            messages: [
                message({ id: 1, content: "Do you ship to Mars?" }),
                message({ id: 2, role: "ai", content: "I don't know.", grounded: false }),
                message({ id: 3, role: "agent", content: "Let me check.", author_name: "Agnes" }),
            ],
        }));
        renderApp("/b/1/inbox/1");
        expect(await screen.findByText(/Agnes ·/)).toBeInTheDocument();
        expect(screen.getByText(/not in documents/)).toBeInTheDocument();
        expect(screen.getByText("Handled by a person")).toBeInTheDocument();
    });

    it("tells the owner when a customer asked for a person", async () => {
        api.getConversation.mockResolvedValue(detail({ handoff_requested_at: "2026-11-27T10:05:00Z" }));
        renderApp("/b/1/inbox/1");
        expect(await screen.findByText(/asked to speak to a person/)).toBeInTheDocument();
    });

    it("explains when the conversation does not exist", async () => {
        api.getConversation.mockRejectedValue(apiError(404, "Conversation not found"));
        renderApp("/b/1/inbox/999");
        expect(await screen.findByText("Conversation not found")).toBeInTheDocument();
    });

    it("changes status and assignee", async () => {
        const user = userEvent.setup();
        api.updateConversation.mockImplementation(async (_b, _c, body) => detail({ ...body }));
        renderApp("/b/1/inbox/1");

        await user.selectOptions(await screen.findByLabelText("Status"), "resolved");
        await waitFor(() => expect(api.updateConversation).toHaveBeenCalledWith(1, "1", { status: "resolved" }));

        await user.selectOptions(screen.getByLabelText("Assigned to"), "u-agnes");
        await waitFor(() => expect(api.updateConversation).toHaveBeenLastCalledWith(1, "1", { assigned_to_id: "u-agnes" }));
        await user.selectOptions(screen.getByLabelText("Assigned to"), "");
        await waitFor(() => expect(api.updateConversation).toHaveBeenLastCalledWith(1, "1", { assigned_to_id: null }));
    });

    it("lets a person take over, then hand back to the AI", async () => {
        const user = userEvent.setup();
        api.takeOverConversation.mockResolvedValue(detail({ handler: "human" }));
        api.releaseConversation.mockResolvedValue(detail({ handler: "ai" }));
        renderApp("/b/1/inbox/1");

        await user.click(await screen.findByRole("button", { name: "Take over" }));
        expect(await screen.findByRole("button", { name: "Hand back to AI" })).toBeInTheDocument();
        expect(api.takeOverConversation).toHaveBeenCalledWith(1, "1");
        await user.click(screen.getByRole("button", { name: "Hand back to AI" }));
        expect(await screen.findByRole("button", { name: "Take over" })).toBeInTheDocument();
        expect(api.releaseConversation).toHaveBeenCalledWith(1, "1");
    });
});

describe("replying", () => {
    it("sends a trimmed reply and clears the box", async () => {
        const user = userEvent.setup();
        api.replyToConversation.mockResolvedValue({});
        renderApp("/b/1/inbox/1");

        const box = await screen.findByLabelText("Reply to customer");
        expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
        await user.type(box, "  Hi Sam, happy to help.  ");
        await user.click(screen.getByRole("button", { name: "Send" }));

        await waitFor(() => expect(api.replyToConversation).toHaveBeenCalledWith(1, "1", "Hi Sam, happy to help."));
        await waitFor(() => expect(box).toHaveValue(""));
    });

    it("keeps the draft and shows the error when sending fails", async () => {
        const user = userEvent.setup();
        api.replyToConversation.mockRejectedValue(apiError(429, "Too many requests. Please slow down and try again shortly"));
        renderApp("/b/1/inbox/1");

        const box = await screen.findByLabelText("Reply to customer");
        await user.type(box, "Important reply");
        await user.click(screen.getByRole("button", { name: "Send" }));

        expect(await screen.findByRole("alert")).toHaveTextContent(/too many requests/i);
        expect(box).toHaveValue("Important reply");
    });

    it("sends with Ctrl+Enter", async () => {
        const user = userEvent.setup();
        api.replyToConversation.mockResolvedValue({});
        renderApp("/b/1/inbox/1");
        await user.type(await screen.findByLabelText("Reply to customer"), "Quick answer{Control>}{Enter}{/Control}");
        await waitFor(() => expect(api.replyToConversation).toHaveBeenCalledWith(1, "1", "Quick answer"));
    });
});

describe("support agents", () => {
    beforeEach(() => api.listWorkspaces.mockResolvedValue([workspace({ role: "agent" })]));

    it("can work the inbox", async () => {
        renderApp("/b/1/inbox/1");
        expect(await screen.findByRole("log", { name: "Messages" })).toBeInTheDocument();
    });

    it("only sees the inbox in the navigation", async () => {
        renderApp("/b/1/inbox");
        const nav = await screen.findByRole("navigation", { name: "Acme Support navigation" });
        expect(within(nav).getAllByRole("link").map((l) => l.textContent)).toEqual(["Inbox"]);
    });

    it.each(["team", "knowledge", "agent", "settings"])("is redirected away from /%s", async (path) => {
        renderApp(`/b/1/${path}`);
        await waitFor(() => expect(screen.getByTestId("location").textContent).toBe("/b/1/inbox"));
    });
});
