import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useAsync } from "../hooks/useAsync";

const deferred = () => {
    let resolve, reject;
    const promise = new Promise((res, rej) => ((resolve = res), (reject = rej)));
    return { promise, resolve, reject };
};

describe("useAsync", () => {
    it("loads data", async () => {
        const { result } = renderHook(() => useAsync(async () => "hello", []));
        expect(result.current.loading).toBe(true);
        await waitFor(() => expect(result.current.loading).toBe(false));
        expect(result.current.data).toBe("hello");
        expect(result.current.error).toBeNull();
    });

    it("exposes errors and can retry", async () => {
        let fail = true;
        const { result } = renderHook(() =>
            useAsync(async () => {
                if (fail) throw new Error("boom");
                return "ok";
            }, [])
        );
        await waitFor(() => expect(result.current.error).toBeTruthy());
        expect(result.current.data).toBeUndefined();
        fail = false;
        await act(async () => {
            result.current.reload();
        });
        await waitFor(() => expect(result.current.data).toBe("ok"));
        expect(result.current.error).toBeNull();
    });

    it("ignores a slow response from a superseded request", async () => {
        const slow = deferred();
        const fast = deferred();
        const { result, rerender } = renderHook(({ id }) => useAsync(() => (id === 1 ? slow.promise : fast.promise), [id]), {
            initialProps: { id: 1 },
        });
        await act(async () => {}); // let request 1 genuinely start (it is now waiting on `slow`)
        rerender({ id: 2 });
        await act(async () => {}); // request 2 starts, waiting on `fast`
        await act(async () => fast.resolve("new"));
        await waitFor(() => expect(result.current.data).toBe("new"));
        await act(async () => slow.resolve("old")); // arrives late and must be discarded
        expect(result.current.data).toBe("new");
    });

    it("quiet refresh keeps existing data visible and does not flash loading", async () => {
        let n = 0;
        const { result } = renderHook(() => useAsync(async () => ++n, []));
        await waitFor(() => expect(result.current.data).toBe(1));
        const states = [];
        await act(async () => {
            const p = result.current.refresh();
            states.push(result.current.loading);
            await p;
        });
        expect(states).toEqual([false]);
        expect(result.current.data).toBe(2);
    });
});
