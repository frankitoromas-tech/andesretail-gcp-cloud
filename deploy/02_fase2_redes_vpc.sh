#!/usr/bin/env bash
# ==============================================================================
# FASE 2: Redes y Conectividad (VPC Custom, Subredes, Cloud NAT y Firewall)
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/00_env.sh"

echo "==> [Fase 2] Creando VPC personalizada: ${VPC_NAME}"
gcloud compute networks create "${VPC_NAME}" \
  --subnet-mode=custom \
  --bgp-routing-mode=regional \
  --project="${PROJECT_ID}" --quiet || true

echo "==> [Fase 2] Creando subred pública/borde (${SUBNET_PUBLIC}) y privada (${SUBNET_PRIVATE})"
gcloud compute networks subnets create "${SUBNET_PUBLIC}" \
  --network="${VPC_NAME}" \
  --region="${REGION}" \
  --range="10.10.1.0/24" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute networks subnets create "${SUBNET_PRIVATE}" \
  --network="${VPC_NAME}" \
  --region="${REGION}" \
  --range="10.10.2.0/24" \
  --enable-private-ip-google-access \
  --project="${PROJECT_ID}" --quiet || true

echo "==> [Fase 2] Configurando Cloud Router y Cloud NAT para salida segura de subred privada"
gcloud compute routers create "router-andesretail" \
  --network="${VPC_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute routers nats create "nat-andesretail-prod" \
  --router="router-andesretail" \
  --region="${REGION}" \
  --nat-all-subnet-ip-ranges \
  --auto-allocate-nat-external-ips \
  --project="${PROJECT_ID}" --quiet || true

echo "==> [Fase 2] Aplicando reglas de Firewall restrictivas (Allow LB/HC & IAP, Deny SSH Internet)"
gcloud compute firewall-rules create "fw-andesretail-allow-lb-hc" \
  --network="${VPC_NAME}" \
  --action=ALLOW \
  --direction=INGRESS \
  --rules=tcp:8080 \
  --source-ranges="130.211.0.0/22,35.191.0.0/16" \
  --target-tags="andesretail-web" \
  --priority=900 \
  --description="Permite trafico HTTP/HealthCheck unicamente desde Google Cloud Load Balancer" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute firewall-rules create "fw-andesretail-allow-iap-ssh" \
  --network="${VPC_NAME}" \
  --action=ALLOW \
  --direction=INGRESS \
  --rules=tcp:22 \
  --source-ranges="35.235.240.0/20" \
  --target-tags="andesretail-web" \
  --priority=950 \
  --description="Permite SSH administrativo unicamente via Identity-Aware Proxy (IAP)" \
  --project="${PROJECT_ID}" --quiet || true

gcloud compute firewall-rules create "fw-andesretail-deny-ssh-internet" \
  --network="${VPC_NAME}" \
  --action=DENY \
  --direction=INGRESS \
  --rules=tcp:22 \
  --source-ranges="0.0.0.0/0" \
  --priority=1000 \
  --description="Bloquea explicitamente acceso SSH directo desde Internet" \
  --project="${PROJECT_ID}" --quiet || true

echo "==> [Fase 2 COMPLETADA] VPC, subredes, Cloud NAT y Firewall configurados."
