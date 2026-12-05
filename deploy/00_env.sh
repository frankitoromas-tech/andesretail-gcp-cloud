#!/usr/bin/env bash
# Variables compartidas para todas las fases del proyecto AndesRetail S.A. en GCP
export PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
export REGION="${REGION:-us-central1}"
export VPC_NAME="vpc-andesretail-prod"
export SUBNET_PUBLIC="subnet-public-edge"
export SUBNET_PRIVATE="subnet-private-app"
export BUCKET_NAME="andesretail-assets-${PROJECT_ID}"
export SQL_INSTANCE="sql-andesretail-prod"
export DB_NAME="andesretail_db"
export DB_USER="andes_app"
export DB_PASS="${DB_PASS:-AndesRetail2026!}"
export SA_WEB_NAME="sa-andesretail-web"
export SA_WEB_EMAIL="${SA_WEB_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
export NOTIFICATION_EMAIL="${NOTIFICATION_EMAIL:-U23243651@utp.edu.pe}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: No hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
  exit 1
fi
