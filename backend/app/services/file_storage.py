"""Validation and storage of uploaded files on local disk.

Security properties:
* the on-disk name is a random UUID, never derived from user input;
* the extension and declared MIME type must both be on the allow-list;
* size is enforced while streaming, so oversized bodies are never fully kept;
* the file's leading bytes must match its claimed format;
* resolved paths are checked to stay inside the upload directory.
"""

import re
import shutil
import unicodedata
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.core.config import BACKEND_DIR, get_settings
from app.core.exceptions import (
    FileTooLargeError,
    InvalidFileError,
    UnsupportedFileTypeError,
)

ALLOWED_TYPES: dict[str, frozenset[str]] = {
    ".pdf": frozenset({"application/pdf"}),
    ".docx": frozenset(
        {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
    ),
    ".txt": frozenset({"text/plain"}),
}

_CHUNK_BYTES = 1024 * 1024
_MAX_DOCX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # zip-bomb guard
_MAX_FILENAME_LENGTH = 200


@dataclass(frozen=True)
class StoredFile:
    relative_path: str
    extension: str
    content_type: str
    size: int


def upload_root() -> Path:
    root = Path(get_settings().upload_dir)
    if not root.is_absolute():
        root = BACKEND_DIR / root
    return root.resolve()


def resolve_storage_path(relative_path: str) -> Path:
    """Map a stored relative path to an absolute one, refusing path traversal."""
    root = upload_root()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise InvalidFileError("Invalid storage path")
    return candidate


def sanitize_filename(filename: str | None) -> str:
    """Reduce a client-supplied name to a safe, display-only basename."""
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = unicodedata.normalize("NFC", name)
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    if len(name) > _MAX_FILENAME_LENGTH:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: _MAX_FILENAME_LENGTH - len(ext) - 1] + dot + ext) if dot else name[:_MAX_FILENAME_LENGTH]
    return name


def validate_declared_type(filename: str, content_type: str | None) -> tuple[str, str]:
    """Check extension and MIME type against the allow-list.

    Returns the lower-cased extension and normalised MIME type.
    """
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_TYPES:
        allowed = ", ".join(sorted(ALLOWED_TYPES))
        raise UnsupportedFileTypeError(f"Unsupported file type. Allowed: {allowed}")

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_TYPES[extension]:
        raise UnsupportedFileTypeError(
            f"The content type '{mime or 'unknown'}' does not match a {extension} file"
        )
    return extension, mime


def _verify_signature(path: Path, extension: str) -> None:
    with path.open("rb") as handle:
        head = handle.read(8192)

    if extension == ".pdf":
        if b"%PDF-" not in head[:1024]:
            raise InvalidFileError("The file is not a valid PDF")
    elif extension == ".docx":
        if not head.startswith(b"PK\x03\x04"):
            raise InvalidFileError("The file is not a valid DOCX document")
        try:
            with zipfile.ZipFile(path) as archive:
                names = set(archive.namelist())
                total = sum(info.file_size for info in archive.infolist())
        except zipfile.BadZipFile as exc:
            raise InvalidFileError("The file is not a valid DOCX document") from exc
        if "word/document.xml" not in names:
            raise InvalidFileError("The file is not a valid DOCX document")
        if total > _MAX_DOCX_UNCOMPRESSED_BYTES:
            raise InvalidFileError("The document expands to an unsafe size")
    elif extension == ".txt":
        if b"\x00" in head:
            raise InvalidFileError("The file is not a plain text file")


def save_upload(upload: UploadFile, business_id: int) -> StoredFile:
    """Validate and persist ``upload`` under the business's own directory."""
    original = sanitize_filename(upload.filename)
    if not original:
        raise InvalidFileError("A file name is required")
    extension, mime = validate_declared_type(original, upload.content_type)

    max_bytes = get_settings().max_upload_size_bytes
    relative = f"{business_id}/{uuid.uuid4().hex}{extension}"
    destination = resolve_storage_path(relative)
    destination.parent.mkdir(parents=True, exist_ok=True)

    size = 0
    try:
        with destination.open("wb") as out:
            while chunk := upload.file.read(_CHUNK_BYTES):
                size += len(chunk)
                if size > max_bytes:
                    limit_mb = get_settings().max_upload_size_mb
                    raise FileTooLargeError(f"File exceeds the {limit_mb} MB limit")
                out.write(chunk)
        if size == 0:
            raise InvalidFileError("The file is empty")
        _verify_signature(destination, extension)
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return StoredFile(relative_path=relative, extension=extension, content_type=mime, size=size)


def delete_file(relative_path: str) -> None:
    """Best-effort removal; a missing file is not an error."""
    try:
        resolve_storage_path(relative_path).unlink(missing_ok=True)
    except (InvalidFileError, OSError):
        pass


def delete_business_files(business_id: int) -> None:
    shutil.rmtree(upload_root() / str(business_id), ignore_errors=True)
