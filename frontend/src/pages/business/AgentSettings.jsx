import { useState } from "react";
import { Button } from "../../components/ui/Button";
import { ErrorState, LoadingBlock, Notice } from "../../components/ui/Feedback";
import { TextAreaField, TextField } from "../../components/ui/Field";
import { Badge, Card, CardHeader, Page, PageHeader } from "../../components/ui/Layout";
import { useBusiness } from "../../context/BusinessContext";
import { useAsync } from "../../hooks/useAsync";
import { getAgent, previewAgent, updateAgent } from "../../services/endpoints";
import { getErrorMessage } from "../../services/errors";

function AgentForm({ businessId, initial }) {
    const [values, setValues] = useState({
        agent_name: initial.agent_name,
        greeting: initial.greeting,
        instructions: initial.instructions ?? "",
        fallback_message: initial.fallback_message,
    });
    const [errors, setErrors] = useState({});
    const [error, setError] = useState("");
    const [saved, setSaved] = useState(false);
    const [saving, setSaving] = useState(false);
    const set = (field) => (e) => setValues((v) => ({ ...v, [field]: e.target.value }));

    async function handleSubmit(e) {
        e.preventDefault();
        setSaved(false);
        setError("");
        const next = {};
        if (!values.agent_name.trim()) next.agent_name = "Give your agent a name.";
        if (!values.greeting.trim()) next.greeting = "Add a greeting.";
        if (!values.fallback_message.trim()) next.fallback_message = "Say what the agent should reply when it doesn't know.";
        setErrors(next);
        if (Object.keys(next).length) return;

        setSaving(true);
        try {
            await updateAgent(businessId, {
                agent_name: values.agent_name.trim(),
                greeting: values.greeting.trim(),
                instructions: values.instructions.trim() || null,
                fallback_message: values.fallback_message.trim(),
            });
            setSaved(true);
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setSaving(false);
        }
    }

    return (
        <form className="form" onSubmit={handleSubmit} noValidate>
            <TextField label="Agent name" value={values.agent_name} onChange={set("agent_name")} error={errors.agent_name} maxLength={100} />
            <TextAreaField label="Greeting" value={values.greeting} onChange={set("greeting")} error={errors.greeting} hint="The first thing customers see in the chat." maxLength={500} />
            <TextAreaField label="Extra guidance (optional)" value={values.instructions} onChange={set("instructions")} hint="Tone or style, for example “Be warm and concise.” The agent still only answers from your documents." maxLength={2000} />
            <TextAreaField label="When the agent doesn't know" value={values.fallback_message} onChange={set("fallback_message")} error={errors.fallback_message} hint="Sent when your documents don't contain the answer, instead of letting the AI guess." maxLength={1000} />
            <Notice tone="error">{error}</Notice>
            <Notice tone="success">{saved ? "Agent settings saved." : ""}</Notice>
            <div><Button type="submit" loading={saving} loadingText="Saving…">Save agent</Button></div>
        </form>
    );
}

function Preview({ businessId }) {
    const [question, setQuestion] = useState("");
    const [result, setResult] = useState(null);
    const [error, setError] = useState("");
    const [asking, setAsking] = useState(false);

    async function ask(e) {
        e.preventDefault();
        if (!question.trim()) return;
        setAsking(true);
        setError("");
        setResult(null);
        try {
            setResult(await previewAgent(businessId, question.trim()));
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setAsking(false);
        }
    }

    return (
        <div className="stack">
            <form className="form" onSubmit={ask}>
                <TextField label="Ask a question as a customer would" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000} placeholder="What is your refund policy?" />
                <div><Button type="submit" loading={asking} loadingText="Thinking…">Ask</Button></div>
            </form>
            <Notice tone="error">{error}</Notice>
            {result && (
                <div className="stack-sm" aria-live="polite">
                    <div className="row">
                        <strong>Answer</strong>
                        <Badge tone={result.grounded ? "success" : "warning"}>
                            {result.grounded ? "Grounded in your documents" : "Not in your documents"}
                        </Badge>
                    </div>
                    <p style={{ whiteSpace: "pre-wrap" }}>{result.answer}</p>
                    {result.sources.length > 0 && (
                        <div>
                            <strong className="small">Sources</strong>
                            <ul className="list small">
                                {result.sources.map((s) => (
                                    <li key={`${s.document_id}-${s.chunk_index}`}>
                                        <span className="mono">[{s.ref}]</span> {s.filename}
                                        <span className="muted"> · match {Math.round(s.score * 100)}%</span>
                                        <blockquote className="muted" style={{ margin: "4px 0 0", paddingLeft: 10, borderLeft: "3px solid var(--border)" }}>{s.snippet}</blockquote>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}
                    {!result.grounded && (
                        <p className="muted small">Add a document covering this topic and the agent will be able to answer it.</p>
                    )}
                </div>
            )}
        </div>
    );
}

export default function AgentSettings() {
    const { id } = useBusiness();
    const { data, loading, error, reload } = useAsync(() => getAgent(id), [id]);

    if (loading) return <LoadingBlock label="Loading agent…" />;
    if (error) return <ErrorState error={error} onRetry={reload} />;

    return (
        <Page>
            <PageHeader title="AI agent" subtitle="Configure how your agent speaks, then test it against your own documents." />
            <div className="grid-2">
                <Card>
                    <CardHeader title="Configuration" />
                    <AgentForm businessId={id} initial={data} />
                </Card>
                <Card>
                    <CardHeader title="Test your agent" />
                    <Preview businessId={id} />
                </Card>
            </div>
        </Page>
    );
}
