import boto3
import os
import logging
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

# AWS Configuration with defaults
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

if not BUCKET_NAME:
    logger.warning("AWS_ACCESS_S3_BUCKET environment variable is not set. S3 operations will fail.")

s3 = boto3.client('s3', region_name=AWS_REGION)

async def generate_presigned_url(object_name, expiration=604800):
    """Generate a presigned URL to share an S3 object"""
    if not BUCKET_NAME:
        logger.error("Cannot generate presigned URL: AWS_ACCESS_S3_BUCKET is not set")
        return None
        
    if not object_name:
        logger.error("Cannot generate presigned URL: object_name is None")
        return None

    try:
        if not check_file_exists(BUCKET_NAME, object_name):
            logger.warning(f"File does not exist in S3: {object_name}")
            return None

        response = s3.generate_presigned_url('get_object',
                        Params={'Bucket': BUCKET_NAME,'Key': object_name},
                        ExpiresIn=expiration
                    )
        return response
    except Exception as e:
        logger.error(f"Error generating presigned URL for {object_name}: {str(e)}")
        return None

def check_file_exists(bucket_name, object_name):
    """Check if an object exists in S3"""
    if not bucket_name or not object_name:
        logger.error("Cannot check file: bucket_name or object_name is None")
        return False
        
    try:
        s3.head_object(Bucket=bucket_name, Key=object_name)
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == '404':
            return False
        else:
            logger.error(f"Error checking file existence: {str(e)}")
            raise