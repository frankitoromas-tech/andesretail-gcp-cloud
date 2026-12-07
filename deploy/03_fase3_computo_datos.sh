#!/usr/bin/env bash
# ==============================================================================
# FASE 3: Cómputo, Autoescalado (MIG), Load Balancer, Cloud SQL y Cloud Storage
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/00_env.sh"

# Etiquetas FinOps estándar (GCP labels: minúsculas, guiones y dígitos) y metadata GCE
GCP_LABELS="proyecto=andesretail,entorno=produccion,curso=servicios-cloud,seccion=43638,equipo=grupo-3"
GCE_METADATA="app-name=andesretail-cyberdays,app-release=v2,proyecto=andesretail,entorno=produccion,curso=servicios-cloud,equipo=grupo-3,costo-centro=ecommerce"

echo "==> [Fase 3.1] Creando Bucket en Cloud Storage (${BUCKET_NAME}) con versionado y acceso uniforme"
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --project="${PROJECT_ID}" --quiet || true

gcloud storage buckets update "gs://${BUCKET_NAME}" \
  --versioning \
  --update-labels="${GCP_LABELS},capa=almacenamiento" \
  --project="${PROJECT_ID}" --quiet
gcloud storage cp "${ROOT_DIR}/app/server.py" "gs://${BUCKET_NAME}/app/server.py" --quiet
printf '{"store":"AndesRetail S.A.","campaign":"Cyber Days","region":"%s"}\n' "${REGION}" > /tmp/andes_banner.json
gcloud storage cp /tmp/andes_banner.json "gs://${BUCKET_NAME}/static/catalog_meta.json" --quiet
rm -f /tmp/andes_banner.json

retry_iam() {
  # Consistencia eventual de IAM tras crear una Service Account nueva
  local i
  for i in 1 2 3 4 5; do
    if "$@" >/dev/null; then
      return 0
    fi
    if [[ "${i}" -lt 5 ]]; then
      sleep 3
    fi
  done
  return 1
}

echo "==> [Fase 3.2] Creando Service Account de aplicación con mínimo privilegio (${SA_WEB_NAME})"
gcloud iam service-accounts create "${SA_WEB_NAME}" \
  --display-name="AndesRetail Web App Service Account" \
  --project="${PROJECT_ID}" --quiet || true

for ROLE in roles/logging.logWriter roles/monitoring.metricWriter; do
  retry_iam gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_WEB_EMAIL}" \
    --role="${ROLE}" --quiet || {
      echo "ERROR: No se pudo asignar ${ROLE} a ${SA_WEB_EMAIL} tras 5 intentos."
      exit 1
    }
done

# Principio de mínimo privilegio: acceso de lectura limitado solo al bucket del proyecto
retry_iam gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_WEB_EMAIL}" \
  --role="roles/storage.objectViewer" --quiet || {
    echo "ERROR: No se pudo asignar roles/storage.objectViewer sobre gs://${BUCKET_NAME} a ${SA_WEB_EMAIL} tras 5 intentos."
    exit 1
  }

echo "==> [Fase 3.3] Configurando Private Service Access y Cloud SQL (IP Privada, Backups 03:00)"
if ! gcloud compute addresses describe "peering-andesretail-sql" \
  --global --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud compute addresses create "peering-andesretail-sql" \
    --global \
    --purpose=VPC_PEERING \
    --prefix-length=16 \
    --network="${VPC_NAME}" \
    --project="${PROJECT_ID}" --quiet
fi

EXISTING_PEERING_RANGES=$(gcloud services vpc-peerings list \
  --network="${VPC_NAME}" \
  --service=servicenetworking.googleapis.com \
  --project="${PROJECT_ID}" \
  --format="value(reservedPeeringRanges)")

if [[ -z "${EXISTING_PEERING_RANGES}" ]]; then
  gcloud services vpc-peerings connect \
    --service=servicenetworking.googleapis.com \
    --ranges="peering-andesretail-sql" \
    --network="${VPC_NAME}" \
    --project="${PROJECT_ID}" --quiet
elif [[ "${EXISTING_PEERING_RANGES}" != *"peering-andesretail-sql"* ]]; then
  gcloud services vpc-peerings update \
    --service=servicenetworking.googleapis.com \
    --ranges="${EXISTING_PEERING_RANGES//;/,},peering-andesretail-sql" \
    --network="${VPC_NAME}" \
    --project="${PROJECT_ID}" --quiet --force
fi

