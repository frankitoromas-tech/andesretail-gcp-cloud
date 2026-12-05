#!/usr/bin/env bash
# ==============================================================================
# FASE 3: Cómputo, Autoescalado (MIG), Load Balancer, Cloud SQL y Cloud Storage
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/00_env.sh"

echo "==> [Fase 3.1] Creando Bucket en Cloud Storage (${BUCKET_NAME}) con versionado y acceso uniforme"
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --project="${PROJECT_ID}" --quiet || true

gcloud storage buckets update "gs://${BUCKET_NAME}" --versioning --quiet
gcloud storage cp "${ROOT_DIR}/app/server.py" "gs://${BUCKET_NAME}/app/server.py" --quiet
printf '{"store":"AndesRetail S.A.","campaign":"Cyber Days","region":"%s"}\n' "${REGION}" > /tmp/andes_banner.json
gcloud storage cp /tmp/andes_banner.json "gs://${BUCKET_NAME}/static/catalog_meta.json" --quiet
rm -f /tmp/andes_banner.json

echo "==> [Fase 3.2] Creando Service Account de aplicación con mínimo privilegio (${SA_WEB_NAME})"
gcloud iam service-accounts create "${SA_WEB_NAME}" \
  --display-name="AndesRetail Web App Service Account" \
  --project="${PROJECT_ID}" --quiet || true

for ROLE in roles/logging.logWriter roles/monitoring.metricWriter; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_WEB_EMAIL}" \
    --role="${ROLE}" --quiet >/dev/null
done

# Principio de mínimo privilegio: acceso de lectura limitado solo al bucket del proyecto
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_WEB_EMAIL}" \
  --role="roles/storage.objectViewer" --quiet >/dev/null

echo "==> [Fase 3.3] Configurando Private Service Access y Cloud SQL (IP Privada, Backups 03:00)"
gcloud compute addresses create "peering-andesretail-sql" \
  --global \
  --purpose=VPC_PEERING \
  --prefix-length=16 \
  --network="${VPC_NAME}" \
  --project="${PROJECT_ID}" --quiet || true

gcloud services vpc-peerings connect \
  --service=servicenetworking.googleapis.com \
  --ranges="peering-andesretail-sql" \
  --network="${VPC_NAME}" \
  --project="${PROJECT_ID}" --quiet || true

gcloud sql instances create "${SQL_INSTANCE}" \
  --database-version=MYSQL_8_0 \
  --tier=db-f1-micro \
  --region="${REGION}" \
  --network="projects/${PROJECT_ID}/global/networks/${VPC_NAME}" \
  --no-assign-ip \
  --backup-start-time=03:00 \
  --enable-bin-log \
  --project="${PROJECT_ID}" --quiet || true

gcloud sql databases create "${DB_NAME}" \
  --instance="${SQL_INSTANCE}" \
  --project="${PROJECT_ID}" --quiet || true

gcloud sql users create "${DB_USER}" \
  --instance="${SQL_INSTANCE}" \
  --host="%" \
  --password="${DB_PASS}" \
  --project="${PROJECT_ID}" --quiet || true

SQL_PRIVATE_IP=$(gcloud sql instances describe "${SQL_INSTANCE}" \
  --project="${PROJECT_ID}" \
  --format="value(ipAddresses[0].ipAddress)")

if [[ -z "${SQL_PRIVATE_IP}" ]]; then
  echo "ERROR: No se pudo obtener la IP privada de Cloud SQL (${SQL_INSTANCE})."
  exit 1
fi
echo "    -> Cloud SQL IP Privada asignada: ${SQL_PRIVATE_IP}"

echo "==> [Fase 3.4] Creando Instance Template (sin IP pública, conectado a Cloud SQL privado)"
STARTUP_FILE=$(mktemp /tmp/andesretail_startup_XXXXXX.sh)
trap 'rm -f "${STARTUP_FILE}"' EXIT

cat > "${STARTUP_FILE}" << EOF
#!/bin/bash
set -euo pipefail

# Reintentos ante convergencia inicial de Cloud NAT en VMs sin IP pública
for i in 1 2 3 4 5; do
  if apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-pymysql curl; then
    break
  fi
  sleep 5
