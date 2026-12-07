# Guion de Demostración en Vivo: AndesRetail S.A. (Equipo de 3 Integrantes)

- **Curso y Modalidad:** Servicios Cloud (Sección 43638 · UTP Virtual) · **Equipo de 3 integrantes** · **Duración sugerida:** 5 a 7 minutos
- **Proyecto GCP:** `project-6cbcc010-facf-444e-a88` (región `us-central1`)
- **Objetivo:** Demostrar en orden cronológico las Fases 1 a 4, la prueba de estrés y la limpieza, cubriendo los **5 criterios de la rúbrica (20/20)**.

| Integrante | Código y Correo UTP | Escenas Asignadas | Criterios de Rúbrica |
| --- | --- | --- | --- |
| **Frank Emiliano Vargas Huamán** | `U23243651` · `U23243651@utp.edu.pe` | Escenas 1 y 2 | Criterios 1 y 2 (Arquitectura, Gobernanza y VPC) |
| **Maricielo Yuriko Caballero Tirado** | `U22241033` · `U22241033@utp.edu.pe` | Escenas 3 y 4 | Criterios 3 y 4 (Cómputo, Datos, Estrés y Monitoring) |
| **Josue Fernando Ccama Tacanahui** | `U24263245` · `U24263245@utp.edu.pe` | Escena 5 y Cierre | Criterios 4 y 5 (Cloud IAM, FinOps Tabla 5 y Limpieza) |

---

## Escena 1 (Fase 1): Gobernanza y Diagrama Oficial (45 seg · Frank Vargas)
1. Mostrar [andesretail_architecture.drawio](../diagrams/andesretail_architecture.drawio) (o [andesretail_architecture.png](../diagrams/andesretail_architecture.png) / Figura 1 en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf)) recorriendo el flujo de tráfico: Usuario -> Global External HTTP Load Balancer (`fr-andesretail-http`) -> VPC Custom (`vpc-andesretail-prod`) -> Subred Pública (`subnet-public-edge`, `router-andesretail` + `nat-andesretail-prod`) / Subred Privada (`subnet-private-app`, MIG multizona `mig-andesretail-web`) -> Cloud SQL MySQL 8.0 privado (`sql-andesretail-prod` por *Private Service Access*) + Cloud Storage (`andesretail-assets-project-6cbcc010-facf-444e-a88`).
2. En **Google Cloud Shell**, fijar el proyecto activo, otorgar permisos y ejecutar la Fase 1:
   ```bash
   gcloud config set project project-6cbcc010-facf-444e-a88
   chmod +x deploy/*.sh
   ./deploy/01_fase1_gobernanza.sh
   ```
3. **Verificación:** Confirmar facturación activa (`billingEnabled=True`), región `us-central1` y habilitación de las 9 APIs (`compute`, `sqladmin`, `servicenetworking`, `storage`, `monitoring`, `logging`, `iam`, `iap`, `cloudresourcemanager`).

## Escena 2 (Fase 2): Redes VPC, Cloud NAT y Firewall Restrictivo (1 min · Frank Vargas)
1. Ejecutar `./deploy/02_fase2_redes_vpc.sh`.
2. En **GCP Console -> VPC Network -> `vpc-andesretail-prod`** (`--subnet-mode=custom`, BGP `regional`), validar:
   - **Subredes:** `subnet-public-edge` (`10.10.1.0/24`) y `subnet-private-app` (`10.10.2.0/24`, con *Private IP Google Access* activo).
   - **Cloud NAT:** `nat-andesretail-prod` en `router-andesretail` para salida controlada desde la subred privada.
   - **Firewall** (etiqueta `andesretail-web` en reglas `ALLOW`):
     - `fw-andesretail-allow-lb-hc` (prioridad `900`, `ALLOW`, `tcp:8080`, orígenes `130.211.0.0/22` y `35.191.0.0/16`).
     - `fw-andesretail-allow-iap-ssh` (prioridad `950`, `ALLOW`, `tcp:22`, origen Identity-Aware Proxy `35.235.240.0/20`).
     - `fw-andesretail-deny-ssh-internet` (prioridad `1000`, `DENY`, `tcp:22`, origen `0.0.0.0/0`).

## Escena 3 (Fase 3): Cómputo Multizona, Cloud SQL Privado y Cloud Storage (1.5 min · Maricielo Caballero)
1. Ejecutar `./deploy/03_fase3_computo_datos.sh` (~4–6 min por Cloud SQL y ~3–5 min de propagación del Load Balancer; alternativa para desplegar Fases 1–4 de una vez: `./deploy/deploy_gcp.sh`).
2. Abrir `http://136.81.11.13` (`fr-andesretail-http`) en el navegador y comprobar:
   - Plataforma **AndesRetail Cyber Days** (tema editorial con `Cotizador Rápido`, filtros de catálogo y selector `Modo oscuro`), endpoint `/health` (`status: UP`) y `/api/catalog` (4 productos servidos desde MySQL).
   - Pulsar **Probar balanceo MIG** (o recargar 2–3 veces) para evidenciar rotación sin cortes entre instancias y zonas (`us-central1-a`, `us-central1-b`, `us-central1-c`).
   - En el panel **Infraestructura Cloud Activa**: `project-6cbcc010-facf-444e-a88`, `Cloud SQL (IP privada): CONECTADO (Cloud SQL Private IP: 10.121.0.3)` y `Bucket Cloud Storage: CONECTADO (gs://andesretail-assets-project-6cbcc010-facf-444e-a88 · 2 objetos)`.
