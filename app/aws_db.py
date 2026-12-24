import boto3

AWS_REGION = "ap-south-1"

dynamodb = boto3.resource(
    "dynamodb",
    region_name=AWS_REGION
)

users_table = dynamodb.Table("SportSphereUsers")
events_table = dynamodb.Table("SportSphereEvents")
registrations_table = dynamodb.Table(
    "SportSphereRegistrations"
)
def test_connection():
    return users_table.table_status