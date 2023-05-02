import os, re

# import boto3
# from botocore.config import Config

# TODO THIS IS ONLY FOR WORKAROUND SEE BELOW
__needs_underscore = re.compile("(?<!/)(ID|[A-Z][a-z])")


# I have kept my code further down commented out as its not fully tested yet and i thought it would be better to leave yours in until i can validate that it works as it should. Unit testing AWS
# Stuff can be tricky so thats really my bottle neck currently.
# TODO PSEUDOCODE, will not work yet until you code it :)
async def get_parameters(prefix: str, params: list) -> dict:
    fields = {field: pascal_to_macro(f"{prefix}/{field}") for field in params}
    result = {k: os.environ.get(v) for k, v in fields.items() if v in os.environ}
    return result


def pascal_to_macro(string):
    """
    Converts a string from PascalCase to MACRO_CASE.

    Args:
        string (str): The string to convert.

    Returns:
        str: The converted string.
    """
    # result = ""
    # for c in string:
    #     if c.isupper():
    #         result += ("" if result.endswith("_") else "_") + c
    #     else:
    #         result += c.upper()
    # return result
    return __environ_workaround(string)


def __environ_workaround(string):
    result = __needs_underscore.sub(r"_\1", string).replace("/", "_").upper()
    return result


# session = boto3.Session(
#     aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
#     aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
#     region_name=os.environ["AWS_DEFAULT_REGION"],
# )

# config = Config(retries={"max_attempts": 10, "mode": "standard"})

# ssm_client = session.client("ssm", config=config)


# # Pass the ssm_client to your functions as needed
# async def get_parameters(
#     prefix: str, params: list, parameter_store=None, ssm_client=None
# ) -> dict:
#     if parameter_store is None:
#         parameter_store = fetch_parameters_from_aws(prefix, params, ssm_client)
#     fields = [f"{prefix}/{field}" for field in params]
#     return {
#         field: parameter_store[field] for field in fields if field in parameter_store
#     }


# def fetch_parameters_from_aws(prefix: str, params: list, ssm_client) -> dict:
#     response = ssm_client.get_parameters(
#         Names=[f"{prefix}/{field}" for field in params], WithDecryption=True
#     )
#     return {param["Name"]: param["Value"] for param in response["Parameters"]}
