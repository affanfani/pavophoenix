import json
import os

from urllib.parse import urlencode, quote_plus
import urllib3

from typing import Optional

http = urllib3.PoolManager()
PARAMETERS_SECRETS_EXTENSION_HTTP_PORT = os.environ.get(
    "PARAMETERS_SECRETS_EXTENSION_HTTP_PORT", 2773
)

def get_ssm_paramater(
    parameter_name: str,
    version: Optional[str] = "1",
    label: Optional[str] = None,
    decrypt: Optional[bool] = True,
):
    """
    Retrieve a parameter from the AWS Systems Manager Parameter Store

    Params:
        parameter_name (str): The name of the parameter to retrieve or it's AWS ARN
        version (str): The version of the parameter to retrieve
        label (str): The label of the parameter to retrieve
        decrypt (bool): Whether to decrypt the parameter value or not

    Returns:
        The value stored in SSM Parameter Store
    """        
    parameters = {"name": parameter_name, "withDecryption": decrypt}
    if version:
        parameters["version"] = version
    elif label:
        parameters["label"] = label
    url_root = f"http://localhost:{PARAMETERS_SECRETS_EXTENSION_HTTP_PORT}/systemsmanager/parameters/get/"
    r = http.request(
        "GET",
        f"{url_root}?{urlencode(parameters, quote_via=quote_plus)}",
        headers={"X-Aws-Parameters-Secrets-Token": os.environ.get("AWS_SESSION_TOKEN")},
    )
    return json.loads(r.data.decode("utf-8"))

