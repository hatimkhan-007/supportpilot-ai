import { useId } from "react";

function Wrapper({ id, label, hint, error, children }) {
    return (
        <div className="field">
            <label htmlFor={id}>{label}</label>
            {children}
            {hint && !error && <span className="field-hint" id={`${id}-hint`}>{hint}</span>}
            {error && <span className="field-error" id={`${id}-error`} role="alert">{error}</span>}
        </div>
    );
}

function describedBy(id, hint, error) {
    return error ? `${id}-error` : hint ? `${id}-hint` : undefined;
}

export function TextField({ label, hint, error, ...props }) {
    const id = useId();
    return (
        <Wrapper id={id} label={label} hint={hint} error={error}>
            <input id={id} aria-invalid={!!error} aria-describedby={describedBy(id, hint, error)} {...props} />
        </Wrapper>
    );
}

export function TextAreaField({ label, hint, error, ...props }) {
    const id = useId();
    return (
        <Wrapper id={id} label={label} hint={hint} error={error}>
            <textarea id={id} aria-invalid={!!error} aria-describedby={describedBy(id, hint, error)} {...props} />
        </Wrapper>
    );
}

export function CheckboxField({ label, hint, ...props }) {
    const id = useId();
    return (
        <div className="field">
            <div className="checkbox">
                <input id={id} type="checkbox" {...props} />
                <label htmlFor={id}>{label}</label>
            </div>
            {hint && <span className="field-hint">{hint}</span>}
        </div>
    );
}
