import boto3
import os
import logging
import re
from botocore.exceptions import ClientError
from io import BytesIO
from ksuid import KsuidMs
from urllib.parse import unquote
from fastapi import UploadFile, File
from datetime import datetime, timezone
from dateutil.relativedelta import relativedelta

logger = logging.getLogger(__name__)

# AWS Configuration with defaults
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

if not BUCKET_NAME:
    logger.warning(
        "AWS_ACCESS_S3_BUCKET environment variable is not set. Using default bucket."
    )

s3 = boto3.client("s3", region_name=AWS_REGION)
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
            MaxKeys=max_keys,  # Limit the number of returned objects
        )
        return response.get("Contents", [])
    except Exception as e:
        logger.error(f"Error listing S3 objects with prefix {prefix}: {e}")
        return []


async def generate_presigned_url(object_name, expiration=604800, created_at=None):
    """Generate a presigned URL to share an S3 object

    Args:
        object_name (str): Name of the file in S3
        expiration (int): URL expiration time in seconds
        created_at (datetime, optional): Creation date of the file from database
    """
    logger.info(f"Attempting to generate presigned URL for object: {object_name}")

    if not (BUCKET_NAME and object_name):
        logger.error(
            f"Cannot generate presigned URL: bucket_name: {BUCKET_NAME}, object_name: {object_name}"
        )
        return None

    try:
        object_name = unquote(object_name)
        logger.info(f"Decoded object name: {object_name}")

        # Check database first for the file's S3 path
        from app.db.database import SessionLocal
        from app.models.application.application_file import ApplicationFile

        db = SessionLocal()
        try:
            # Look for the file in application_files table
            file_record = (
                db.query(ApplicationFile)
                .filter(
                    ApplicationFile.name == object_name,
                    ApplicationFile.deleted_at.is_(None),
                )
                .first()
            )

            if file_record and file_record.url:
                s3_path = file_record.url
                logger.info(f"Found file path in database: {s3_path}")

                # Generate presigned URL directly without checking existence
                response = s3.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": BUCKET_NAME, "Key": s3_path},
                    ExpiresIn=expiration,
                )
                logger.info(f"Generated presigned URL from DB path for {s3_path}")
                return response
        finally:
            db.close()

        # Initialize s3_path as None
        s3_path = None
        paths_checked = []

        # First check if file exists at root level (legacy support)
        if check_file_exists(BUCKET_NAME, object_name):
            logger.info(f"File found at root level (legacy): {object_name}")
            s3_path = object_name
        else:
            paths_checked.append(f"root: {object_name}")

            # Extract quote ID from filename if present
            match = re.search(r"qt_([a-zA-Z0-9]+)", object_name)
            if match:
                quote_id = match.group()

                # For regular PFAs (not signed), check date-organized paths
                if "pfa_" in object_name and "signed" not in object_name.lower():
                    logger.info(
                        f"Checking date-organized paths for PFA file: {object_name}"
                    )

                    # Try current and last 3 months for date-based paths
                    now = datetime.now(timezone.utc)
                    for months_back in range(4):
                        check_date = now - relativedelta(months=months_back)
                        date_prefix = f"{check_date.year}/{check_date.month:02d}/"
                        date_path = f"{date_prefix}PFA/{quote_id}/{object_name}"

                        if check_file_exists(BUCKET_NAME, date_path):
                            logger.info(
                                f"File found at date-organized path: {date_path}"
                            )
                            s3_path = date_path
                            break
                        paths_checked.append(f"date-organized: {date_path}")

                    # If not found in date paths, try non-date organized path
                    if not s3_path:
                        organized_path = f"PFA/{quote_id}/{object_name}"
                        if check_file_exists(BUCKET_NAME, organized_path):
                            logger.info(
                                f"File found at organized path: {organized_path}"
                            )
                            s3_path = organized_path
                        else:
                            paths_checked.append(f"organized: {organized_path}")

                # For signed PFAs, check SIGNED_PFA paths
                elif "signed" in object_name.lower():
                    # Check date-organized signed paths
                    now = datetime.now(timezone.utc)
                    for months_back in range(4):
                        check_date = now - relativedelta(months=months_back)
                        date_prefix = f"{check_date.year}/{check_date.month:02d}/"
                        date_path = f"{date_prefix}SIGNED_PFA/{quote_id}/{object_name}"

                        if check_file_exists(BUCKET_NAME, date_path):
                            logger.info(
                                f"File found at date-organized signed path: {date_path}"
                            )
                            s3_path = date_path
                            break
                        paths_checked.append(f"date-signed: {date_path}")

                    # Try non-date SIGNED_PFA path
                    if not s3_path:
                        signed_path = f"SIGNED_PFA/{quote_id}/{object_name}"
                        if check_file_exists(BUCKET_NAME, signed_path):
                            logger.info(f"File found at signed path: {signed_path}")
                            s3_path = signed_path
                        else:
                            paths_checked.append(f"signed: {signed_path}")

            # If still not found, log all paths that were checked
            if not s3_path:
                logger.error(f"File not found. Paths checked: {paths_checked}")
                return None

        logger.info(
            f"Generating S3 presigned URL with expiration {expiration} seconds for path: {s3_path}"
        )
        response = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": BUCKET_NAME, "Key": s3_path},
            ExpiresIn=expiration,
        )
        logger.info(f"Successfully generated presigned URL for {s3_path}")
        return response

    except Exception as e:
        logger.error(
            f"Error generating presigned URL for s3://{BUCKET_NAME}/{object_name}: {str(e)}"
        )
        return None


