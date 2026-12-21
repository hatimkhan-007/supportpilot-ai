import { useState } from "react";
import { useNavigate } from "react-router-dom";
import CopyButton from "../../components/CopyButton";
import { Button } from "../../components/ui/Button";
import { ConfirmButton } from "../../components/ui/ConfirmButton";
import { ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { CheckboxField, TextAreaField, TextField } from "../../components/ui/Field";
import { Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { deleteBusiness, getBusiness, updateBusiness } from "../../services/endpoints";
import { getErrorMessage } from "../../services/errors";
import { chatUrl } from "../../utils/links";
import { validateBusiness } from "../../utils/validation";

function SettingsForm({ initial }) {
    const business = useBusiness();
    const [name, setName] = useState(initial.name);
    const [description, setDescription] = useState(initial.description ?? "");
    const [isActive, setIsActive] = useState(initial.is_active);
    const [fieldErrors, setFieldErrors] = useState({});
    const [error, setError] = useState("");
    const [saved, setSaved] = useState(false);
    const [saving, setSaving] = useState(false);

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");
        setSaved(false);
        const errors = validateBusiness({ name, description });
        setFieldErrors(errors);
        if (Object.keys(errors).length) return;

        setSaving(true);
        try {
            await updateBusiness(business.id, {
                name: name.trim(),
                description: description.trim() || null,
                is_active: isActive,
            });
            await business.reloadWorkspaces();
            setSaved(true);
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    return (
        <form className="form" onSubmit={handleSubmit} noValidate>
            <TextField label="Business name" value={name} onChange={(e) => setName(e.target.value)} error={fieldErrors.name} maxLength={255} />
            <TextAreaField label="Description" value={description} onChange={(e) => setDescription(e.target.value)} error={fieldErrors.description} />
            <CheckboxField
                label="Accept customer chats"
                hint="Turn this off to take your chat page offline without deleting anything."
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
            />
            <Notice tone="error">{error}</Notice>
            <Notice tone="success">{saved ? "Settings saved." : ""}</Notice>
            <div>
                <Button type="submit" loading={saving} loadingText="Saving…">Save changes</Button>
            </div>
        </form>
    );
}

export default function BusinessSettings() {
    const business = useBusiness();
    const navigate = useNavigate();
    const { data, loading, error, reload } = useAsync(() => getBusiness(business.id), [business.id]);
    const [deleting, setDeleting] = useState(false);
    const [deleteError, setDeleteError] = useState("");

    async function handleDelete() {
        setDeleting(true);
        setDeleteError("");
        try {
            await deleteBusiness(business.id);
            await business.reloadWorkspaces();
            navigate("/dashboard", { replace: true });
        } catch (err) {
            setDeleteError(getErrorMessage(err));
            setDeleting(false);
        }
    }

    if (loading) return <LoadingBlock label="Loading settings…" />;
    if (error) return <ErrorState error={error} onRetry={reload} />;

    const link = chatUrl(data.slug);
    return (
        <Page>
            <PageHeader title="Business settings" subtitle={data.name} />
            <div className="stack">
                <Card>
                    <CardHeader title="Details" />
                    <SettingsForm initial={data} />
                </Card>

                <Card>
                    <CardHeader title="Customer chat link" actions={<CopyButton text={link} label="Copy link" />} />
                    <p className="mono" style={{ wordBreak: "break-all" }}>{link}</p>
                    <p className="muted small" style={{ marginTop: 6 }}>The link stays the same if you rename the business.</p>
                </Card>

                <Card>
                    <CardHeader title="Danger zone" />
                    <p className="muted" style={{ marginBottom: 12 }}>
                        Deleting this business permanently removes its documents, conversations, team and analytics. This cannot be undone.
                    </p>
                    <Notice tone="error">{deleteError}</Notice>
                    <ConfirmButton label="Delete business" confirmLabel="Yes, delete everything" loading={deleting} onConfirm={handleDelete} />
                </Card>
            </div>
        </Page>
    );
}
