export const MAX_UPLOAD_MB = 10;

export const FILE_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
};

export const ACCEPT = Object.keys(FILE_TYPES).join(",");

export function extensionOf(name) {
    const dot = name.lastIndexOf(".");
    return dot === -1 ? "" : name.slice(dot).toLowerCase();
}

/** Returns an error message, or null when the file may be uploaded. */
export function validateFile(file, maxMb = MAX_UPLOAD_MB) {
    if (!(extensionOf(file.name) in FILE_TYPES)) {
        return `“${file.name}” is not supported. Upload a PDF, DOCX or TXT file.`;
    }
    if (file.size === 0) return `“${file.name}” is empty.`;
    if (file.size > maxMb * 1024 * 1024) return `“${file.name}” is larger than ${maxMb} MB.`;
    return null;
}

/**
 * Browsers often report an empty or generic MIME type for DOCX/TXT files.
 * The server checks the type against the extension, so set the right one.
 */
export function withCorrectType(file) {
    const expected = FILE_TYPES[extensionOf(file.name)];
    if (!expected || file.type === expected) return file;
    return new File([file], file.name, { type: expected, lastModified: file.lastModified });
}
