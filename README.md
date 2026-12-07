# AndesRetail S.A.: Infraestructura Empresarial en Google Cloud Platform

Proyecto integrador de migración y modernización de infraestructura *On-Premise* hacia **Google Cloud Platform (GCP)** en la región `us-central1`.

| Campo | Detalle |
| --- | --- |
| **Universidad** | Universidad Tecnológica del Perú (UTP) · Virtual |
| **Curso** | Servicios Cloud |
| **Sección** | 43638 / Virtual en vivo |
| **Docente** | Christian Alonso Vega Cervantes |
| **Estudiantes** | Frank Emiliano Vargas Huamán (`U23243651` · `U23243651@utp.edu.pe`)<br>Maricielo Yuriko Caballero Tirado (`U22241033` · `U22241033@utp.edu.pe`)<br>Josue Fernando Ccama Tacanahui (`U24263245` · `U24263245@utp.edu.pe`) |
| **Modalidad** | Grupal (3 integrantes) |

---

## Contexto y Solución Implementada

AndesRetail S.A. opera una tienda de comercio electrónico sobre servidores físicos locales que colapsan durante campañas de picos de tráfico (*Cyber Days*), carecen de redundancia multizona y mantienen copias de respaldo vulnerables sin cifrado ni recuperación puntual.

La infraestructura diseñada traslada la plataforma a **GCP (`us-central1`)** con separación estricta de capas:

