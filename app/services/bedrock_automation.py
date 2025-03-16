import boto3
import uuid
import os
import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, Union
from botocore.config import Config
from fastapi import HTTPException
from app.schemas.form_extraction import ExtractFormRequest

# Constants
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
BLUEPRINT_ID = os.environ.get('BEDROCK_BLUEPRINT_ID', '6d8070e6119f')
BLUEPRINT_ARN = os.environ.get('BEDROCK_BLUEPRINT_ARN', 'arn:aws:bedrock:us-east-1:318108814388:blueprint/6d8070e6119f')
PROJECT_ARN = os.environ.get('BEDROCK_PROJECT_ARN', 'arn:aws:bedrock:us-east-1:318108814388:data-automation-project/f4d927354640')
PROFILE_ARN = os.environ.get('BEDROCK_PROFILE_ARN', 'arn:aws:bedrock:us-east-1:318108814388:data-automation-profile/us.data-automation-v1')

class BedrockDataAutomation:
    def __init__(self):
        config = Config(
            region_name=AWS_REGION,
            signature_version='v4',
            retries={
                'max_attempts': 10,
                'mode': 'standard'
            }
        )
        self.client = boto3.client('bedrock-data-automation-runtime', config=config)
        self.s3_client = boto3.client('s3', config=config)

    def check_s3_object_exists(self, bucket: str, key: str) -> bool:
        try:
            self.s3_client.head_object(Bucket=bucket, Key=key)
            return True
        except Exception:
            return False

    async def extract_form(self, request: ExtractFormRequest):
        try:
            if not self.check_s3_object_exists(request.bucket_name, request.object_key):
                raise HTTPException(status_code=404, detail="Input file not found in S3")

            input_uri = f"s3://{request.bucket_name}/{request.object_key}"
            output_bucket = request.output_bucket or request.bucket_name
            timestamp = uuid.uuid4().hex[:8]
            output_uri = f"s3://{output_bucket}/{request.output_prefix}/{timestamp}/"

            request_payload = {
                'inputConfiguration': {
                    's3Uri': input_uri
                },
                'outputConfiguration': {
                    's3Uri': output_uri
                },
                'dataAutomationProfileArn': PROFILE_ARN,
                'dataAutomationConfiguration': {
                    'dataAutomationProjectArn': PROJECT_ARN,
                    'stage': 'LIVE'
                },
                'notificationConfiguration': {
                    'eventBridgeConfiguration': {
                        'eventBridgeEnabled': True
                    }
                }
            }

            response = self.client.invoke_data_automation_async(**request_payload)
            
            return {
                'status': 'success',
                'message': 'Form extraction job started',
                'job_details': {
                    'invocationArn': response.get('invocationArn'),
                    'input_uri': input_uri,
                    'output_uri': output_uri
                }
            }

        except HTTPException as e:
            raise e
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
            
    async def get_extraction_results(self, output_uri: str, invocation_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Download and parse the result.json file from a completed form extraction job
        
        Args:
            output_uri: The S3 URI where results are stored (e.g., s3://bucket/output/timestamp/)
            invocation_id: Optional invocation ID to help locate the specific result file
            
        Returns:
            The parsed JSON content from the result.json file, containing only the inference_result
            and source information
        """
        try:
            # Parse S3 URI
            if not output_uri.startswith('s3://'):
                raise ValueError(f"Invalid S3 URI format: {output_uri}")
                
            # Remove s3:// prefix and trailing slash if present
            clean_uri = output_uri[5:].rstrip('/')
            parts = clean_uri.split('/', 1)
            
            if len(parts) != 2:
                raise ValueError(f"Cannot parse bucket and prefix from URI: {output_uri}")
                
            bucket = parts[0]
            prefix = parts[1]
            
            # Find the result.json file
            if invocation_id:
                # If invocation ID is provided, construct a more specific prefix
                result_prefix = f"{prefix}/{invocation_id}/0/custom_output/0/"
            else:
                # If no invocation ID, we'll list objects and find the pattern
                result_prefix = prefix
            
            # List objects in the bucket with the prefix
            response = self.s3_client.list_objects_v2(Bucket=bucket, Prefix=result_prefix)
            
            if 'Contents' not in response:
                raise HTTPException(status_code=404, detail="No results found in the specified location")
            
            # Look for result.json file
            result_key = None
            result_pattern = re.compile(r'.*/result\.json$')
            
            for obj in response['Contents']:
                if result_pattern.match(obj['Key']):
                    result_key = obj['Key']
                    break
            
            if not result_key:
                raise HTTPException(
                    status_code=404, 
                    detail="result.json not found in the output location. The job may still be processing."
                )
            
            # Create a temporary directory to store the downloaded file
            tmp_dir = Path("/tmp/form_extraction_results")
            tmp_dir.mkdir(exist_ok=True, parents=True)
            
            # Download the file
            local_file = tmp_dir / 'result.json'
            self.s3_client.download_file(bucket, result_key, str(local_file))
            
            # Parse the JSON file
            with open(local_file, 'r') as f:
                result_data = json.load(f)
                
            # Extract only the inference_result part if it exists
            inference_result = result_data.get('inference_result', {})
            
            return {
                'status': 'success',
                'message': 'Results retrieved successfully',
                'inference_result': inference_result,
                'source': {
                    'bucket': bucket,
                    'key': result_key
                }
            }
            
        except HTTPException as e:
            raise e
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error retrieving results: {str(e)}")

# Create singleton instance
bedrock_automation = BedrockDataAutomation() 