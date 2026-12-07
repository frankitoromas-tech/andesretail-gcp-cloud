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
gcloud compute instance-groups managed delete mig-andesretail-web --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute health-checks delete hc-andesretail-http --project="${PROJECT_ID}" --quiet || true
gcloud compute instance-templates delete tpl-andesretail-web-v1 --project="${PROJECT_ID}" --quiet || true

echo "==> Eliminando Cloud SQL y Cloud Storage..."
gcloud sql instances delete sql-andesretail-prod --project="${PROJECT_ID}" --quiet || true
gcloud storage rm -r "gs://andesretail-assets-${PROJECT_ID}" --quiet || true

echo "==> Eliminando VPC Peering, Cloud NAT, Router, Firewall, Subredes y VPC..."
for attempt in 1 2 3 4 5; do
  if gcloud services vpc-peerings delete --service=servicenetworking.googleapis.com --network="${VPC_NAME}" --project="${PROJECT_ID}" --quiet 2>/dev/null; then
    break
  fi
  if PEER_OUT=$(gcloud services vpc-peerings list --network="${VPC_NAME}" --service=servicenetworking.googleapis.com --project="${PROJECT_ID}" --format="value(peering)" 2>/dev/null); then
    if ! printf '%s\n' "${PEER_OUT}" | grep -q .; then
      break
    fi
  fi
  echo "    Esperando liberación de VPC peering tras eliminar Cloud SQL (intento ${attempt}/5)..."
  sleep 10
done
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
ACCESS_TOKEN=$(gcloud auth print-access-token 2>/dev/null || true)
if [[ -n "${ACCESS_TOKEN}" ]]; then
  CHANNELS_JSON=$(mktemp /tmp/andes_cleanup_channels_XXXXXX.json)
  LIST_HTTP=$(curl -sS -o "${CHANNELS_JSON}" -w "%{http_code}" \
    -H "Authorization: Bearer ${ACCESS_TOKEN}" \
    "https://monitoring.googleapis.com/v3/projects/${PROJECT_ID}/notificationChannels" || true)
  if [[ "${LIST_HTTP}" =~ ^2 ]]; then
    while IFS= read -r CH_NAME; do
      [[ -z "${CH_NAME}" ]] && continue
      DEL_HTTP=$(curl -sS -o /dev/null -w "%{http_code}" -X DELETE \
        -H "Authorization: Bearer ${ACCESS_TOKEN}" \
        "https://monitoring.googleapis.com/v3/${CH_NAME}?force=true" || true)
      if [[ ! "${DEL_HTTP}" =~ ^2 ]]; then
        echo "    Aviso: no se pudo eliminar canal ${CH_NAME} (HTTP ${DEL_HTTP})." >&2
      fi
    done < <(python3 -c '
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
for ch in data.get("notificationChannels", []):
    if ch.get("type") == "email" and (ch.get("displayName") or "").startswith("Alertas AndesRetail"):
        name = ch.get("name", "")
        if name:
            print(name)
' "${CHANNELS_JSON}")
  fi
  rm -f "${CHANNELS_JSON}"
fi
for SA in sa-andesretail-web sa-perfil-netadmin sa-perfil-developer sa-perfil-auditor; do
  gcloud iam service-accounts delete "${SA}@${PROJECT_ID}.iam.gserviceaccount.com" --project="${PROJECT_ID}" --quiet || true
done
for ROLE in andesretailNetworkAdmin andesretailDeveloper andesretailAuditor; do
  gcloud iam roles delete "${ROLE}" --project="${PROJECT_ID}" --quiet || true
done

echo "==> Limpieza completada."
