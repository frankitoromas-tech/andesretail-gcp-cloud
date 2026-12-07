# Guion de Demostración en Vivo y Guía de Exposición: AndesRetail S.A. (Equipo de 3 Integrantes)

- **Curso y Modalidad:** Servicios Cloud (Sección 43638 · UTP Virtual en vivo) · **Docente:** Christian Alonso Vega Cervantes · **Equipo:** 3 integrantes · **Duración sugerida:** 5 a 7 minutos (más ronda de sustentación)
- **Proyecto GCP:** `project-6cbcc010-facf-444e-a88` (región `us-central1`) · **Load Balancer (`fr-andesretail-http`):** `http://136.81.11.13` · **Cloud SQL Privada:** `10.121.0.3`
- **Dashboard en Vivo:** [AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88)
- **Propósito Dual:** Sirve tanto como **guion cronometrado del video demo** como **guía ejecutiva de exposición y sustentación oral** ("listo para la exposición"), cubriendo las **4 Fases técnicas oficiales** de [Guia_Proyecto_Servicios_Cloud.pdf](Guia_Proyecto_Servicios_Cloud.pdf), las **7 Etapas Operativas del Ciclo Cloud** y los **5 criterios de la rúbrica (20/20)**.

## Equipo de 3 Integrantes y Asignación de Escenas

| Integrante | Código y Correo UTP | Escenas Asignadas | Fases UTP / Etapas Operativas | Criterios de Rúbrica |
| --- | --- | --- | --- | --- |
| **Frank Emiliano Vargas Huamán** | `U23243651` · `U23243651@utp.edu.pe` | Escenas 1 y 2 | Fases 1 y 2 · Etapas 1 y 2 | Criterios 1 y 2 (Arquitectura, Gobernanza, VPC, NAT y Firewall) |
| **Maricielo Yuriko Caballero Tirado** | `U22241033` · `U22241033@utp.edu.pe` | Escenas 3 y 4 | Fases 3 y 4 (observabilidad) · Etapas 3, 4 y 6 | Criterios 3 y 4 (Cómputo MIG/LB, Datos, Metadata, Estrés y Monitoring) |
| **Josue Fernando Ccama Tacanahui** | `U24263245` · `U24263245@utp.edu.pe` | Escena 5 y Cierre | Fase 4 (IAM/FinOps) · Etapas 5 y 7 | Criterios 4 y 5 (Cloud IAM, Etiquetado FinOps, Tabla 5 y Limpieza) |

## Correspondencia: 4 Fases Oficiales UTP vs. 7 Etapas Operativas del Ciclo Cloud

La [Guia_Proyecto_Servicios_Cloud.pdf](Guia_Proyecto_Servicios_Cloud.pdf) agrupa el proyecto en **4 Fases técnicas** de diseño y evaluación; en despliegue y exposición oral se desglosan en **7 Etapas Operativas** continuas (documentadas también en [README.md](../README.md) y en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf)):

