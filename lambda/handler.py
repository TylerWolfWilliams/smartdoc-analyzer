import boto3
import json
import os
import uuid
from decimal import Decimal
from datetime import datetime

REGION = os.environ.get('AWS_REGION', 'us-east-1')
TABLE_NAME = os.environ['DYNAMODB_TABLE']
MODEL_ID = 'anthropic.claude-3-haiku-20240307-v1:0'

s3 = boto3.client('s3')
bedrock = boto3.client('bedrock-runtime', region_name=REGION)
dynamodb = boto3.resource('dynamodb', region_name=REGION)
table = dynamodb.Table(TABLE_NAME)


# DynamoDB returns Decimal types — this helper lets us JSON serialize them
class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def analyze_document(event, context):
    """Triggered by S3 upload. Reads the file, calls Bedrock, stores result in DynamoDB."""
    for record in event['Records']:
        bucket = record['s3']['bucket']['name']
        key = record['s3']['object']['key']

        print(f"Processing file: s3://{bucket}/{key}")

        # Read the uploaded file from S3
        obj = s3.get_object(Bucket=bucket, Key=key)
        content = obj['Body'].read().decode('utf-8')

        # Build prompt for Bedrock (Claude)
        prompt = f"""You are a document analyst. Analyze the following document and respond with ONLY a valid JSON object containing:
- "summary": A 2-3 sentence summary of the document
- "key_topics": A list of 3-5 main topics or themes
- "entities": A list of important names, organizations, or dates mentioned
- "sentiment": Overall tone (positive / neutral / negative)

Document:
{content[:4000]}

Respond ONLY with valid JSON. No explanation, no markdown, just the JSON object."""

        # Call Amazon Bedrock (Claude 3 Haiku)
        response = bedrock.invoke_model(
            modelId=MODEL_ID,
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "messages": [{"role": "user", "content": prompt}]
            }),
            contentType='application/json',
            accept='application/json'
        )

        result = json.loads(response['body'].read())
        analysis_text = result['content'][0]['text']

        # Parse the JSON response from Claude
        try:
            analysis = json.loads(analysis_text)
        except json.JSONDecodeError:
            analysis = {"raw_analysis": analysis_text}

        # Store result in DynamoDB
        item_id = str(uuid.uuid4())
        table.put_item(Item={
            'id': item_id,
            'filename': key,
            'bucket': bucket,
            'analysis': analysis,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'completed'
        })

        print(f"Stored analysis for {key} with id={item_id}")

    return {'statusCode': 200, 'body': 'Analysis complete'}


def get_results(event, context):
    """API Gateway handler — returns analysis results from DynamoDB."""
    http_method = event.get('httpMethod', 'GET')
    path = event.get('path', '/')
    path_params = event.get('pathParameters') or {}

    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*'
    }

    # GET /results — list all results
    if http_method == 'GET' and path.rstrip('/') == '/results':
        response = table.scan(Limit=50)
        items = response.get('Items', [])
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'count': len(items), 'results': items}, cls=DecimalEncoder)
        }

    # GET /results/{id} — get a specific result
    if http_method == 'GET' and path_params.get('id'):
        item_id = path_params['id']
        response = table.get_item(Key={'id': item_id})
        item = response.get('Item')
        if not item:
            return {'statusCode': 404, 'headers': headers, 'body': json.dumps({'error': 'Not found'})}
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(item, cls=DecimalEncoder)
        }

    return {
        'statusCode': 400,
        'headers': headers,
        'body': json.dumps({'error': 'Invalid request. Use GET /results or GET /results/{id}'})
    }


def lambda_handler(event, context):
    """Entry point — routes S3 events to analysis, API Gateway events to query."""
    # S3 trigger
    if 'Records' in event and event['Records'][0].get('eventSource') == 'aws:s3':
        return analyze_document(event, context)
    # API Gateway trigger
    return get_results(event, context)
