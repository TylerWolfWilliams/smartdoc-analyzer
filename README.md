# SmartDoc Analyzer

An event-driven, serverless AI pipeline that automatically analyzes text documents using Amazon Bedrock (Claude) and stores the results for querying via a REST API.

## Real-World Use Case

Organizations receive large volumes of unstructured text — reports, feedback forms, support tickets, research notes. Manually reading and summarizing these is slow and expensive. SmartDoc Analyzer automates this: drop a file into S3 and within seconds you get a structured AI-generated summary, topic extraction, entity recognition, and sentiment score — all queryable via API.

---

## Architecture

```
User uploads .txt file
        │
        ▼
┌───────────────┐   S3 ObjectCreated   ┌─────────────────────┐
│               │  ─────────────────▶  │                     │
│   Amazon S3   │                      │   AWS Lambda        │
│   (Bucket)    │                      │   (analyzer fn)     │
│               │                      │                     │
└───────────────┘                      └──────────┬──────────┘
                                                   │
                              ┌────────────────────┤
                              │                    │
                    ┌─────────▼──────┐   ┌─────────▼──────────┐
                    │                │   │                     │
                    │ Amazon Bedrock │   │  Amazon DynamoDB    │
                    │ Claude 3 Haiku │   │  (results table)    │
                    │ (AI Analysis)  │   │                     │
                    └────────────────┘   └─────────▲──────────┘
                                                   │
                                        ┌──────────┴──────────┐
                                        │                     │
                                        │   AWS Lambda        │
                              ┌────────▶│   (same fn, GET)    │
                              │         │                     │
                    ┌─────────┴──────┐  └─────────────────────┘
                    │                │
                    │  API Gateway   │
                    │  REST API      │  ◀── User queries results
                    │  GET /results  │
                    └────────────────┘
```

---

## AWS Services Used

| Service | Purpose |
|---|---|
| **Amazon S3** | Stores uploaded documents; triggers Lambda on upload |
| **AWS Lambda** | Serverless compute — runs analysis logic and API handler |
| **Amazon Bedrock** | Calls Claude 3 Haiku to summarize and extract document info |
| **Amazon DynamoDB** | Stores analysis results; fast key-value lookups |
| **Amazon API Gateway** | REST API for querying stored results |
| **AWS IAM** | Least-privilege roles/policies for Lambda |
| **AWS CloudFormation** | Infrastructure as Code — all resources defined in one template |

---

## Project Structure

```
capstone/
├── README.md                        # This file
├── lambda/
│   └── handler.py                   # Lambda function (S3 trigger + API handler)
├── cloudformation/
│   └── template.yaml                # All AWS resources defined as IaC
└── scripts/
    └── deploy.sh                    # Deploys stack + uploads Lambda code
```

---

## Setup & Deployment

### Prerequisites
- AWS CLI installed and configured with your sandbox credentials
- Bedrock model access enabled for `anthropic.claude-3-haiku-20240307-v1:0` in your region

### Deploy

```bash
bash scripts/deploy.sh
```

This will:
1. Create all AWS resources via CloudFormation
2. Upload the real Lambda code
3. Print the S3 bucket name and API endpoint

### Test It

1. Upload a `.txt` file to the S3 bucket printed in the outputs:
   ```bash
   aws s3 cp my_document.txt s3://smartdoc-analyzer-documents-<your-account-id>/
   ```

2. Query the results API (URL printed in outputs):
   ```bash
   curl https://<api-id>.execute-api.us-east-1.amazonaws.com/prod/results
   ```

### Teardown

```bash
# Empty the bucket first (required before CloudFormation can delete it)
aws s3 rm s3://smartdoc-analyzer-documents-<your-account-id>/ --recursive

# Delete the stack (removes all resources)
aws cloudformation delete-stack --stack-name smartdoc-analyzer --region us-east-1
```

---

## What Claude Returns

For each uploaded document, Bedrock returns structured JSON like:

```json
{
  "summary": "This document outlines Q3 revenue results for the western region...",
  "key_topics": ["revenue", "sales performance", "regional targets", "Q3"],
  "entities": ["Western Region", "Q3 2024", "Sarah Johnson"],
  "sentiment": "positive"
}
```

This is stored in DynamoDB alongside the filename and timestamp.
