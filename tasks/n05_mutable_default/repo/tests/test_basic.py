from users import add_tag, make_user


def test_first_user():
    assert make_user("ann") == {"name": "ann", "tags": ["new"]}


def test_add_tag_once():
    user = {"name": "bo", "tags": []}
    add_tag(user, "x")
    add_tag(user, "x")
    assert user["tags"] == ["x"]
