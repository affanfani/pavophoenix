import os, re, asyncio
from typing import Optional, Any
from urllib.parse import urlencode, quote_plus
import aiohttp


# TODO LOW PRIORITY: I feel like this whole module could be more elegant with generators and yield statements

__PARAMETERS_SECRETS_EXTENSION_HTTP_PORT = os.environ.get(
    "PARAMETERS_SECRETS_EXTENSION_HTTP_PORT", 2773
)

# when code is running locally, retrieve from environment variables.
# elsewhere, use the parameter store.
__IS_LOCAL = True  # os.environ.get("EXECUTION_ENVIRONMENT") == "LOCAL"

# when retrieving values from the parameter store, we use PascalCase (occasionally camelCase) and slashes.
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
    if __IS_LOCAL:
        results = get_environ_parameters(parameters)
    else:
        parameter_list = {
            short_name: {"name": name} for short_name, name in parameters.items()
        }
        verbose_results = await get_ssm_parameters(parameter_list)
        results = {
            short_name: result["value"]
            for short_name, result in verbose_results.items()
        }
    return results


async def get_ssm_parameters(
    parameters: dict[str, dict[str, Optional[str]]],
    decrypt: Optional[bool] = True,
):
    """
    Retrieve parameters from the AWS Systems Manager Parameter Store

    Params:
        parameters (dict[str, dict]): A dictionary of parameters to fetch. Each key is a "short_name" for the parameter. Each value is a dictionary consisting of a "name" and, optionally, a "version" and/or "label":
            short_name (str): The short name of the parameter, e.g. UserID
            name (str): The name of the parameter to retrieve or its AWS ARN, e.g. /providers/stetson/UserID
            version (str): The version of the parameter to retrieve, e.g. 1
            label (str): The label of the parameter to retrieve
        decrypt (bool): Whether to decrypt the parameter values or not

    Returns:
        The same dictionary -- but with the "value" added to each. The dictionary order may be different, since calls are executed asynchronously.
    """
    url_root = f"http://localhost:{__PARAMETERS_SECRETS_EXTENSION_HTTP_PORT}/systemsmanager/parameters/get/"
    session_token = os.environ.get("AWS_SESSION_TOKEN")
    async with aiohttp.ClientSession() as session:
        tasks = [
            __get_ssm_parameter(
                url_root=url_root,
                session_token=session_token,
                session=session,
                decrypt=decrypt,
                short_name=short_name,
                **parameter_dict,
            )
            for short_name, parameter_dict in parameters.items()
        ]
        verbose_result = await asyncio.gather(*tasks)
        result = {
            parameter["short_name"]: {
                k: v for k, v in parameter.items() if k != "short_name"
            }
            for parameter in verbose_result
        }
        return result


async def __get_ssm_parameter(
    url_root: str,
    session_token: str,
    session: aiohttp.ClientSession,
    decrypt: bool,
    short_name: str,
    name: str,
    version: Optional[str] = "1",
    label: Optional[str] = None,
):
    """
    Retrieve a single parameter from the AWS Systems Manager Parameter Store

    Params:
        url_root (str): See `get_ssm_parameter`
        session_token (str): See `get_ssm_parameter`
        session (aiohttp.ClientSession): See `get_ssm_parameter`
        decrypt (bool): Whether to decrypt the parameter value
        short_name (str): The short name of the parameter, e.g. UserID
        name (str): The name of the parameter to retrieve or its AWS ARN, e.g. /providers/stetson/UserID
        version (str): The version of the parameter to retrieve, e.g. 1
        label (str): The label of the parameter to retrieve

    Returns:
        A dictionary with the parameter's short_name, name, version, label, and value.
    """
    query_parameters = {"name": name, "withDecryption": decrypt}
    if version:
        query_parameters["version"] = version
    elif label:
        query_parameters["label"] = label
    async with session.get(
        f"{url_root}?{urlencode(query_parameters, quote_via=quote_plus)}",
        headers={"X-Aws-Parameters-Secrets-Token": session_token},
    ) as response:
        value_dict = await response.json()
        return {
            "short_name": short_name,
            "name": name,
            "version": version,
            "label": label,
            "value": value_dict["Parameter"]["Value"],
        }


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
