import { useState } from "react";
import { Link, NavLink, Outlet, useMatch, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useWorkspaces, WorkspaceProvider } from "../../context/WorkspaceContext";
import { Button } from "../ui/Button";

const OWNER_NAV = [
    ["", "Overview", true],
    ["inbox", "Inbox"],
    ["knowledge", "Knowledge base"],
    ["agent", "AI agent"],
    ["analytics", "Analytics"],
    ["team", "Team"],
    ["settings", "Settings"],
];
const AGENT_NAV = [["inbox", "Inbox"]];

function Sidebar({ open, onNavigate }) {
    const { currentUser, logout } = useAuth();
    const { workspaces } = useWorkspaces();
    const navigate = useNavigate();
    const match = useMatch("/b/:businessId/*");
    const businessId = match?.params.businessId;
    const current = workspaces.find((w) => String(w.business_id) === businessId);
    const items = current?.role === "agent" ? AGENT_NAV : OWNER_NAV;

    function switchBusiness(event) {
        const next = workspaces.find((w) => String(w.business_id) === event.target.value);
        if (!next) return;
        navigate(next.role === "agent" ? `/b/${next.business_id}/inbox` : `/b/${next.business_id}`);
        onNavigate();
    }

    return (
        <aside className={`sidebar ${open ? "open" : ""}`} aria-label="Main navigation">
            <Link to="/dashboard" className="brand" onClick={onNavigate}>
                <span className="brand-mark" aria-hidden="true">SP</span>
                SupportPilot AI
            </Link>

            <nav className="nav" aria-label="Workspace">
                <NavLink to="/dashboard" end onClick={onNavigate}>All businesses</NavLink>
            </nav>

            {workspaces.length > 0 && (
                <div className="stack-sm">
                    <label className="nav-label" htmlFor="business-switcher">Business</label>
                    <select id="business-switcher" value={current ? String(current.business_id) : ""} onChange={switchBusiness}>
                        {!current && <option value="">Select a business…</option>}
                        {workspaces.map((w) => (
                            <option key={w.business_id} value={w.business_id}>
                                {w.name}{w.role === "agent" ? " (agent)" : ""}
                            </option>
                        ))}
                    </select>
                </div>
            )}

            {current && (
                <nav className="nav" aria-label={`${current.name} navigation`}>
                    {items.map(([path, label, end]) => (
                        <NavLink key={label} to={`/b/${current.business_id}${path ? `/${path}` : ""}`} end={end} onClick={onNavigate}>
                            {label}
                        </NavLink>
                    ))}
                </nav>
            )}

            <div className="sidebar-footer">
                <NavLink to="/account" onClick={onNavigate} style={{ color: "#c9cfe8" }}>Account settings</NavLink>
                <span title={currentUser?.email} style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{currentUser?.email}</span>
                <Button variant="secondary" size="small" onClick={logout}>Log out</Button>
            </div>
        </aside>
    );
}

function Frame() {
    const [open, setOpen] = useState(false);
    const close = () => setOpen(false);

    return (
        <div className="shell">
            <div className="mobile-bar">
                <strong>SupportPilot AI</strong>
                <button className="btn btn-secondary btn-small" aria-expanded={open} aria-controls="main-nav" onClick={() => setOpen((v) => !v)}>
                    Menu
                </button>
            </div>
            {open && <div className="scrim" onClick={close} aria-hidden="true" />}
            <Sidebar open={open} onNavigate={close} />
            <main className="main" id="main">
                <Outlet />
            </main>
        </div>
    );
}

/** Layout route for every signed-in page. */
export default function AppShell() {
    return (
        <WorkspaceProvider>
            <Frame />
        </WorkspaceProvider>
    );
}
