from matrix import shape, transpose


def test_column():
    assert transpose([[1], [2], [3]]) == [[1, 2, 3]]


def test_row():
    assert transpose([[1, 2, 3]]) == [[1], [2], [3]]


def test_empty():
    assert transpose([]) == []


def test_shape_swaps():
    m = [[1, 2, 3, 4], [5, 6, 7, 8]]
    assert shape(transpose(m)) == (4, 2)
