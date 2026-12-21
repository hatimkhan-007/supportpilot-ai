import { LinkButton } from "../components/ui/Button";
import { EmptyState, ErrorState, LoadingBlock } from "../components/ui/Feedback";
import { Badge, Card, Page, PageHeader } from "../components/ui/Layout";
import { useAuth } from "../context/AuthContext";
import { useWorkspaces } from "../context/WorkspaceContext";

function Dashboard() {
    const { currentUser } = useAuth();
    const { workspaces, loading, error, reload } = useWorkspaces();

    return (
        <Page>
            <PageHeader
                title="Your businesses"
                subtitle={`Signed in as ${currentUser?.email}`}
                actions={<LinkButton to="/businesses/new">Create business</LinkButton>}
            />

            {loading && <LoadingBlock label="Loading your businesses…" />}
            {error && <ErrorState error={error} onRetry={reload} />}

            {!loading && !error && workspaces.length === 0 && (
                <Card>
                    <EmptyState
                        title="No businesses yet"
                        description="Create your first business to upload documents and launch an AI support agent. If you were invited to help a team, accept the invitation instead."
                        action={
                            <div className="row" style={{ justifyContent: "center" }}>
                                <LinkButton to="/businesses/new">Create your first business</LinkButton>
                                <LinkButton to="/accept-invite" variant="secondary">I have an invitation</LinkButton>
                            </div>
                        }
                    />
                </Card>
            )}

            {!loading && !error && workspaces.length > 0 && (
                <ul className="grid-cards list" aria-label="Businesses">
                    {workspaces.map((w) => (
                        <li key={w.business_id} style={{ padding: 0, border: 0 }}>
                            <Card>
                                <div className="row-between">
                                    <h2>{w.name}</h2>
                                    <Badge tone={w.role === "owner" ? "info" : ""}>{w.role}</Badge>
                                </div>
                                <p className="muted small mono" style={{ margin: "6px 0 14px" }}>{w.slug}</p>
                                <div className="row">
                                    {!w.is_active && <Badge tone="warning">Inactive</Badge>}
                                    <LinkButton
                                        to={w.role === "owner" ? `/b/${w.business_id}` : `/b/${w.business_id}/inbox`}
                                        variant="secondary"
                                        size="small"
                                        aria-label={`Open ${w.name}`}
                                    >
                                        Open
                                    </LinkButton>
                                </div>
                            </Card>
                        </li>
                    ))}
                </ul>
            )}
        </Page>
    );
}

export default Dashboard;
