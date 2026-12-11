import os

TRUE_WORDS = {"1", "true", "yes", "on"}
FALSE_WORDS = {"0", "false", "no", "off"}


def parse_bool(value):
    if value in TRUE_WORDS:
        return True
    if value in FALSE_WORDS:
        return False
    raise ValueError(f"not a boolean: {value!r}")


def get_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return parse_bool(value)