3. Confirmar en **GCP Console**:
   - **Compute Engine -> VM instances / Instance groups:** VMs `e2-micro` (Debian 12, plantilla `tpl-andesretail-web-v1`) con *External IP: None*, en `mig-andesretail-web` (`2–6` réplicas, *health check* `hc-andesretail-http` en `:8080/health`, autoescalado `CPU > 70%`, *cool-down* `90 s`).
   - **SQL -> `sql-andesretail-prod`:** MySQL 8.0 (`db-f1-micro`), solo IP privada vía `peering-andesretail-sql` (`/16`), base `andesretail_db`, respaldos diarios a las `03:00` y *binary logging* activo.
   - **Cloud Storage:** bucket `andesretail-assets-project-6cbcc010-facf-444e-a88` con versionado, *Uniform Bucket-Level Access* y objetos `app/server.py` + `static/catalog_meta.json`, leído por `sa-andesretail-web` (`roles/storage.objectViewer` acotado al bucket).

## Escena 4: Fase 4 (Monitoring) y Prueba de Estrés en Vivo (1.5 min · Maricielo Caballero)
1. Desplegar la Fase 4 antes de la carga (por defecto `deploy/00_env.sh` asigna `NOTIFICATION_EMAIL=U23243651@utp.edu.pe`, ajustable con `export NOTIFICATION_EMAIL=...` a cualquiera de los tres correos del equipo) y lanzar la prueba de estrés:
   ```bash
   # Opcional: export NOTIFICATION_EMAIL="U22241033@utp.edu.pe"  # o U23243651@utp.edu.pe / U24263245@utp.edu.pe
   ./deploy/04_fase4_iam_monitoring.sh
   ./deploy/stress_test.sh
   ```
   - `stress_test.sh` envía tráfico con `24` hilos durante `300 s` a `http://136.81.11.13/stress?n=25000` e imprime cada `15 s` el número de réplicas activas en `mig-andesretail-web`.
2. En **Compute Engine -> Instance groups -> `mig-andesretail-web` -> Monitoring**, verificar que la CPU supera el **70 %** y el MIG escala automáticamente de `2` hasta `3–6` instancias.
3. En **Monitoring**:
   - **Dashboards:** abrir `AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)` (CPU MIG, Peticiones/Latencia LB, Tamaño del MIG y CPU/Conexiones Cloud SQL).
   - **Alerting & Uptime Checks:** mostrar las dos alertas activas (`AndesRetail - Alerta Saturación CPU > 70% (MIG)` y `AndesRetail - Alerta Caída de Instancias (MIG < 2)`), el *Uptime Check* `uptime-andesretail-lb` (`:80/health` cada `1 min`) y el canal de notificación por correo (`Alertas AndesRetail`).

## Escena 5: Fase 4 (Cloud IAM) y Presupuesto FinOps (1 min · Josue Ccama)
1. En **IAM & Admin -> Roles** e **IAM & Admin -> IAM** (apoyándose en [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png)), mostrar los 3 roles personalizados bajo mínimo privilegio sin usar `Owner` ni `Editor`:
   - `AndesRetail Administrador de Red` (`andesretailNetworkAdmin`) -> `sa-perfil-netadmin@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - `AndesRetail Desarrollador` (`andesretailDeveloper`) -> `sa-perfil-developer@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - `AndesRetail Auditor` (`andesretailAuditor`) -> `sa-perfil-auditor@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - Junto con `sa-andesretail-web` acotado a `roles/logging.logWriter`, `roles/monitoring.metricWriter` y `roles/storage.objectViewer` en el bucket.
2. Mostrar la **Tabla 5** en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf), la captura verificada [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png) y el enlace en vivo [Google Cloud Pricing Calculator: Estimate Summary](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D) ([Calculadora interactiva](https://cloud.google.com/products/calculator?dl=CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg)):
   - En `us-central1`, el costo mensual baja de **`$268,51 USD/mes`** (*On-Demand*) a **`$191,24 USD/mes`** optimizado mediante **CUDs a 1 año** (`Compute Engine 2 × e2-standard-2` y `Cloud SQL db-standard-2`), encendido programado `240 h/mes` en Dev/QA (`e2-medium`) y *Lifecycle* a Nearline en Cloud Storage.
   - **Ahorro neto:** **`$77,27 USD/mes`** (**`28,8 %`**) y gasto anual optimizado de **`$2.294,88 USD/año`** (ahorro anual de `$927,24 USD/año`; el despliegue de prueba académica con `e2-micro` y `db-f1-micro` consume ~$0,05 USD/hora).

---

## Cierre Post-Grabación: Limpieza de Recursos (`deploy/cleanup_gcp.sh`)
Al concluir la grabación, ejecutar `./deploy/cleanup_gcp.sh` para eliminar en orden Load Balancer (`fr-andesretail-http`, proxy, URL map, backend service y health check), `mig-andesretail-web`, `tpl-andesretail-web-v1`, `sql-andesretail-prod`, bucket `gs://andesretail-assets-project-6cbcc010-facf-444e-a88`, VPC Peering, Cloud NAT, Router, reglas de firewall, subredes, `vpc-andesretail-prod`, recursos de Monitoring, las 4 cuentas de servicio y los 3 roles personalizados hasta confirmar `==> Limpieza completada.`.
