#!/usr/bin/env bash
# ==============================================================================
# AndesRetail S.A. - Orquestador Completo en Orden (Fases 1 -> 2 -> 3 -> 4)
# ==============================================================================
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bash "${SCRIPT_DIR}/01_fase1_gobernanza.sh"
bash "${SCRIPT_DIR}/02_fase2_redes_vpc.sh"
bash "${SCRIPT_DIR}/03_fase3_computo_datos.sh"
bash "${SCRIPT_DIR}/04_fase4_iam_monitoring.sh"
