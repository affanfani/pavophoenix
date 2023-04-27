from typing import Any


def get_class(cls: str, leading_dots: int = 0) -> Any:
    """
    Get a class programmatically from its string representation.
    See https://stackoverflow.com/a/452981.
    """
    parts = cls.split(".")
    module = "." * leading_dots + ".".join(parts[:-1])
    m = __import__(module)
    for comp in parts[1:]:
        m = getattr(m, comp)
    return m


def get_function(fun: str, leading_dots: int = 0) -> Any:
    """
    Currently just calls get_class, which should also work for functions?
    I hope it works. :)
    """
    return get_class(cls=fun, leading_dots=leading_dots)


def snake_to_camel(snake_str: str) -> str:
    components = snake_str.split("_")
    # We capitalize the first letter of each component except the first one
    return components[0] + "".join(x.title() for x in components[1:])
