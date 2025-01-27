import boto3
import os

from botocore.exceptions import ClientError

s3 = boto3.client('s3', region_name=os.environ.get("AWS_REGION", "us-east-1"))
BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
LOCAL_FILE_PATH = os.environ.get("LOCAL_FILE_PATH", "/tmp/")

async def generate_presigned_url(object_name, expiration=604800):
        """Generate a presigned URL to share an S3 object"""
        if not check_file_exists(BUCKET_NAME, object_name):
            return None
        try:
            response = s3.generate_presigned_url('get_object',
                            Params={'Bucket': BUCKET_NAME,'Key': object_name},
                            ExpiresIn=expiration
                        )
        except Exception as e:
            return None

        # The response contains the presigned URL
        return response
    
def check_file_exists(bucket_name, object_name):
    try:
        s3.head_object(Bucket=bucket_name, Key=object_name)
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == '404':
            return False
        else:
            raise