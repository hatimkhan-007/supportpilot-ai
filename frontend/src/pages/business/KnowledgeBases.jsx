import { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../components/ui/Button";
import { ConfirmButton } from "../../components/ui/ConfirmButton";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { TextAreaField, TextField } from "../../components/ui/Field";
import { Badge, Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { createKnowledgeBase, deleteKnowledgeBase, listKnowledgeBases } from "../../services/endpoints";
import { getErrorMessage } from "../../services/errors";

function CreateForm({ businessId, onCreated }) {
    const [title, setTitle] = useState("");
    const [description, setDescription] = useState("");
    const [titleError, setTitleError] = useState("");
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");
        if (title.trim().length < 2) return setTitleError("Title must be at least 2 characters.");
        setTitleError("");
        setSaving(true);
        try {
            await createKnowledgeBase(businessId, { title: title.trim(), description: description.trim() || null });
            setTitle("");
            setDescription("");
            onCreated();
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    return (
        <form className="form" onSubmit={handleSubmit} noValidate>
            <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} error={titleError} maxLength={255} placeholder="e.g. Returns & shipping policy" />
            <TextAreaField label="Description (optional)" value={description} onChange={(e) => setDescription(e.target.value)} />
            <Notice tone="error">{error}</Notice>
            <div><Button type="submit" loading={saving} loadingText="Creating…">Create knowledge base</Button></div>
        </form>
    );
}

export default function KnowledgeBases() {
    const { id } = useBusiness();
    const { data, loading, error, reload } = useAsync(() => listKnowledgeBases(id), [id]);
    const [deleteError, setDeleteError] = useState("");
    const [deletingId, setDeletingId] = useState(null);

    async function handleDelete(kb) {
        setDeletingId(kb.id);
        setDeleteError("");
        try {
            await deleteKnowledgeBase(id, kb.id);
            reload();
        } catch (err) {
            setDeleteError(getErrorMessage(err));
        } finally {
            setDeletingId(null);
        }
    }

    return (
        <Page>
            <PageHeader title="Knowledge base" subtitle="The documents your AI agent answers from. Customers only ever get answers grounded in these." />
            <div className="stack">
                <Card>
                    <CardHeader title="New knowledge base" />
                    <CreateForm businessId={id} onCreated={reload} />
                </Card>

                {loading && <LoadingBlock label="Loading knowledge bases…" />}
                {error && <ErrorState error={error} onRetry={reload} />}
                {data?.length === 0 && (
                    <Card><EmptyState title="No knowledge bases yet" description="Create one above, then upload your PDFs, Word documents or text files." /></Card>
                )}
                <Notice tone="error">{deleteError}</Notice>
                {data?.length > 0 && (
                    <ul className="grid-cards list" aria-label="Knowledge bases">
                        {data.map((kb) => (
                            <li key={kb.id} style={{ padding: 0, border: 0 }}>
                                <Card>
                                    <div className="row-between">
                                        <h2><Link to={`/b/${id}/knowledge/${kb.id}`}>{kb.title}</Link></h2>
                                        <Badge tone="info">{kb.document_count} {kb.document_count === 1 ? "document" : "documents"}</Badge>
                                    </div>
                                    {kb.description && <p className="muted small" style={{ margin: "6px 0" }}>{kb.description}</p>}
                                    <div className="row" style={{ marginTop: 12 }}>
                                        <Link className="btn btn-secondary btn-small" to={`/b/${id}/knowledge/${kb.id}`}>Manage documents</Link>
                                        <ConfirmButton label="Delete" size="small" confirmLabel="Delete knowledge base" loading={deletingId === kb.id} onConfirm={() => handleDelete(kb)} />
                                    </div>
                                </Card>
                            </li>
                        ))}
                    </ul>
                )}
            </div>
        </Page>
    );
}
