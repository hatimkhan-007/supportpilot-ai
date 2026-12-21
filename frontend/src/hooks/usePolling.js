import { useEffect, useRef } from "react";

/** Call `callback` every `intervalMs` while `enabled`. Pauses while the tab is hidden. */
export function usePolling(callback, intervalMs, enabled = true) {
    const saved = useRef(callback);

    useEffect(() => {
        saved.current = callback;
    });

    useEffect(() => {
        if (!enabled) return undefined;
        const id = setInterval(() => {
            if (typeof document !== "undefined" && document.hidden) return;
            saved.current();
        }, intervalMs);
        return () => clearInterval(id);
    }, [intervalMs, enabled]);
}
