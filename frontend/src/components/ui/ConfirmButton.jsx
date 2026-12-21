import { useState } from "react";
import { Button } from "./Button";

/**
 * A destructive action that needs a second click.
 * Renders `label`; after clicking it asks "Are you sure?" with Confirm / Cancel.
 */
export function ConfirmButton({ label, confirmLabel = "Confirm", onConfirm, loading = false, size, variant = "danger" }) {
    const [asking, setAsking] = useState(false);

    if (!asking) {
        return (
            <Button variant="secondary" size={size} onClick={() => setAsking(true)}>
                {label}
            </Button>
        );
    }
    return (
        <span className="row" role="group" aria-label="Confirm action">
            <span className="small">Are you sure?</span>
            <Button
                variant={variant}
                size="small"
                loading={loading}
                onClick={async () => {
                    await onConfirm();
                    setAsking(false);
                }}
            >
                {confirmLabel}
            </Button>
            <Button variant="secondary" size="small" disabled={loading} onClick={() => setAsking(false)}>
                Cancel
            </Button>
        </span>
    );
}
