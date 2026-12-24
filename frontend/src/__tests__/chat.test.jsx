import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/chatApi";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/chatApi");

const encoder = new TextEncoder();
const sse = (event, data) => encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
const apiError = (status, detail) => ({ response: { status, data: { detail } } });

const INFO = { business_name: "Acme Support", agent_name: "Aria", greeting: "Hi! How can I help you today?" };
const customerMsg = (id, content) => ({ id, role: "customer", content, grounded: null, sources: null, created_at: "2026-11-27T10:00:00Z" });
const aiMsg = (id, content, extra = {}) => ({ id, role: "ai", content, grounded: true, sources: null, created_at: "2026-11-27T10:00:01Z", ...extra });
const SOURCE = { ref: 1, document_id: 4, filename: "refunds.txt", chunk_index: 0, snippet: "Refunds: 30 days.", score: 0.8 };

/** A response whose chunks arrive only when the test pushes them. */
function controllableStream() {
    let controller;
    const body = new ReadableStream({ start: (c) => (controller = c) });
    return {
        response: { ok: true, status: 200, body },
        push: (event, data) => controller.enqueue(sse(event, data)),
        end: () => controller.close(),
    };
}
const streamOf = (...events) => {
    const s = controllableStream();
    events.forEach(([e, d]) => s.push(e, d));
    s.end();
    return s.response;
};
const stubFetch = (...responses) => {
    const fetchMock = vi.fn();
    responses.forEach((r) => fetchMock.mockResolvedValueOnce(r));
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
};

const openChat = (slug = "acme") => renderApp(`/chat/${slug}`, { user: null });
const typeAndSend = async (user, text) => {
    await user.type(await screen.findByLabelText("Your message"), text);
    await user.click(screen.getByRole("button", { name: "Send" }));
};

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.getChatInfo.mockResolvedValue(INFO);
    api.startConversation.mockResolvedValue({ conversation_id: "c1", access_token: "tok-secret", ...INFO });
});
afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
});

describe("starting a chat", () => {
    it("is public: no sign-in, shows the business, agent and greeting", async () => {
        openChat();
        expect(await screen.findByRole("heading", { name: "Acme Support" })).toBeInTheDocument();
        expect(screen.getByText("Chat with Aria")).toBeInTheDocument();
        expect(screen.getByText("Hi! How can I help you today?")).toBeInTheDocument();
        expect(screen.getByTestId("location").textContent).toBe("/chat/acme");
        expect(api.getChatInfo).toHaveBeenCalledWith("acme");
    });

    it("works even if Firebase never responds (customers do not depend on it)", async () => {
        const { firebaseAuthModule } = await import("../test/firebaseMock");
        firebaseAuthModule.onAuthStateChanged.mockImplementation(() => () => {}); // auth state never resolves
        openChat();
        expect(await screen.findByRole("heading", { name: "Acme Support" })).toBeInTheDocument();
        expect(firebaseAuthModule.onAuthStateChanged).not.toHaveBeenCalled();
    });

    it("does not create a conversation until the first message", async () => {
        openChat();
        await screen.findByRole("heading", { name: "Acme Support" });
        expect(api.startConversation).not.toHaveBeenCalled();
        expect(screen.queryByRole("button", { name: "Talk to a person" })).not.toBeInTheDocument();
    });

    it("says so when the chat is unavailable", async () => {
        api.getChatInfo.mockRejectedValue(apiError(404, "Chat is not available"));
        openChat("gone");
        expect(await screen.findByText("This chat isn't available")).toBeInTheDocument();
    });

    it("shows a retryable error when the server cannot be reached", async () => {
        api.getChatInfo.mockRejectedValue({ message: "Network Error", request: {} });
        openChat();
        expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    });
});

