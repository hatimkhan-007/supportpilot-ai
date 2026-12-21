import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, LinkButton } from "../../components/ui/Button";
import { Notice } from "../../components/ui/Feedback";
import { TextAreaField, TextField } from "../../components/ui/Field";
import { Card, Page, PageHeader } from "../../components/ui/Layout";
import { useWorkspaces } from "../../context/WorkspaceContext";
import { createBusiness } from "../../services/endpoints";
import { getErrorMessage } from "../../services/errors";
import { validateBusiness } from "../../utils/validation";

export default function BusinessNew() {
    const navigate = useNavigate();
    const { reload } = useWorkspaces();
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [fieldErrors, setFieldErrors] = useState({});
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");
        const errors = validateBusiness({ name, description });
        setFieldErrors(errors);
        if (Object.keys(errors).length) return;

        setSaving(true);
        try {
            const business = await createBusiness({
                name: name.trim(),
                description: description.trim() || null,
            });
            await reload();
            navigate(`/b/${business.id}`, { replace: true });
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    return (
        <Page>
            <PageHeader title="Create a business" subtitle="Each business has its own knowledge base, AI agent, inbox and analytics." />
            <Card style={{ maxWidth: 560 }}>
                <form className="form" onSubmit={handleSubmit} noValidate>
                    <TextField
                        label="Business name"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        error={fieldErrors.name}
                        maxLength={255}
                        autoFocus
                    />
                    <TextAreaField
                        label="Description (optional)"
                        value={description}
                        onChange={(e) => setDescription(e.target.value)}
                        error={fieldErrors.description}
                        hint="A short summary of what your business does."
                    />
                    <Notice tone="error">{error}</Notice>
                    <div className="row">
                        <Button type="submit" loading={saving} loadingText="Creating…">Create business</Button>
                        <LinkButton to="/dashboard" variant="secondary">Cancel</LinkButton>
                    </div>
                </form>
            </Card>
        </Page>
    );
}