- **Red privada y perímetro (`vpc-andesretail-prod`):** VPC personalizada con subred de borde (`10.10.1.0/24`) para `router-andesretail` y `nat-andesretail-prod`, y subred privada (`10.10.2.0/24`) con *Private Google Access* para cómputo sin IPs públicas externas. El firewall habilita TCP `:8080` únicamente desde los rangos de Google Cloud Load Balancing (`130.211.0.0/22`, `35.191.0.0/16`), restringe SSH `:22` a Identity-Aware Proxy (`35.235.240.0/20`) y bloquea explícitamente `:22` desde `0.0.0.0/0`.
- **Cómputo elástico y balanceo:** Grupo de Instancias Administradas regional (`mig-andesretail-web`, plantilla `tpl-andesretail-web-v1` en Debian 12, `e2-micro`, `--no-address`) distribuido entre `us-central1-a`, `us-central1-b` y `us-central1-c`, con mínimo 2 y máximo 6 réplicas, autoescalado al superar **70 % de CPU** (*cool-down* de 90 s) y *health check* HTTP (`/health`) detrás de un Global External HTTP Load Balancer (`fr-andesretail-http`).
- **Persistencia gestionada:** Cloud SQL MySQL 8.0 (`sql-andesretail-prod`, `db-f1-micro` en despliegue de prueba) conectado por *Private Service Access* (`/16` `peering-andesretail-sql`) sin IP pública (`--no-assign-ip`), respaldos diarios a las `03:00` y *binary logging*, junto a un bucket Cloud Storage (`andesretail-assets-project-6cbcc010-facf-444e-a88`) con versionado y *Uniform Bucket-Level Access*.
- **Gobierno IAM y observabilidad:** Tres roles personalizados de mínimo privilegio (`andesretailNetworkAdmin`, `andesretailDeveloper`, `andesretailAuditor`), cuenta de servicio de ejecución `sa-andesretail-web`, tablero personalizado en Cloud Monitoring, *Uptime Check* cada 60 s y dos alertas activas (CPU > 70 % e instancias < 2) notificadas por correo.
- **Optimización FinOps:** En la cotización oficial verificada en vivo con **Google Cloud Pricing Calculator** (`us-central1`), la aplicación de *Committed Use Discounts* (CUDs a 1 año en Compute Engine y Cloud SQL), programación horaria en Dev/QA (`240 h/mes`) y reglas *Lifecycle* hacia Nearline reduce el costo mensual de **$268,51 USD/mes** (*On-Demand*) a **$191,24 USD/mes** optimizado, generando un ahorro neto de **$77,27 USD/mes** (**28,8 %**; gasto anual optimizado de **$2.294,88 USD/año**; detalle en [docs/Informe_Tecnico_AndesRetail_GCP.pdf](docs/Informe_Tecnico_AndesRetail_GCP.pdf) y captura en [docs/evidencia_pricing_calculator.png](docs/evidencia_pricing_calculator.png)):
  - Resumen oficial: [Google Cloud Pricing Calculator: Estimate Summary](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D)
  - Calculadora interactiva: [Google Cloud Pricing Calculator: Interactive Link](https://cloud.google.com/products/calculator?dl=CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg)

---

## Diagramas de Arquitectura y Seguridad

### Arquitectura Multi-Zona y Flujo de Tráfico
![Arquitectura GCP](diagrams/andesretail_architecture.png)

### Seguridad Perimetral (Firewall) y Segregación en Cloud IAM
![Seguridad Firewall e IAM](diagrams/andesretail_security_iam.png)

### Evidencia Oficial en Google Cloud Pricing Calculator (`us-central1`)
![Evidencia GCP Pricing Calculator](docs/evidencia_pricing_calculator.png)

### Evidencia Web en Vivo y Observabilidad (`project-6cbcc010-facf-444e-a88`)
- **Proyecto GCP:** `project-6cbcc010-facf-444e-a88` (`us-central1`) | **Load Balancer (`fr-andesretail-http`):** `http://136.81.11.13` | **Cloud SQL Private IP:** `10.121.0.3`
- **Cloud Monitoring Dashboard:** [AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88) (`projects/475091095904/dashboards/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d`)

![Evidencia Web en vivo via Global HTTP LB](docs/evidencia_web_lb.png)

---

## Estructura del Repositorio

| Ruta | Descripción |
| --- | --- |
| `app/` | Servicio web en Python (`app/server.py`) con catálogo conectado a Cloud SQL, verificación de Cloud Storage y endpoints `/`, `/health`, `/api/catalog` y `/stress`. |
| `deploy/` | Scripts Bash por fases (`00_env.sh`, `01_fase1_gobernanza.sh` a `04_fase4_iam_monitoring.sh`), orquestador (`deploy_gcp.sh`), prueba de estrés (`stress_test.sh`) y limpieza (`cleanup_gcp.sh`). |
| `diagrams/` | Diagramas exportados en PNG y SVG (`andesretail_architecture.*`, `andesretail_security_iam.*`), fuente editable (`andesretail_architecture.drawio`) y generador (`build_diagram.py`). |
| `docs/` | Guía original del curso (`Guia_Proyecto_Servicios_Cloud.pdf`), informe técnico final APA 7 (`Informe_Tecnico_AndesRetail_GCP.pdf`), generador (`build_report.py`), logo institucional (`logo_utp.svg`), evidencia oficial de costos (`evidencia_pricing_calculator.png`), captura web en vivo (`evidencia_web_lb.png`) y guion de demo (`Guion_Video_Demo_GCP.md`). |
| `monitoring/` | Definiciones JSON para Cloud Monitoring: tablero operativo (`dashboard.json`) y políticas de alerta (`alert_cpu_high.json`, `alert_instance_down.json`). |

---

## Guía de Ejecución Paso a Paso en GCP

### Requisitos previos
1. Contar con un proyecto GCP con **facturación o créditos educativos activos** y `gcloud` CLI autenticado (o ejecutar directamente desde **Google Cloud Shell**).
2. Seleccionar el proyecto activo y otorgar permisos de ejecución a los scripts:

```bash
gcloud config set project project-6cbcc010-facf-444e-a88
chmod +x deploy/*.sh
```

> Opcional: exporta `DB_PASS`, `REGION` (por defecto `us-central1`) o `NOTIFICATION_EMAIL` (por defecto `U23243651@utp.edu.pe`) antes de ejecutar las fases si deseas sobreescribir los valores de `deploy/00_env.sh`.

### Secuencia ordenada de despliegue

1. **Fase 1: Gobernanza y habilitación de APIs**
   Verifica que el proyecto tenga facturación habilitada y activa las 9 APIs necesarias (`compute`, `sqladmin`, `servicenetworking`, `storage`, `monitoring`, `logging`, `iam`, `iap`, `cloudresourcemanager`):
   ```bash
   ./deploy/01_fase1_gobernanza.sh
   ```

2. **Fase 2: Redes VPC, Cloud NAT y Firewall restrictivo**
   Crea `vpc-andesretail-prod`, las subredes `subnet-public-edge` y `subnet-private-app`, `router-andesretail`, `nat-andesretail-prod` y las tres reglas de firewall (LB/Health Check, IAP SSH y bloqueo SSH desde Internet):
   ```bash
   ./deploy/02_fase2_redes_vpc.sh
   ```

3. **Fase 3: Cómputo multizona, Load Balancer, Cloud SQL privado y Cloud Storage**
   Crea el bucket versionado, la cuenta de servicio `sa-andesretail-web`, el enlace privado VPC Peering, la instancia Cloud SQL `sql-andesretail-prod`, la plantilla inmutable, el MIG multizona `mig-andesretail-web` (2–6 instancias, CPU > 70 %) y el balanceador global HTTP (`fr-andesretail-http`):
   ```bash
   ./deploy/03_fase3_computo_datos.sh
   ```
   *(Provisionar Cloud SQL y propagar el Load Balancer toma aproximadamente 4 a 6 minutos).*

4. **Fase 4: Cloud IAM granular y Cloud Monitoring**
   Crea los roles personalizados (`andesretailNetworkAdmin`, `andesretailDeveloper`, `andesretailAuditor`), sus identidades `sa-perfil-*`, el canal de notificación por correo, el tablero (`monitoring/dashboard.json`), las dos alertas y el *Uptime Check* contra `/health`:
   ```bash
   ./deploy/04_fase4_iam_monitoring.sh
   ```

   *(Alternativa en un comando para las fases 1 a 4: `./deploy/deploy_gcp.sh`)*.

5. **Prueba de estrés y validación de autoescalado**
   Envía carga concurrente contra `http://136.81.11.13/stress?n=25000` (24 hilos durante 300 s por defecto) e imprime cada 15 s el número de réplicas activas en `mig-andesretail-web`:
   ```bash
   ./deploy/stress_test.sh
   ```

6. **Limpieza de recursos (post-demostración)**
   Elimina Load Balancer, MIG, plantilla, Cloud SQL, bucket, red VPC, reglas de firewall, alertas, tablero, cuentas de servicio y roles personalizados para evitar consumo de créditos:
   ```bash
   ./deploy/cleanup_gcp.sh
   ```

---

## Estado de Entregables

| Entregable / Componente | Estado | Detalle |
| --- | --- | --- |
| Código de aplicación e infraestructura (`app/`, `deploy/`, `monitoring/`) | Completado localmente | Servicio web en Python, scripts declarativos por fase, prueba de estrés y definiciones JSON de monitoreo listos para ejecutar. |
| Diagramas oficiales (`diagrams/`) | Completado localmente | Topología GCP y matriz Firewall/IAM en `.png`, `.svg` y fuente `.drawio`. |
| Informe Técnico de Arquitectura (`docs/Informe_Tecnico_AndesRetail_GCP.pdf`) | Completado localmente | Documento APA 7 de 10 páginas con análisis, tablas de red/firewall/IAM y comparativa FinOps. |
| Guion de demostración (`docs/Guion_Video_Demo_GCP.md`) | Completado localmente | Secuencia cronometrada de 5 escenas para sustentación grupal de 3 integrantes (5–7 min). |
| Evidencia y cotización oficial en GCP Pricing Calculator (`docs/evidencia_pricing_calculator.png`) | Completado | Cotización en vivo verificada en `us-central1` (`$268,51 USD/mes` On-Demand vs. `$191,24 USD/mes` optimizado; ahorro de `$77,27 USD/mes` / `28,8 %`, `$2.294,88 USD/año`) con [resumen oficial](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D) y [calculadora interactiva](https://cloud.google.com/products/calculator?dl=CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg). |
| Despliegue real y prueba de estrés en GCP | Completado | Despliegue en vivo verificado en `project-6cbcc010-facf-444e-a88` (`http://136.81.11.13`, Cloud SQL privado `10.121.0.3`, IAM granular y *Uptime Check* `6/6` regiones `150/150` exitosos); `stress_test.sh` escaló `mig-andesretail-web` automáticamente `2 -> 4 -> 6` (`273,76 %` pico de CPU en Cloud Monitoring, retorno a `2` tras *cool-down*). |
| Video Demo en vivo en GCP Console / Cloud Shell | Listo para grabar | Entorno en vivo activo en GCP y guion grupal cronometrado en [docs/Guion_Video_Demo_GCP.md](docs/Guion_Video_Demo_GCP.md) para grabar los 5–7 minutos (3 integrantes). |
