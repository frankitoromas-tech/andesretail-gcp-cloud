#!/usr/bin/env bash
# ==============================================================================
# FASE 1: Diseño de Arquitectura y Gobernanza (APIs y Estructura del Proyecto)
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/00_env.sh"

echo "==> [Fase 1] Verificando facturación y configurando proyecto GCP: ${PROJECT_ID} (${REGION})"
BILLING_OK=$(gcloud billing projects describe "${PROJECT_ID}" --format="value(billingEnabled)" 2>/dev/null || true)
if [[ "${BILLING_OK}" != "True" ]]; then
  echo "ERROR: El proyecto '${PROJECT_ID}' no tiene facturación activa (billingEnabled=${BILLING_OK:-false})."
  echo "Vincula una cuenta de facturación o créditos en https://console.cloud.google.com/billing antes de continuar."
  exit 1
fi

gcloud config set compute/region "${REGION}" --quiet

echo "==> [Fase 1] Habilitando APIs de arquitectura empresarial..."
gcloud services enable \
  compute.googleapis.com \
  sqladmin.googleapis.com \
  servicenetworking.googleapis.com \
  storage.googleapis.com \
  monitoring.googleapis.com \
  logging.googleapis.com \
  iam.googleapis.com \
  iap.googleapis.com \
  cloudresourcemanager.googleapis.com \
  --project="${PROJECT_ID}" --quiet

echo "==> [Fase 1 COMPLETADA] APIs activas. Diagrama editable en diagrams/andesretail_architecture.drawio."
