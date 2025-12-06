import boto3
import os

class StorageClient:
    def __init__(self):
        self.s3 = boto3.client(
            's3',
            endpoint_url=os.getenv('S3_ENDPOINT_URL'),
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
        )
        self.bucket = os.getenv('S3_BUCKET', 'genuity-data')

    def upload_file(self, file_path: str, object_name: str):
        self.s3.upload_file(file_path, self.bucket, object_name)

    def download_file(self, object_name: str, file_path: str):
        self.s3.download_file(self.bucket, object_name, file_path)
