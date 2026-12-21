import pytest

from app.core.exceptions import ExtractionError
from app.rag.extraction import extract_text
from tests.helpers import make_docx, make_pdf


def _write(tmp_path, name, data: bytes):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_extracts_txt_utf8_with_bom(tmp_path):
    path = _write(tmp_path, "a.txt", "\ufeffCafé open 9-5".encode("utf-8"))
    assert extract_text(path, ".txt") == "Café open 9-5"


def test_extracts_txt_legacy_encoding(tmp_path):
    path = _write(tmp_path, "a.txt", "Café".encode("cp1252"))
    assert extract_text(path, ".txt") == "Café"


def test_extracts_pdf_text(tmp_path):
    path = _write(tmp_path, "a.pdf", make_pdf("Refunds within 30 days"))
    assert "Refunds within 30 days" in extract_text(path, ".pdf")


def test_pdf_without_text_layer_is_rejected(tmp_path):
    path = _write(tmp_path, "scan.pdf", make_pdf(None))
    with pytest.raises(ExtractionError, match="No text"):
        extract_text(path, ".pdf")


def test_corrupt_pdf_is_rejected(tmp_path):
    path = _write(tmp_path, "bad.pdf", b"%PDF-1.4\nthis is not really a pdf")
    with pytest.raises(ExtractionError):
        extract_text(path, ".pdf")


def test_extracts_docx_paragraphs_and_tables_in_order(tmp_path):
    data = make_docx(["Opening hours", "Closing note"], table=[["Mon", "9-5"], ["Tue", "9-6"]])
    text = extract_text(_write(tmp_path, "a.docx", data), ".docx")
    assert "Opening hours" in text and "Mon | 9-5" in text and "Tue | 9-6" in text
    assert text.index("Opening hours") < text.index("Closing note")


def test_corrupt_docx_is_rejected(tmp_path):
    with pytest.raises(ExtractionError):
        extract_text(_write(tmp_path, "bad.docx", b"PK\x03\x04garbage"), ".docx")


def test_empty_txt_is_rejected(tmp_path):
    with pytest.raises(ExtractionError):
        extract_text(_write(tmp_path, "e.txt", b"   \n "), ".txt")


def test_unsupported_extension(tmp_path):
    with pytest.raises(ExtractionError):
        extract_text(_write(tmp_path, "a.exe", b"x"), ".exe")
