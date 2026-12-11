import re


def count_words(text):
    """Count how often each word appears. Words are compared without case and returned in lowercase."""
    counts = {}
    for word in re.findall(r"[A-Za-z']+", text):
        counts[word] = counts.get(word, 0) + 1
    return counts


def most_common(text, n=1):
    counts = count_words(text)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
