def page_count(total_items, per_page):
    if per_page <= 0:
        raise ValueError("per_page must be positive")
    return total_items // per_page


def page_slice(items, page, per_page):
    """Items on a 1-based page."""
    start = (page - 1) * per_page
    return items[start:start + per_page]
