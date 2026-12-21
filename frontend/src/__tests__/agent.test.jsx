import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const AGENT = { business_id: 1, agent_name: "Support Assistant", greeting: "Hi!", instructions: null, fallback_message: "I don't know." };

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
    api.getAgent.mockResolvedValue(AGENT);
});

describe("agent configuration", () => {
    it("loads the current configuration", async () => {
        renderApp("/b/1/agent");
        expect(await screen.findByLabelText("Agent name")).toHaveValue("Support Assistant");
        expect(screen.getByLabelText("Greeting")).toHaveValue("Hi!");
        expect(screen.getByLabelText("When the agent doesn't know")).toHaveValue("I don't know.");
    });

    it("saves trimmed values and sends empty guidance as null", async () => {
        const user = userEvent.setup();
        api.updateAgent.mockResolvedValue(AGENT);
        renderApp("/b/1/agent");

        const name = await screen.findByLabelText("Agent name");
        await user.clear(name);
        await user.type(name, "  Aria ");
        await user.click(screen.getByRole("button", { name: "Save agent" }));

        expect(await screen.findByText("Agent settings saved.")).toBeInTheDocument();
        expect(api.updateAgent).toHaveBeenCalledWith(1, { agent_name: "Aria", greeting: "Hi!", instructions: null, fallback_message: "I don't know." });
    });

    it("requires a name, greeting and fallback message", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/agent");
        await user.clear(await screen.findByLabelText("Agent name"));
        await user.clear(screen.getByLabelText("When the agent doesn't know"));
        await user.click(screen.getByRole("button", { name: "Save agent" }));

        expect(await screen.findByText("Give your agent a name.")).toBeInTheDocument();
        expect(screen.getByText(/Say what the agent should reply/)).toBeInTheDocument();
        expect(api.updateAgent).not.toHaveBeenCalled();
    });
});

describe("answer preview", () => {
    const ask = async (user, text = "What is your refund policy?") => {
        await user.type(await screen.findByLabelText("Ask a question as a customer would"), text);
        await user.click(screen.getByRole("button", { name: "Ask" }));
    };

    it("shows a grounded answer with its sources", async () => {
        const user = userEvent.setup();
        api.previewAgent.mockResolvedValue({
            answer: "Refunds are accepted within 30 days [1].",
            grounded: true,
            sources: [{ ref: 1, document_id: 4, filename: "refunds.txt", chunk_index: 0, snippet: "Our refund policy: 30 days.", score: 0.82 }],
        });
        renderApp("/b/1/agent");
        await ask(user);

        expect(await screen.findByText("Refunds are accepted within 30 days [1].")).toBeInTheDocument();
        expect(screen.getByText("Grounded in your documents")).toBeInTheDocument();
        expect(screen.getByText(/refunds\.txt/)).toBeInTheDocument();
        expect(screen.getByText(/match 82%/)).toBeInTheDocument();
        expect(api.previewAgent).toHaveBeenCalledWith(1, "What is your refund policy?");
    });

    it("clearly marks an answer that is not in the documents", async () => {
        const user = userEvent.setup();
        api.previewAgent.mockResolvedValue({ answer: "I don't know.", grounded: false, sources: [] });
        renderApp("/b/1/agent");
        await ask(user, "Do you sell zebras?");

        expect(await screen.findByText("Not in your documents")).toBeInTheDocument();
        expect(screen.getByText(/Add a document covering this topic/)).toBeInTheDocument();
    });

    it("explains when the AI service is not configured", async () => {
        const user = userEvent.setup();
        api.previewAgent.mockRejectedValue({ response: { status: 503, data: { detail: "The AI language model is not configured. Please contact the administrator." } } });
        renderApp("/b/1/agent");
        await ask(user);
        expect(await screen.findByRole("alert")).toHaveTextContent("The AI language model is not configured");
    });

    it("does nothing for a blank question", async () => {
        const user = userEvent.setup();
        renderApp("/b/1/agent");
        await user.type(await screen.findByLabelText("Ask a question as a customer would"), "   ");
        await user.click(screen.getByRole("button", { name: "Ask" }));
        await waitFor(() => expect(api.previewAgent).not.toHaveBeenCalled());
    });
});
