import os

from aws_lambda_powertools.utilities import parameters


def get_parameters_from_ssm() -> None:
    """
    Fetch all SSM params for the given env 
    and make them available as env vars. 
    """
    if os.getenv("LOCAL") == "1":
        # Don't fetch anything from 
        # SSM if running locally
        return
    all_parameters = parameters.get_parameters(f"/{os.environ['ENV']}/")
    print(all_parameters)
    for key, value in all_parameters.items():
        os.environ[key] = value
