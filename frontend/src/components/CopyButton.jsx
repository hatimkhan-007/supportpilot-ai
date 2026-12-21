import { useState } from "react";
import { Button } from "./ui/Button";

/** Copies `text` to the clipboard and briefly confirms. */
export default function CopyButton({ text, label = "Copy" }) {
    const [state, setState] = useState("idle");

    async function copy() {
        try {
            await navigator.clipboard.writeText(text);
            setState("copied");
        } catch {
            setState("failed");
        }
        setTimeout(() => setState("idle"), 2000);
    }

    return (
        <Button variant="secondary" size="small" onClick={copy}>
            {state === "copied" ? "Copied!" : state === "failed" ? "Copy failed" : label}
        </Button>
    );
}
