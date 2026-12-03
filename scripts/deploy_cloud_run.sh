#!/usr/bin/env bash
set -euo pipefail

# Run inside Google Cloud Shell after redeeming your $100 GCP credits:
#   export GEMINI_API_KEY="your-gemini-api-key"
#   bash scripts/deploy_cloud_run.sh

PROJECT_ID="${GCP_PROJECT_ID:-$(gcloud config get-value project)}"
REGION="${GCP_REGION:-asia-south1}"
SERVICE_NAME="opspulse-live"

echo "Deploying ${SERVICE_NAME} to project=${PROJECT_ID} region=${REGION}..."
gcloud services enable run.googleapis.com cloudbuild.googleapis.com bigquery.googleapis.com firestore.googleapis.com aiplatform.googleapis.com generativelanguage.googleapis.com texttospeech.googleapis.com --project "${PROJECT_ID}"

gcloud run deploy "${SERVICE_NAME}" \
  --source . \
  --project "${PROJECT_ID}" \
  --region "${REGION}" \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_API_KEY=${GEMINI_API_KEY:-},GCP_PROJECT_ID=${PROJECT_ID}"
