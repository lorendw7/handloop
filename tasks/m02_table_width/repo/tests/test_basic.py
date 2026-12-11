from report.table import format_table


def test_values_wider_than_headers():
    out = format_table(["a", "b"], [["xyz", 12345]])
    assert out.splitlines() == ["a   | b    ", "----+------", "xyz | 12345"]
