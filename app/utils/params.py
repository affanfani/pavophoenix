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
