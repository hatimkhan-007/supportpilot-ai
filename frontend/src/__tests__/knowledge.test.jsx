import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../services/endpoints";
import { resetFirebaseMock } from "../test/firebaseMock";
import { renderApp, workspace } from "../test/render";

vi.mock("firebase/auth", async () => (await import("../test/firebaseMock")).firebaseAuthModule);
vi.mock("../config/firebase", () => ({ auth: {} }));
vi.mock("../services/endpoints");

const apiError = (status, detail) => ({ response: { status, data: { detail } } });
const doc = (overrides = {}) => ({
    id: 1, original_filename: "refunds.txt", file_size: 2048, status: "ready", chunk_count: 3,
    error_message: null, created_at: "2026-11-27T10:00:00Z", ...overrides,
});
const KB = { id: 5, title: "Policies", description: "All our policies", document_count: 1 };

beforeEach(() => {
    resetFirebaseMock();
    vi.resetAllMocks();
    api.listWorkspaces.mockResolvedValue([workspace()]);
});

describe("knowledge base list", () => {
    it("lists knowledge bases with document counts", async () => {
        api.listKnowledgeBases.mockResolvedValue([KB, { ...KB, id: 6, title: "Pricing", document_count: 0 }]);
        renderApp("/b/1/knowledge");
        const list = await screen.findByRole("list", { name: "Knowledge bases" });
        expect(within(list).getByRole("link", { name: "Policies" })).toHaveAttribute("href", "/b/1/knowledge/5");
        expect(within(list).getByText("1 document")).toBeInTheDocument();
        expect(within(list).getByText("0 documents")).toBeInTheDocument();
    });

    it("shows an empty state", async () => {
        api.listKnowledgeBases.mockResolvedValue([]);
        renderApp("/b/1/knowledge");
        expect(await screen.findByText("No knowledge bases yet")).toBeInTheDocument();
    });

    it("validates and creates a knowledge base, then refreshes the list", async () => {
        const user = userEvent.setup();
        api.listKnowledgeBases.mockResolvedValue([]);
        api.createKnowledgeBase.mockResolvedValue({ id: 9 });
        renderApp("/b/1/knowledge");

        await user.click(await screen.findByRole("button", { name: "Create knowledge base" }));
        expect(await screen.findByText("Title must be at least 2 characters.")).toBeInTheDocument();
        expect(api.createKnowledgeBase).not.toHaveBeenCalled();

        await user.type(screen.getByLabelText("Title"), "  Shipping  ");
        await user.click(screen.getByRole("button", { name: "Create knowledge base" }));
        await waitFor(() => expect(api.createKnowledgeBase).toHaveBeenCalledWith(1, { title: "Shipping", description: null }));
        await waitFor(() => expect(api.listKnowledgeBases).toHaveBeenCalledTimes(2));
    });

    it("deletes only after confirmation", async () => {
        const user = userEvent.setup();
        api.listKnowledgeBases.mockResolvedValue([KB]);
        api.deleteKnowledgeBase.mockResolvedValue(undefined);
        renderApp("/b/1/knowledge");

        await user.click(await screen.findByRole("button", { name: "Delete" }));
        expect(api.deleteKnowledgeBase).not.toHaveBeenCalled();
        await user.click(screen.getByRole("button", { name: "Delete knowledge base" }));
        await waitFor(() => expect(api.deleteKnowledgeBase).toHaveBeenCalledWith(1, 5));
    });
});

