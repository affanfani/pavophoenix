import os
import boto3
import pytest

@pytest.fixture(scope='module')
def ssm_client():
    """Create a new SSM client and yield it as a fixture."""
    # Rewrite above but using env vars
    session = boto3.Session(
        aws_access_key_id=os.environ['AWS_ACCESS_KEY_ID'],
        aws_secret_access_key=os.environ['AWS_SECRET_ACCESS_KEY'],
        region_name=os.environ['AWS_DEFAULT_REGION']
    )

    yield session.client('ssm')

@pytest.fixture(scope='module')
def test_parameters(ssm_client):
    """Add some test parameters to AWS Parameter Store and yield their names."""
    names = ['/test/param1', '/test/param2', '/test/param3']
    for name in names:
        ssm_client.put_parameter(
            Name=name,
            Value=f'TestValue_{name}',
            Type='SecureString',
            Overwrite=True
        )
    yield names
    for name in names:
        ssm_client.delete_parameter(Name=name)

def test_get_parameter(ssm_client, test_parameters):

    # Use ssm client to get parameters
    response = ssm_client.get_parameters(
        Names=test_parameters,
        WithDecryption=True
    )

    """Test that the get_parameter function retrieves the correct values."""

    param1_value = response['Parameters'][0]['Value']
    param2_value = response['Parameters'][1]['Value']
    param3_value = response['Parameters'][2]['Value']

    # Print out the values
    print(param1_value)
    print(param2_value)
    print(param3_value)
    
    assert param1_value == 'TestValue_/test/param1'
    assert param2_value == 'TestValue_/test/param2'
    assert param3_value == 'TestValue_/test/param3'
