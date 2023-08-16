import os
import re
from typing import Optional
from aws_lambda_powertools import Logger
from aws_lambda_powertools.utilities import parameters


class ParameterHelper:
    """Class that is used as a helper to get all SSM Parameters for a given prefix"""

    def __init__(self, parameter_prefix: str, logger: Optional[Logger] = None):
        """
        :param parameter_prefix [str]: prefix to find the parameters. Eg: "/dev".
        :param logger [Logger]: custom logger for structured logging.
        """
        if not logger:
            logger = Logger(service="SSM-Params-Loader")
        self.logger = logger
        self.parameter_prefix = parameter_prefix

    def set_all_env_parameters(self) -> dict:
        """
        Method to retrieve all AWS SSM Parameters based on a given prefix.

        :returns: dict of new environment variables set.
        """
        try:
            # Retrieve all parameters within a path e.g., /dev
            self.logger.info(
                f"Retrieving SSM Parameters for {self.parameter_prefix} prefix"
            )
            all_parameters: dict = parameters.get_parameters(
                path=self.parameter_prefix,
                recursive=True,
                decrypt=True,
            )

            for parameter, value in all_parameters.items():
                self.logger.info(f"Param: {parameter} is set to: {value}")
                os.environ[parameter] = value

            return all_parameters
        except parameters.exceptions.GetParameterError as error:
            return {"comments": None, "message": str(error), "statusCode": 400}


def get_env_var(keys: list[str], prefix: Optional[str] = None) -> dict[str, any]:
    """
    Retrieve values from environment variables based on a given list of keys and an optional prefix.

    Params:
        keys (list[str]): List of keys to retrieve.
        prefix (Optional[str]): Prefix that precedes the rest of the key.

    Returns:
        A dictionary of those keys and their values in the environment.
    """
    results = {}
    for key in keys:
        env_key = f"{prefix}/{key}" if prefix else key
        env_var_name = ps_to_environ(env_key)
        value = os.environ.get(env_var_name)
        if value is not None:
            results[key] = value
    return results


# (or a string, such as the short name of a GA, may already be in snake_case. in this case no change is necessary.)
__NEEDS_UNDERSCORE = re.compile(r"(?<!/)(ID|[A-Z][a-z])")
__INITIAL_UNDERSCORES = re.compile(r"^_+")


def ps_to_environ(parameter_name):
    """
    Converts a string from parameter-store-style (PascalCase, separated by slashes) to environment-variable-style (MACRO_CASE, with underscores instead).
    Used in `get_environ_parameters`.

    Args:
        string (str): The string to convert.

    Returns:
        str: The converted string.
    """
    result_with_initial_underscores = (
        __NEEDS_UNDERSCORE.sub(r"_\1", parameter_name).replace("/", "_").upper()
    )
    result = __INITIAL_UNDERSCORES.sub("", result_with_initial_underscores)
    return result
