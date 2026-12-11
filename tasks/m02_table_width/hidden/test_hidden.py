from report.table import format_table
from report.width import column_width


def test_header_wider_than_values():
    out = format_table(["name", "quantity"], [["tea", 3]])
    assert out.splitlines() == ["name | quantity", "-----+---------", "tea  | 3       "]


def test_all_lines_same_length():
    out = format_table(["id", "description"], [[1, "x"], [22, "yy"]])
    assert len({len(line) for line in out.splitlines()}) == 1


def test_width_helper():
    assert column_width("quantity", [3]) == 8
    assert column_width("q", ["long value"]) == 10
    assert column_width("empty", []) == 5