done

mkdir -p /opt/andesretail
TOKEN=\$(curl -s -f -H "Metadata-Flavor: Google" "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
curl -s -f --retry 5 -H "Authorization: Bearer \${TOKEN}" \
  "https://storage.googleapis.com/storage/v1/b/${BUCKET_NAME}/o/app%2Fserver.py?alt=media" \
  -o /opt/andesretail/server.py

cat > /etc/default/andesretail << 'ENVEOF'
PORT=8080
GCP_PROJECT=${PROJECT_ID}
DB_HOST=${SQL_PRIVATE_IP}
DB_USER=${DB_USER}
DB_PASS=${DB_PASS}
DB_NAME=${DB_NAME}
BUCKET_NAME=${BUCKET_NAME}
ENVEOF
chmod 600 /etc/default/andesretail

cat > /etc/systemd/system/andesretail.service << 'SVCEOF'
[Unit]
Description=AndesRetail Web Service
After=network-online.target
Wants=network-online.target

[Service]
EnvironmentFile=/etc/default/andesretail
ExecStart=/usr/bin/python3 /opt/andesretail/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl daemon-reload
systemctl enable --now andesretail.service
EOF

gcloud compute instance-templates create "tpl-andesretail-web-v1" \
  --machine-type=e2-micro \
  --subnet="${SUBNET_PRIVATE}" \
  --no-address \
  --region="${REGION}" \
  --tags="andesretail-web" \
  --service-account="${SA_WEB_EMAIL}" \
  --scopes=cloud-platform \
  --image-family=debian-12 \
  --image-project=debian-cloud \
  --metadata-from-file=startup-script="${STARTUP_FILE}" \
  --project="${PROJECT_ID}" --quiet || true

echo "==> [Fase 3.5] Creando Health Check, MIG Multizona (Autohealing + Autoescalado CPU > 70%)"
gcloud compute health-checks create http "hc-andesretail-http" \
  --port=8080 \
  --request-path="/health" \
  --check-interval=10s \
  --timeout=5s \
  --healthy-threshold=2 \
  --unhealthy-threshold=3 \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute instance-groups managed create "mig-andesretail-web" \
  --template="tpl-andesretail-web-v1" \
  --size=2 \
  --region="${REGION}" \
  --zones="${REGION}-a,${REGION}-b,${REGION}-c" \
  --health-check="hc-andesretail-http" \
  --initial-delay=120 \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute instance-groups managed set-named-ports "mig-andesretail-web" \
  --named-ports="http:8080" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" --quiet

gcloud compute instance-groups managed set-autoscaling "mig-andesretail-web" \
  --region="${REGION}" \
  --min-num-replicas=2 \
  --max-num-replicas=6 \
  --target-cpu-utilization=0.70 \
  --cool-down-period=90 \
  --project="${PROJECT_ID}" --quiet

echo "==> [Fase 3.6] Creando Global External HTTP Load Balancer"
gcloud compute backend-services create "bs-andesretail-web" \
  --protocol=HTTP \
  --port-name=http \
  --health-checks="hc-andesretail-http" \
  --global \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute backend-services add-backend "bs-andesretail-web" \
  --instance-group="mig-andesretail-web" \
  --instance-group-region="${REGION}" \
  --balancing-mode=UTILIZATION \
  --max-utilization=0.8 \
  --global \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute url-maps create "urlmap-andesretail" \
  --default-service="bs-andesretail-web" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute target-http-proxies create "proxy-andesretail-http" \
  --url-map="urlmap-andesretail" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute forwarding-rules create "fr-andesretail-http" \
  --global \
  --target-http-proxy="proxy-andesretail-http" \
  --ports=80 \
  --project="${PROJECT_ID}" --quiet || true

LB_IP=$(gcloud compute forwarding-rules describe "fr-andesretail-http" --global --format="value(IPAddress)" --project="${PROJECT_ID}")
echo "==> [Fase 3 COMPLETADA] Load Balancer disponible en: http://${LB_IP}"
echo "    (Nota: El Load Balancer tarda ~3 a 5 minutos en propagar y marcar backends saludables)."
