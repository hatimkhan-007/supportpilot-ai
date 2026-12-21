import { Link, useParams } from "react-router-dom";
import DocumentList from "../../components/DocumentList";
import DocumentUpload from "../../components/DocumentUpload";
import { EmptyState, ErrorState, LoadingBlock } from "../../components/ui/Feedback";
import { Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { usePolling } from "../../hooks/usePolling";
import { getKnowledgeBase, listDocuments } from "../../services/endpoints";
import { isNotFound } from "../../services/errors";

const IN_PROGRESS = ["pending", "processing"];

export default function KnowledgeBaseDetail() {
    const { id } = useBusiness();
    const { knowledgeBaseId } = useParams();
    const kb = useAsync(() => getKnowledgeBase(id, knowledgeBaseId), [id, knowledgeBaseId]);
    const docs = useAsync(() => listDocuments(id, knowledgeBaseId), [id, knowledgeBaseId]);

    // Keep status badges live while anything is still being processed.
    usePolling(docs.refresh, 3000, docs.data?.some((d) => IN_PROGRESS.includes(d.status)) ?? false);

    if (kb.loading) return <LoadingBlock label="Loading knowledge base…" />;
    if (kb.error) {
        return isNotFound(kb.error) ? (
            <Page><EmptyState title="Knowledge base not found" action={<Link to={`/b/${id}/knowledge`}>Back to knowledge bases</Link>} /></Page>
        ) : (
            <ErrorState error={kb.error} onRetry={kb.reload} />
        );
    }

    return (
        <Page>
            <PageHeader
                title={kb.data.title}
                subtitle={kb.data.description || "Upload documents for your AI agent to learn from."}
                actions={<Link to={`/b/${id}/knowledge`}>← All knowledge bases</Link>}
            />
            <div className="stack">
                <Card>
                    <CardHeader title="Upload documents" />
                    <DocumentUpload businessId={id} knowledgeBaseId={knowledgeBaseId} onUploaded={docs.reload} />
                </Card>
                <Card>
                    <CardHeader title="Documents" />
                    {docs.loading && !docs.data && <LoadingBlock label="Loading documents…" />}
                    {docs.error && <ErrorState error={docs.error} onRetry={docs.reload} />}
                    {docs.data?.length === 0 && <EmptyState title="No documents yet" description="Upload a file above to get started." />}
                    {docs.data?.length > 0 && (
                        <DocumentList businessId={id} knowledgeBaseId={knowledgeBaseId} documents={docs.data} onChanged={docs.reload} />
                    )}
                </Card>
            </div>
        </Page>
    );
}
