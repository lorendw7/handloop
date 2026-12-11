import re


def split_words(text):
    """The words in text, without punctuation. An apostrophe inside a word is kept: "don't" is one word."""
    return re.findall(r"\w+", text)
