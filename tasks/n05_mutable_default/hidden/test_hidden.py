from users import add_tag, make_user


def test_users_are_independent():
    a = make_user("a")
    b = make_user("b")
    assert b["tags"] == ["new"]
    add_tag(a, "admin")
    assert b["tags"] == ["new"]


def test_given_tags():
    assert make_user("c", ["x"])["tags"] == ["x", "new"]


def test_caller_list_not_changed():
    mine = ["x"]
    make_user("d", mine)
    assert mine == ["x"]
