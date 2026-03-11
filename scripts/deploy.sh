#!/bin/bash
# SmartDoc Analyzer — Deployment Script
# Usage: bash scripts/deploy.sh
# Requires: AWS CLI configured with sandbox credentials

set -e  # exit on any error

PROJECT_NAME="smartdoc-analyzer"
REGION="us-east-1"
STACK_NAME="$PROJECT_NAME"
LAMBDA_FUNCTION_NAME="${PROJECT_NAME}-analyzer"

echo "========================================"
echo " SmartDoc Analyzer — Deploying to AWS"
echo "========================================"

# ── Step 1: Deploy CloudFormation stack (creates all AWS resources) ──
echo ""
echo "[1/3] Deploying CloudFormation stack..."
aws cloudformation deploy \
  --template-file cloudformation/template.yaml \
  --stack-name "$STACK_NAME" \
  --parameter-overrides ProjectName="$PROJECT_NAME" \
  --capabilities CAPABILITY_NAMED_IAM \
  --region "$REGION"

echo "      CloudFormation stack deployed."

# ── Step 2: Package and upload the real Lambda code ──
echo ""
echo "[2/3] Packaging and uploading Lambda function..."
cd lambda
zip -r ../lambda_package.zip handler.py
cd ..

aws lambda update-function-code \
  --function-name "$LAMBDA_FUNCTION_NAME" \
  --zip-file fileb://lambda_package.zip \
  --region "$REGION"

rm lambda_package.zip
echo "      Lambda function updated."

# ── Step 3: Print stack outputs (bucket name, API URL, etc.) ──
echo ""
echo "[3/3] Stack outputs:"
aws cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --query 'Stacks[0].Outputs' \
  --output table \
  --region "$REGION"

echo ""
echo "========================================"
echo " Deployment complete!"
echo " Upload a .txt file to the S3 bucket to"
echo " trigger analysis, then hit the API URL."
echo "========================================"
