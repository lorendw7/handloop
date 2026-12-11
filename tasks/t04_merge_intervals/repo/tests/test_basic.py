from intervals import merge_intervals


def test_sorted_input():
    assert merge_intervals([[1, 3], [2, 5], [7, 8]]) == [[1, 5], [7, 8]]


def test_unsorted_input():
    assert merge_intervals([[3, 4], [1, 2], [2, 3]]) == [[1, 4]]
