import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const apiError = (status, detail) => ({ response: { status, data: { detail } } });
const member = (o = {}) => ({ id: 1, label: "Agnes", role: "agent", status: "active", user_id: "u1", email: "agnes@example.com", full_name: null, invite_expires_at: null, joined_at: "2026-11-20T10:00:00Z", created_at: "2026-11-19T10:00:00Z", ...o });

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
    api.listTeam.mockResolvedValue([]);
});

describe("team management", () => {
    it("lists active members and pending invitations", async () => {
        api.listTeam.mockResolvedValue([member(), member({ id: 2, label: "Bob", status: "pending", email: null, joined_at: null, invite_expires_at: "2026-12-04T10:00:00Z" })]);
        renderApp("/b/1/team");
        expect(await screen.findByText("Agnes")).toBeInTheDocument();
        expect(screen.getByText(/agnes@example\.com/)).toBeInTheDocument();
        expect(screen.getByText("Active")).toBeInTheDocument();
        expect(screen.getByText("Invited")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Remove" })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Revoke" })).toBeInTheDocument();
    });

    it("shows an empty state", async () => {
        renderApp("/b/1/team");
        expect(await screen.findByText("No team members yet")).toBeInTheDocument();
    });

    it("requires a label before creating an invitation", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/team");
        await user.click(await screen.findByRole("button", { name: "Create invitation" }));
        expect(await screen.findByText(/Enter a name or email/)).toBeInTheDocument();
        expect(api.createInvite).not.toHaveBeenCalled();
    });

    it("creates an invitation and shows the one-time link", async () => {
        const user = userEvent.setup();
        api.createInvite.mockResolvedValue({ id: 3, label: "Carol", invite_token: "tok_secret-123", expires_at: "2026-12-04T10:00:00Z" });
        renderApp("/b/1/team");

        await user.type(await screen.findByLabelText("Who are you inviting?"), "  Carol ");
        await user.click(screen.getByRole("button", { name: "Create invitation" }));

        expect(await screen.findByText(/Invitation created for Carol/)).toBeInTheDocument();
        expect(screen.getByText(/\/accept-invite#token=tok_secret-123$/)).toBeInTheDocument(); // fragment: never sent to a server
        expect(api.createInvite).toHaveBeenCalledWith(1, "Carol");
        expect(screen.getByLabelText("Who are you inviting?")).toHaveValue("");
        await waitFor(() => expect(api.listTeam).toHaveBeenCalledTimes(2)); // list refreshed
    });

    it("shows the server's reason when an invitation is refused", async () => {
        const user = userEvent.setup();
        api.createInvite.mockRejectedValue(apiError(409, "The team member limit for this business has been reached"));
        renderApp("/b/1/team");
        await user.type(await screen.findByLabelText("Who are you inviting?"), "Dan");
        await user.click(screen.getByRole("button", { name: "Create invitation" }));
        expect(await screen.findByRole("alert")).toHaveTextContent("team member limit");
    });

    it("removes a member only after confirmation", async () => {
        const user = userEvent.setup();
        api.listTeam.mockResolvedValue([member()]);
        api.removeTeamMember.mockResolvedValue(undefined);
        renderApp("/b/1/team");

        await user.click(await screen.findByRole("button", { name: "Remove" }));
        expect(api.removeTeamMember).not.toHaveBeenCalled();
        await user.click(screen.getByRole("button", { name: "Remove member" }));
        await waitFor(() => expect(api.removeTeamMember).toHaveBeenCalledWith(1, 1));
    });
});

describe("accepting an invitation", () => {
    it("prefills the code from the link and joins the team", async () => {
        const user = userEvent.setup();
        api.acceptInvite.mockResolvedValue({ business_id: 5, name: "Other Co", slug: "x", role: "agent", is_active: true });
        api.listWorkspaces.mockResolvedValue([workspace({ business_id: 5, name: "Other Co", role: "agent" })]);
        api.listConversations.mockResolvedValue({ items: [], total: 0, limit: 20, offset: 0 });
        api.conversationCounts.mockResolvedValue({ open: 0, pending: 0, resolved: 0, total: 0, human_handled: 0 });
        renderApp("/accept-invite?token=abcdefghijklmnopqrstuvwxyz0123456789");

        expect(await screen.findByLabelText("Invitation code")).toHaveValue("abcdefghijklmnopqrstuvwxyz0123456789");
        await user.click(screen.getByRole("button", { name: "Join team" }));
        await waitFor(() => expect(screen.getByTestId("location").textContent).toBe("/b/5/inbox"));
        expect(api.acceptInvite).toHaveBeenCalledWith("abcdefghijklmnopqrstuvwxyz0123456789");
    });

    it("reads the code from the URL fragment and removes it from the address bar", async () => {
        renderApp("/accept-invite#token=abcdefghijklmnopqrstuvwxyz0123456789");
        expect(await screen.findByLabelText("Invitation code")).toHaveValue("abcdefghijklmnopqrstuvwxyz0123456789");
        await waitFor(() => expect(screen.getByTestId("location").textContent).toBe("/accept-invite")); // secret no longer in the URL
        expect(screen.getByLabelText("Invitation code")).toHaveValue("abcdefghijklmnopqrstuvwxyz0123456789"); // but still in the form
    });

    it("rejects an obviously incomplete code without calling the API", async () => {
        const user = userEvent.setup();
        renderApp("/accept-invite");
        await user.type(await screen.findByLabelText("Invitation code"), "short");
        await user.click(screen.getByRole("button", { name: "Join team" }));
        expect(await screen.findByRole("alert")).toHaveTextContent(/full invitation code/);
        expect(api.acceptInvite).not.toHaveBeenCalled();
    });

    it("shows the server's message for an invalid or expired invitation", async () => {
        const user = userEvent.setup();
        api.acceptInvite.mockRejectedValue(apiError(400, "This invitation is invalid or has expired"));
        renderApp("/accept-invite?token=abcdefghijklmnopqrstuvwxyz0123456789");
        await user.click(await screen.findByRole("button", { name: "Join team" }));
        expect(await screen.findByRole("alert")).toHaveTextContent("invalid or has expired");
    });
});
