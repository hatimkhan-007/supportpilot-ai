import { formatDateTime } from "../utils/format";

/** One chat message. `perspective` decides which side the customer is on. */
export default function MessageBubble({ message, perspective = "staff" }) {
    const isCustomer = message.role === "customer";
    const mine = perspective === "customer" ? isCustomer : !isCustomer;
    const label = isCustomer
        ? perspective === "customer" ? "You" : "Customer"
        : message.role === "agent" ? message.author_name || "Support team" : "AI assistant";

    return (
        <div className={`bubble-row ${mine ? "mine" : "theirs"} ${message.role === "agent" ? "agent" : ""}`}>
            <div className="bubble">{message.content}</div>
            <div className="bubble-meta">
                {label} · {formatDateTime(message.created_at)}
                {perspective === "staff" && message.role === "ai" && message.grounded === false && " · not in documents"}
            </div>
            {message.sources?.length > 0 && (
                <details className="sources">
                    <summary>{message.sources.length} {message.sources.length === 1 ? "source" : "sources"}</summary>
                    {message.sources.map((s) => (
                        <blockquote key={`${s.document_id}-${s.chunk_index}`}>
                            <strong>[{s.ref}] {s.filename}</strong>
                            <div>{s.snippet}</div>
                        </blockquote>
                    ))}
                </details>
            )}
        </div>
    );
}
