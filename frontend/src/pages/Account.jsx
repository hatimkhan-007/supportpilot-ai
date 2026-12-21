import { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { ErrorState, LoadingBlock, Notice } from "../components/ui/Feedback";
import { Badge, Card, CardHeader, Page, PageHeader } from "../components/ui/Layout";
import { useAuth } from "../context/AuthContext";
import { useWorkspaces } from "../context/WorkspaceContext";
import { useAsync } from "../hooks/useAsync";
import { getMe } from "../services/endpoints";
import { firebaseErrorMessage } from "../services/errors";
import { formatDate } from "../utils/format";

export default function Account() {
    const { currentUser, logout, resetPassword } = useAuth();
    const { workspaces } = useWorkspaces();
    const me = useAsync(getMe, []);
    const [notice, setNotice] = useState({ tone: "info", text: "" });
    const [sending, setSending] = useState(false);

    async function handleReset() {
        setSending(true);
        try {
            await resetPassword(currentUser.email);
            setNotice({ tone: "success", text: `A password reset link was sent to ${currentUser.email}.` });
        } catch (err) {
            setNotice({ tone: "error", text: firebaseErrorMessage(err) });
        } finally {
            setSending(false);
        }
    }

    return (
        <Page>
            <PageHeader title="Account settings" />
            <div className="stack">
                <Card>
                    <CardHeader title="Profile" />
                    {me.loading && <LoadingBlock label="Loading profile…" />}
                    {me.error && <ErrorState error={me.error} onRetry={me.reload} />}
                    {me.data && (
                        <dl className="stack-sm" style={{ margin: 0 }}>
                            <div><dt className="muted small">Email</dt><dd style={{ margin: 0 }}>{me.data.email}</dd></div>
                            <div><dt className="muted small">Member since</dt><dd style={{ margin: 0 }}>{formatDate(currentUser?.metadata?.creationTime)}</dd></div>
                        </dl>
                    )}
                </Card>

                <Card>
                    <CardHeader title="Your workspaces" actions={<Link to="/accept-invite">Accept an invitation</Link>} />
                    {workspaces.length === 0 ? (
                        <p className="muted">You are not part of any business yet.</p>
                    ) : (
                        <ul className="list">
                            {workspaces.map((w) => (
                                <li key={w.business_id} className="row-between">
                                    <span>{w.name}</span>
                                    <Badge tone={w.role === "owner" ? "info" : ""}>{w.role}</Badge>
                                </li>
                            ))}
                        </ul>
                    )}
                </Card>

                <Card>
                    <CardHeader title="Security" />
                    <Notice tone={notice.tone}>{notice.text}</Notice>
                    <div className="row" style={{ marginTop: notice.text ? 12 : 0 }}>
                        <Button variant="secondary" loading={sending} loadingText="Sending…" onClick={handleReset}>
                            Send password reset email
                        </Button>
                        <Button variant="secondary" onClick={logout}>Log out</Button>
                    </div>
                </Card>
            </div>
        </Page>
    );
}
