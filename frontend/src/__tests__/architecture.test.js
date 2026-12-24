import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = resolve(__dirname, "..");

function walk(dir) {
    return readdirSync(dir).flatMap((name) => {
        const full = join(dir, name);
        return statSync(full).isDirectory() ? walk(full) : [full];
    });
}

const IMPORT = /(?:import|export)\s[^"']*?from\s*["']([^"']+)["']|import\s*["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g;

/** Import specifiers of a file. Dynamic `import()` is included only when `dynamic` is true. */
function specifiersOf(file, { dynamic = true } = {}) {
    const source = readFileSync(file, "utf8");
    return [...source.matchAll(IMPORT)].map((m) => m[1] ?? m[2] ?? (dynamic ? m[3] : undefined)).filter(Boolean);
}

function resolveRelative(from, specifier) {
    const base = resolve(dirname(from), specifier);
    return [base, `${base}.js`, `${base}.jsx`, join(base, "index.js"), join(base, "index.jsx")].find((p) => existsSync(p) && statSync(p).isFile());
}

/** Every package and local file reachable from `entry` (lazy imports count unless `dynamic: false`). */
function reachable(entry, { dynamic = true } = {}) {
    const files = new Set();
    const packages = new Set();
    const queue = [entry];
    while (queue.length) {
        const file = queue.pop();
        if (files.has(file)) continue;
        files.add(file);
        if (file.endsWith(".css")) continue;
        for (const spec of specifiersOf(file, { dynamic })) {
            if (spec.startsWith(".")) {
                const target = resolveRelative(file, spec);
                if (target) queue.push(target);
            } else {
                packages.add(spec);
            }
        }
    }
    return { files, packages };
}

describe("stylesheets", () => {
    it("imports every CSS file in src/ (an unimported stylesheet ships an unstyled app)", () => {
        const stylesheets = walk(SRC).filter((f) => f.endsWith(".css"));
        expect(stylesheets.length).toBeGreaterThan(0);
        const everything = reachable(join(SRC, "main.jsx")).files;
        const importedByTree = new Set();
        for (const file of walk(SRC).filter((f) => /\.jsx?$/.test(f) && !f.includes("__tests__"))) {
            for (const spec of specifiersOf(file)) {
                if (spec.endsWith(".css")) importedByTree.add(resolve(dirname(file), spec));
            }
        }
        for (const css of stylesheets) {
            expect(importedByTree.has(css), `${css.replace(SRC, "src")} is never imported`).toBe(true);
        }
        expect(everything.size).toBeGreaterThan(1);
    });
});

describe("public customer chat", () => {
    it("never pulls in Firebase or the authenticated API client", () => {
        const { files, packages } = reachable(join(SRC, "pages", "PublicChat.jsx"));
        const firebase = [...packages].filter((p) => p.startsWith("firebase"));
        expect(firebase).toEqual([]);

        const local = [...files].map((f) => f.replace(SRC, "src"));
        expect(local).not.toContain("src/services/api.js");
        expect(local).not.toContain("src/services/endpoints.js");
        expect(local).not.toContain("src/context/AuthContext.jsx");
        expect(local).not.toContain("src/config/firebase.js");
    });

    it("is loaded separately from the signed-in application", () => {
        const app = readFileSync(join(SRC, "App.jsx"), "utf8");
        expect(app).toMatch(/lazy\(\(\) => import\("\.\/pages\/PublicChat"\)\)/);
        expect(app).toMatch(/lazy\(\(\) => import\("\.\/AuthenticatedApp"\)\)/);
        // Initial load (static imports only) must not include Firebase; it arrives with the lazy chunk.
        expect([...reachable(join(SRC, "App.jsx"), { dynamic: false }).packages].some((p) => p.startsWith("firebase"))).toBe(false);
    });

    it("sanity check: the signed-in application does use Firebase (so the check above can fail)", () => {
        expect([...reachable(join(SRC, "AuthenticatedApp.jsx")).packages].some((p) => p.startsWith("firebase"))).toBe(true);
    });
});
