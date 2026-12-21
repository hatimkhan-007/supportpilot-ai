import { Link } from "react-router-dom";
import { Card } from "./ui/Layout";

/** Centered card used by the login and registration pages. */
export default function AuthLayout({ title, subtitle, children, footer }) {
    return (
        <div className="auth-wrap">
            <Card className="auth-card">
                <Link to="/" className="brand">
                    <span className="brand-mark" aria-hidden="true">SP</span>
                    SupportPilot AI
                </Link>
                <h1>{title}</h1>
                {subtitle && <p className="muted" style={{ marginTop: 4 }}>{subtitle}</p>}
                <div style={{ marginTop: 18 }}>{children}</div>
                {footer && <p className="muted small" style={{ marginTop: 18, textAlign: "center" }}>{footer}</p>}
            </Card>
        </div>
    );
}
