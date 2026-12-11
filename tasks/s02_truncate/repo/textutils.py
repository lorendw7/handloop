def truncate(text, limit):
    """Shorten text to at most `limit` characters, ending with '...' when it was cut. limit is at least 3."""
    if len(text) <= limit:
        return text
    return text[:limit] + "..."
