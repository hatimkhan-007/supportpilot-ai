import { useEffect, useRef, useState } from "react";
import { useOutletContext, useParams } from "react-router-dom";
import MessageBubble from "../../components/MessageBubble";
import { Button } from "../../components/ui/Button";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { Badge, Card } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { usePolling } from "../../hooks/usePolling";
import {
    getConversation,
    listAssignees,
    releaseConversation,
    replyToConversation,
    takeOverConversation,
    updateConversation,
} from "../../services/endpoints";
import { getErrorMessage, isNotFound } from "../../services/errors";
import { formatDateTime, statusTone } from "../../utils/format";

export default function ConversationPanel() {
    const { id } = useBusiness();
    const { conversationId } = useParams();
    const { refreshList } = useOutletContext();
    const convo = useAsync(() => getConversation(id, conversationId), [id, conversationId]);
    const assignees = useAsync(() => listAssignees(id), [id]);
    const [draft, setDraft] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const end = useRef(null);

    usePolling(convo.refresh, 5000);

    const messageCount = convo.data?.messages.length ?? 0;
    useEffect(() => {
        end.current?.scrollIntoView?.({ block: "end" });
    }, [messageCount, conversationId]);

    async function act(action) {
        setBusy(true);
        setError("");
        try {
            const result = await action();
            if (result && result.messages) convo.setData(result);
            else await convo.refresh();
            refreshList();
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setBusy(false);
        }
    }

    async function send(e) {
        e.preventDefault();
        const text = draft.trim();
        if (!text) return;
        await act(async () => {
            await replyToConversation(id, conversationId, text);
            setDraft("");
        });
    }

    if (convo.loading && !convo.data) return <Card><LoadingBlock label="Loading conversation…" /></Card>;
    if (convo.error && !convo.data) {
        return isNotFound(convo.error) ? (
            <Card><EmptyState title="Conversation not found" description="It may belong to a different business." /></Card>
        ) : (
            <Card><ErrorState error={convo.error} onRetry={convo.reload} /></Card>
        );
    }

    const c = convo.data;
    const human = c.handler === "human";
    return (
        <Card>
            <div className="row-between" style={{ marginBottom: 12 }}>
                <div>
                    <h2>{c.customer_name || c.customer_email || `Visitor #${c.id}`}</h2>
                    <div className="muted small">
                        {c.customer_email && c.customer_name ? `${c.customer_email} · ` : ""}Started {formatDateTime(c.created_at)}
                    </div>
                </div>
                <div className="row">
                    <Badge tone={statusTone(c.status)}>{c.status}</Badge>
                    <Badge tone={human ? "info" : ""}>{human ? "Handled by a person" : "Handled by AI"}</Badge>
                </div>
            </div>

            <div className="row" style={{ marginBottom: 12 }}>
                <label className="small" htmlFor="convo-status">Status</label>
                <select id="convo-status" className="input" style={{ width: "auto" }} value={c.status} disabled={busy}
                    onChange={(e) => act(() => updateConversation(id, conversationId, { status: e.target.value }))}>
                    <option value="open">Open</option>
                    <option value="pending">Pending</option>
                    <option value="resolved">Resolved</option>
                </select>
                <label className="small" htmlFor="convo-assignee">Assigned to</label>
                <select id="convo-assignee" className="input" style={{ width: "auto" }} value={c.assigned_to?.id ?? ""} disabled={busy}
                    onChange={(e) => act(() => updateConversation(id, conversationId, { assigned_to_id: e.target.value || null }))}>
                    <option value="">Unassigned</option>
                    {assignees.data?.map((a) => <option key={a.id} value={a.id}>{a.name}{a.role === "owner" ? " (owner)" : ""}</option>)}
                </select>
                {human ? (
                    <Button variant="secondary" size="small" disabled={busy} onClick={() => act(() => releaseConversation(id, conversationId))}>Hand back to AI</Button>
                ) : (
                    <Button variant="secondary" size="small" disabled={busy} onClick={() => act(() => takeOverConversation(id, conversationId))}>Take over</Button>
                )}
            </div>

            {c.handoff_requested_at && <div style={{ marginBottom: 12 }}><Notice tone="info">The customer asked to speak to a person ({formatDateTime(c.handoff_requested_at)}).</Notice></div>}
            {c.status === "resolved" && c.handler === "ai" && <div style={{ marginBottom: 12 }}><Notice tone="info">Resolved conversations go back to the AI if the customer writes again.</Notice></div>}

            <div className="messages" style={{ maxHeight: 420, overflowY: "auto", padding: "4px 2px" }} role="log" aria-label="Messages">
                {c.messages.map((m) => <MessageBubble key={m.id} message={m} perspective="staff" />)}
                <div ref={end} />
            </div>

            <form onSubmit={send} style={{ marginTop: 14 }}>
                <Notice tone="error">{error}</Notice>
                <label className="sr-only" htmlFor="reply">Reply to customer</label>
                <div className="composer" style={{ marginTop: error ? 8 : 0 }}>
                    <textarea id="reply" value={draft} maxLength={4000} placeholder={human ? "Write a reply…" : "Replying will take over from the AI…"}
                        onChange={(e) => setDraft(e.target.value)}
                        onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") send(e); }} />
                    <Button type="submit" loading={busy} disabled={!draft.trim()}>Send</Button>
                </div>
            </form>
        </Card>
    );
}
