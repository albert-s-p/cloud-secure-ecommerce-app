import boto3
import os
from dotenv import load_dotenv

load_dotenv()

s3 = boto3.client(
    's3',
    region_name           = os.getenv('AWS_REGION'),
    aws_access_key_id     = os.getenv('AWS_ACCESS_KEY'),
    aws_secret_access_key = os.getenv('AWS_SECRET_KEY')
)

bucket = os.getenv('AWS_BUCKET')

print("Deleting all images from S3...")
print("=" * 40)

objects = s3.list_objects_v2(Bucket=bucket, Prefix='products/')

if 'Contents' in objects:
    for obj in objects['Contents']:
        s3.delete_object(Bucket=bucket, Key=obj['Key'])
        print(f"Deleted: {obj['Key']}")
    print("=" * 40)
    print("All images deleted!")
else:
    print("No images found in S3!")