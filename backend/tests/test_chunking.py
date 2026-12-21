import pytest

from app.rag.chunking import split_text

SAMPLE = " ".join(f"Sentence number {i} explains our refund policy." for i in range(150))


def test_short_text_is_a_single_chunk():
    chunks = split_text("Short text.", 500, 50)
    assert [c.content for c in chunks] == ["Short text."]
    assert chunks[0].index == 0


def test_empty_text_yields_no_chunks():
    assert split_text("   ", 500, 50) == []


def test_chunks_never_exceed_size_and_are_never_empty():
    chunks = split_text(SAMPLE, 300, 60)
    assert len(chunks) > 5
    assert all(0 < c.char_count <= 300 for c in chunks)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_consecutive_chunks_overlap():
    chunks = split_text(SAMPLE, 300, 60)
    for previous, current in zip(chunks, chunks[1:]):
        tail_words = previous.content.split()[-3:]
        assert " ".join(tail_words) in current.content


def test_no_overlap_when_zero():
    chunks = split_text("word " * 400, 100, 0)
    assert "".join(c.content.replace(" ", "") for c in chunks) == "word" * 400


def test_every_word_is_preserved():
    chunks = split_text(SAMPLE, 250, 50)
    joined = " ".join(c.content for c in chunks)
    for i in range(150):
        assert f"number {i} " in joined


def test_prefers_paragraph_boundaries():
    text = ("A" * 40 + " word.\n\n") + ("B" * 40 + " word.")
    chunks = split_text(text, 60, 0)
    assert chunks[0].content.endswith("word.") and chunks[0].content.startswith("A")
    assert chunks[1].content.startswith("B")


def test_hard_splits_text_without_any_boundary():
    chunks = split_text("x" * 1000, 100, 10)
    assert all(c.char_count <= 100 for c in chunks)
    assert len(chunks) >= 10


def test_is_deterministic():
    assert split_text(SAMPLE, 300, 60) == split_text(SAMPLE, 300, 60)


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, 150), (100, -1)])
def test_invalid_parameters_raise(size, overlap):
    with pytest.raises(ValueError):
        split_text("text", size, overlap)
