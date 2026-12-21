import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatRequestError, parseSseBlock, readSseEvents, streamMessage } from "../services/chatStream";

const encoder = new TextEncoder();

/** A body whose chunks arrive one by one (simulating network packets). */
function bodyOf(chunks) {
    return new ReadableStream({
        start(controller) {
            chunks.forEach((c) => controller.enqueue(encoder.encode(c)));
            controller.close();
        },
    });
}

const sse = (event, data) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;

async function collect(body) {
    const events = [];
    for await (const e of readSseEvents(body)) events.push(e);
    return events;
}

describe("parseSseBlock", () => {
    it("parses event and JSON data", () => {
        expect(parseSseBlock('event: token\ndata: {"text":"hi"}')).toEqual({ event: "token", data: { text: "hi" } });
    });
    it("ignores blocks without data or with invalid JSON", () => {
        expect(parseSseBlock("event: ping")).toBeNull();
        expect(parseSseBlock("event: token\ndata: {nope")).toBeNull();
    });
});

describe("readSseEvents", () => {
    it("yields events and reassembles ones split across chunks", async () => {
        const text = sse("token", { text: "Hel" }) + sse("token", { text: "lo" });
        const mid = Math.floor(text.length / 2); // splits an event in half
        const events = await collect(bodyOf([text.slice(0, mid), text.slice(mid)]));
        expect(events.map((e) => e.data.text)).toEqual(["Hel", "lo"]);
    });

    it("handles CRLF line endings", async () => {
        const events = await collect(bodyOf([sse("token", { text: "x" }).replace(/\n/g, "\r\n")]));
        expect(events).toEqual([{ event: "token", data: { text: "x" } }]);
    });

    it("delivers each event before the stream ends", async () => {
        let release;
        const gate = new Promise((resolve) => (release = resolve));
        const body = new ReadableStream({
            async start(controller) {
                controller.enqueue(encoder.encode(sse("token", { text: "first" })));
                await gate;
                controller.enqueue(encoder.encode(sse("done", {})));
                controller.close();
            },
        });
        const iterator = readSseEvents(body);
        const first = await iterator.next(); // resolves while the stream is still open
        expect(first.value.data.text).toBe("first");
        release();
        expect((await iterator.next()).value.event).toBe("done");
    });
});

describe("streamMessage", () => {
    afterEach(() => vi.unstubAllGlobals());

    it("sends the token header and reports events in order", async () => {
        const fetchMock = vi.fn().mockResolvedValue({
            ok: true,
            body: bodyOf([sse("customer_message", { id: 1 }), sse("token", { text: "A" }), sse("done", { ai_message: { id: 2 } })]),
        });
        vi.stubGlobal("fetch", fetchMock);
        const seen = [];
        await streamMessage({ conversationId: "c1", token: "secret", content: "hello", onEvent: (e) => seen.push(e.event) });

        expect(seen).toEqual(["customer_message", "token", "done"]);
        const [url, options] = fetchMock.mock.calls[0];
        expect(url).toContain("/api/v1/public/chat/conversations/c1/messages/stream");
        expect(options.headers["X-Conversation-Token"]).toBe("secret");
        expect(JSON.parse(options.body)).toEqual({ content: "hello" });
    });

    it("turns HTTP errors into ChatRequestError with the server's message", async () => {
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 429, json: async () => ({ detail: "Slow down" }) }));
        await expect(streamMessage({ conversationId: "c", token: "t", content: "x", onEvent: () => {} })).rejects.toMatchObject({
            name: "ChatRequestError",
            status: 429,
            message: "Slow down",
        });
    });

    it("reports an unreachable server", async () => {
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
        const error = await streamMessage({ conversationId: "c", token: "t", content: "x", onEvent: () => {} }).catch((e) => e);
        expect(error).toBeInstanceOf(ChatRequestError);
        expect(error.message).toMatch(/cannot reach the server/i);
    });
});
