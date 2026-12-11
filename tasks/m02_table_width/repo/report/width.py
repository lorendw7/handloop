def column_width(header, values):
    """Width of a column: the longest of the header and the values."""
    return max(len(str(v)) for v in values) if values else len(header)
