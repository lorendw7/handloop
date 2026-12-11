from sanitize import strip_html


def test_no_tags():
    assert strip_html("plain text") == "plain text"


def test_only_a_tag():
    assert strip_html("<br>") == ""
