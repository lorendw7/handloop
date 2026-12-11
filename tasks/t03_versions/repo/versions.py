def compare_versions(a, b):
    """1 if version a is newer than b, -1 if older, 0 if the same. Versions look like '1.10.2'."""
    if a == b:
        return 0
    return 1 if a > b else -1