| Fase Oficial (Guía UTP) | Etapas Operativas del Ciclo Cloud | Escena / Scripts / Artefactos Clave | Expositor |
| --- | --- | --- | --- |
| **Fase 1:** Diseño de Arquitectura y Gobernanza | **1. Gobernanza y APIs** | Escena 1 · [01_fase1_gobernanza.sh](../deploy/01_fase1_gobernanza.sh), [andesretail_architecture.drawio](../diagrams/andesretail_architecture.drawio) | Frank Vargas |
| **Fase 2:** Redes y Conectividad | **2. Red VPC, Cloud NAT y Firewall** | Escena 2 · [02_fase2_redes_vpc.sh](../deploy/02_fase2_redes_vpc.sh) | Frank Vargas |
| **Fase 3:** Cómputo, Autoescalado y Datos | **3. Cómputo Elástico MIG/LB** | Escena 3 · [03_fase3_computo_datos.sh](../deploy/03_fase3_computo_datos.sh) (`tpl-andesretail-web-v1`, `mig-andesretail-web`, `fr-andesretail-http`) | Maricielo Caballero |
| **Fase 3:** Cómputo, Autoescalado y Datos | **4. Persistencia Privada Cloud SQL y Storage** | Escena 3 · [03_fase3_computo_datos.sh](../deploy/03_fase3_computo_datos.sh) (`sql-andesretail-prod`, `peering-andesretail-sql`, `gs://andesretail-assets-project-6cbcc010-facf-444e-a88`) | Maricielo Caballero |
| **Fase 4:** Seguridad, Observabilidad y Presupuesto | **5. IAM Granular y Etiquetado FinOps** | Escena 5 · [04_fase4_iam_monitoring.sh](../deploy/04_fase4_iam_monitoring.sh), [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png), etiquetas FinOps en Bucket, Cloud SQL y Template | Josue Ccama |
| **Fase 4:** Seguridad, Observabilidad y Presupuesto | **6. Observabilidad, Metadata de Instancia y Pruebas de Estrés** | Escena 4 · [04_fase4_iam_monitoring.sh](../deploy/04_fase4_iam_monitoring.sh), [stress_test.sh](../deploy/stress_test.sh), [server.py](../app/server.py) (`/api/metadata`, `/api/catalog`, `/health`) | Maricielo Caballero |
| **Fase 4:** Seguridad, Observabilidad y Presupuesto | **7. Optimización FinOps, Limpieza y Sustentación** | Escena 5 y Cierre · [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png), [cleanup_gcp.sh](../deploy/cleanup_gcp.sh) y Banco de Preguntas (Criterio 5) | Josue Ccama (sustentación grupal) |

---

## Checklist Previo (30 seg antes de grabar o exponer)

1. Abrir en el navegador: `http://136.81.11.13`, `GCP Console -> VPC Network`, `Compute Engine -> Instance groups -> mig-andesretail-web`, `Cloud Monitoring -> Dashboards`, `IAM & Admin -> Roles` y [Resumen oficial en GCP Pricing Calculator](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D).
2. En **Google Cloud Shell** (o terminal local autenticada), fijar el proyecto y confirmar disponibilidad inmediata del balanceador:
   ```bash
   gcloud config set project project-6cbcc010-facf-444e-a88
   curl -s http://136.81.11.13/health
   ```

---

## Escena 1 (Fase 1 · Etapa 1): Gobernanza, APIs y Diagrama Oficial (45 seg · Frank Vargas)

- **Qué decir al exponer:** "AndesRetail S.A. presentaba caídas en Cyber Days y respaldos vulnerables en su servidor local. Migramos bajo un modelo *Lift-and-Modernize* hacia `us-central1` en GCP usando Compute Engine con MIG multizona, manteniendo control directo del sistema operativo Debian 12 sin la sobrecarga operativa inicial de Kubernetes."
1. Mostrar [andesretail_architecture.drawio](../diagrams/andesretail_architecture.drawio) (o [andesretail_architecture.png](../diagrams/andesretail_architecture.png) / Figura 1 en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf)) recorriendo el flujo de tráfico: Usuario -> Global External HTTP Load Balancer (`fr-andesretail-http`) -> VPC Custom (`vpc-andesretail-prod`) -> Subred Pública (`subnet-public-edge`, `router-andesretail` + `nat-andesretail-prod`) / Subred Privada (`subnet-private-app`, MIG multizona `mig-andesretail-web`) -> Cloud SQL MySQL 8.0 privado (`sql-andesretail-prod` por *Private Service Access*) + Cloud Storage (`andesretail-assets-project-6cbcc010-facf-444e-a88`).
2. En **Google Cloud Shell**, fijar el proyecto activo, otorgar permisos y ejecutar [01_fase1_gobernanza.sh](../deploy/01_fase1_gobernanza.sh):
   ```bash
   gcloud config set project project-6cbcc010-facf-444e-a88
   chmod +x deploy/*.sh
   ./deploy/01_fase1_gobernanza.sh
   ```
