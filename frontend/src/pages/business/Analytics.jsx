import { useState } from "react";
import BarChart from "../../components/charts/BarChart";
import BarList from "../../components/charts/BarList";
import StatCard from "../../components/StatCard";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { getFrequentQuestions, getOverview, getTrends, getUnansweredQuestions } from "../../services/endpoints";
import { rangeFor } from "../../utils/dates";
import { formatDate, formatMs, formatPercent, formatSeconds } from "../../utils/format";

const RANGES = [[7, "7 days"], [30, "30 days"], [90, "90 days"]];
const MESSAGE_SERIES = [
    { key: "customer_messages", label: "Customer", color: "var(--primary)" },
    { key: "ai_messages", label: "AI", color: "#8b8fe8" },
    { key: "agent_messages", label: "Team", color: "var(--success)" },
];
const CONVERSATION_SERIES = [{ key: "conversations_started", label: "Conversations started", color: "var(--primary)" }];

function Section({ title, state, children, empty }) {
    return (
        <Card>
            <CardHeader title={title} />
            {state.loading && <LoadingBlock label={`Loading ${title.toLowerCase()}…`} />}
            {state.error && <ErrorState error={state.error} onRetry={state.reload} />}
            {state.data && (empty?.(state.data) ? <EmptyState title={empty(state.data)} /> : children(state.data))}
        </Card>
    );
}

export default function Analytics() {
    const { id } = useBusiness();
    const [days, setDays] = useState(30);
    const params = rangeFor(days);
    const deps = [id, days];
    const overview = useAsync(() => getOverview(id, params), deps);
    const trends = useAsync(() => getTrends(id, params), deps);
    const frequent = useAsync(() => getFrequentQuestions(id, { ...params, limit: 10 }), deps);
    const unanswered = useAsync(() => getUnansweredQuestions(id, { ...params, limit: 10 }), deps);

    const o = overview.data;
    return (
        <Page>
            <PageHeader
                title="Analytics"
                subtitle={o ? `${formatDate(o.range.start)} – ${formatDate(o.range.end)} (${o.range.timezone})` : "How your AI agent is performing"}
                actions={
                    <div className="tabs" role="group" aria-label="Date range">
                        {RANGES.map(([n, label]) => (
                            <button key={n} className="tab" aria-pressed={days === n} onClick={() => setDays(n)}>{label}</button>
                        ))}
                    </div>
                }
            />

            <div className="stack">
                {overview.loading && <LoadingBlock label="Loading overview…" />}
                {overview.error && <ErrorState error={overview.error} onRetry={overview.reload} />}
                {o && (
                    <>
                        <div className="stat-grid">
                            <StatCard label="Conversations" value={o.conversations.total} hint={`${o.messages.total} messages`} />
                            <StatCard label="AI-handled" value={o.conversations.ai_handled} hint="No person needed" />
                            <StatCard label="Human-handled" value={o.conversations.human_handled} hint="A person was involved" />
                            <StatCard label="AI resolution rate" value={formatPercent(o.ai.resolution_rate)} hint={`${o.ai.resolved_by_ai} of ${o.ai.conversations} conversations`} />
                            <StatCard label="Answer rate" value={formatPercent(o.ai.answer_rate)} hint={`${o.ai.unanswered} unanswered`} />
                            <StatCard label="AI response time" value={formatMs(o.response_times.ai_avg_ms)} hint={`95th percentile ${formatMs(o.response_times.ai_p95_ms)}`} />
                            <StatCard label="Human response time" value={formatSeconds(o.response_times.human_avg_seconds)} hint={`${o.response_times.human_samples} replies`} />
                        </div>
                        {o.conversations.total === 0 && (
                            <Notice tone="info">No conversations in this period yet. Share your chat link to start collecting data.</Notice>
                        )}
                    </>
                )}

                <div className="grid-2">
                    <Section title="Conversations over time" state={trends}>
                        {(t) => <BarChart days={t.days} series={CONVERSATION_SERIES} title="Conversations started per day" />}
                    </Section>
                    <Section title="Messages over time" state={trends}>
                        {(t) => <BarChart days={t.days} series={MESSAGE_SERIES} title="Messages per day by sender" />}
                    </Section>
                </div>

                <div className="grid-2">
                    <Section title="Most frequently asked questions" state={frequent} empty={(d) => (d.items.length === 0 ? "No questions in this period" : null)}>
                        {(d) => (
                            <>
                                <BarList label="Most frequent questions" items={d.items.map((q) => ({
                                    key: q.conversation_id + q.question,
                                    label: q.question,
                                    count: q.count,
                                    detail: q.variants > 1 ? `${q.variants} different wordings grouped` : undefined,
                                }))} />
                                <p className="muted small" style={{ marginTop: 12 }}>
                                    Similar questions are grouped by shared keywords, so this is approximate.
                                    {d.truncated && " Only the most recent messages in this period were analysed."}
                                </p>
                            </>
                        )}
                    </Section>
                    <Section title="Unanswered questions" state={unanswered} empty={(d) => (d.items.length === 0 ? "Every question was answered 🎉" : null)}>
                        {(d) => (
                            <>
                                <BarList label="Unanswered questions" items={d.items.map((q) => ({ key: q.conversation_id + q.question, label: q.question, count: q.count }))} />
                                <p className="muted small" style={{ marginTop: 12 }}>
                                    The AI had no answer for these in your documents. Adding material that covers them is the fastest way to improve it.
                                </p>
                            </>
                        )}
                    </Section>
                </div>
            </div>
        </Page>
    );
}
