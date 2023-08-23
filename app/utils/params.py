import os
import re
from typing import Optional, Any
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


# when retrieving values from the parameter store, we've traditionally expected to use PascalCase (occasionally camelCase) and slashes.
# when retrieving values from the environment, we use MACRO_CASE, with slashes converted to underscores.
# if we see an uppercase letter follwed by a lowercase letter in camelCase, that needs an underscore in MACRO_CASE.
# if we see the uppercase letters ID, like with "SiteID," that also gets an underscore.
# if it's already preceded by a slash, it will get an underscore anyway; don't add one.
# (or a string, such as the short name of a GA, may already be in snake_case. in this case no change is necessary.)
__NEEDS_UNDERSCORE = re.compile(r"(?<!/)(ID|[A-Z][a-z])")

# if it's at the beginning of a word (as with PascalCase), that should also not get an underscore.
# instead of trying to work that case into __NEEDS_UNDERSCORE, we use __INITIAL_UNDERSCORES to remove any we added.
__INITIAL_UNDERSCORES = re.compile(r"^_+")


async def get_parameters(params: list, prefix: Optional[str] = None) -> dict[str, Any]:
    """
    Retrieve parameters from the AWS Systems Manager Parameter Store, or from environment variables.
    This is a simplified utility for the moment, assuming that we want version 1 of every parameter, and there are no labels.
    Params:
        params (list[str]): List of parameter names to retrieve.
        prefix (Optional[str]): Prefix that predecedes the rest of the parameter name.
    Returns:
        A dictionary of those parameters and their values.
    """
    parameters = (
        {name: f"{prefix}/{name}" for name in params}
        if prefix
        else dict(zip(params, params))
    )
    results = get_environ_parameters(parameters)
    return results


def get_environ_parameters(parameters: dict[str, str]) -> dict:
    """
    Retrieve parameters from environment variables.
    Params:
        parameters (dict[str, str]): A dictionary of parameters to fetch. Each key is a "short_name" for the parameter. Each value is a the full name as it would appear in the parameter store.
    Returns:
        A dictionary of short names and their values in the environment. If it doesn't show up among the environment variables, that parameter is omitted.
    """
    parameter_dict = {
        short_name: ps_to_environ(name) for short_name, name in parameters.items()
    }
    result = {
        short_name: os.environ.get(name)
        for short_name, name in parameter_dict.items()
        if name in os.environ
    }
    return result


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