3. **Verificación:** Confirmar facturación activa (`billingEnabled=True`), región `us-central1` y habilitación de las 9 APIs (`compute`, `sqladmin`, `servicenetworking`, `storage`, `monitoring`, `logging`, `iam`, `iap`, `cloudresourcemanager`).

## Escena 2 (Fase 2 · Etapa 2): Red VPC, Cloud NAT, Firewall y Pruebas Negativas (1 min · Frank Vargas)

- **Qué decir al exponer:** "Reemplazamos la red `default` por una VPC personalizada con aislamiento estricto: las instancias web viven en subred privada sin IP pública, descargan actualizaciones vía Cloud NAT, consumen APIs de Google mediante *Private Google Access* y solo aceptan tráfico desde el balanceador o administración por túnel IAP."
1. Ejecutar [02_fase2_redes_vpc.sh](../deploy/02_fase2_redes_vpc.sh).
2. En **GCP Console -> VPC Network -> `vpc-andesretail-prod`** (`--subnet-mode=custom`, BGP `regional`), validar:
   - **Subredes:** `subnet-public-edge` (`10.10.1.0/24`) y `subnet-private-app` (`10.10.2.0/24`, con *Private IP Google Access* activo).
   - **Cloud NAT:** `nat-andesretail-prod` en `router-andesretail` para salida controlada desde la subred privada.
   - **Firewall** (etiqueta de red `andesretail-web` en reglas `ALLOW`):
     - `fw-andesretail-allow-lb-hc` (prioridad `900`, `ALLOW`, `tcp:8080`, orígenes `130.211.0.0/22` y `35.191.0.0/16`).
     - `fw-andesretail-allow-iap-ssh` (prioridad `950`, `ALLOW`, `tcp:22`, origen Identity-Aware Proxy `35.235.240.0/20`).
     - `fw-andesretail-deny-ssh-internet` (prioridad `1000`, `DENY`, `tcp:22`, origen `0.0.0.0/0`).
3. **Pruebas negativas de seguridad perimetral en vivo (bloqueo `:22` y `:8080`):** Confirmar en terminal que la IP pública del balanceador (`136.81.11.13`) únicamente responde por HTTP `:80`, mientras que el acceso directo al puerto interno `:8080` y al puerto SSH `:22` expira por bloqueo perimetral (`timeout 3s`):
   ```bash
   curl -I -s --connect-timeout 3 http://136.81.11.13/health | head -n 1
   curl -sS --connect-timeout 3 http://136.81.11.13:8080/health || echo "BLOQUEADO: puerto 8080 no expuesto al exterior"
   timeout 3 bash -c "</dev/tcp/136.81.11.13/22" 2>/dev/null && echo "ABIERTO" || echo "BLOQUEADO: puerto 22 denegado"
   ```

## Escena 3 (Fase 3 · Etapas 3 y 4): Cómputo Elástico MIG/LB, Metadata, Cloud SQL y Storage (1.5 min · Maricielo Caballero)

