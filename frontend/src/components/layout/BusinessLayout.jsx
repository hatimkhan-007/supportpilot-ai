import { Navigate, Outlet, useLocation, useParams } from "react-router-dom";
import { BusinessProvider, useBusiness } from "../../context/BusinessContext";
import { useWorkspaces } from "../../context/WorkspaceContext";
import { LinkButton } from "../ui/Button";
import { EmptyState, ErrorState, LoadingBlock } from "../ui/Feedback";
import { Page } from "../ui/Layout";

/** Resolves /b/:businessId to a workspace the user can access. */
export default function BusinessLayout() {
    const { businessId } = useParams();
    const { workspaces, loading, error, reload } = useWorkspaces();

    if (loading) return <LoadingBlock label="Loading your workspace…" />;
    if (error) return <ErrorState error={error} onRetry={reload} />;

    const workspace = workspaces.find((w) => String(w.business_id) === businessId);
    if (!workspace) {
        return (
            <Page>
                <EmptyState
                    title="Business not found"
                    description="It may have been deleted, or you may not have access to it."
                    action={<LinkButton to="/dashboard">Back to your businesses</LinkButton>}
                />
            </Page>
        );
    }

    const value = {
        id: workspace.business_id,
        name: workspace.name,
        slug: workspace.slug,
        isActive: workspace.is_active,
        role: workspace.role,
        isOwner: workspace.role === "owner",
        reloadWorkspaces: reload,
    };
    return (
        <BusinessProvider value={value}>
            <Outlet />
        </BusinessProvider>
    );
}

/** Wrap owner-only pages: support agents are sent to the inbox instead. */
export function OwnerOnly({ children }) {
    const business = useBusiness();
    const location = useLocation();
    if (!business.isOwner) {
        return <Navigate to={`/b/${business.id}/inbox`} replace state={{ from: location }} />;
    }
    return children;
}
