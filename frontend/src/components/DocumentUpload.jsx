import { useRef, useState } from "react";
import { uploadDocument } from "../services/endpoints";
import { getErrorMessage } from "../services/errors";
import { ACCEPT, MAX_UPLOAD_MB, validateFile, withCorrectType } from "../utils/files";
import { Button } from "./ui/Button";
import { Notice } from "./ui/Feedback";

/** Drag-and-drop / file-picker upload that reports each file's outcome. */
export default function DocumentUpload({ businessId, knowledgeBaseId, onUploaded }) {
    const input = useRef(null);
    const [dragging, setDragging] = useState(false);
    const [busy, setBusy] = useState(false);
    const [progress, setProgress] = useState(0);
    const [errors, setErrors] = useState([]);
    const [done, setDone] = useState([]);

    async function handleFiles(fileList) {
        const files = Array.from(fileList);
        if (files.length === 0) return;
        setErrors([]);
        setDone([]);

        const problems = [];
        const successes = [];
        setBusy(true);
        for (const file of files) {
            const invalid = validateFile(file);
            if (invalid) {
                problems.push(invalid);
                continue;
            }
            setProgress(0);
            try {
                const document = await uploadDocument(businessId, knowledgeBaseId, withCorrectType(file), setProgress);
                if (document.status === "failed") {
                    problems.push(`“${file.name}” was uploaded but could not be processed: ${document.error_message}`);
                } else {
                    successes.push(file.name);
                }
            } catch (error) {
                problems.push(`“${file.name}”: ${getErrorMessage(error)}`);
            }
        }
        setBusy(false);
        setErrors(problems);
        setDone(successes);
        if (input.current) input.current.value = "";
        onUploaded?.();
    }

    return (
        <div className="stack-sm">
            <div
                className={`dropzone ${dragging ? "active" : ""}`}
                onDragOver={(e) => {
                    e.preventDefault();
                    setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                    e.preventDefault();
                    setDragging(false);
                    handleFiles(e.dataTransfer.files);
                }}
            >
                <p>Drag files here, or</p>
                <input
                    ref={input}
                    id="document-input"
                    className="sr-only"
                    type="file"
                    accept={ACCEPT}
                    multiple
                    onChange={(e) => handleFiles(e.target.files)}
                />
                <Button variant="secondary" loading={busy} loadingText={`Uploading… ${progress}%`} onClick={() => input.current?.click()}>
                    Choose files
                </Button>
                <p className="muted small" style={{ marginTop: 8 }}>PDF, DOCX or TXT · up to {MAX_UPLOAD_MB} MB each</p>
                {busy && (
                    <div className="progress" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100} style={{ marginTop: 10 }}>
                        <div style={{ width: `${progress}%` }} />
                    </div>
                )}
            </div>
            {errors.map((message) => (
                <Notice key={message} tone="error">{message}</Notice>
            ))}
            {done.length > 0 && <Notice tone="success">Uploaded and processed: {done.join(", ")}</Notice>}
        </div>
    );
}
