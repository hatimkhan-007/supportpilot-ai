import { vi } from "vitest";

/**
 * Controllable stand-in for `firebase/auth`.
 *
 *   vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
 *   vi.mock("../config/firebase", () => ({ auth: {} }));
 */
let current = null;
const listeners = new Set();

export const authState = {
    set(user) {
        current = user;
        listeners.forEach((listener) => listener(user));
    },
    get: () => current,
};

export const testUser = { uid: "uid-1", email: "owner@example.com", getIdToken: async () => "test-token" };

export const firebaseAuthModule = {
    getAuth: vi.fn(() => ({
        get currentUser() {
            return current;
        },
    })),
    onAuthStateChanged: vi.fn((_auth, callback) => {
        listeners.add(callback);
        queueMicrotask(() => callback(current));
        return () => listeners.delete(callback);
    }),
    signInWithEmailAndPassword: vi.fn(async (_auth, email, password) => {
        if (password === "wrong-password") throw Object.assign(new Error("Firebase: Error (auth/invalid-credential)."), { code: "auth/invalid-credential" });
        authState.set({ ...testUser, email });
        return { user: current };
    }),
    createUserWithEmailAndPassword: vi.fn(async (_auth, email) => {
        if (email === "taken@example.com") throw Object.assign(new Error("Firebase: Error (auth/email-already-in-use)."), { code: "auth/email-already-in-use" });
        authState.set({ ...testUser, email });
        return { user: current };
    }),
    signOut: vi.fn(async () => authState.set(null)),
    sendPasswordResetEmail: vi.fn(async () => {}),
};

export function resetFirebaseMock() {
    current = null;
    listeners.clear();
    Object.values(firebaseAuthModule).forEach((fn) => fn.mockClear());
}
