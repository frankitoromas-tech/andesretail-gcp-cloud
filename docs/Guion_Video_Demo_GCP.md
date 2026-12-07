# Guion de Demostración en Vivo — Grupal (3 integrantes) — AndesRetail S.A.

Integrantes: **Frank Emiliano Vargas Huamán (`U23243651`)**, **Maricielo Yuriko Caballero Tirado (`U22241033`)** y **Josue Fernando Ccama Tacanahui (`U24263245`)** · Modalidad: **Grupal (3 integrantes)** · Duración sugerida: **5 a 7 minutos** · Objetivo: Demostrar en orden cada fase y cumplir los **5 criterios de la rúbrica (20/20)**.

---

## Escena 1: Fase 1 — Gobernanza y Diagrama Oficial (45 seg)
1. Mostrar brevemente el diagrama en **Draw.io** (`diagrams/andesretail_architecture.drawio`) o en el informe PDF destacando las capas: Load Balancer -> VPC Custom (`vpc-andesretail-prod`) -> Subred Pública (Cloud NAT) / Subred Privada (MIG multizona) -> Cloud SQL privado + Cloud Storage.
2. En **Google Cloud Shell**, verificar el proyecto activo y ejecutar la Fase 1:
   ```bash
   gcloud config set project TU_PROJECT_ID
   chmod +x deploy/*.sh
   ./deploy/01_fase1_gobernanza.sh
   ```

## Escena 2: Fase 2 — Redes VPC, Cloud NAT y Firewall Restrictivo (1 min)
1. Ejecutar `./deploy/02_fase2_redes_vpc.sh`.
2. En **GCP Console -> VPC Network -> `vpc-andesretail-prod`**:
   - Mostrar las subredes `subnet-public-edge` (`10.10.1.0/24`) y `subnet-private-app` (`10.10.2.0/24`).
   - Mostrar **Cloud NAT** (`nat-andesretail-prod`).
   - En **Firewall**, mostrar:
     - `fw-andesretail-allow-lb-hc` (permite tráfico solo del Load Balancer en `:8080`).
     - `fw-andesretail-allow-iap-ssh` (SSH solo por Identity-Aware Proxy `35.235.240.0/20`).
     - `fw-andesretail-deny-ssh-internet` (bloqueo explícito a `0.0.0.0/0` puerto 22).

## Escena 3: Fase 3 — Cómputo Multizona, Cloud SQL Privado y Cloud Storage (1.5 min)
1. Ejecutar `./deploy/03_fase3_computo_datos.sh` (toma ~4-6 min por la creación de Cloud SQL).
2. Abrir la IP pública del Load Balancer (`http://<LB_IP>`) en el navegador:
   - Mostrar la tienda **AndesRetail S.A.** y recargar 2–3 veces para evidenciar el balanceo entre zonas (`us-central1-a` / `us-central1-b`).
   - Señalar en la cabecera de telemetría que **Cloud SQL** aparece `CONECTADO (Cloud SQL Private IP: 10.x.x.x)` y **Cloud Storage** `CONECTADO`.
3. Mostrar en **GCP Console**:
   - **Compute Engine -> VM instances**: confirmar *External IP: None*.
   - **SQL -> `sql-andesretail-prod`**: confirmar que solo tiene IP Privada y respaldos automáticos a las 03:00.
   - **Cloud Storage**: confirmar bucket con versionado, *Uniform Bucket-Level Access* y el objeto estático `static/catalog_meta.json`.

## Escena 4: Prueba de Estrés y Autoescalado en Vivo (1.5 min)
1. Asegurar que la Fase 4 ya está desplegada (`./deploy/04_fase4_iam_monitoring.sh`) y lanzar en terminal:
   ```bash
   ./deploy/stress_test.sh
   ```
2. Mostrar en **Compute Engine -> Instance groups -> `mig-andesretail-web` -> Monitoring**:
   - La CPU supera el **70%** y el MIG escala automáticamente de **2 instancias a 3–6 instancias**.
3. Ir a **Monitoring -> Dashboards** (`AndesRetail S.A. - Producción GCP`) y **Monitoring -> Alerting** para mostrar las dos alertas activas (**CPU > 70%** y **Caída de instancias MIG < 2**) junto al **Uptime Check** (`/health`) y su notificación configurada hacia `U23243651@utp.edu.pe`.

## Escena 5: Fase 4 — Cloud IAM (Roles Personalizados) y Presupuesto (1 min)
1. En **IAM & Admin -> Roles** e **IAM & Admin -> IAM**, mostrar los 3 roles personalizados (`AndesRetail Administrador de Red`, `AndesRetail Desarrollador`, `AndesRetail Auditor`) asignados a sus respectivas identidades bajo mínimo privilegio, sin usar `Owner` ni `Editor`.
2. Mostrar la tabla de costos optimizados con **CUDs** (Tabla 5) en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf), la captura verificada en [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png) y el [resumen oficial en vivo de GCP Pricing Calculator](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D) (`$268,51 USD/mes` On-Demand frente a **`$191,24 USD/mes`** optimizado, ahorro de **`$77,27 USD/mes`** / **`28,8 %`** y gasto anual optimizado de `$2.294,88 USD/año`).

> **Al terminar de grabar:** Ejecutar `./deploy/cleanup_gcp.sh` para eliminar todos los recursos y evitar consumo de créditos.