- **Qué decir al exponer:** "Cada réplica del MIG arranca desde una plantilla inmutable sin IP pública, descarga la aplicación desde Cloud Storage con el token OAuth de `sa-andesretail-web` y lee el catálogo desde Cloud SQL privado (`10.121.0.3`). Además, la propia interfaz expone en tiempo real la metadata de Compute Engine y las fichas técnicas del inventario."
1. Ejecutar [03_fase3_computo_datos.sh](../deploy/03_fase3_computo_datos.sh) (~4–6 min por Cloud SQL y ~3–5 min de propagación del Load Balancer; alternativa para desplegar Fases 1–4 de una vez: [deploy_gcp.sh](../deploy/deploy_gcp.sh)).
2. Abrir `http://136.81.11.13` (`fr-andesretail-http`) en el navegador (ver [evidencia_web_lb.png](evidencia_web_lb.png)) y comprobar:
   - **Portal AndesRetail Cyber Days:** tema editorial con `Modo oscuro` / `Modo claro`, buscador/filtros por categoría y **Cotizador Rápido** (Subtotal, IGV 18 % y Total PEN).
   - **Catálogo Cloud SQL y Ficha técnica (`AR-101` a `AR-104`):** validar los 4 productos desde MySQL (`AR-101` Laptop Pro Andes 15", `AR-102` Monitor 4K UltraWide 34", `AR-103` Teclado Mecánico Wireless, `AR-104` SSD NVMe 2TB Enterprise), abrir el panel **"Ficha técnica"** en un SKU para mostrar especificaciones de hardware (procesador/panel/switches/PCIe, garantía) y etiquetas funcionales de producto.
   - **Balanceo y Metadata en UI:** pulsar **Probar balanceo MIG** (2–3 veces) para evidenciar rotación sin cortes entre instancias y zonas (`us-central1-a`, `us-central1-b`, `us-central1-c`). En el panel **Infraestructura Cloud Activa**, señalar `project-6cbcc010-facf-444e-a88`, `Cloud SQL (IP privada): CONECTADO (Cloud SQL Private IP: 10.121.0.3)`, `Bucket Cloud Storage: CONECTADO (gs://andesretail-assets-project-6cbcc010-facf-444e-a88 · 2 objetos)` y la sección **Metadata de Cómputo y Etiquetas GCP** (`e2-micro`, plataforma CPU física, `instance/id`, IP interna sin IP pública, tag `andesretail-web` y etiquetas FinOps).
3. **Verificación en vivo de endpoints JSON y Metadata Compute Engine (en Cloud Shell):**
   ```bash
   curl -s http://136.81.11.13/health
   curl -s http://136.81.11.13/api/catalog
   curl -s http://136.81.11.13/api/metadata
   gcloud compute instances list --project=project-6cbcc010-facf-444e-a88
   ```
   - Confirmar en `/api/metadata` y en `gcloud compute instances list`: `machine-type: e2-micro`, `cpu-platform`, `instance/id`, `INTERNAL_IP` (`10.10.2.x`) con `EXTERNAL_IP` vacía (`--no-address`), y network tag `andesretail-web`.
4. Confirmar en **GCP Console**:
   - **Compute Engine -> VM instances / Instance groups:** VMs `e2-micro` (Debian 12, plantilla `tpl-andesretail-web-v1`) con *External IP: None*, en `mig-andesretail-web` (`2–6` réplicas, *health check* `hc-andesretail-http` en `:8080/health`, `initialDelaySec=180`, autoescalado `CPU > 70%`, *cool-down* `90 s`).
   - **SQL -> `sql-andesretail-prod`:** MySQL 8.0 (`db-f1-micro`), solo IP privada (`10.121.0.3`) vía `peering-andesretail-sql` (`/16`), base `andesretail_db`, respaldos diarios a las `03:00` y *binary logging* activo.
   - **Cloud Storage:** bucket `andesretail-assets-project-6cbcc010-facf-444e-a88` con versionado, *Uniform Bucket-Level Access* y objetos `app/server.py` + `static/catalog_meta.json`, leído por `sa-andesretail-web` (`roles/storage.objectViewer` acotado al bucket).

## Escena 4 (Fase 4 · Etapa 6): Observabilidad, Uptime Check y Prueba de Estrés en Vivo (1.5 min · Maricielo Caballero)