describe("documents and upload", () => {
    beforeEach(() => {
        api.getKnowledgeBase.mockResolvedValue(KB);
        api.listDocuments.mockResolvedValue([doc()]);
    });

    const upload = (files) => userEvent.upload(document.getElementById("document-input"), files);
    const named = (name, type = "text/plain", content = "hello") => new File([content], name, { type });

    it("shows each document with its status, size and chunk count", async () => {
        api.listDocuments.mockResolvedValue([doc(), doc({ id: 2, original_filename: "scan.pdf", status: "failed", chunk_count: 0, error_message: "No text could be extracted." })]);
        renderApp("/b/1/knowledge/5");

        expect(await screen.findByText("refunds.txt")).toBeInTheDocument();
        expect(screen.getByText(/2\.0 KB · 3 chunks/)).toBeInTheDocument();
        expect(screen.getByText("ready")).toBeInTheDocument();
        expect(screen.getByText("failed")).toBeInTheDocument();
        expect(screen.getByRole("alert")).toHaveTextContent("No text could be extracted.");
    });

    it("uploads a valid file and refreshes the list", async () => {
        api.uploadDocument.mockResolvedValue(doc({ id: 3, original_filename: "faq.txt" }));
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        await upload(named("faq.txt"));
        expect(await screen.findByText(/Uploaded and processed: faq\.txt/)).toBeInTheDocument();
        expect(api.uploadDocument).toHaveBeenCalledTimes(1);
        const [business, kb, sent] = api.uploadDocument.mock.calls[0];
        expect([business, kb, sent.name]).toEqual([1, "5", "faq.txt"]);
        await waitFor(() => expect(api.listDocuments).toHaveBeenCalledTimes(2));
    });

    it("blocks unsupported and empty files without calling the API, even if the file picker is bypassed", async () => {
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        // `applyAccept: false` simulates "All files" in the picker, which skips the accept filter.
        const user = userEvent.setup({ applyAccept: false });
        await user.upload(document.getElementById("document-input"), [
            named("virus.exe", "application/octet-stream"),
            new File([], "empty.txt", { type: "text/plain" }),
        ]);
        expect(await screen.findByText(/virus\.exe.*not supported/)).toBeInTheDocument();
        expect(screen.getByText(/empty\.txt.*is empty/)).toBeInTheDocument();
        expect(api.uploadDocument).not.toHaveBeenCalled();
    });

    it("accepts files dropped onto the drop zone", async () => {
        api.uploadDocument.mockResolvedValue(doc({ id: 8, original_filename: "dropped.txt" }));
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        const zone = screen.getByText("Drag files here, or").closest(".dropzone");
        fireEvent.dragOver(zone);
        expect(zone).toHaveClass("active");
        fireEvent.drop(zone, { dataTransfer: { files: [named("dropped.txt")] } });

        expect(await screen.findByText(/Uploaded and processed: dropped\.txt/)).toBeInTheDocument();
        expect(zone).not.toHaveClass("active");
    });

    it("sends the correct MIME type even when the browser reports none", async () => {
        api.uploadDocument.mockResolvedValue(doc());
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        await upload(named("policy.docx", "", "docx bytes"));
        await waitFor(() => expect(api.uploadDocument).toHaveBeenCalled());
        expect(api.uploadDocument.mock.calls[0][2].type).toBe("application/vnd.openxmlformats-officedocument.wordprocessingml.document");
    });

    it("reports a server rejection per file and still uploads the others", async () => {
        api.uploadDocument
            .mockRejectedValueOnce(apiError(413, "File exceeds the 10 MB limit"))
            .mockResolvedValueOnce(doc({ id: 4, original_filename: "ok.txt" }));
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        await upload([named("big.txt"), named("ok.txt")]);
        expect(await screen.findByText(/big\.txt.*File exceeds the 10 MB limit/)).toBeInTheDocument();
        expect(await screen.findByText(/Uploaded and processed: ok\.txt/)).toBeInTheDocument();
        expect(api.uploadDocument).toHaveBeenCalledTimes(2);
    });

    it("tells the user when a file uploaded but could not be processed", async () => {
        api.uploadDocument.mockResolvedValue(doc({ status: "failed", error_message: "The AI embedding service is not configured." }));
        renderApp("/b/1/knowledge/5");
        await screen.findByText("refunds.txt");

        await upload(named("a.txt"));
        expect(await screen.findByText(/uploaded but could not be processed: The AI embedding service is not configured/)).toBeInTheDocument();
        expect(screen.queryByText(/Uploaded and processed/)).not.toBeInTheDocument();
    });

    it("retries a failed document", async () => {
        const user = userEvent.setup();
        api.listDocuments.mockResolvedValue([doc({ status: "failed", error_message: "boom", chunk_count: 0 })]);
        api.reprocessDocument.mockResolvedValue(doc());
        renderApp("/b/1/knowledge/5");

        await user.click(await screen.findByRole("button", { name: "Retry processing" }));
        await waitFor(() => expect(api.reprocessDocument).toHaveBeenCalledWith(1, "5", 1));
    });

    it("deletes a document only after confirmation", async () => {
        const user = userEvent.setup();
        api.deleteDocument.mockResolvedValue(undefined);
        renderApp("/b/1/knowledge/5");

        await user.click(await screen.findByRole("button", { name: "Delete" }));
        expect(api.deleteDocument).not.toHaveBeenCalled();
        await user.click(screen.getByRole("button", { name: "Delete document" }));
        await waitFor(() => expect(api.deleteDocument).toHaveBeenCalledWith(1, "5", 1));
    });

    it("previews the extracted text of a ready document", async () => {
        const user = userEvent.setup();
        api.listChunks.mockResolvedValue([{ id: 1, chunk_index: 0, content: "Refunds are accepted within 30 days." }]);
        renderApp("/b/1/knowledge/5");

        await user.click(await screen.findByRole("button", { name: "Preview extracted text" }));
        expect(await screen.findByText("Refunds are accepted within 30 days.")).toBeInTheDocument();
        expect(api.listChunks).toHaveBeenCalledWith(1, "5", 1, { limit: 5 });
    });

    it("shows a clear message for an unknown knowledge base", async () => {
        api.getKnowledgeBase.mockRejectedValue(apiError(404, "Knowledge base not found"));
        renderApp("/b/1/knowledge/999");
        expect(await screen.findByText("Knowledge base not found")).toBeInTheDocument();
    });
});
