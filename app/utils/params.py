import re
from typing import Optional, Any
import json
import os
import boto3
from aws_lambda_powertools.logging import Logger

logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))


class ParameterHelper:
    def __init__(self):
        logger.info("init the ssm boto3 client")
        self.ssm_client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION"))
        self.env_variables = []

    def get_parameter_from_ssm(self, name):
        try:
            logger.debug(f"decrypt param {name}")
            response = self.ssm_client.get_parameter(Name=name, WithDecryption=True)
            return response["Parameter"]["Value"]
        except self.ssm_client.exceptions.ParameterNotFound:
            logger.debug(f"Parameter {name} not found in SSM")
            return None

    def load_env_variables(self):
        env_variables = os.environ.keys()
        logger.info(f"load env vars for env name {os.environ.get('ENV')} SSM Keys starts with /{os.environ.get('ENV')}/")
        self.env_variables = [
            var for var in env_variables if os.environ[var].startswith(f"/{os.environ.get('ENV')}/")
        ]

    def update_environment_variables(self):
        for var in self.env_variables:
            ssm_value = self.get_parameter_from_ssm(os.environ[var])
            if ssm_value is not None:
                logger.debug(
                    f"Overwriting environment variable {var} with value from SSM"
                )
                os.environ[var] = ssm_value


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
    # print which param they tried to get vs got.
    logger.debug("Tried to get param from SSM: ", json.dumps(parameters))
    logger.debug("Got param from SSM: ", json.dumps(results))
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
        short_name: os.environ.get(name, None)
        for short_name, name in parameter_dict.items()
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
