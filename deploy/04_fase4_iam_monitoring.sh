#!/usr/bin/env bash
# ==============================================================================
# FASE 4: Seguridad (Cloud IAM Granular/Personalizado) y Observabilidad
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/00_env.sh"

echo "==> [Fase 4.1] Creando Roles Personalizados (Custom Roles) en Cloud IAM"
gcloud iam roles create "andesretailNetworkAdmin" \
  --project="${PROJECT_ID}" \
  --title="AndesRetail Administrador de Red" \
  --description="Gestion granular de VPC, subredes, Cloud NAT y firewall sin acceso a datos" \
  --permissions="compute.networks.get,compute.networks.list,compute.networks.updatePolicy,compute.subnetworks.get,compute.subnetworks.list,compute.subnetworks.create,compute.subnetworks.update,compute.firewalls.get,compute.firewalls.list,compute.firewalls.create,compute.firewalls.update,compute.firewalls.delete,compute.routers.get,compute.routers.list,compute.routers.create,compute.routers.update" \
  --stage="GA" --quiet || true

gcloud iam roles create "andesretailDeveloper" \
  --project="${PROJECT_ID}" \
  --title="AndesRetail Desarrollador" \
  --description="Despliegue de instancias, plantillas y objetos en Cloud Storage sin modificar IAM ni red" \
  --permissions="compute.instances.get,compute.instances.list,compute.instanceTemplates.get,compute.instanceTemplates.list,compute.instanceTemplates.create,compute.instanceGroupManagers.get,compute.instanceGroupManagers.list,compute.instanceGroupManagers.update,storage.buckets.get,storage.objects.get,storage.objects.list,storage.objects.create,storage.objects.delete" \
  --stage="GA" --quiet || true

gcloud iam roles create "andesretailAuditor" \
  --project="${PROJECT_ID}" \
  --title="AndesRetail Auditor" \
  --description="Solo lectura de configuraciones, metricas, politicas IAM y registros de auditoria" \
  --permissions="compute.instances.get,compute.instances.list,compute.networks.get,compute.networks.list,compute.subnetworks.list,compute.firewalls.list,monitoring.timeSeries.list,monitoring.alertPolicies.list,monitoring.dashboards.list,monitoring.uptimeCheckConfigs.list,logging.logEntries.list,iam.roles.list,resourcemanager.projects.getIamPolicy" \
  --stage="GA" --quiet || true

echo "==> [Fase 4.2] Creando identidades de perfil y vinculando roles personalizados (Mínimo Privilegio)"
declare -A PROFILES=(
  ["sa-perfil-netadmin"]="projects/${PROJECT_ID}/roles/andesretailNetworkAdmin"
  ["sa-perfil-developer"]="projects/${PROJECT_ID}/roles/andesretailDeveloper"
  ["sa-perfil-auditor"]="projects/${PROJECT_ID}/roles/andesretailAuditor"
)

for SA in "${!PROFILES[@]}"; do
  SA_EMAIL="${SA}@${PROJECT_ID}.iam.gserviceaccount.com"
  if ! gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    gcloud iam service-accounts create "${SA}" \
      --display-name="Perfil ${SA} (AndesRetail)" \
      --project="${PROJECT_ID}" --quiet
  fi
  IAM_BOUND=0
  for attempt in 1 2 3 4 5; do
    if gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
      --member="serviceAccount:${SA_EMAIL}" \
      --role="${PROFILES[$SA]}" --quiet >/dev/null; then
      IAM_BOUND=1
      break
    fi
    echo "    Esperando propagación IAM para ${SA_EMAIL} (intento ${attempt}/5)..."
    sleep 3
  done
  if [[ "${IAM_BOUND}" -ne 1 ]]; then
    echo "ERROR: No se pudo vincular el rol ${PROFILES[$SA]} a ${SA_EMAIL} tras 5 intentos." >&2
    exit 1
  fi
done

echo "==> [Fase 4.3] Creando Canal de Notificación, Dashboard, Uptime Check y Alertas"
ACCESS_TOKEN=$(gcloud auth print-access-token)
if [[ -z "${ACCESS_TOKEN}" ]]; then
  echo "ERROR: No se pudo obtener token OAuth con gcloud auth print-access-token." >&2
  exit 1
fi

