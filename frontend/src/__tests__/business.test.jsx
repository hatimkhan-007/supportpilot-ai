import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const location = () => screen.getByTestId("location").textContent;
const apiError = (status, detail) => ({ response: { status, data: { detail } } });

const OVERVIEW = {
    conversations: { total: 12 },
    ai: { resolution_rate: 0.75, resolved_by_ai: 9, conversations: 12, answer_rate: 0.8 },
    response_times: { ai_avg_ms: 1250 },
};

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
});

describe("dashboard", () => {
    it("lists every business with the user's role and role-appropriate links", async () => {
        api.listWorkspaces.mockResolvedValue([
            workspace(),
            workspace({ business_id: 2, name: "Beta Shop", role: "agent", slug: "beta-shop-1" }),
        ]);
        renderApp("/dashboard");

        const list = await screen.findByRole("list", { name: "Businesses" });
        expect(within(list).getByText("Acme Support")).toBeInTheDocument();
        expect(within(list).getByText("Beta Shop")).toBeInTheDocument();
        expect(within(list).getByText("owner")).toBeInTheDocument();
        expect(within(list).getByText("agent")).toBeInTheDocument();
        expect(screen.getByRole("link", { name: "Open Acme Support" })).toHaveAttribute("href", "/b/1");
        expect(screen.getByRole("link", { name: "Open Beta Shop" })).toHaveAttribute("href", "/b/2/inbox");
    });

    it("shows an empty state with next steps when there are no businesses", async () => {
        api.listWorkspaces.mockResolvedValue([]);
        renderApp("/dashboard");
        expect(await screen.findByText("No businesses yet")).toBeInTheDocument();
        expect(screen.getByRole("link", { name: "Create your first business" })).toHaveAttribute("href", "/businesses/new");
        expect(screen.getByRole("link", { name: "I have an invitation" })).toHaveAttribute("href", "/accept-invite");
    });

    it("shows an error and recovers when retried", async () => {
        const user = userEvent.setup();
        api.listWorkspaces.mockRejectedValueOnce({ message: "Network Error", request: {} });
        renderApp("/dashboard");

        expect((await screen.findAllByRole("alert"))[0]).toHaveTextContent(/cannot reach the server/i);
        await user.click(screen.getAllByRole("button", { name: "Try again" })[0]);
        expect(await screen.findByRole("list", { name: "Businesses" })).toBeInTheDocument();
    });
});

describe("creating a business", () => {
    it("validates the name before calling the API", async () => {
        const user = userEvent.setup();
        renderApp("/businesses/new");
        await user.type(await screen.findByLabelText("Business name"), " a ");
        await user.click(screen.getByRole("button", { name: "Create business" }));

        expect(await screen.findByText("Business name must be at least 2 characters.")).toBeInTheDocument();
        expect(api.createBusiness).not.toHaveBeenCalled();
    });

    it("creates the business with trimmed values and opens it", async () => {
        const user = userEvent.setup();
        api.createBusiness.mockResolvedValue({ id: 7, name: "New Cafe" });
        api.listWorkspaces.mockResolvedValue([workspace({ business_id: 7, name: "New Cafe" })]);
        api.listKnowledgeBases.mockResolvedValue([]);
        api.getOverview.mockResolvedValue(OVERVIEW);
        renderApp("/businesses/new");

        await user.type(await screen.findByLabelText("Business name"), "  New Cafe  ");
        await user.click(screen.getByRole("button", { name: "Create business" }));

        await waitFor(() => expect(location()).toBe("/b/7"));
        expect(api.createBusiness).toHaveBeenCalledWith({ name: "New Cafe", description: null });
    });

    it("shows the server's error and keeps the form", async () => {
        const user = userEvent.setup();
        api.createBusiness.mockRejectedValue(apiError(422, "name: String should have at least 2 characters"));
        renderApp("/businesses/new");

        await user.type(await screen.findByLabelText("Business name"), "Valid Name");
        await user.click(screen.getByRole("button", { name: "Create business" }));

        expect(await screen.findByRole("alert")).toHaveTextContent("String should have at least 2 characters");
        expect(location()).toBe("/businesses/new");
        expect(screen.getByLabelText("Business name")).toHaveValue("Valid Name");
    });

    it("prevents double submission while saving", async () => {
        const user = userEvent.setup();
        let finish;
        api.createBusiness.mockReturnValue(new Promise((resolve) => (finish = resolve)));
        renderApp("/businesses/new");

        await user.type(await screen.findByLabelText("Business name"), "Slow Shop");
        await user.click(screen.getByRole("button", { name: "Create business" }));
        const busy = await screen.findByRole("button", { name: /Creating/ });
        expect(busy).toBeDisabled();
        await user.click(busy);
        expect(api.createBusiness).toHaveBeenCalledTimes(1);
        finish({ id: 9 });
    });
});