describe("sending messages", () => {
    it("creates the conversation with optional details, then streams the reply with sources", async () => {
        const user = userEvent.setup();
        const fetchMock = stubFetch(streamOf(
            ["customer_message", customerMsg(11, "What is your refund policy?")],
            ["token", { text: "Refunds are " }],
            ["token", { text: "accepted within 30 days [1]." }],
            ["done", { ai_message: aiMsg(12, "Refunds are accepted within 30 days [1].", { sources: [SOURCE] }) }]
        ));
        openChat();

        await user.click(await screen.findByText("Add your details (optional)"));
        await user.type(screen.getByLabelText("Your name"), "  Sam ");
        await user.type(screen.getByLabelText("Your email"), "sam@example.com");
        await typeAndSend(user, "What is your refund policy?");

        const log = screen.getByRole("log", { name: "Conversation" });
        expect(await within(log).findByText("Refunds are accepted within 30 days [1].")).toBeInTheDocument();
        expect(within(log).getByText("What is your refund policy?")).toBeInTheDocument();
        expect(within(log).getByText("1 source")).toBeInTheDocument();
        expect(within(log).getByText("[1] refunds.txt")).toBeInTheDocument();

        expect(api.startConversation).toHaveBeenCalledWith("acme", { customer_name: "Sam", customer_email: "sam@example.com" });
        const [url, options] = fetchMock.mock.calls[0];
        expect(url).toContain("/conversations/c1/messages/stream");
        expect(options.headers["X-Conversation-Token"]).toBe("tok-secret");
        expect(screen.getByLabelText("Your message")).toHaveValue("");
        expect(JSON.parse(localStorage.getItem("supportpilot:chat:acme"))).toEqual({ conversationId: "c1", token: "tok-secret" });
    });

    it("shows a typing indicator, then each fragment as soon as it arrives", async () => {
        const user = userEvent.setup();
        const stream = controllableStream();
        stubFetch(stream.response);
        openChat();
        await typeAndSend(user, "hello");

        expect(await screen.findByRole("status", { name: "The assistant is typing" })).toBeInTheDocument();
        stream.push("customer_message", customerMsg(1, "hello"));
        stream.push("token", { text: "Hello" });
        expect(await screen.findByText("Hello")).toBeInTheDocument(); // visible while the stream is still open
        expect(screen.queryByRole("status", { name: "The assistant is typing" })).not.toBeInTheDocument();
        expect(screen.getByRole("button", { name: /Send/ })).toBeDisabled();

        stream.push("token", { text: " there!" });
        expect(await screen.findByText("Hello there!")).toBeInTheDocument();
        stream.push("done", { ai_message: aiMsg(2, "Hello there!") });
        stream.end();
        await waitFor(() => expect(screen.getByText("Hello there!")).toBeInTheDocument());
        await waitFor(() => expect(screen.getByLabelText("Your message")).not.toBeDisabled());
    });

    it("sends on Enter, adds a line on Shift+Enter, and ignores blank messages", async () => {
        const user = userEvent.setup();
        const fetchMock = stubFetch(streamOf(["customer_message", customerMsg(1, "line one\nline two")], ["done", { ai_message: aiMsg(2, "ok") }]));
        openChat();
        const box = await screen.findByLabelText("Your message");

        await user.type(box, "   {Enter}");
        expect(fetchMock).not.toHaveBeenCalled();
        expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();

        await user.type(box, "line one{Shift>}{Enter}{/Shift}line two");
        expect(box).toHaveValue("   line one\nline two");
        await user.type(box, "{Enter}");
        await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
        expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ content: "line one\nline two" });
    });

    it("keeps the draft and removes the unsent message when the server refuses it", async () => {
        const user = userEvent.setup();
        stubFetch({ ok: false, status: 429, json: async () => ({ detail: "Too many requests. Please slow down and try again shortly" }) });
        openChat();
        await typeAndSend(user, "spam spam");

        expect(await screen.findByRole("alert")).toHaveTextContent(/too many requests/i);
        const log = screen.getByRole("log", { name: "Conversation" });
        expect(within(log).queryByText("spam spam")).not.toBeInTheDocument();
        expect(screen.getByLabelText("Your message")).toHaveValue("spam spam");
    });

    it("keeps the customer's message and shows the error if the AI fails mid-reply", async () => {
        const user = userEvent.setup();
        stubFetch(streamOf(
            ["customer_message", customerMsg(1, "refund policy?")],
            ["token", { text: "Refunds are " }],
            ["error", { detail: "The AI provider timed out" }]
        ));
        openChat();
        await typeAndSend(user, "refund policy?");

        expect(await screen.findByRole("alert")).toHaveTextContent("The AI provider timed out");
        const log = screen.getByRole("log", { name: "Conversation" });
        expect(within(log).getByText("refund policy?")).toBeInTheDocument();
        expect(within(log).queryByText(/Refunds are/)).not.toBeInTheDocument(); // no half-finished reply left behind
    });

    it("stops the AI from being mentioned when a person is already handling the chat", async () => {
        const user = userEvent.setup();
        stubFetch(streamOf(["customer_message", customerMsg(1, "hello?")], ["done", { ai_message: null }]));
        openChat();
        await typeAndSend(user, "hello?");
        expect(await screen.findByText(/A member of our team is handling this conversation/)).toBeInTheDocument();
        expect(screen.queryByRole("button", { name: "Talk to a person" })).not.toBeInTheDocument();
    });
});

