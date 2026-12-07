#!/usr/bin/env bash
# ==============================================================================
# AndesRetail S.A. - Prueba de Estrés HTTP para Validar Autoescalado (CPU > 70%)
# ==============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-us-central1}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: Define PROJECT_ID o ejecuta 'gcloud config set project TU_PROJECT_ID'."
  exit 1
fi

LB_IP="${1:-$(gcloud compute forwarding-rules describe fr-andesretail-http --global --format='value(IPAddress)' --project="${PROJECT_ID}")}"
CONCURRENCY="${CONCURRENCY:-24}"
DURATION_SEC="${DURATION_SEC:-300}"

echo "==> Iniciando prueba de estrés contra http://${LB_IP}/stress?n=25000"
echo "==> Concurrencia: ${CONCURRENCY} hilos | Duración: ${DURATION_SEC} segundos"
echo "==> Observa el aumento de instancias en GCP Console -> Compute Engine -> Instance Groups (mig-andesretail-web)"

END_TIME=$((SECONDS + DURATION_SEC))
worker() {
  while [ $SECONDS -lt $END_TIME ]; do
    curl -s --connect-timeout 5 --max-time 25 -o /dev/null "http://${LB_IP}/stress?n=25000" || true
  done
}

for _ in $(seq 1 "${CONCURRENCY}"); do
  worker &
done

while [ $SECONDS -lt $END_TIME ]; do
  COUNT=$(gcloud compute instance-groups managed list-instances mig-andesretail-web --region="${REGION}" --project="${PROJECT_ID}" --format="value(name)" 2>/dev/null | wc -l)
  echo "[$(date +%H:%M:%S)] Instancias activas en MIG: ${COUNT}"
  sleep 15
done

wait
echo "==> Prueba de estrés finalizada."
