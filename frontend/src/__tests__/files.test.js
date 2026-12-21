import { describe, expect, it } from "vitest";
import { FILE_TYPES, extensionOf, validateFile, withCorrectType } from "../utils/files";

const file = (name, size = 100, type = "") => {
    const f = new File(["x"], name, { type });
    Object.defineProperty(f, "size", { value: size });
    return f;
};

describe("validateFile", () => {
    it.each(["a.pdf", "b.DOCX", "c.txt", "my.report.final.PDF"])("accepts %s", (name) => {
        expect(validateFile(file(name))).toBeNull();
    });

    it.each(["virus.exe", "photo.png", "notes", "archive.zip", "doc.doc", "page.html"])("rejects %s", (name) => {
        expect(validateFile(file(name))).toMatch(/not supported/);
    });

    it("rejects empty and oversized files", () => {
        expect(validateFile(file("a.txt", 0))).toMatch(/empty/);
        expect(validateFile(file("a.txt", 10 * 1024 * 1024 + 1))).toMatch(/larger than 10 MB/);
        expect(validateFile(file("a.txt", 10 * 1024 * 1024))).toBeNull();
        expect(validateFile(file("a.txt", 3 * 1024 * 1024), 2)).toMatch(/larger than 2 MB/);
    });
});

describe("withCorrectType", () => {
    it("fixes an empty or generic MIME type from the extension", () => {
        expect(withCorrectType(file("a.docx", 10, "")).type).toBe(FILE_TYPES[".docx"]);
        expect(withCorrectType(file("a.txt", 10, "application/octet-stream")).type).toBe("text/plain");
        expect(withCorrectType(file("A.PDF", 10, "")).type).toBe("application/pdf");
    });

    it("keeps the same file object when the type is already right, and the name always", () => {
        const good = file("a.pdf", 10, "application/pdf");
        expect(withCorrectType(good)).toBe(good);
        expect(withCorrectType(file("report.docx", 10, "")).name).toBe("report.docx");
    });
});

it("extensionOf", () => {
    expect(extensionOf("a.b.PDF")).toBe(".pdf");
    expect(extensionOf("noext")).toBe("");
});
