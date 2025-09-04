import boto3
import os
import logging
import re
from botocore.exceptions import ClientError
from urllib.parse import unquote
from datetime import datetime

logger = logging.getLogger(__name__)

# AWS Configuration with defaults
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

if not BUCKET_NAME:
    logger.warning("AWS_ACCESS_S3_BUCKET environment variable is not set. Using default bucket.")

s3 = boto3.client('s3', region_name=AWS_REGION)
logger.info("Init AWS S3 boto3 client")

def list_s3_objects(prefix: str, max_keys: int = 100):
    """List objects in S3 with given prefix"""
    try:
        response = s3.list_objects_v2(
            Bucket=BUCKET_NAME, 
            Prefix=prefix,
            MaxKeys=max_keys  # Limit the number of returned objects
        )
        return response.get('Contents', [])
    except Exception as e:
        logger.error(f"Error listing S3 objects with prefix {prefix}: {e}")
        return []

async def generate_presigned_url(object_name, expiration=604800, created_at=None, force_download=False):
    """Generate a presigned URL to share an S3 object
    
    Args:
        object_name (str): S3 path or filename (e.g. '2025/09/DOCUMENTS/app_123/file.pdf' or 'FinanceAgreement_qt_123_signed.pdf')
        expiration (int): URL expiration time in seconds
        created_at (datetime, optional): Creation date of the file from database (deprecated)
        force_download (bool): If True, adds Content-Disposition header to force download
    """
    logger.info(f"Attempting to generate presigned URL for object: {object_name}")
    
    if not (BUCKET_NAME and object_name):
        logger.error(f"Cannot generate presigned URL: bucket_name: {BUCKET_NAME}, object_name: {object_name}")
        return None

    try:
        # URL decode the object name in case it's URL encoded
        object_name = unquote(object_name)
        logger.info(f"Decoded object name: {object_name}")
        
        # First check if file exists at the exact path provided (for regular documents with full S3 path)
        if check_file_exists(BUCKET_NAME, object_name):
            logger.info(f"File found at provided path: {object_name}")
            s3_path = object_name
        else:
            # Legacy support for signed PFAs that need path construction
            # Extract quote ID from filename for signed PFAs
            # Example Signed PFA : FinanceAgreement_qt_2yNyy2cy5Mn8KMWZ6jCT0rDN9dG_signed.pdf
            match = re.search(r'qt_([a-zA-Z0-9]+)', object_name)
            if match and 'FinanceAgreement' in object_name and 'signed' in object_name:
                quote_id = match.group()
                # Try the new path format with quote_id
                s3_path = f"SIGNED_PFA/{quote_id}/{object_name}"
                logger.info(f"Constructed S3 path for quote-specific Signed PFA file: {s3_path}")
                
                if not check_file_exists(BUCKET_NAME, s3_path):
                    logger.error(f"File not found at quote-specific path: {s3_path}")
                    return None
                
                logger.info(f"File found at constructed path: s3://{BUCKET_NAME}/{s3_path}")
            else:
                logger.error(f"File not found and unable to construct path for: {object_name}")
                return None

        logger.info(f"Generating S3 presigned URL with expiration {expiration} seconds")
        
        # Build params for presigned URL
        params = {'Bucket': BUCKET_NAME, 'Key': s3_path}
        
        # Add Content-Disposition header to force download if requested
        if force_download:
            # Extract filename from path for Content-Disposition
            filename = s3_path.split('/')[-1] if '/' in s3_path else s3_path
            params['ResponseContentDisposition'] = f'attachment; filename="{filename}"'
            logger.info(f"Adding Content-Disposition header to force download as: {filename}")
        
        response = s3.generate_presigned_url('get_object',
                    Params=params,
                    ExpiresIn=expiration
                )
        logger.info(f"Successfully generated presigned URL for {s3_path}")
        return response
    except Exception as e:
        logger.error(f"Error generating presigned URL for s3://{BUCKET_NAME}/{object_name}: {str(e)}")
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
        elif e.response['Error']['Code'] == '400':
            logger.error(f"Bad request when checking file existence. Invalid key format: {object_name}")
            return False
        else:
            logger.error(f"Error checking file existence: {str(e)}")
            raise

