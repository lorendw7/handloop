import re


def strip_html(text):
    """Remove HTML tags and keep the text between them."""
    return re.sub(r"<.*>", "", text)
