import boto3
import pytest

@pytest.fixture(scope='module')
def ssm_client():
    """Create a new SSM client and yield it as a fixture."""
    yield boto3.client('ssm')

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
    """Test that the get_parameter function retrieves the correct values."""
    from my_utils import get_parameter
    
    param1_value = get_parameter('/test/param1')
    param2_value = get_parameter('/test/param2')
    param3_value = get_parameter('/test/param3')
    
    assert param1_value == 'TestValue_/test/param1'
    assert param2_value == 'TestValue_/test/param2'
    assert param3_value == 'TestValue_/test/param3'
