from slug import slugify


def test_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_many_spaces():
    assert slugify("Hello   World") == "hello-world"