MONITORING_CHANNELS_API="https://monitoring.googleapis.com/v3/projects/${PROJECT_ID}/notificationChannels"
CHANNELS_LIST_JSON=$(mktemp /tmp/andes_channels_list_XXXXXX.json)
LIST_HTTP=$(curl -sS -o "${CHANNELS_LIST_JSON}" -w "%{http_code}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  "${MONITORING_CHANNELS_API}")
if [[ ! "${LIST_HTTP}" =~ ^2 ]]; then
  echo "ERROR: Falló GET ${MONITORING_CHANNELS_API} (HTTP ${LIST_HTTP}):" >&2
  cat "${CHANNELS_LIST_JSON}" >&2
  rm -f "${CHANNELS_LIST_JSON}"
  exit 1
fi

CHANNEL_ID=$(python3 -c '
import json, sys
email = sys.argv[2]
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
for ch in data.get("notificationChannels", []):
    if ch.get("type") != "email":
        continue
    labels = ch.get("labels") or {}
    if labels.get("email_address") == email or labels.get("emailAddress") == email:
        print(ch.get("name", ""))
        break
' "${CHANNELS_LIST_JSON}" "${NOTIFICATION_EMAIL}")
rm -f "${CHANNELS_LIST_JSON}"

if [[ -z "${CHANNEL_ID}" ]]; then
  CHANNEL_REQ_JSON=$(mktemp /tmp/andes_channel_req_XXXXXX.json)
  CHANNEL_RESP_JSON=$(mktemp /tmp/andes_channel_resp_XXXXXX.json)
  python3 -c '
import json, sys
email = sys.argv[1]
payload = {
    "type": "email",
    "displayName": f"Alertas AndesRetail ({email})",
    "labels": {"email_address": email},
    "enabled": True,
}
with open(sys.argv[2], "w", encoding="utf-8") as f:
    json.dump(payload, f)
' "${NOTIFICATION_EMAIL}" "${CHANNEL_REQ_JSON}"
  CREATE_HTTP=$(curl -sS -o "${CHANNEL_RESP_JSON}" -w "%{http_code}" \
    -X POST \
    -H "Authorization: Bearer ${ACCESS_TOKEN}" \
    -H "Content-Type: application/json" \
    -d @"${CHANNEL_REQ_JSON}" \
    "${MONITORING_CHANNELS_API}")
  if [[ ! "${CREATE_HTTP}" =~ ^2 ]]; then
    echo "ERROR: Falló POST ${MONITORING_CHANNELS_API} (HTTP ${CREATE_HTTP}):" >&2
    cat "${CHANNEL_RESP_JSON}" >&2
    rm -f "${CHANNEL_REQ_JSON}" "${CHANNEL_RESP_JSON}"
    exit 1
  fi
  CHANNEL_ID=$(python3 -c '
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
print(data.get("name", ""))
' "${CHANNEL_RESP_JSON}")
  rm -f "${CHANNEL_REQ_JSON}" "${CHANNEL_RESP_JSON}"
fi

if [[ -z "${CHANNEL_ID}" ]]; then
  echo "ERROR: CHANNEL_ID está vacío; abortando creación de políticas de alerta sin canal de notificación." >&2
  exit 1
fi
echo "    Canal de notificación activo: ${CHANNEL_ID}"

EXISTING_DASH=$(gcloud monitoring dashboards list \
  --project="${PROJECT_ID}" \
  --filter='displayName="AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)"' \
  --format="value(name)" 2>/dev/null | head -n 1 || true)
if [[ -z "${EXISTING_DASH}" ]]; then
  gcloud monitoring dashboards create \
    --config-from-file="${ROOT_DIR}/monitoring/dashboard.json" \
    --project="${PROJECT_ID}" --quiet
fi

for POLICY_FILE in "${ROOT_DIR}/monitoring/alert_cpu_high.json" "${ROOT_DIR}/monitoring/alert_instance_down.json"; do
  TMP_POLICY=$(mktemp /tmp/andes_policy_XXXXXX.json)
  python3 -c "
import json, sys
with open(sys.argv[1], 'r', encoding='utf-8') as f:
    data = json.load(f)
ch = sys.argv[2]
if not ch:
    raise SystemExit('ERROR: notification channel vacío')
data['notificationChannels'] = [ch]
with open(sys.argv[3], 'w', encoding='utf-8') as f:
    json.dump(data, f)
" "${POLICY_FILE}" "${CHANNEL_ID}" "${TMP_POLICY}"
  PNAME=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['displayName'])" "${POLICY_FILE}")
  EXISTS=$(gcloud monitoring policies list --project="${PROJECT_ID}" --filter="displayName=\"${PNAME}\"" --format="value(name)" 2>/dev/null | head -n 1 || true)
  if [[ -z "${EXISTS}" ]]; then
    gcloud monitoring policies create --policy-from-file="${TMP_POLICY}" --project="${PROJECT_ID}" --quiet
  fi
  rm -f "${TMP_POLICY}"
done

LB_IP=$(gcloud compute forwarding-rules describe "fr-andesretail-http" --global --format="value(IPAddress)" --project="${PROJECT_ID}" 2>/dev/null || true)
if [[ -n "${LB_IP}" ]]; then
  EXISTING_UPTIME=$(gcloud monitoring uptime list-configs --project="${PROJECT_ID}" --filter='displayName="uptime-andesretail-lb"' --format="value(name)" 2>/dev/null | head -n 1 || true)
  if [[ -z "${EXISTING_UPTIME}" ]]; then
    gcloud monitoring uptime create "uptime-andesretail-lb" \
      --resource-type="uptime-url" \
      --resource-labels="host=${LB_IP},project_id=${PROJECT_ID}" \
      --protocol="http" \
      --path="/health" \
      --port=80 \
      --period=1 \
      --timeout=10 \
      --project="${PROJECT_ID}" --quiet || true
  fi
fi

echo "==> [Fase 4 COMPLETADA] Roles personalizados IAM, Canal de Notificación, Uptime Check, Dashboard y Alertas activas."
