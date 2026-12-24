import { useCallback, useEffect, useRef, useState } from "react";
import { streamMessage } from "../services/chatStream";
import { clearSession, loadSession, saveSession } from "../services/chatStorage";
import { getChatInfo, getChatMessages, requestHuman, startConversation } from "../services/chatApi";
import { getErrorMessage } from "../services/errors";

const POLL_MS = 4000;
const isStale = (error) => [401, 404].includes(error?.response?.status);

/** Everything the customer chat page needs for one business. */
export function useChatSession(slug) {
    const [phase, setPhase] = useState("loading"); // loading | ready | unavailable | error
    const [info, setInfo] = useState(null);
    const [session, setSession] = useState(null);
    const [messages, setMessages] = useState([]);
    const [handler, setHandler] = useState("ai");
    const [streamingText, setStreamingText] = useState(null); // null = nothing streaming
    const [sending, setSending] = useState(false);
    const [error, setError] = useState("");
    const abort = useRef(null);
    const localId = useRef(0);

    // ---------------------------------------------------------------- load
    useEffect(() => {
        let cancelled = false;
        (async () => {
            try {
                const chatInfo = await getChatInfo(slug);
                if (cancelled) return;
                setInfo(chatInfo);

                const saved = loadSession(slug);
                if (saved) {
                    try {
                        const history = await getChatMessages(saved.conversationId, saved.token);
                        if (cancelled) return;
                        setSession(saved);
                        setMessages(history.messages);
                        setHandler(history.handler);
                    } catch (err) {
                        if (!isStale(err)) throw err;
                        clearSession(slug); // expired or deleted: start fresh
                    }
                }
                setPhase("ready");
            } catch (err) {
                if (cancelled) return;
                setPhase(err?.response?.status === 404 ? "unavailable" : "error");
                setError(getErrorMessage(err));
            }
        })();
        return () => {
            cancelled = true;
            abort.current?.abort();
        };
    }, [slug]);

    // ------------------------------------------- pick up replies from a person
    const latest = useRef({ lastId: 0, sending: false });
    useEffect(() => {
        latest.current = {
            lastId: messages.reduce((max, m) => (typeof m.id === "number" ? Math.max(max, m.id) : max), 0),
            sending,
        };
    }, [messages, sending]);

    useEffect(() => {
        if (!session || handler !== "human") return undefined;
        const id = setInterval(async () => {
            if (document.hidden || latest.current.sending) return;
            try {
                const fresh = await getChatMessages(session.conversationId, session.token, latest.current.lastId);
                setHandler(fresh.handler);
                if (fresh.messages.length) {
                    setMessages((current) => {
                        const known = new Set(current.map((m) => m.id));
                        return [...current, ...fresh.messages.filter((m) => !known.has(m.id))];
                    });
                }
            } catch {
                /* transient; the next poll retries */
            }
        }, POLL_MS);
        return () => clearInterval(id);
    }, [session, handler]);

    // ---------------------------------------------------------------- actions
    const ensureSession = useCallback(
        async (details) => {
            if (session) return session;
            const created = await startConversation(slug, details);
            const next = { conversationId: created.conversation_id, token: created.access_token };
            saveSession(slug, next);
            setSession(next);
            return next;
        },
        [session, slug]
    );

    /** Returns true if the message was accepted (so the caller can clear its input). */
    const send = useCallback(
        async (text, details = {}) => {
            setError("");
            const optimistic = { id: `local-${++localId.current}`, role: "customer", content: text, created_at: new Date().toISOString() };
            setSending(true);
            let current;
            try {
                current = await ensureSession(details);
            } catch (err) {
                setError(getErrorMessage(err));
                setSending(false);
                return false;
            }

            setMessages((m) => [...m, optimistic]);
            setStreamingText("");
            abort.current = new AbortController();
            try {
                await streamMessage({
                    conversationId: current.conversationId,
                    token: current.token,
                    content: text,
                    signal: abort.current.signal,
                    onEvent: ({ event, data }) => {
                        if (event === "customer_message") {
                            setMessages((m) => m.map((x) => (x.id === optimistic.id ? data : x)));
                        } else if (event === "token") {
                            setStreamingText((t) => (t ?? "") + data.text);
                        } else if (event === "done") {
                            setStreamingText(null);
                            if (data.ai_message) setMessages((m) => [...m, data.ai_message]);
                            else setHandler("human"); // a person is handling it; the AI stays silent
                        } else if (event === "error") {
                            setStreamingText(null);
                            setError(data.detail);
                        }
                    },
                });
                return true;
            } catch (err) {
                if (err?.name === "AbortError") return false;
                // Refused before streaming started: the message was not saved.
                setMessages((m) => m.filter((x) => x.id !== optimistic.id));
                setError(err?.message ?? getErrorMessage(err));
                return false;
            } finally {
                setStreamingText(null);
                setSending(false);
            }
        },
        [ensureSession]
    );

    const askForPerson = useCallback(async () => {
        if (!session) return;
        setError("");
        try {
            const result = await requestHuman(session.conversationId, session.token);
            setHandler(result.handler);
            if (result.message) setMessages((m) => [...m, result.message]);
        } catch (err) {
            setError(getErrorMessage(err));
        }
    }, [session]);

    const newConversation = useCallback(() => {
        abort.current?.abort();
        clearSession(slug);
        setSession(null);
        setMessages([]);
        setHandler("ai");
        setStreamingText(null);
        setError("");
    }, [slug]);

    return { phase, info, session, messages, handler, streamingText, sending, error, send, askForPerson, newConversation };
}
