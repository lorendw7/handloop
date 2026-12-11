from money import split


def test_extra_cent_first():
    assert split(100, 3) == [34, 33, 33]


def test_sums_always_match():
    for amount in (0, 1, 7, 99, 1001):
        for parts in (1, 2, 3, 6, 11):
            shares = split(amount, parts)
            assert sum(shares) == amount
            assert max(shares) - min(shares) <= 1


def test_more_parts_than_cents():
    assert split(2, 4) == [1, 1, 0, 0]
