import os
import boto3
import json
import urllib3
# from botocore.config import Config


def retrieve_extension_value(url): 
    port = "2773"
    http = urllib3.PoolManager()
    url = ('http://localhost:' + port + url)
    headers = { "X-Aws-Parameters-Secrets-Token": os.environ.get('AWS_SESSION_TOKEN') }
    response = http.request("GET", url, headers=headers)
    response = json.loads(response.data)   
    return response

def export_ssm_parameter_env_secrects():
    if os.environ.get('EXECUTION_ENV') == "lambda":
        aws_session_token = os.environ['AWS_SESSION_TOKEN']
        print(aws_session_token)
        env = os.environ.get("ENV")
        SECRETS_PATH = '/' + env + "SECRETS"
        parameter_url = ('/systemsmanager/parameters/get/?name=' + SECRETS_PATH)
        config_values = retrieve_extension_value(parameter_url)['Parameter']['Value']
        print("Found config values: " + json.dumps(config_values))
        return config_values