sync_sql_labels() {
  # Cloud SQL GA (gcloud sql instances create/patch) no expone --labels; se sincroniza vía SQL Admin API v1beta4
  local instance_name="$1"
  local labels_csv="$2"
  local current_json desired_payload patch_resp op_name http_code access_token

  current_json=$(gcloud sql instances describe "${instance_name}" \
    --project="${PROJECT_ID}" \
    --format="json(settings.userLabels)")

  desired_payload=$(python3 -c '
import json, sys
cur = (json.loads(sys.argv[1]).get("settings") or {}).get("userLabels") or {}
desired = {}
for item in sys.argv[2].split(","):
    if "=" in item:
        k, v = item.split("=", 1)
        desired[k.strip()] = v.strip()
merged = dict(cur)
merged.update(desired)
if merged == cur:
    print("")
else:
    print(json.dumps({"settings": {"userLabels": merged}}))
' "${current_json}" "${labels_csv}")

  if [[ -z "${desired_payload}" ]]; then
    echo "    -> Etiquetas FinOps de Cloud SQL (${instance_name}) ya sincronizadas."
    return 0
  fi

  access_token=$(gcloud auth print-access-token)
  if [[ -z "${access_token}" ]]; then
    echo "ERROR: No se pudo obtener token OAuth para etiquetar ${instance_name}." >&2
    return 1
  fi

  patch_resp=$(mktemp /tmp/andes_sql_patch_XXXXXX.json)
  if ! http_code=$(curl -sS -o "${patch_resp}" -w "%{http_code}" \
    -X PATCH \
    -H "Authorization: Bearer ${access_token}" \
    -H "Content-Type: application/json" \
    -d "${desired_payload}" \
    "https://sqladmin.googleapis.com/sql/v1beta4/projects/${PROJECT_ID}/instances/${instance_name}"); then
    rm -f "${patch_resp}"
    return 1
  fi

  if [[ ! "${http_code}" =~ ^2 ]]; then
    echo "ERROR: Falló PATCH userLabels en ${instance_name} (HTTP ${http_code}):" >&2
    cat "${patch_resp}" >&2
    rm -f "${patch_resp}"
    return 1
  fi

  op_name=$(python3 -c '
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    print(json.load(f).get("name", ""))
' "${patch_resp}")
  rm -f "${patch_resp}"
  if [[ -n "${op_name}" ]]; then
    gcloud sql operations wait "${op_name}" --project="${PROJECT_ID}" --quiet >/dev/null
  fi
  echo "    -> Etiquetas FinOps aplicadas en Cloud SQL (${instance_name})."
}

if ! gcloud sql instances describe "${SQL_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud sql instances create "${SQL_INSTANCE}" \
    --database-version=MYSQL_8_0 \
    --tier=db-f1-micro \
    --region="${REGION}" \
    --network="projects/${PROJECT_ID}/global/networks/${VPC_NAME}" \
    --no-assign-ip \
    --backup-start-time=03:00 \
    --enable-bin-log \
    --project="${PROJECT_ID}" --quiet
else
  echo "    -> Instancia Cloud SQL ${SQL_INSTANCE} ya existe, reutilizando."
fi

sync_sql_labels "${SQL_INSTANCE}" "${GCP_LABELS},capa=datos"

if ! gcloud sql databases describe "${DB_NAME}" \
  --instance="${SQL_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud sql databases create "${DB_NAME}" \
    --instance="${SQL_INSTANCE}" \
    --project="${PROJECT_ID}" --quiet
fi

if ! gcloud sql users describe "${DB_USER}" --host="%" \
  --instance="${SQL_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud sql users create "${DB_USER}" \
    --instance="${SQL_INSTANCE}" \
    --host="%" \
    --password="${DB_PASS}" \
    --project="${PROJECT_ID}" --quiet
fi

SQL_PRIVATE_IP=$(gcloud sql instances describe "${SQL_INSTANCE}" \
  --project="${PROJECT_ID}" \
  --format="value(ipAddresses.filter('type=PRIVATE').slice(0,1).firstof(ipAddress))")

if [[ -z "${SQL_PRIVATE_IP}" ]]; then
  SQL_PRIVATE_IP=$(gcloud sql instances describe "${SQL_INSTANCE}" \
    --project="${PROJECT_ID}" \
    --format="value(ipAddresses[0].ipAddress)")
fi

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
APT_OK=0
for i in 1 2 3 4 5; do
  if apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-pymysql curl; then
    APT_OK=1
    break
  fi
  sleep 5
done
if [[ "\${APT_OK}" -ne 1 ]]; then
  echo "ERROR: apt-get falló tras 5 intentos (revisar Cloud NAT / DNS)." >&2
  exit 1
fi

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
  --labels="${GCP_LABELS},capa=computo" \
  --metadata="${GCE_METADATA}" \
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
  --initial-delay=180 \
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
