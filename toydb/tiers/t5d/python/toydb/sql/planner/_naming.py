import re

_WORD_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def snake(name: str) -> str:
    return _WORD_BOUNDARY.sub("_", name).lower()


def kind(obj: object) -> str:
    return snake(type(obj).__name__)
