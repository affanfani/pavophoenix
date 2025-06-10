import boto3
import os
import logging
from botocore.exceptions import ClientError
from urllib.parse import unquote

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
    logger.info(f"Attempting to generate presigned URL for object: {object_name}")
    
    if not BUCKET_NAME:
        logger.error(f"Cannot generate presigned URL: env AWS_ACCESS_S3_BUCKET is not set. Current value: {BUCKET_NAME}")
        return None
        
    if not object_name:
        logger.error("Cannot generate presigned URL: object_name is None")
        return None

    try:
        # URL decode the object name in case it's URL encoded
        object_name = unquote(object_name)
        logger.info(f"Decoded object name: {object_name}")
        
        logger.info(f"Checking if file exists in bucket {BUCKET_NAME}")
        if not check_file_exists(BUCKET_NAME, object_name):
            logger.warning(f"File does not exist in S3: {object_name}")
            return None

        logger.info(f"Generating presigned URL with expiration {expiration} seconds")
        response = s3.generate_presigned_url('get_object',
                        Params={'Bucket': BUCKET_NAME,'Key': object_name},
                        ExpiresIn=expiration
                    )
        logger.info(f"Successfully generated presigned URL for {object_name}")
        return response
    except Exception as e:
        logger.error(f"Error generating presigned URL for {object_name}: {str(e)}")
        logger.error(f"AWS Region: {AWS_REGION}, Bucket: {BUCKET_NAME}")
        return None

def check_file_exists(bucket_name, object_name):
    """Check if an object exists in S3"""
    logger.info(f"Checking if object {object_name} exists in bucket {bucket_name}")
    
    if not bucket_name or not object_name:
        logger.error(f"Cannot check file: bucket_name: {bucket_name}, object_name: {object_name}")
        return False
        
    try:
        # URL decode the object name in case it's URL encoded
        object_name = unquote(object_name)
        s3.head_object(Bucket=bucket_name, Key=object_name)
        logger.info(f"File {object_name} exists in bucket {bucket_name}")
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == '404':
            logger.warning(f"File {object_name} not found in bucket {bucket_name}")
            return False
        else:
            logger.error(f"Error checking file existence: {str(e)}")
            raise