describe("business settings", () => {
    const details = { id: 1, name: "Acme Support", slug: "acme-support-abc123", description: "We sell anvils", is_active: true };

    it("shows current details and the customer chat link", async () => {
        api.getBusiness.mockResolvedValue(details);
        renderApp("/b/1/settings");

        expect(await screen.findByLabelText("Business name")).toHaveValue("Acme Support");
        expect(screen.getByLabelText("Description")).toHaveValue("We sell anvils");
        expect(screen.getByText(/\/chat\/acme-support-abc123$/)).toBeInTheDocument();
    });

    it("saves changes with trimmed values and refreshes the workspace list", async () => {
        const user = userEvent.setup();
        api.getBusiness.mockResolvedValue(details);
        api.updateBusiness.mockResolvedValue({});
        renderApp("/b/1/settings");

        const name = await screen.findByLabelText("Business name");
        await user.clear(name);
        await user.type(name, "  Acme Renamed ");
        await user.click(screen.getByLabelText("Accept customer chats"));
        const before = api.listWorkspaces.mock.calls.length;
        await user.click(screen.getByRole("button", { name: "Save changes" }));

        expect(await screen.findByText("Settings saved.")).toBeInTheDocument();
        expect(api.updateBusiness).toHaveBeenCalledWith(1, { name: "Acme Renamed", description: "We sell anvils", is_active: false });
        expect(api.listWorkspaces.mock.calls.length).toBeGreaterThan(before);
    });

    it("rejects an invalid name without calling the API", async () => {
        const user = userEvent.setup();
        api.getBusiness.mockResolvedValue(details);
        renderApp("/b/1/settings");

        const name = await screen.findByLabelText("Business name");
        await user.clear(name);
        await user.click(screen.getByRole("button", { name: "Save changes" }));
        expect(await screen.findByText("Business name must be at least 2 characters.")).toBeInTheDocument();
        expect(api.updateBusiness).not.toHaveBeenCalled();
    });

    it("needs confirmation before deleting, and cancelling deletes nothing", async () => {
        const user = userEvent.setup();
        api.getBusiness.mockResolvedValue(details);
        renderApp("/b/1/settings");

        await user.click(await screen.findByRole("button", { name: "Delete business" }));
        expect(api.deleteBusiness).not.toHaveBeenCalled();
        await user.click(screen.getByRole("button", { name: "Cancel" }));
        expect(screen.getByRole("button", { name: "Delete business" })).toBeInTheDocument();
        expect(api.deleteBusiness).not.toHaveBeenCalled();
    });

    it("deletes the business after confirmation and returns to the dashboard", async () => {
        const user = userEvent.setup();
        api.getBusiness.mockResolvedValue(details);
        api.deleteBusiness.mockResolvedValue(undefined);
        renderApp("/b/1/settings");

        await user.click(await screen.findByRole("button", { name: "Delete business" }));
        api.listWorkspaces.mockResolvedValue([]);
        await user.click(screen.getByRole("button", { name: "Yes, delete everything" }));

        await waitFor(() => expect(location()).toBe("/dashboard"));
        expect(api.deleteBusiness).toHaveBeenCalledWith(1);
        expect(await screen.findByText("No businesses yet")).toBeInTheDocument();
    });

    it("reports a failed deletion and stays on the page", async () => {
        const user = userEvent.setup();
        api.getBusiness.mockResolvedValue(details);
        api.deleteBusiness.mockRejectedValue(apiError(503, "The vector store is unavailable"));
        renderApp("/b/1/settings");

        await user.click(await screen.findByRole("button", { name: "Delete business" }));
        await user.click(screen.getByRole("button", { name: "Yes, delete everything" }));
        expect(await screen.findByRole("alert")).toHaveTextContent("The vector store is unavailable");
        expect(location()).toBe("/b/1/settings");
    });
});

describe("business overview and access", () => {
    it("shows real figures and setup progress", async () => {
        api.listKnowledgeBases.mockResolvedValue([{ id: 1, title: "FAQ", document_count: 3 }]);
        api.getOverview.mockResolvedValue(OVERVIEW);
        renderApp("/b/1");

        expect(await screen.findByRole("heading", { name: "Acme Support" })).toBeInTheDocument();
        expect(screen.getByText("75%")).toBeInTheDocument();
        expect(screen.getByText("9 of 12")).toBeInTheDocument();
        expect(screen.getByText("1.3 s")).toBeInTheDocument();
        expect(screen.getByText("Create a knowledge base", { exact: false }).closest("li")).toHaveTextContent("(done)");
        expect(screen.getByText("Upload your documents").closest("li")).toHaveTextContent("(done)");
    });

    it("marks setup steps as to-do for a brand new business", async () => {
        api.listKnowledgeBases.mockResolvedValue([]);
        api.getOverview.mockResolvedValue({ ...OVERVIEW, ai: { ...OVERVIEW.ai, resolution_rate: null, answer_rate: null } });
        renderApp("/b/1");
        expect(await screen.findByText("Upload your documents")).toBeInTheDocument();
        expect(screen.getByText("Upload your documents").closest("li")).toHaveTextContent("(to do)");
        expect(screen.getAllByText("—").length).toBeGreaterThan(0);
    });

    it("sends support agents to the inbox instead of owner pages", async () => {
        api.listWorkspaces.mockResolvedValue([workspace({ role: "agent" })]);
        renderApp("/b/1/settings");
        await waitFor(() => expect(location()).toBe("/b/1/inbox"));
        expect(api.getBusiness).not.toHaveBeenCalled();
    });

    it("explains when a business does not exist or is not accessible", async () => {
        renderApp("/b/999");
        expect(await screen.findByText("Business not found")).toBeInTheDocument();
        expect(screen.getByRole("link", { name: "Back to your businesses" })).toHaveAttribute("href", "/dashboard");
    });
});
