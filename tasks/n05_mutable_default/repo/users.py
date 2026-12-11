def make_user(name, tags=[]):
    tags.append("new")
    return {"name": name, "tags": tags}


def add_tag(user, tag):
    if tag not in user["tags"]:
        user["tags"].append(tag)
    return user