def generate_s3_key(
    file_type: str,
    file_name: str,
    entity_id: str = None,
    use_date_prefix: bool = True,
    upload_date: datetime = None,
) -> str:
    """
    Generate consistent S3 keys with date-based organization

    Args:
        file_type: Type of file ('pfa', 'signed_pfa', 'document')
        file_name: Name of the file
        entity_id: Quote ID, Application ID, etc.
        use_date_prefix: Whether to add year/month prefix (default True for new uploads)
        upload_date: Optional specific date to use (defaults to current UTC time)

    Returns:
        Formatted S3 key with date and folder structure
    """
    # Generate date prefix in UTC
    if use_date_prefix:
        date_to_use = upload_date if upload_date else datetime.now(timezone.utc)
        date_prefix = f"{date_to_use.year}/{date_to_use.month:02d}/"
    else:
        date_prefix = ""

    if file_type == "pfa" and entity_id:
        return f"{date_prefix}PFA/{entity_id}/{file_name}"
    elif file_type == "signed_pfa" and entity_id:
        return f"{date_prefix}SIGNED_PFA/{entity_id}/{file_name}"
    elif file_type == "document" and entity_id:
        return f"{date_prefix}DOCUMENTS/{entity_id}/{file_name}"
    else:
        # Fallback with date prefix for unknown types
        return f"{date_prefix}{file_name}" if date_prefix else file_name


def check_file_exists(bucket_name, object_name):
    """Check if an object exists in S3"""
    logger.info(f"Checking if object {object_name} exists in bucket {bucket_name}")

    if not bucket_name or not object_name:
        logger.error(
            f"Cannot check file: bucket_name: {bucket_name}, object_name: {object_name}"
        )
        return False

    try:
        # URL decode the object name in case it's URL encoded
        object_name = unquote(object_name)
        s3.head_object(Bucket=bucket_name, Key=object_name)
        logger.info(f"File {object_name} exists in bucket {bucket_name}")
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            logger.warning(f"File {object_name} not found in bucket {bucket_name}")
            return False
        elif e.response["Error"]["Code"] == "400":
            logger.error(
                f"Bad request when checking file existence. Invalid key format: {object_name}"
            )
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
