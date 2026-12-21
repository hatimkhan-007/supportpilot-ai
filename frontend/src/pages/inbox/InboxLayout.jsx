import { useState } from "react";
import { NavLink, Outlet, useParams } from "react-router-dom";
import { EmptyState, ErrorState, LoadingBlock } from "../../components/ui/Feedback";
import { Badge, Card, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { useDebounced } from "../../hooks/useDebounced";
import { usePolling } from "../../hooks/usePolling";
import { conversationCounts, listConversations } from "../../services/endpoints";
import { statusTone, timeAgo } from "../../utils/format";

const PAGE_SIZE = 20;
const STATUS_TABS = [
    ["", "All"],
    ["pending", "Needs attention"],
    ["open", "Open"],
    ["resolved", "Resolved"],
];

function ConversationRow({ businessId, conversation: c }) {
    const who = c.customer_name || c.customer_email || `Visitor #${c.id}`;
    return (
        <NavLink to={`/b/${businessId}/inbox/${c.id}`} className={({ isActive }) => `convo ${isActive ? "active" : ""}`} aria-label={`Conversation with ${who}`}>
            <div className="convo-top">
                <span>{who}</span>
                <span className="muted small">{timeAgo(c.last_message_at)}</span>
            </div>
            <div className="convo-preview">
                {c.last_message ? `${c.last_message.role === "customer" ? "" : c.last_message.role === "agent" ? "You/Team: " : "AI: "}${c.last_message.preview}` : "No messages"}
            </div>
            <div className="row" style={{ marginTop: 6, gap: 6 }}>
                <Badge tone={statusTone(c.status)}>{c.status}</Badge>
                {c.handler === "human" && <Badge tone="info">Human</Badge>}
                {c.awaiting_human && <Badge tone="danger">Awaiting reply</Badge>}
                {c.assigned_to && <span className="muted small">→ {c.assigned_to.name}</span>}
            </div>
        </NavLink>
    );
}

export default function InboxLayout() {
    const { id } = useBusiness();
    const { conversationId } = useParams();
    const [status, setStatus] = useState("");
    const [assigned, setAssigned] = useState("");
    const [search, setSearch] = useState("");
    const [offset, setOffset] = useState(0);
    const debouncedSearch = useDebounced(search);

    const params = {
        limit: PAGE_SIZE,
        offset,
        ...(status && { status }),
        ...(assigned && { assigned }),
        ...(debouncedSearch.trim() && { search: debouncedSearch.trim() }),
    };
    const list = useAsync(() => listConversations(id, params), [id, status, assigned, debouncedSearch, offset]);
    const counts = useAsync(() => conversationCounts(id), [id]);

    // Keep the inbox live without flashing loading states.
    usePolling(() => {
        list.refresh();
        counts.refresh();
    }, 10000);

    const refreshAll = () => {
        list.refresh();
        counts.refresh();
    };
    const resetPage = (setter) => (value) => {
        setter(value);
        setOffset(0);
    };
    const tabCount = (key) => (counts.data ? (key === "" ? counts.data.total : counts.data[key]) : null);

    return (
        <Page>
            <PageHeader title="Inbox" subtitle="Customer conversations. Reply as a person at any time. The AI steps aside while you do." />

            <div className="inbox">
                <Card className="inbox-list">
                    <div className="stack-sm" style={{ padding: 12 }}>
                        <input
                            className="input"
                            type="search"
                            aria-label="Search conversations"
                            placeholder="Search name, email or message…"
                            value={search}
                            onChange={(e) => resetPage(setSearch)(e.target.value)}
                            maxLength={100}
                        />
                        <div className="tabs" role="group" aria-label="Filter by status">
                            {STATUS_TABS.map(([key, label]) => (
                                <button key={label} className="tab" aria-pressed={status === key} onClick={() => resetPage(setStatus)(key)}>
                                    {label}{tabCount(key) !== null ? ` (${tabCount(key)})` : ""}
                                </button>
                            ))}
                        </div>
                        <select className="input" aria-label="Filter by assignee" value={assigned} onChange={(e) => resetPage(setAssigned)(e.target.value)}>
                            <option value="">Everyone's conversations</option>
                            <option value="me">Assigned to me</option>
                            <option value="unassigned">Unassigned</option>
                        </select>
                    </div>

                    {list.loading && !list.data && <LoadingBlock label="Loading conversations…" />}
                    {list.error && <ErrorState error={list.error} onRetry={list.reload} />}
                    {list.data?.items.length === 0 && (
                        <EmptyState
                            title={status || assigned || debouncedSearch ? "No matching conversations" : "No conversations yet"}
                            description={status || assigned || debouncedSearch ? "Try changing the filters." : "When customers chat with your AI agent, their conversations appear here."}
                        />
                    )}
                    {list.data?.items.map((c) => <ConversationRow key={c.id} businessId={id} conversation={c} />)}

                    {list.data && list.data.total > PAGE_SIZE && (
                        <div className="row-between" style={{ padding: 12 }}>
                            <button className="btn btn-secondary btn-small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
                            <span className="muted small">{offset + 1}–{Math.min(offset + PAGE_SIZE, list.data.total)} of {list.data.total}</span>
                            <button className="btn btn-secondary btn-small" disabled={offset + PAGE_SIZE >= list.data.total} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button>
                        </div>
                    )}
                </Card>

                <div>
                    {conversationId ? (
                        <Outlet context={{ refreshList: refreshAll }} />
                    ) : (
                        <Card><EmptyState title="Select a conversation" description="Choose a conversation on the left to read it and reply." /></Card>
                    )}
                </div>
            </div>
        </Page>
    );
}