describe("resuming a conversation", () => {
    beforeEach(() => localStorage.setItem("supportpilot:chat:acme", JSON.stringify({ conversationId: "c9", token: "old-token" })));

    it("reloads the history instead of starting a new conversation", async () => {
        api.getChatMessages.mockResolvedValue({ conversation_id: "c9", status: "open", handler: "ai", messages: [customerMsg(1, "Earlier question"), aiMsg(2, "Earlier answer")] });
        openChat();
        expect(await screen.findByText("Earlier answer")).toBeInTheDocument();
        expect(screen.getByText("Earlier question")).toBeInTheDocument();
        expect(api.getChatMessages).toHaveBeenCalledWith("c9", "old-token");
        expect(api.startConversation).not.toHaveBeenCalled();
        expect(screen.getByRole("button", { name: "Talk to a person" })).toBeInTheDocument();
    });

    it("discards credentials the server no longer accepts and starts fresh", async () => {
        api.getChatMessages.mockRejectedValue(apiError(404, "Conversation not found"));
        openChat();
        expect(await screen.findByRole("heading", { name: "Acme Support" })).toBeInTheDocument();
        expect(localStorage.getItem("supportpilot:chat:acme")).toBeNull();
        expect(screen.queryByText("Earlier answer")).not.toBeInTheDocument();
    });

    it("can start a new conversation on request", async () => {
        const user = userEvent.setup();
        api.getChatMessages.mockResolvedValue({ conversation_id: "c9", status: "open", handler: "ai", messages: [aiMsg(2, "Earlier answer")] });
        openChat();
        await user.click(await screen.findByRole("button", { name: "New conversation" }));
        expect(screen.queryByText("Earlier answer")).not.toBeInTheDocument();
        expect(localStorage.getItem("supportpilot:chat:acme")).toBeNull();
    });
});

describe("talking to a person", () => {
    beforeEach(() => localStorage.setItem("supportpilot:chat:acme", JSON.stringify({ conversationId: "c9", token: "tok" })));

    it("asks for a person, shows the acknowledgement, then picks up the agent's reply by polling", async () => {
        vi.useFakeTimers({ shouldAdvanceTime: true });
        const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
        api.getChatMessages
            .mockResolvedValueOnce({ conversation_id: "c9", status: "open", handler: "ai", messages: [customerMsg(1, "My order is lost"), aiMsg(2, "Sorry, I don't know.", { grounded: false })] })
            .mockResolvedValue({ conversation_id: "c9", status: "open", handler: "human", messages: [{ id: 4, role: "agent", content: "Hi, Agnes here. Let me look.", grounded: null, sources: null, created_at: "2026-11-27T10:05:00Z" }] });
        api.requestHuman.mockResolvedValue({ handler: "human", status: "pending", message: aiMsg(3, "I've passed your conversation to our support team.", { grounded: null }) });
        openChat();

        await user.click(await screen.findByRole("button", { name: "Talk to a person" }));
        expect(await screen.findByText(/passed your conversation to our support team/)).toBeInTheDocument();
        expect(api.requestHuman).toHaveBeenCalledWith("c9", "tok");
        expect(screen.getByText(/A member of our team is handling this conversation/)).toBeInTheDocument();
        expect(screen.queryByRole("button", { name: "Talk to a person" })).not.toBeInTheDocument();

        await vi.advanceTimersByTimeAsync(4100);
        expect(await screen.findByText("Hi, Agnes here. Let me look.")).toBeInTheDocument();
        expect(api.getChatMessages).toHaveBeenLastCalledWith("c9", "tok", 3); // only asks for newer messages

        const pollsSoFar = api.getChatMessages.mock.calls.length;
        await vi.advanceTimersByTimeAsync(4100); // the server repeats the same message; it must not be added twice
        expect(api.getChatMessages.mock.calls.length).toBeGreaterThan(pollsSoFar); // a second poll really happened
        await vi.advanceTimersByTimeAsync(50); // ...and its response has been processed
        expect(screen.getAllByText("Hi, Agnes here. Let me look.")).toHaveLength(1);
    });

    it("does not poll while the AI is handling the conversation", async () => {
        vi.useFakeTimers({ shouldAdvanceTime: true });
        api.getChatMessages.mockResolvedValue({ conversation_id: "c9", status: "open", handler: "ai", messages: [aiMsg(2, "Hello")] });
        openChat();
        await screen.findByText("Hello");
        const calls = api.getChatMessages.mock.calls.length;
        await vi.advanceTimersByTimeAsync(13000);
        expect(api.getChatMessages.mock.calls.length).toBe(calls);
    });

    it("shows the server's reason if the request fails", async () => {
        const user = userEvent.setup();
        api.getChatMessages.mockResolvedValue({ conversation_id: "c9", status: "open", handler: "ai", messages: [aiMsg(2, "Hello")] });
        api.requestHuman.mockRejectedValue(apiError(429, "Too many requests. Please slow down and try again shortly"));
        openChat();
        await user.click(await screen.findByRole("button", { name: "Talk to a person" }));
        expect(await screen.findByRole("alert")).toHaveTextContent(/too many requests/i);
        expect(screen.getByRole("button", { name: "Talk to a person" })).toBeInTheDocument();
    });
});

describe("browsers without storage", () => {
    it("still lets the visitor chat", async () => {
        const user = userEvent.setup();
        const setItem = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
            throw new Error("QuotaExceededError");
        });
        stubFetch(streamOf(["customer_message", customerMsg(1, "hi")], ["token", { text: "Hello!" }], ["done", { ai_message: aiMsg(2, "Hello!") }]));
        openChat();
        await typeAndSend(user, "hi");
        expect(await screen.findByText("Hello!")).toBeInTheDocument();
        setItem.mockRestore();
    });
});
