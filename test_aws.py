import boto3

dynamodb = boto3.resource(
    "dynamodb",
    region_name="ap-south-1"
)

try:
    table = dynamodb.Table("SportSphereUsers")

    response = table.table_status

    print("DynamoDB connection successful!")
    print("Table status:", response)

except Exception as e:
    print("Connection failed:", e)