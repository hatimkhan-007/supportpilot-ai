import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import MessageBubble from "../components/MessageBubble";
import { Button } from "../components/ui/Button";
import { ErrorState, LoadingBlock, Notice } from "../components/ui/Feedback";
import { Card } from "../components/ui/Layout";
import { useChatSession } from "../hooks/useChatSession";

const MAX_CHARS = 2000;

function Typing() {
    return (
        <div className="bubble-row theirs" role="status" aria-label="The assistant is typing">
            <div className="bubble"><span className="typing" aria-hidden="true"><i /><i /><i /></span></div>
        </div>
    );
}

/** Public, sign-in-free chat with a business's AI agent. */
export default function PublicChat() {
    const { slug } = useParams();
    const chat = useChatSession(slug);
    const [draft, setDraft] = useState("");
    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const end = useRef(null);

    useEffect(() => {
        end.current?.scrollIntoView?.({ block: "end" });
    }, [chat.messages.length, chat.streamingText]);

    if (chat.phase === "loading") return <LoadingBlock label="Starting chat…" />;
    if (chat.phase === "unavailable") {
        return (
            <div className="chat-page">
                <Card><div className="state-block"><h3>This chat isn't available</h3><p>The business may have paused its support chat. Please try again later.</p></div></Card>
            </div>
        );
    }
    if (chat.phase === "error") return <div className="chat-page"><Card><ErrorState message={chat.error} onRetry={() => window.location.reload()} /></Card></div>;

    const human = chat.handler === "human";
    const text = draft.trim();

    async function submit(e) {
        e.preventDefault();
        if (!text || chat.sending) return;
        const details = {};
        if (!chat.session) {
            if (name.trim()) details.customer_name = name.trim();
            if (email.trim()) details.customer_email = email.trim();
        }
        const accepted = await chat.send(text, details);
        if (accepted) setDraft("");
    }

    return (
        <div className="chat-page">
            <header className="row-between">
                <div>
                    <h1>{chat.info.business_name}</h1>
                    <p className="muted small">Chat with {chat.info.agent_name}</p>
                </div>
                {chat.session && <Button variant="ghost" size="small" onClick={chat.newConversation}>New conversation</Button>}
            </header>

            <Card className="chat-window">
                <div className="messages" role="log" aria-live="polite" aria-label="Conversation">
                    <div className="bubble-row theirs">
                        <div className="bubble">{chat.info.greeting}</div>
                        <div className="bubble-meta">{chat.info.agent_name}</div>
                    </div>
                    {chat.messages.map((m) => <MessageBubble key={m.id} message={m} perspective="customer" />)}
                    {chat.streamingText === "" && <Typing />}
                    {chat.streamingText && (
                        <div className="bubble-row theirs"><div className="bubble">{chat.streamingText}</div></div>
                    )}
                    <div ref={end} />
                </div>
            </Card>

            {human && <Notice tone="info">A member of our team is handling this conversation. They'll reply here. You can keep this page open.</Notice>}
            <Notice tone="error">{chat.error}</Notice>

            {!chat.session && (
                <details>
                    <summary className="small muted" style={{ cursor: "pointer" }}>Add your details (optional)</summary>
                    <div className="grid-2" style={{ marginTop: 8 }}>
                        <input className="input" aria-label="Your name" placeholder="Your name" value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
                        <input className="input" aria-label="Your email" type="email" placeholder="Your email" value={email} onChange={(e) => setEmail(e.target.value)} />
                    </div>
                </details>
            )}

            <form className="stack-sm" onSubmit={submit}>
                <div className="composer">
                    <label className="sr-only" htmlFor="chat-input">Your message</label>
                    <textarea
                        id="chat-input"
                        rows={1}
                        value={draft}
                        maxLength={MAX_CHARS}
                        placeholder="Type your question…"
                        onChange={(e) => setDraft(e.target.value)}
                        onKeyDown={(e) => {
                            if (e.key === "Enter" && !e.shiftKey) {
                                e.preventDefault();
                                submit(e);
                            }
                        }}
                    />
                    <Button type="submit" loading={chat.sending} disabled={!text}>Send</Button>
                </div>
                <div className="row-between small muted">
                    <span>{draft.length}/{MAX_CHARS}</span>
                    {chat.session && !human && (
                        <Button variant="ghost" size="small" onClick={chat.askForPerson} disabled={chat.sending}>Talk to a person</Button>
                    )}
                </div>
            </form>
        </div>
    );
}
