export function Card({ children, className = "", ...props }) {
    return (
        <section className={`card ${className}`.trim()} {...props}>
            {children}
        </section>
    );
}

export function CardHeader({ title, actions }) {
    return (
        <div className="card-header">
            <h2>{title}</h2>
            {actions && <div className="row">{actions}</div>}
        </div>
    );
}

export function PageHeader({ title, subtitle, actions }) {
    return (
        <header className="page-header">
            <div>
                <h1>{title}</h1>
                {subtitle && <p>{subtitle}</p>}
            </div>
            {actions && <div className="row">{actions}</div>}
        </header>
    );
}

export function Page({ children }) {
    return <div className="page">{children}</div>;
}

export function Badge({ tone, children }) {
    return <span className={`badge ${tone ? `badge-${tone}` : ""}`.trim()}>{children}</span>;
}
