from text.normalize import normalize


def find_all(query, items):
    """Indexes of the items equal to query, ignoring case and surrounding spaces."""
    q = normalize(query)
    return [i for i, item in enumerate(items) if normalize(item) == q]


def contains(query, items):
    return bool(find_all(query, items))
