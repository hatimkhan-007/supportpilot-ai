from app.rag.text_cleaning import clean_text


def test_normalizes_newlines_and_collapses_blank_lines():
    assert clean_text("a\r\nb\r\n\r\n\r\n\r\nc") == "a\nb\n\nc"


def test_collapses_horizontal_whitespace_and_strips():
    assert clean_text("  hello \t  world\u00a0!  ") == "hello world !"


def test_removes_control_and_zero_width_characters():
    assert clean_text("a\x00b\x07c\u200bd\ufeff") == "abcd"


def test_form_feed_becomes_paragraph_break():
    assert clean_text("page one\x0cpage two") == "page one\n\npage two"


def test_empty_and_whitespace_only():
    assert clean_text("") == ""
    assert clean_text(" \n\t \r\n ") == ""
