import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Run an async loader and track its state.
 *
 * `loader` is re-run whenever `deps` change or `reload()` is called. Responses
 * from superseded calls are ignored, so a slow earlier request can never
 * overwrite a newer one.
 */
export function useAsync(loader, deps = []) {
    const [state, setState] = useState({ data: undefined, error: null, loading: true });
    const tracker = useRef({ latest: 0 });
    const loaderRef = useRef(loader);

    useEffect(() => {
        loaderRef.current = loader;
    });

    const run = useCallback(({ quiet = false } = {}) => {
        const id = ++tracker.current.latest;
        if (!quiet) setState((s) => ({ ...s, loading: true, error: null }));
        return Promise.resolve()
            .then(() => loaderRef.current())
            .then(
                (data) => {
                    if (id === tracker.current.latest) setState({ data, error: null, loading: false });
                },
                (error) => {
                    if (id === tracker.current.latest) {
                        setState((s) => ({ data: quiet ? s.data : undefined, error, loading: false }));
                    }
                }
            );
    }, []);

    useEffect(() => {
        const current = tracker.current;
        run();
        return () => {
            current.latest++; // ignore any response still in flight
        };
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, deps);

    return {
        ...state,
        reload: () => run(),
        /** Refresh without flashing a loading state (for polling). */
        refresh: () => run({ quiet: true }),
        setData: (updater) =>
            setState((s) => ({ ...s, data: typeof updater === "function" ? updater(s.data) : updater })),
    };
}
