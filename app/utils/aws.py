import boto3
import os
import logging
import re
from botocore.exceptions import ClientError
from io import BytesIO
from ksuid import KsuidMs
from urllib.parse import unquote
from datetime import datetime
from fastapi import UploadFile, File


logger = logging.getLogger(__name__)

# AWS Configuration with defaults
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

if not BUCKET_NAME:
    logger.warning("AWS_ACCESS_S3_BUCKET environment variable is not set. Using default bucket.")

s3 = boto3.client('s3', region_name=AWS_REGION)
logger.info("Init AWS S3 boto3 client")


async def upload_to_s3(file: UploadFile = File(...)):
    file_name = file.filename
    contents = await file.read()

    extension = file_name.split('.')[-1]
    file_name_array = file_name.split('.')[:-1]
    file_name = '.'.join(file_name_array)
    file_key = KsuidMs()
 
    if file_name.startswith("signature"):
        put_key = file_name+"_"+str(file_key)+"."+extension
    else:
        put_key = file_name+"."+extension
    
    file_obj = BytesIO(contents)
    try:
        s3.upload_fileobj(
            Fileobj=file_obj,
            Bucket=BUCKET_NAME,
            Key=put_key
        )
        logger.info(f"Successfully uploaded {put_key} to {BUCKET_NAME}")
    except Exception as e:
        logger.error(f"Error uploading file to S3: {str(e)}")
        raise

    return {
        "message": f"Successfully uploaded {file_name} to {BUCKET_NAME}.",
        "fileName": f"{put_key}"
    }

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
        object_name (str): Name of the file in S3 (e.g. 'FinanceAgreement_qt_123_signed.pdf')
        expiration (int): URL expiration time in seconds
        created_at (datetime, optional): Creation date of the file from database (deprecated)
    """
    logger.info(f"Attempting to generate presigned URL for object: {object_name}")
    
    if not (BUCKET_NAME and object_name):
        logger.error(f"Cannot generate presigned URL: bucket_name: {BUCKET_NAME}, object_name: {object_name}")
        return None

    try:
        # URL decode the object name in case it's URL encoded
        object_name = unquote(object_name)
        logger.info(f"Decoded object name: {object_name}")
        
        # First check if file exists at root level of the S3 Bucket(legacy support)
        if check_file_exists(BUCKET_NAME, object_name):
            logger.info(f"File found at root level: {object_name}")
            s3_path = object_name
        else:
            # Extract quote ID from filename
            # Example Signed PFA : FinanceAgreement_qt_2yNyy2cy5Mn8KMWZ6jCT0rDN9dG_signed.pdf
            match = re.search(r'qt_([a-zA-Z0-9]+)', object_name)
            if not match:
                logger.error(f"Could not extract quote ID from object name: {object_name}")
                return None
                
            quote_id = match.group()
            # Try the new path format with quote_id
            s3_path = f"SIGNED_PFA/{quote_id}/{object_name}"
            logger.info(f"Constructed S3 path for quote-specific Signed PFA file: {s3_path}")
            
            if not check_file_exists(BUCKET_NAME, s3_path):
                logger.error(f"File not found at quote-specific path: {s3_path}")
                return None
            
            logger.info(f"File found at  path: s3://{BUCKET_NAME}/{s3_path}")

        logger.info(f"Generating S3 presigned URL with expiration {expiration} seconds")
        response = s3.generate_presigned_url('get_object',
                    Params={'Bucket': BUCKET_NAME, 'Key': s3_path},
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

async def replace_in_s3(file: UploadFile, key: str):
    """
    Replace an existing file in S3 using the same key.
    
    Args:
        file (UploadFile): New file to upload.
        key (str): Name/Key of the file that already exists in S3.
    """
    contents = await file.read()
    file_obj = BytesIO(contents)

    try:
        s3.upload_fileobj(
            Fileobj=file_obj,
            Bucket=BUCKET_NAME,
            Key=key 
        )
        logger.info(f"Successfully replaced {key} in {BUCKET_NAME}")
    except Exception as e:
        logger.error(f"Error replacing file in S3: {str(e)}")
        raise

    return {
        "message": f"Successfully replaced {key} in {BUCKET_NAME}.",
        "fileName": key
    }

async def generate_replace_presigned_url(
    object_name: str, 
    application_uid: str,
    file_type: str,   # "PFA", "SignedPFA", "Other"
    expiration: int = 604800
):
    """
    Generate a presigned URL to share an S3 object.
    
    Rules:
      - PFA or SignedPFA → SIGNED/{applicationUid}/{object_name}
      - Others → DOCUMENTS/{applicationUid}/{object_name}
    """
    logger.info(f"Generating presigned URL for object: {object_name}, type: {file_type}, appUid: {application_uid}")

    if not (BUCKET_NAME and object_name and application_uid):
        logger.error(f"Missing params. bucket={BUCKET_NAME}, object={object_name}, appUid={application_uid}")
        return None

    try:
        object_name = unquote(object_name)
        filename = os.path.basename(object_name)
        now = datetime.now()
        year_month = now.strftime("%Y/%m")

        if file_type in ("PFA", "Signed PFA", "SIGNEDPFA"):
            s3_key = f"{year_month}SIGNED_PFA/{application_uid}/{filename}"
        else:
            s3_key = f"{year_month}DOCUMENTS/{application_uid}/{filename}"

        # verify existence in bucket
        if not check_file_exists(BUCKET_NAME, s3_key):
            logger.warning(f"File not found in bucket with key: {s3_key}")
            return None

        # generate presigned URL with forced filename
        presigned = s3.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": BUCKET_NAME,
                "Key": s3_key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"'
            },
            ExpiresIn=expiration,
        )
        logger.info(f"Generated presigned URL for {s3_key}")
        return {"url": presigned, "key": s3_key}

    except Exception as e:
        logger.error(f"Error generating presigned URL: {e}")
        return None
