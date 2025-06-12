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
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET", "dev-pavo-portal-uploads")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

if not BUCKET_NAME:
    logger.warning("AWS_ACCESS_S3_BUCKET environment variable is not set. Using default bucket.")

s3 = boto3.client('s3', region_name=AWS_REGION)

def extract_date_from_filename(filename: str) -> str:
    """Extract date from the filename based on quote ID pattern"""
    # Quote IDs contain creation timestamp encoded in them
    # Format: qt_2yNJm4AwATDRUxosd42t86PMDvC
    # The timestamp is encoded in the ID after qt_
    try:
        if '_qt_' in filename or filename.startswith('qt_'):
            # Extract the quote ID part
            match = re.search(r'qt_([a-zA-Z0-9]+)', filename)
            if match:
                quote_id = match.group(1)
                # The first few characters of the ID encode the timestamp
                # Convert this to a date - implementation depends on your ID generation logic
                # For now, using current date as fallback
                today = datetime.now()
                return f"{today.year}/{today.month:02d}/{today.day:02d}"
    except Exception as e:
        logger.error(f"Error extracting date from filename {filename}: {e}")
    return None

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

async def generate_presigned_url(object_name, expiration=604800, created_at=None):
    """Generate a presigned URL to share an S3 object
    
    Args:
        object_name (str): Name of the file in S3
        expiration (int): URL expiration time in seconds
        created_at (datetime, optional): Creation date of the file from database (deprecated)
    """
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
        
        # First check if file exists at root level (legacy support)
        if check_file_exists(BUCKET_NAME, object_name):
            logger.info(f"File found at root level: {object_name}")
            s3_path = object_name
        else:
            s3_path = None
            
            # Extract application ID from filename if it matches the pattern
            # Example: FinanceAgreement_qt_2yNyy2cy5Mn8KMWZ6jCT0rDN9dG_signed.pdf
            match = re.search(r'qt_([a-zA-Z0-9]+)', object_name)
            if match:
                quote_id = match.group(1)
                # Try the new path format with application ID
                test_path = f"SIGNED_PFA/app_{quote_id}/{object_name}"
                if check_file_exists(BUCKET_NAME, test_path):
                    s3_path = test_path
                    logger.info(f"File found at application-specific path: {s3_path}")
            
            # If still not found, then do a limited list operation as last resort
            if not s3_path:
                logger.info("File not found in application path, performing limited list operation")
                signed_pfa_objects = list_s3_objects(f'SIGNED_PFA/', max_keys=100)
                
                for obj in signed_pfa_objects:
                    if obj['Key'].endswith(object_name):
                        s3_path = obj['Key']
                        logger.info(f"File found in SIGNED_PFA directory: {s3_path}")
                        break
            
            if not s3_path:
                logger.warning(f"File not found in any location: {object_name}")
                return None

        logger.info(f"Generating presigned URL with expiration {expiration} seconds")
        response = s3.generate_presigned_url('get_object',
                    Params={'Bucket': BUCKET_NAME, 'Key': s3_path},
                    ExpiresIn=expiration
                )
        logger.info(f"Successfully generated presigned URL for {s3_path}")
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
        elif e.response['Error']['Code'] == '400':
            logger.error(f"Bad request when checking file existence. Invalid key format: {object_name}")
            return False
        else:
            logger.error(f"Error checking file existence: {str(e)}")
            raise