- **Qué decir al exponer:** "Para validar elasticidad real ante picos de Cyber Days, ejecutamos 24 hilos concurrentes durante 300 segundos contra `/stress?n=25000`, monitoreando en tiempo real el aumento de CPU, el escalado horizontal multizona, la disponibilidad global con Uptime Check y el retorno automático tras el *cool-down*."
1. Desplegar la Fase 4 antes de la carga (por defecto [00_env.sh](../deploy/00_env.sh) asigna `NOTIFICATION_EMAIL=U23243651@utp.edu.pe`, ajustable con `export NOTIFICATION_EMAIL=...` a cualquiera de los tres correos del equipo) y lanzar [stress_test.sh](../deploy/stress_test.sh):
   ```bash
   # Opcional: export NOTIFICATION_EMAIL="U22241033@utp.edu.pe"  # o U23243651@utp.edu.pe / U24263245@utp.edu.pe
   ./deploy/04_fase4_iam_monitoring.sh
   ./deploy/stress_test.sh 136.81.11.13
   ```
   - `stress_test.sh` envía tráfico con `24` hilos durante `300 s` a `http://136.81.11.13/stress?n=25000` e imprime cada `15 s` el número de réplicas activas en `mig-andesretail-web`.
2. En **Compute Engine -> Instance groups -> `mig-andesretail-web` -> Monitoring**, mostrar los resultados verificados de la prueba de carga:
   - **Escalamiento automático observado:** **`2 -> 4 -> 6` réplicas** activas repartidas equitativamente en las 3 zonas (`2` en `us-central1-a`, `2` en `us-central1-b`, `2` en `us-central1-c`).
   - **Pico de CPU registrado:** **`273,76 %`** en `compute.googleapis.com/instance/cpu/utilization` (sobre instancias `e2-micro` *burstable*, superando el umbral del `70 %`).
   - **Scale-in automático:** al cesar la carga y transcurrir el periodo de estabilización (*cool-down* de `90 s`), el grupo reduce automáticamente de `6` a `2` réplicas base para evitar gasto innecesario.
3. En **GCP Console -> Monitoring**:
   - **Dashboards:** abrir [AndesRetail S.A. - Producción GCP (MIG + LB + Cloud SQL)](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88) (4 gráficos: CPU MIG vs umbral `70 %`, Peticiones RPS y Latencia p95 del Load Balancer, Tamaño del MIG y CPU/Conexiones de Cloud SQL).
   - **Alerting & Uptime Checks:** mostrar las 2 alertas activas (`AndesRetail - Alerta Saturación CPU > 70% (MIG)` y `AndesRetail - Alerta Caída de Instancias (MIG < 2)`), el canal por correo (`Alertas AndesRetail`) y el *Uptime Check* `uptime-andesretail-lb` (`GET http://136.81.11.13:80/health` cada `60 s`) con **6 de 6 ubicaciones globales activas** (`eur-belgium`, `sa-brazil-sao_paulo`, `usa-oregon`, `apac-singapore`, `usa-iowa`, `usa-virginia`) y **`150/150` sondeos exitosos (`check_passed = True`)**.

## Escena 5 (Fase 4 · Etapas 5 y 7): Cloud IAM, Etiquetado FinOps y Presupuesto Tabla 5 (1.5 min · Josue Ccama)

- **Qué decir al exponer:** "Ninguna cuenta operativa ni de aplicación usa `Owner` o `Editor`. Segregamos funciones con tres roles personalizados, etiquetamos todos los recursos para trazabilidad FinOps por proyecto y sección, y optimizamos el presupuesto mensual de producción en `us-central1` en un 28,8 %."
1. En **IAM & Admin -> Roles** e **IAM & Admin -> IAM** (apoyándose en [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png)), mostrar los 3 roles personalizados bajo mínimo privilegio:
   - `AndesRetail Administrador de Red` (`andesretailNetworkAdmin`, 16 permisos de red) -> `sa-perfil-netadmin@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - `AndesRetail Desarrollador` (`andesretailDeveloper`, 13 permisos de cómputo/objetos) -> `sa-perfil-developer@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - `AndesRetail Auditor` (`andesretailAuditor`, 13 permisos de solo lectura) -> `sa-perfil-auditor@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com`
   - Junto con `sa-andesretail-web`, acotado estrictamente a `roles/logging.logWriter`, `roles/monitoring.metricWriter` y `roles/storage.objectViewer` sobre el bucket del proyecto.
