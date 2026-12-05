#!/usr/bin/env bash
# ==============================================================================
# AndesRetail S.A. - Limpieza Segura de Recursos GCP (Evitar cargos post-demo)
# ==============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-us-central1}"
VPC_NAME="vpc-andesretail-prod"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: Define PROJECT_ID o ejecuta 'gcloud config set project TU_PROJECT_ID'."
  exit 1
fi

echo "==> Eliminando Load Balancer y MIG en ${PROJECT_ID}..."
gcloud compute forwarding-rules delete fr-andesretail-http --global --project="${PROJECT_ID}" --quiet || true
gcloud compute target-http-proxies delete proxy-andesretail-http --project="${PROJECT_ID}" --quiet || true
gcloud compute url-maps delete urlmap-andesretail --project="${PROJECT_ID}" --quiet || true
gcloud compute backend-services delete bs-andesretail-web --global --project="${PROJECT_ID}" --quiet || true
gcloud compute health-checks delete hc-andesretail-http --project="${PROJECT_ID}" --quiet || true
gcloud compute instance-groups managed delete mig-andesretail-web --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute instance-templates delete tpl-andesretail-web-v1 --project="${PROJECT_ID}" --quiet || true

echo "==> Eliminando Cloud SQL y Cloud Storage..."
gcloud sql instances delete sql-andesretail-prod --project="${PROJECT_ID}" --quiet || true
gcloud storage rm -r "gs://andesretail-assets-${PROJECT_ID}" --quiet || true

echo "==> Eliminando VPC Peering, Cloud NAT, Router, Firewall, Subredes y VPC..."
gcloud services vpc-peerings delete --service=servicenetworking.googleapis.com --network="${VPC_NAME}" --project="${PROJECT_ID}" --quiet || true
gcloud compute addresses delete peering-andesretail-sql --global --project="${PROJECT_ID}" --quiet || true
gcloud compute routers nats delete nat-andesretail-prod --router=router-andesretail --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute routers delete router-andesretail --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute firewall-rules delete fw-andesretail-allow-lb-hc fw-andesretail-allow-iap-ssh fw-andesretail-deny-ssh-internet --project="${PROJECT_ID}" --quiet || true
gcloud compute networks subnets delete subnet-public-edge subnet-private-app --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute networks delete "${VPC_NAME}" --project="${PROJECT_ID}" --quiet || true

echo "==> Eliminando recursos de Cloud Monitoring, IAM Custom Roles y Service Accounts..."
for DASH in $(gcloud monitoring dashboards list --project="${PROJECT_ID}" --filter='displayName="AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)"' --format="value(name)" 2>/dev/null || true); do
  gcloud monitoring dashboards delete "${DASH}" --project="${PROJECT_ID}" --quiet || true
done
for POL in $(gcloud monitoring policies list --project="${PROJECT_ID}" --filter='displayName:"AndesRetail"' --format="value(name)" 2>/dev/null || true); do
  gcloud monitoring policies delete "${POL}" --project="${PROJECT_ID}" --quiet || true
done
for UP in $(gcloud monitoring uptime list-configs --project="${PROJECT_ID}" --filter='displayName="uptime-andesretail-lb"' --format="value(name)" 2>/dev/null || true); do
  gcloud monitoring uptime delete "${UP}" --project="${PROJECT_ID}" --quiet || true
done
for SA in sa-andesretail-web sa-perfil-netadmin sa-perfil-developer sa-perfil-auditor; do
  gcloud iam service-accounts delete "${SA}@${PROJECT_ID}.iam.gserviceaccount.com" --project="${PROJECT_ID}" --quiet || true
done
for ROLE in andesretailNetworkAdmin andesretailDeveloper andesretailAuditor; do
  gcloud iam roles delete "${ROLE}" --project="${PROJECT_ID}" --quiet || true
done

echo "==> Limpieza completada."
