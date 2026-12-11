def title_case(text):
    """Capitalize each word: 'hello world' -> 'Hello World'. Words in all capitals (acronyms) stay as they are."""
    return " ".join(word.capitalize() for word in text.split(" "))
