import { getErrorMessage } from "../../services/errors";
import { Button } from "./Button";

export function Spinner({ label = "Loading" }) {
    return <span className="spinner" role="status" aria-label={label} />;
}

export function LoadingBlock({ label = "Loading…" }) {
    return (
        <div className="loading-block" role="status" aria-live="polite">
            <span className="spinner" aria-hidden="true" />
            <span>{label}</span>
        </div>
    );
}

/** Inline message. `tone`: error | success | info. */
export function Notice({ tone = "info", children, ...props }) {
    if (!children) return null;
    return (
        <div className={`notice notice-${tone}`} role={tone === "error" ? "alert" : "status"} {...props}>
            {children}
        </div>
    );
}

/** Full error panel with an optional retry. Accepts an Error or a message. */
export function ErrorState({ error, message, onRetry, title = "Something went wrong" }) {
    return (
        <div className="state-block" role="alert">
            <h3>{title}</h3>
            <p>{message ?? getErrorMessage(error)}</p>
            {onRetry && (
                <Button variant="secondary" onClick={onRetry}>
                    Try again
                </Button>
            )}
        </div>
    );
}

export function EmptyState({ title, description, action }) {
    return (
        <div className="state-block">
            <h3>{title}</h3>
            {description && <p>{description}</p>}
            {action}
        </div>
    );
}
