import { useState } from "react";
import { deleteDocument, listChunks, reprocessDocument } from "../services/endpoints";
import { getErrorMessage } from "../services/errors";
import { formatBytes, formatDateTime, statusTone } from "../utils/format";
import { Button } from "./ui/Button";
import { ConfirmButton } from "./ui/ConfirmButton";
import { LoadingBlock, Notice } from "./ui/Feedback";
import { Badge } from "./ui/Layout";

function ChunkPreview({ businessId, knowledgeBaseId, documentId }) {
    const [state, setState] = useState({ open: false, loading: false, chunks: null, error: "" });

    async function toggle() {
        if (state.open) return setState((s) => ({ ...s, open: false }));
        setState((s) => ({ ...s, open: true, loading: true, error: "" }));
        try {
            const chunks = await listChunks(businessId, knowledgeBaseId, documentId, { limit: 5 });
            setState({ open: true, loading: false, chunks, error: "" });
        } catch (error) {
            setState({ open: true, loading: false, chunks: null, error: getErrorMessage(error) });
        }
    }

    return (
        <div>
            <Button variant="ghost" size="small" onClick={toggle} aria-expanded={state.open}>
                {state.open ? "Hide extracted text" : "Preview extracted text"}
            </Button>
            {state.open && state.loading && <LoadingBlock label="Loading preview…" />}
            {state.open && state.error && <Notice tone="error">{state.error}</Notice>}
            {state.open && state.chunks?.map((chunk) => (
                <blockquote key={chunk.id} className="small muted" style={{ margin: "6px 0", paddingLeft: 10, borderLeft: "3px solid var(--border)" }}>
                    {chunk.content}
                </blockquote>
            ))}
        </div>
    );
}

/** Table of a knowledge base's documents with per-document actions. */
export default function DocumentList({ businessId, knowledgeBaseId, documents, onChanged }) {
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState("");

    async function run(id, action) {
        setBusyId(id);
        setError("");
        try {
            await action();
            onChanged();
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setBusyId(null);
        }
    }

    return (
        <div className="stack-sm">
            <Notice tone="error">{error}</Notice>
            <ul className="list">
                {documents.map((doc) => (
                    <li key={doc.id}>
                        <div className="row-between">
                            <div className="grow">
                                <strong style={{ overflowWrap: "anywhere" }}>{doc.original_filename}</strong>
                                <div className="muted small">
                                    {formatBytes(doc.file_size)} · {doc.chunk_count} chunks · {formatDateTime(doc.created_at)}
                                </div>
                            </div>
                            <Badge tone={statusTone(doc.status)}>{doc.status}</Badge>
                            <div className="row">
                                {doc.status === "failed" && (
                                    <Button size="small" variant="secondary" loading={busyId === doc.id} onClick={() => run(doc.id, () => reprocessDocument(businessId, knowledgeBaseId, doc.id))}>
                                        Retry processing
                                    </Button>
                                )}
                                <ConfirmButton
                                    label="Delete"
                                    size="small"
                                    confirmLabel="Delete document"
                                    loading={busyId === doc.id}
                                    onConfirm={() => run(doc.id, () => deleteDocument(businessId, knowledgeBaseId, doc.id))}
                                />
                            </div>
                        </div>
                        {doc.status === "failed" && doc.error_message && (
                            <div style={{ marginTop: 8 }}><Notice tone="error">{doc.error_message}</Notice></div>
                        )}
                        {doc.status === "ready" && (
                            <ChunkPreview businessId={businessId} knowledgeBaseId={knowledgeBaseId} documentId={doc.id} />
                        )}
                    </li>
                ))}
            </ul>
        </div>
    );
}
