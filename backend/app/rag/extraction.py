"""Extract raw text from uploaded PDF, DOCX and TXT files."""

from pathlib import Path

from docx import Document as load_docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.exceptions import ExtractionError

MAX_PDF_PAGES = 1000


def _extract_pdf(path: Path) -> str:
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("The PDF is password protected")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ExtractionError(f"The PDF has more than {MAX_PDF_PAGES} pages")
        pages = [page.extract_text() or "" for page in reader.pages]
    except ExtractionError:
        raise
    except (PyPdfError, ValueError, KeyError, OSError) as exc:
        raise ExtractionError("The PDF could not be read") from exc
    return "\x0c".join(pages)  # form feed marks page breaks for the cleaner


def _extract_docx(path: Path) -> str:
    try:
        document = load_docx(str(path))
    except Exception as exc:  # python-docx raises several unrelated types
        raise ExtractionError("The DOCX file could not be read") from exc

    blocks: list[str] = []
    # Walk the body in document order so tables stay next to surrounding text.
    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            blocks.append(Paragraph(child, document).text)
        elif child.tag.endswith("}tbl"):
            table = Table(child, document)
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                blocks.append(" | ".join(c for c in cells if c))
    return "\n\n".join(blocks)


def _extract_txt(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Legacy Windows text files: maps every byte, so it cannot fail.
        return data.decode("cp1252", errors="replace")


_EXTRACTORS = {
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
    ".txt": _extract_txt,
}


def extract_text(path: Path, extension: str) -> str:
    """Return the raw text of the file at ``path``.

    Raises:
        ExtractionError: unsupported type, unreadable file, or no text content
            (for example a scanned PDF without a text layer).
    """
    extractor = _EXTRACTORS.get(extension.lower())
    if extractor is None:
        raise ExtractionError(f"Unsupported file extension: {extension}")
    text = extractor(path)
    if not text.strip():
        raise ExtractionError(
            "No text could be extracted. Scanned or image-only documents are not supported."
        )
    return text
