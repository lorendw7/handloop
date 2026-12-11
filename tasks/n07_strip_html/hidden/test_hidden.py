from sanitize import strip_html


def test_two_tags():
    assert strip_html("<b>bold</b> and <i>italic</i>") == "bold and italic"


def test_paragraph():
    assert strip_html("<p>hi</p>") == "hi"


def test_attributes():
    assert strip_html('<a href="x">link</a>!') == "link!"
