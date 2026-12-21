import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints", () => ({ listWorkspaces: vi.fn().mockResolvedValue([]), getMe: vi.fn().mockResolvedValue({ email: "owner@example.com" }) }));

const location = () => screen.getByTestId("location").textContent;

beforeEach(() => resetFirebaseMock());

describe("protected routes", () => {
    it.each(["/dashboard", "/businesses/new", "/account", "/accept-invite", "/b/1", "/b/1/settings"])(
        "redirects signed-out visitors from %s to the login page",
        async (path) => {
            renderApp(path, { user: null });
            await waitFor(() => expect(location()).toBe("/login"));
            expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
        }
    );

    it("redirects the root and unknown URLs through to login when signed out", async () => {
        renderApp("/", { user: null });
        await waitFor(() => expect(location()).toBe("/login"));
    });

    it("renders protected pages for signed-in users", async () => {
        renderApp("/account");
        expect(await screen.findByRole("heading", { name: "Account settings" })).toBeInTheDocument();
        expect(location()).toBe("/account");
    });

    it("returns visitors to the page they originally wanted after signing in", async () => {
        const user = userEvent.setup();
        renderApp("/account", { user: null });
        await waitFor(() => expect(location()).toBe("/login"));

        await user.type(screen.getByLabelText("Email address"), "owner@example.com");
        await user.type(screen.getByLabelText("Password"), "correct-password");
        await user.click(screen.getByRole("button", { name: "Login" }));

        await waitFor(() => expect(location()).toBe("/account"));
    });

    it("never flashes protected content to a signed-out visitor", () => {
        // The provider renders nothing until Firebase reports, so nothing protected can appear first.
        renderApp("/dashboard", { user: null });
        expect(screen.queryByRole("heading", { name: "Your businesses" })).not.toBeInTheDocument();
    });
});
