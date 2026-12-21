import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { Notice } from "../components/ui/Feedback";
import { TextField } from "../components/ui/Field";
import { Card, Page, PageHeader } from "../components/ui/Layout";
import { useWorkspaces } from "../context/WorkspaceContext";
import { acceptInvite } from "../services/endpoints";
import { getErrorMessage } from "../services/errors";

/** The code arrives in the URL fragment (never sent to any server or logged); a ?token= link still works. */
function tokenFromLocation(location) {
    const fromHash = new URLSearchParams(location.hash.replace(/^#/, "")).get("token");
    return fromHash ?? new URLSearchParams(location.search).get("token") ?? "";
}

export default function AcceptInvite() {
    const location = useLocation();
    const navigate = useNavigate();
    const { reload } = useWorkspaces();
    const [token, setToken] = useState(() => tokenFromLocation(location));

    // Don't leave the secret sitting in the address bar / browser history.
    useEffect(() => {
        if (location.hash || location.search) navigate(location.pathname, { replace: true });
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);

    async function handleSubmit(e) {
        e.preventDefault();
        setError("");
        if (token.trim().length < 20) {
            setError("Paste the full invitation code you were given.");
            return;
        }
        setSaving(true);
        try {
            const workspace = await acceptInvite(token.trim());
            await reload();
            navigate(`/b/${workspace.business_id}/inbox`, { replace: true });
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    return (
        <Page>
            <PageHeader title="Join a team" subtitle="Enter the invitation code the business owner gave you." />
            <Card style={{ maxWidth: 560 }}>
                <form className="form" onSubmit={handleSubmit} noValidate>
                    <TextField label="Invitation code" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" spellCheck={false} />
                    <Notice tone="error">{error}</Notice>
                    <div>
                        <Button type="submit" loading={saving} loadingText="Joining…">Join team</Button>
                    </div>
                </form>
            </Card>
        </Page>
    );
}
