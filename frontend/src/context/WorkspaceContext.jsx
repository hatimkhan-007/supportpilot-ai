import { createContext, useContext, useMemo } from "react";
import { useAsync } from "../hooks/useAsync";
import { listWorkspaces } from "../services/endpoints";

const WorkspaceContext = createContext(null);

/** Loads every business the signed-in user owns or works in. */
export function WorkspaceProvider({ children }) {
    const { data, loading, error, reload } = useAsync(listWorkspaces, []);

    const value = useMemo(
        () => ({ workspaces: data ?? [], loading, error, reload }),
        [data, loading, error, reload]
    );
    return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspaces() {
    const value = useContext(WorkspaceContext);
    if (!value) throw new Error("useWorkspaces must be used inside <WorkspaceProvider>");
    return value;
}
