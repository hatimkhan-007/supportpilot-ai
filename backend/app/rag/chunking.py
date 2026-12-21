"""Split cleaned text into overlapping, size-bounded chunks."""

from dataclasses import dataclass

# Preferred places to break, strongest first.
_BREAKS = ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ")


@dataclass(frozen=True)
class TextChunk:
    index: int
    content: str

    @property
    def char_count(self) -> int:
        return len(self.content)


def _find_break(text: str, window_start: int, end: int) -> int:
    """Pick the best split position in ``text[window_start:end]``.

    Returns an index just *after* the chosen separator, or ``end`` when the
    window contains no natural boundary (hard split).
    """
    for separator in _BREAKS:
        position = text.rfind(separator, window_start, end)
        if position != -1:
            return position + len(separator)
    return end


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[TextChunk]:
    """Split ``text`` into chunks of at most ``chunk_size`` characters.

    Consecutive chunks share roughly ``chunk_overlap`` characters so that facts
    straddling a boundary remain retrievable. Splits prefer paragraph, line,
    sentence and word boundaries, in that order.
    """
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

    text = text.strip()
    length = len(text)
    chunks: list[TextChunk] = []
    start = 0

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Never search so early that the next start could fail to advance.
            window_start = start + max(chunk_size // 2, chunk_overlap + 1)
            end = _find_break(text, min(window_start, end), end)

        piece = text[start:end].strip()
        if piece:
            chunks.append(TextChunk(index=len(chunks), content=piece))
        if end >= length:
            break

        next_start = end - chunk_overlap
        # Don't begin the overlap in the middle of a word.
        while 0 < next_start < end and not text[next_start - 1].isspace():
            next_start += 1
        start = max(next_start, start + 1)

    return chunks
