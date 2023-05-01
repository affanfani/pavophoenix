import importlib, inspect
from pathlib import Path
from typing import Any, Generator


def get_class(cls: str) -> type:
    """
    Get a class based on an absolute or relative function path.
    """
    return __import_this(cls)


def get_function(fun: str) -> callable:
    """
    Get a function based on an absolute or relative function path.
    Currently this is not used anywhere in the code base.
    It was originally used in models/systems/fp.py, but I worried about circular imports.
    """
    return __import_this(fun)


def __import_this(thing: str) -> Any:
    dots = 0
    while thing.startswith("."):
        thing = thing[1:]
        dots += 1
    if dots:
        # 2 because it's called by get_class or get_function,
        # which in turn is called by something somewhere else
        how_far_back = 2
        calling_file = Path(inspect.stack()[how_far_back][1])
        app_directory = Path(__file__).parents[1]
        branch = ".".join(calling_file.relative_to(app_directory).parts[:-dots])
        import_path = f"..{branch}.{thing}"
    else:
        import_path = thing
    module_name, thing_name = import_path.rsplit(".", 1)
    package_name = ".".join(__name__.split(".")[:-1])
    module = importlib.import_module(module_name, package=package_name)
    return getattr(module, thing_name)


def snake_to_camel(snake_str: str) -> str:
    """
    Take a string in snake_case and convert it to camelCase.
    Will not work for dunder or sunder variable names.
    """
    components = snake_str.split("_")
    # simply capitalize the first letter of each component except the first one
    return "".join(__camel_generator(components))


def __camel_generator(components: list[str]) -> Generator[str, None, None]:
    yield components[0]
    for component in components[1:]:
        if component.upper() in __abbreviations:
            yield component.upper()
        else:
            yield component.title()


__abbreviations = ["UID", "GUID"]
