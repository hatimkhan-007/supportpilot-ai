"""Normalisation of raw extracted text before chunking."""

import re
import unicodedata

# Control characters except tab (\x09) and newline (\x0a); \r is handled earlier.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_HORIZONTAL_WS = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(raw: str) -> str:
    """Return ``raw`` with consistent newlines, whitespace and no control noise.

    Paragraph breaks (blank lines) are preserved because the chunker uses them
    as preferred split points.
    """
    text = unicodedata.normalize("NFC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x0c", "\n\n")  # PDF form feed = page break
    text = _ZERO_WIDTH.sub("", text)
    text = _CONTROL_CHARS.sub("", text)
    text = _HORIZONTAL_WS.sub(" ", text)
    # Trim spaces around newlines, then collapse runs of blank lines.
    text = re.sub(r" ?\n ?", "\n", text)
    text = _BLANK_LINES.sub("\n\n", text)
    return text.strip()
