def transpose(m):
    if not m:
        return []
    return [[m[r][c] for r in range(len(m))] for c in range(len(m))]


def shape(m):
    return (len(m), len(m[0]) if m else 0)
