import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { authState, firebaseAuthModule, resetFirebaseMock } from "../test/firebaseMock";
import { renderApp } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints", () => ({ listWorkspaces: vi.fn().mockResolvedValue([]), getMe: vi.fn() }));

const location = () => screen.getByTestId("location").textContent;

beforeEach(() => resetFirebaseMock());

describe("login", () => {
    it("signs in with a trimmed email and goes to the dashboard", async () => {
        const user = userEvent.setup();
        renderApp("/login", { user: null });

        await user.type(await screen.findByLabelText("Email address"), "  owner@example.com ");
        await user.type(screen.getByLabelText("Password"), "correct-password");
        await user.click(screen.getByRole("button", { name: "Login" }));

        await waitFor(() => expect(location()).toBe("/dashboard"));
        expect(firebaseAuthModule.signInWithEmailAndPassword).toHaveBeenCalledWith({}, "owner@example.com", "correct-password");
        expect(await screen.findByRole("heading", { name: "Your businesses" })).toBeInTheDocument();
    });

    it("shows a friendly error (not Firebase's raw message) for bad credentials", async () => {
        const user = userEvent.setup();
        renderApp("/login", { user: null });

        await user.type(await screen.findByLabelText("Email address"), "owner@example.com");
        await user.type(screen.getByLabelText("Password"), "wrong-password");
        await user.click(screen.getByRole("button", { name: "Login" }));

        expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
        expect(screen.queryByText(/Firebase: Error/)).not.toBeInTheDocument();
        expect(location()).toBe("/login");
    });

    it("sends a password reset without revealing whether the account exists", async () => {
        const user = userEvent.setup();
        firebaseAuthModule.sendPasswordResetEmail.mockRejectedValueOnce({ code: "auth/user-not-found" });
        renderApp("/login", { user: null });

        await user.click(await screen.findByRole("button", { name: "Forgot password?" }));
        expect(await screen.findByRole("alert")).toHaveTextContent(/enter your email/i);
        expect(firebaseAuthModule.sendPasswordResetEmail).not.toHaveBeenCalled();

        await user.type(screen.getByLabelText("Email address"), "nobody@example.com");
        await user.click(screen.getByRole("button", { name: "Forgot password?" }));
        expect(await screen.findByRole("status")).toHaveTextContent(/if an account exists/i);
    });

    it("sends already signed-in visitors straight to the dashboard", async () => {
        renderApp("/login");
        await waitFor(() => expect(location()).toBe("/dashboard"));
    });
});

describe("registration", () => {
    async function fill(user, { email = "new@example.com", password = "secret123", confirm = "secret123" } = {}) {
        if (email) await user.type(await screen.findByLabelText("Email address"), email);
        if (password) await user.type(screen.getByLabelText("Password"), password);
        if (confirm) await user.type(screen.getByLabelText("Confirm password"), confirm);
        await user.click(screen.getByRole("button", { name: "Register" }));
    }

    it("validates the form before calling Firebase", async () => {
        const user = userEvent.setup();
        renderApp("/register", { user: null });
        await fill(user, { email: "not-an-email", password: "123", confirm: "456" });

        expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
        expect(screen.getByText("Use at least 6 characters.")).toBeInTheDocument();
        expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();
        expect(firebaseAuthModule.createUserWithEmailAndPassword).not.toHaveBeenCalled();
    });

    it("creates the account and opens the dashboard", async () => {
        const user = userEvent.setup();
        renderApp("/register", { user: null });
        await fill(user);

        await waitFor(() => expect(location()).toBe("/dashboard"));
        expect(firebaseAuthModule.createUserWithEmailAndPassword).toHaveBeenCalledWith({}, "new@example.com", "secret123");
    });

    it("explains when the email is already registered", async () => {
        const user = userEvent.setup();
        renderApp("/register", { user: null });
        await fill(user, { email: "taken@example.com" });

        expect(await screen.findByRole("alert")).toHaveTextContent("An account with this email already exists.");
        expect(location()).toBe("/register");
    });
});

describe("logout", () => {
    it("returns to the login page", async () => {
        const user = userEvent.setup();
        renderApp("/dashboard");

        await user.click(await screen.findByRole("button", { name: "Log out" }));
        await waitFor(() => expect(location()).toBe("/login"));
        expect(authState.get()).toBeNull();
    });
});
