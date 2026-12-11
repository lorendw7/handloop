from intervals import merge_intervals


def test_unsorted():
    assert merge_intervals([[8, 9], [1, 3], [2, 4]]) == [[1, 4], [8, 9]]


def test_input_not_changed():
    data = [[5, 6], [1, 2]]
    merge_intervals(data)
    assert data == [[5, 6], [1, 2]]


def test_contained():
    assert merge_intervals([[1, 10], [2, 3]]) == [[1, 10]]


def test_empty():
    assert merge_intervals([]) == []
