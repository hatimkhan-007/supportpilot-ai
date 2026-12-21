import { API_BASE_URL } from "./publicApi";

/** Error carrying an HTTP status, thrown before a stream starts. */
export class ChatRequestError extends Error {
    constructor(message, status) {
        super(message);
        this.name = "ChatRequestError";
        this.status = status;
    }
}

/** Parse one SSE block ("event: x\ndata: {...}") into {event, data}. */
export function parseSseBlock(block) {
    let event = "message";
    const dataLines = [];
    for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (dataLines.length === 0) return null;
    try {
        return { event, data: JSON.parse(dataLines.join("\n")) };
    } catch {
        return null;
    }
}

/** Yield SSE events from a fetch body as soon as each one is complete. */
export async function* readSseEvents(body) {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    try {
        for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
            let boundary;
            while ((boundary = buffer.indexOf("\n\n")) !== -1) {
                const parsed = parseSseBlock(buffer.slice(0, boundary));
                buffer = buffer.slice(boundary + 2);
                if (parsed) yield parsed;
            }
        }
        const rest = parseSseBlock(buffer.trim());
        if (rest) yield rest;
    } finally {
        reader.releaseLock();
    }
}

async function errorFromResponse(response) {
    let message = "The message could not be sent.";
    try {
        const body = await response.json();
        if (typeof body?.detail === "string") message = body.detail;
    } catch {
        /* keep the generic message */
    }
    if (response.status === 429 && message === "The message could not be sent.") {
        message = "Too many messages. Please wait a moment.";
    }
    return new ChatRequestError(message, response.status);
}

/**
 * Send a customer message and stream the AI reply.
 *
 * `onEvent` receives {event, data} for: customer_message, token, done, error.
 * Rejects with ChatRequestError if the request is refused before streaming.
 */
export async function streamMessage({ conversationId, token, content, signal, onEvent }) {
    let response;
    try {
        response = await fetch(`${API_BASE_URL}/api/v1/public/chat/conversations/${conversationId}/messages/stream`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-Conversation-Token": token },
            body: JSON.stringify({ content }),
            signal,
        });
    } catch (error) {
        if (error?.name === "AbortError") throw error;
        throw new ChatRequestError("Cannot reach the server. Check your connection and try again.", 0);
    }
    if (!response.ok) throw await errorFromResponse(response);
    if (!response.body) throw new ChatRequestError("Streaming is not supported by this browser.", 0);

    for await (const event of readSseEvents(response.body)) onEvent(event);
}