2. **Verificación en vivo de etiquetas FinOps (`proyecto=andesretail, entorno=produccion, seccion=43638`) en Bucket, Cloud SQL e Instance Template:**
   ```bash
   gcloud storage buckets describe gs://andesretail-assets-project-6cbcc010-facf-444e-a88 --format="yaml(location,uniform_bucket_level_access,versioning_enabled,labels)"
   gcloud sql instances describe sql-andesretail-prod --project=project-6cbcc010-facf-444e-a88 --format="yaml(state,ipAddresses,settings.backupConfiguration,settings.userLabels)"
   gcloud compute instance-templates describe tpl-andesretail-web-v1 --project=project-6cbcc010-facf-444e-a88 --format="yaml(properties.machineType,properties.tags,properties.labels,properties.serviceAccounts)"
   ```
3. Mostrar la **Tabla 5** en [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf), la captura verificada [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png) y el enlace en vivo [Google Cloud Pricing Calculator: Estimate Summary](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D) ([Calculadora interactiva](https://cloud.google.com/products/calculator?dl=CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg)):
   - En `us-central1`, el costo mensual baja de **`$268,51 USD/mes`** (*On-Demand*) a **`$191,24 USD/mes`** optimizado mediante **CUDs a 1 año** (`Compute Engine 2 × e2-standard-2` con `-36,3 %` y `Cloud SQL db-standard-2` con `-22,2 %`), encendido programado `240 h/mes` en Dev/QA (`e2-medium`, `-64,5 %`) y *Lifecycle* a Nearline tras 30 días en Cloud Storage.
   - **Ahorro neto:** **`$77,27 USD/mes`** (**`28,8 %`**) y gasto anual optimizado de **`$2.294,88 USD/año`** (ahorro anual de **`$927,24 USD/año`**; el despliegue académico con `e2-micro` y `db-f1-micro` consume ~$0,05 USD/hora).

---

## Banco Rápido de Preguntas para la Sustentación (Criterio 5 de Rúbrica)

1. **¿Por qué eligieron Compute Engine con MIG frente a Cloud Run o GKE?**
   Permite migrar bajo enfoque *Lift-and-Modernize* conservando control directo del sistema operativo Debian 12 y servicios `systemd`, sin asumir la complejidad operativa de un clúster GKE en la etapa inicial, pero manteniendo autoescalado (`2` a `6` réplicas al superar `70 %` de CPU), distribución multizona (`us-central1-a/b/c`) y autohealing (`/health`).
2. **¿Cómo garantizan que ni las VMs ni Cloud SQL tengan exposición pública a Internet?**
   La plantilla `tpl-andesretail-web-v1` usa `--no-address` dentro de `subnet-private-app` (`10.10.2.0/24`); solo el Load Balancer global (`fr-andesretail-http`) recibe tráfico HTTP en `:80`. El firewall (`andesretail-web`) permite `:8080` únicamente desde los rangos de Google Cloud LB (`130.211.0.0/22`, `35.191.0.0/16`), restringe SSH `:22` a IAP (`35.235.240.0/20`) y deniega `:22` desde `0.0.0.0/0` (prioridad `1000`). Cloud SQL (`sql-andesretail-prod`) usa `--no-assign-ip` y enlaza por *Private Service Access* (`peering-andesretail-sql` `/16`, IP `10.121.0.3`).
3. **Si las VMs no tienen IP pública, ¿cómo instalan dependencias Debian y acceden a Cloud Storage?**
   El tráfico saliente hacia repositorios Debian en Internet sale a través de `nat-andesretail-prod` (`router-andesretail` en `subnet-public-edge`), mientras que las llamadas a Cloud Storage, Cloud Logging y Cloud Monitoring viajan por red interna de Google gracias a *Private Google Access* en `subnet-private-app`, autenticadas con el token OAuth de `sa-andesretail-web` obtenido desde `metadata.google.internal`.
4. **¿Por qué la CPU alcanzó `273,76 %` en la prueba de estrés y por qué el *cool-down* es de `90 s`?**
   Las instancias `e2-micro` tienen 2 vCPU compartidos en modo *burstable*, donde `100 %` representa 1 vCPU base y ráfagas bajo 24 hilos concurrentes (`/stress?n=25000`) pueden superar `100 %`. Al cruzar `70 %`, el autoescalador creó réplicas `2 -> 4 -> 6`. El periodo de estabilización (*cool-down*) de `90 s` evita que el autoescalador mida métricas inestables mientras las nuevas VMs ejecutan el `startup-script`, logrando un escalado ordenado sin oscilaciones.
5. **¿Cómo protegen la continuidad operativa y la recuperación de datos?**
   En cómputo, mediante `mig-andesretail-web` distribuido en 3 zonas (`us-central1-a/b/c`) con `min=2` y *health check* cada `10 s` (`hc-andesretail-http`). En persistencia, `sql-andesretail-prod` cifra los datos en reposo (AES-256), ejecuta respaldos diarios automatizados a las `03:00` y mantiene *binary logging* para recuperación puntual (PITR); el bucket `andesretail-assets-project-6cbcc010-facf-444e-a88` habilita versionado y *Uniform Bucket-Level Access*.
6. **¿Cómo demuestran el principio de mínimo privilegio en Cloud IAM?**
   Ninguna cuenta de servicio o perfil utiliza `Owner` ni `Editor`. Se implementaron 3 roles personalizados (`andesretailNetworkAdmin`, `andesretailDeveloper`, `andesretailAuditor`) asignados a `sa-perfil-*` sin traslape entre red, despliegue y auditoría, y la cuenta de ejecución de las VMs (`sa-andesretail-web`) únicamente tiene `logging.logWriter`, `monitoring.metricWriter` y `storage.objectViewer` acotado al bucket del proyecto.
7. **¿Cómo se logra el ahorro del 28,8 % en la simulación FinOps (Tabla 5) y cómo evitan sobrecostos académicos?**
   Sobre la arquitectura de producción en `us-central1` (`$268,51 USD/mes` *On-Demand*), se aplican *Committed Use Discounts* a 1 año para la carga base permanente (`2 × e2-standard-2` baja `36,3 %` a `$63,64`; `db-standard-2` baja `22,2 %` a `$86,47`), apagado programado en Dev/QA a `240 h/mes` (`e2-medium` baja `64,5 %` a `$9,04`) y reglas *Lifecycle* hacia Nearline en Cloud Storage, bajando el total a `$191,24 USD/mes` (`$77,27 USD/mes` o `$927,24 USD/año` ahorrados). En la prueba académica se usan `e2-micro` + `db-f1-micro` (~`$0,05 USD/hora`), etiquetas FinOps (`proyecto`, `entorno`, `seccion`, `capa`) para imputación de costos y limpieza automatizada con [cleanup_gcp.sh](../deploy/cleanup_gcp.sh).

---

## Cierre Post-Grabación y Post-Sustentación: Limpieza de Recursos (`deploy/cleanup_gcp.sh`)

Al concluir la grabación y la sustentación en vivo ante el jurado, ejecutar `./deploy/cleanup_gcp.sh` (ver [cleanup_gcp.sh](../deploy/cleanup_gcp.sh)) para eliminar en orden Load Balancer (`fr-andesretail-http`, proxy, URL map, backend service y health check), `mig-andesretail-web`, `tpl-andesretail-web-v1`, `sql-andesretail-prod`, bucket `gs://andesretail-assets-project-6cbcc010-facf-444e-a88`, VPC Peering, Cloud NAT, Router, reglas de firewall, subredes, `vpc-andesretail-prod`, recursos de Monitoring (tablero, alertas, *Uptime Check* y canal de notificación), las 4 cuentas de servicio y los 3 roles personalizados hasta confirmar `==> Limpieza completada.`.
