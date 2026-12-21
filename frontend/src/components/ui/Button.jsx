import { Link } from "react-router-dom";

const classes = (variant, size) => ["btn", `btn-${variant}`, size === "small" ? "btn-small" : ""].filter(Boolean).join(" ");

/** Standard button. While `loading` it is disabled and shows `loadingText`. */
export function Button({ variant = "primary", size, loading = false, loadingText, children, disabled, type = "button", ...props }) {
    return (
        <button type={type} className={classes(variant, size)} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
            {loading && <span className="spinner" aria-hidden="true" style={{ width: 14, height: 14, borderWidth: 2 }} />}
            {loading && loadingText ? loadingText : children}
        </button>
    );
}

/** A link styled as a button. */
export function LinkButton({ variant = "primary", size, to, children, ...props }) {
    return (
        <Link to={to} className={classes(variant, size)} {...props}>
            {children}
        </Link>
    );
}
