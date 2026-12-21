import { useState } from "react";
import CopyButton from "../../components/CopyButton";
import { Button } from "../../components/ui/Button";
import { ConfirmButton } from "../../components/ui/ConfirmButton";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { TextField } from "../../components/ui/Field";
import { Badge, Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { createInvite, listTeam, removeTeamMember } from "../../services/endpoints";
import { getErrorMessage } from "../../services/errors";
import { formatDate } from "../../utils/format";

function InviteForm({ businessId, onCreated }) {
    const [label, setLabel] = useState("");
    const [labelError, setLabelError] = useState("");
    const [error, setError] = useState("");
    const [invite, setInvite] = useState(null);
    const [saving, setSaving] = useState(false);

    async function submit(e) {
        e.preventDefault();
        setError("");
        setInvite(null);
        if (!label.trim()) return setLabelError("Enter a name or email so you can recognise this person.");
        setLabelError("");
        setSaving(true);
        try {
            setInvite(await createInvite(businessId, label.trim()));
            setLabel("");
            onCreated();
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    const link = invite ? `${window.location.origin}/accept-invite#token=${encodeURIComponent(invite.invite_token)}` : "";
    return (
        <div className="stack">
            <form className="form" onSubmit={submit} noValidate>
                <TextField label="Who are you inviting?" value={label} onChange={(e) => setLabel(e.target.value)} error={labelError} maxLength={150} hint="A name or email. It is only a label; access comes from the invitation code." />
                <Notice tone="error">{error}</Notice>
                <div><Button type="submit" loading={saving} loadingText="Creating…">Create invitation</Button></div>
            </form>
            {invite && (
                <Notice tone="success">
                    <strong>Invitation created for {invite.label}.</strong> Copy it now: it is shown only once. Send it to them privately.
                    <p className="mono" style={{ wordBreak: "break-all", margin: "8px 0" }}>{link}</p>
                    <CopyButton text={link} label="Copy invitation link" />
                    <p className="small" style={{ marginTop: 8 }}>Valid until {formatDate(invite.expires_at)}. They must sign in (or register) and open the link.</p>
                </Notice>
            )}
        </div>
    );
}

export default function Team() {
    const { id } = useBusiness();
    const { data, loading, error, reload } = useAsync(() => listTeam(id), [id]);
    const [removing, setRemoving] = useState(null);
    const [removeError, setRemoveError] = useState("");

    async function remove(member) {
        setRemoving(member.id);
        setRemoveError("");
        try {
            await removeTeamMember(id, member.id);
            reload();
        } catch (err) {
            setRemoveError(getErrorMessage(err));
        } finally {
            setRemoving(null);
        }
    }

    return (
        <Page>
            <PageHeader title="Team" subtitle="Support agents can work the inbox. They cannot change settings, documents or see analytics." />
            <div className="stack">
                <Card>
                    <CardHeader title="Invite a support agent" />
                    <InviteForm businessId={id} onCreated={reload} />
                </Card>
                <Card>
                    <CardHeader title="Members" />
                    {loading && <LoadingBlock label="Loading team…" />}
                    {error && <ErrorState error={error} onRetry={reload} />}
                    <Notice tone="error">{removeError}</Notice>
                    {data?.length === 0 && <EmptyState title="No team members yet" description="Invite someone to help answer customers." />}
                    {data?.length > 0 && (
                        <ul className="list">
                            {data.map((m) => (
                                <li key={m.id} className="row-between">
                                    <div className="grow">
                                        <strong>{m.label}</strong>
                                        <div className="muted small">
                                            {m.status === "active" ? `${m.email} · joined ${formatDate(m.joined_at)}` : `Invitation expires ${formatDate(m.invite_expires_at)}`}
                                        </div>
                                    </div>
                                    <Badge tone={m.status === "active" ? "success" : "warning"}>{m.status === "active" ? "Active" : "Invited"}</Badge>
                                    <ConfirmButton
                                        label={m.status === "active" ? "Remove" : "Revoke"}
                                        confirmLabel={m.status === "active" ? "Remove member" : "Revoke invitation"}
                                        size="small"
                                        loading={removing === m.id}
                                        onConfirm={() => remove(m)}
                                    />
                                </li>
                            ))}
                        </ul>
                    )}
                </Card>
            </div>
        </Page>
    );
}
