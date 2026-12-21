import { Navigate } from "react-router-dom";
import CopyButton from "../../components/CopyButton";
import { LinkButton } from "../../components/ui/Button";
import { ErrorState, LoadingBlock } from "../../components/ui/Feedback";
import { Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { getOverview, listKnowledgeBases } from "../../services/endpoints";
import { formatMs, formatPercent } from "../../utils/format";
import { chatUrl } from "../../utils/links";
import StatCard from "../../components/StatCard";

function Step({ done, title, children }) {
    return (
        <li className="row" style={{ alignItems: "flex-start" }}>
            <span aria-hidden="true">{done ? "✅" : "⬜"}</span>
            <div className="grow">
                <strong>{title}</strong>
                <span className="sr-only">{done ? " (done)" : " (to do)"}</span>
                <div className="muted small">{children}</div>
            </div>
        </li>
    );
}

export default function BusinessOverview() {
    const business = useBusiness();
    const kbs = useAsync(() => (business.isOwner ? listKnowledgeBases(business.id) : Promise.resolve([])), [business.id]);
    const stats = useAsync(() => (business.isOwner ? getOverview(business.id) : Promise.resolve(null)), [business.id]);

    if (!business.isOwner) return <Navigate to={`/b/${business.id}/inbox`} replace />;
    if (kbs.loading || stats.loading) return <LoadingBlock label="Loading overview…" />;
    if (kbs.error || stats.error) return <ErrorState error={kbs.error || stats.error} onRetry={() => { kbs.reload(); stats.reload(); }} />;

    const hasKb = kbs.data.length > 0;
    const hasDocs = kbs.data.some((kb) => kb.document_count > 0);
    const s = stats.data;
    const link = chatUrl(business.slug);

    return (
        <Page>
            <PageHeader title={business.name} subtitle="Last 30 days at a glance" />

            <div className="stat-grid" style={{ marginBottom: 16 }}>
                <StatCard label="Conversations" value={s.conversations.total} />
                <StatCard label="AI resolution rate" value={formatPercent(s.ai.resolution_rate)} hint={`${s.ai.resolved_by_ai} of ${s.ai.conversations}`} />
                <StatCard label="Answer rate" value={formatPercent(s.ai.answer_rate)} hint="Replies grounded in your documents" />
                <StatCard label="AI response time" value={formatMs(s.response_times.ai_avg_ms)} />
            </div>

            <div className="grid-2">
                <Card>
                    <CardHeader title="Get started" />
                    <ol className="list" style={{ listStyle: "none" }}>
                        <Step done={hasKb} title="Create a knowledge base">
                            <LinkButton to={`/b/${business.id}/knowledge`} variant="ghost" size="small">Open knowledge base</LinkButton>
                        </Step>
                        <Step done={hasDocs} title="Upload your documents">
                            PDF, DOCX or TXT files with your policies, FAQs and product information.
                        </Step>
                        <Step done={false} title="Test your AI agent">
                            <LinkButton to={`/b/${business.id}/agent`} variant="ghost" size="small">Preview answers</LinkButton>
                        </Step>
                        <Step done={false} title="Share your chat link">Customers can chat without creating an account.</Step>
                    </ol>
                </Card>

                <Card>
                    <CardHeader title="Customer chat link" />
                    <p className="mono" style={{ wordBreak: "break-all", marginBottom: 12 }}>{link}</p>
                    <div className="row">
                        <CopyButton text={link} label="Copy link" />
                        <a className="btn btn-secondary btn-small" href={link} target="_blank" rel="noreferrer">Open chat</a>
                    </div>
                    {!business.isActive && (
                        <p className="small" style={{ marginTop: 12, color: "var(--warning)" }}>
                            This business is inactive, so customers cannot start chats.
                        </p>
                    )}
                </Card>
            </div>
        </Page>
    );
}
