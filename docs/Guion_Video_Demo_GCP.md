# Guion de exposición y video demo: AndesRetail S.A. en Google Cloud

- **Curso:** Servicios Cloud (sección `43638`, UTP Virtual en vivo)
- **Docente:** Christian Alonso Vega Cervantes
- **Duración objetivo:** 6 min 40 s de demostración en vivo + ronda de preguntas
- **Proyecto activo:** `project-6cbcc010-facf-444e-a88` (`us-central1`)
- **Portal en vivo:** http://136.81.11.13/ (`fr-andesretail-http`)
- **Informe APA 7:** [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf)

## Reparto de expositores

| Expositor | Código y correo UTP | Escenas | Bloque de la rúbrica |
| --- | --- | --- | --- |
| **Frank Emiliano Vargas Huamán** | `U23243651` · `U23243651@utp.edu.pe` | 1 y 2 (0:00 a 1:35) | Arquitectura, gobernanza, VPC, NAT y firewall |
| **Maricielo Yuriko Caballero Tirado** | `U22241033` · `U22241033@utp.edu.pe` | 3 y 4 (1:35 a 5:05) | Portal en vivo, MIG, Cloud SQL, Storage y Monitoring |
| **Josue Fernando Ccama Tacanahui** | `U24263245` · `U24263245@utp.edu.pe` | 5 y cierre (5:05 a 6:40) | IAM mínimo privilegio, FinOps, presupuesto y limpieza |

## Pestañas listas antes de empezar (copiar y abrir)

1. **Tienda en vivo:** http://136.81.11.13/ (probar antes http://136.81.11.13/health -> `200 OK`)
2. **Diagramas y PDF:** [andesretail_architecture.png](../diagrams/andesretail_architecture.png), [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png), [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf) (`Tabla 5`) y [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png)
3. **VPC y Firewall:** https://console.cloud.google.com/networking/networks/list?project=project-6cbcc010-facf-444e-a88 y https://console.cloud.google.com/net-security/firewall-manager/firewall-policies/list?project=project-6cbcc010-facf-444e-a88
4. **Compute Engine (VMs y MIG):** https://console.cloud.google.com/compute/instances?project=project-6cbcc010-facf-444e-a88 y https://console.cloud.google.com/compute/instanceGroups/list?project=project-6cbcc010-facf-444e-a88
5. **Cloud SQL y Storage:** https://console.cloud.google.com/sql/instances?project=project-6cbcc010-facf-444e-a88 y https://console.cloud.google.com/storage/browser/andesretail-assets-project-6cbcc010-facf-444e-a88?project=project-6cbcc010-facf-444e-a88
6. **Tablero Monitoring (dejar seleccionado el tramo de la prueba de estrés):** https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88
7. **Uptime Check y Alertas:** https://console.cloud.google.com/monitoring/uptime?project=project-6cbcc010-facf-444e-a88 y https://console.cloud.google.com/monitoring/alerting?project=project-6cbcc010-facf-444e-a88
8. **IAM Roles y Pricing Calculator:** https://console.cloud.google.com/iam-admin/roles?project=project-6cbcc010-facf-444e-a88 y https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D

## Correspondencia: 4 fases UTP y 7 etapas operativas

Las 4 fases vienen de la [guía del curso](Guia_Proyecto_Servicios_Cloud.pdf). Las 7 etapas registran el orden de ejecución real del equipo (detalle completo en [README.md](../README.md)).

| Fase UTP | Etapa operativa | Expositor y escena | Archivo de respaldo |
| --- | --- | --- | --- |
| **1. Diseño de Arquitectura y Gobernanza** | **1. Gobernanza y 9 APIs** | Frank · Escena 1 | [01_fase1_gobernanza.sh](../deploy/01_fase1_gobernanza.sh) y [andesretail_architecture.drawio](../diagrams/andesretail_architecture.drawio) |
| **2. Redes y Conectividad** | **2. VPC, Cloud NAT y Firewall** | Frank · Escena 2 | [02_fase2_redes_vpc.sh](../deploy/02_fase2_redes_vpc.sh) |
| **3. Cómputo, Autoescalado y Datos** | **3. MIG regional y Balanceador HTTP** | Maricielo · Escena 3 | [03_fase3_computo_datos.sh](../deploy/03_fase3_computo_datos.sh) |
| **3. Cómputo, Autoescalado y Datos** | **4. Cloud SQL privado y Cloud Storage** | Maricielo · Escena 3 | [03_fase3_computo_datos.sh](../deploy/03_fase3_computo_datos.sh) |
| **4. Seguridad, Observabilidad y Presupuesto** | **5. IAM mínimo privilegio y FinOps** | Josue · Escena 5 | [04_fase4_iam_monitoring.sh](../deploy/04_fase4_iam_monitoring.sh) y [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png) |
| **4. Seguridad, Observabilidad y Presupuesto** | **6. Monitoring, metadata y prueba de estrés** | Maricielo · Escena 4 | [stress_test.sh](../deploy/stress_test.sh) y [server.py](../app/server.py) |
| **4. Seguridad, Observabilidad y Presupuesto** | **7. Costos FinOps, limpieza y sustentación** | Josue · Escena 5 y cierre | [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png) y [cleanup_gcp.sh](../deploy/cleanup_gcp.sh) |

---

## Escena 1 · Arquitectura y gobernanza (0:00 a 0:45 · Frank)

**En pantalla:**
1. Abre [andesretail_architecture.png](../diagrams/andesretail_architecture.png) y recorre con el cursor: `Clientes web -> fr-andesretail-http (136.81.11.13:80) -> mig-andesretail-web (us-central1-a/b/c) -> sql-andesretail-prod (10.121.0.3)` y `Cloud Storage`.
2. Muestra en Cloud Console el selector con `project-6cbcc010-facf-444e-a88` (facturación activa y 9 APIs habilitadas: `compute`, `sqladmin`, `servicenetworking`, `storage`, `monitoring`, `logging`, `iam`, `iap`, `cloudresourcemanager`).

**Qué decir:**
> En cada Cyber Days, el servidor físico de AndesRetail colapsaba por tráfico y dependía de copias locales sin redundancia. Migramos la tienda a Google Cloud en `us-central1`. El balanceador global recibe el tráfico por el puerto 80 y lo reparte entre máquinas virtuales Debian 12 repartidas en tres zonas. Elegimos Compute Engine con grupo administrado en lugar de Cloud Run o GKE para conservar el control sobre Debian y `systemd`, y escalar de dos a seis réplicas según el consumo de CPU. La facturación y las nueve APIs requeridas quedaron habilitadas desde la primera fase.

---

## Escena 2 · Red privada, NAT y firewall (0:45 a 1:35 · Frank)

**En pantalla:**
1. En **VPC networks**, abre `vpc-andesretail-prod` y señala `subnet-public-edge` (`10.10.1.0/24`) y `subnet-private-app` (`10.10.2.0/24` con **Private Google Access** activo).
2. En **VM instances**, apunta a las réplicas del MIG (`10.10.2.x`) y señala la columna **External IP vacía**. Menciona `nat-andesretail-prod` en `router-andesretail`.
3. En **Firewall**, señala las tres reglas sobre `andesretail-web`:
   - `fw-andesretail-allow-lb-hc` (prioridad `900`, `ALLOW tcp:8080` desde `130.211.0.0/22` y `35.191.0.0/16`)
   - `fw-andesretail-allow-iap-ssh` (prioridad `950`, `ALLOW tcp:22` desde IAP `35.235.240.0/20`)
   - `fw-andesretail-deny-ssh-internet` (prioridad `1000`, `DENY tcp:22` desde `0.0.0.0/0`)

**Qué decir:**
> Ninguna máquina virtual tiene IP pública. La única entrada desde Internet es el balanceador HTTP. Cuando Debian necesita descargar paquetes, sale de forma controlada por Cloud NAT, y para hablar con Cloud Storage y Logging usa Private Google Access sin tocar Internet. El firewall bloquea SSH directo desde cualquier IP externa y solo admite túneles autenticados por Identity-Aware Proxy. Maricielo muestra ahora la aplicación viva detrás de esta red.

---

## Escena 3 · Tienda en vivo, cómputo y datos (1:35 a 3:20 · Maricielo)

**En pantalla (en http://136.81.11.13/):**
1. **Hero y tarjeta Infraestructura en vivo (25 s):** señala el servidor y zona activos (`0h74` en `Zona B` o `csqc` en `Zona C`), Cloud SQL conectada, Cloud Storage (`2 archivos verificados`) y la sección **Gestión FinOps** (*Proyecto: AndesRetail S.A.*, *Entorno: Producción*, *Curso: Servicios Cloud (43638)*).
2. **Ver identificadores técnicos (15 s):** abre el desplegable 5 segundos para mostrar `project-6cbcc010-facf-444e-a88`, IP privada de Cloud SQL `10.121.0.3`, IP privada de la VM `10.10.2.x`, bucket `gs://andesretail-assets-project-6cbcc010-facf-444e-a88` y etiquetas `proyecto=andesretail`, `entorno=produccion`, `seccion=43638`. Ciérralo.
3. **Vitrina destacada (15 s):** cambia entre dos de los cuatro productos (`AR-101` Laptop Pro Andes 15", `AR-102` Monitor 4K UltraWide 34", `AR-103` Teclado Mecánico Wireless, `AR-104` SSD NVMe 2TB Enterprise).
4. **Catálogo Cyber Days (20 s):** cambia entre vista cuadrícula y lista, busca `AR-102`, limpia el buscador y filtra por una categoría.
5. **Cotizador rápido / Proforma (25 s):** agrega un producto, señala subtotal, IGV del 18 % y total en soles, pulsa **Imprimir proforma**, muestra la vista previa y regresa al portal.

**Qué decir:**
> Entramos por la IP pública del balanceador, `136.81.11.13`. La tarjeta de infraestructura confirma qué nodo atiende esta visita, la conexión privada a MySQL 8.0 en `10.121.0.3` y los dos archivos verificados en Cloud Storage. Tradujimos las etiquetas FinOps a español para lectura directa y dejamos los identificadores técnicos en un desplegable para auditoría. El catálogo lee precios, stock y etiquetas desde Cloud SQL, y el cotizador calcula subtotal, IGV del 18 % y genera una proforma lista para imprimir.

**Respaldo rápido en Cloud Console (solo si el docente pide detalle):**
- `mig-andesretail-web`: plantilla `tpl-andesretail-web-v1`, `e2-micro`, Debian 12, `min=2`, `max=6`, CPU `70 %`, cool-down `90 s`, health check `hc-andesretail-http` (`:8080/health`, `initialDelaySec=180`).
- `sql-andesretail-prod`: `MYSQL_8_0_46`, `db-f1-micro`, sin IP pública (`ipv4Enabled: false`), `peering-andesretail-sql /16`, backup diario `03:00` y registro binario activo (PITR).
- Bucket `andesretail-assets-project-6cbcc010-facf-444e-a88`: acceso uniforme (UBLA), versionado activo y permisos `roles/storage.objectViewer` acotados a `sa-andesretail-web`.

---

## Escena 4 · Consola multizona, carga y Monitoring (3:20 a 5:05 · Maricielo)

**En pantalla:**
1. En http://136.81.11.13/#consola-mig (45 s):
   - Pulsa **Probar nodo activo** y sigue el trazado SVG (`Visitante -> Balanceador global 136.81.11.13 -> Zona B o C -> MySQL 8.0 privada + Cloud Storage`).
   - Pulsa **Simular 6 visitas simultáneas** y lee cuántas respuestas atendió cada zona/nodo y el rango de latencia en milisegundos.
   - Pulsa **Probar carga de procesador** (`8,000` iteraciones en `/stress?n=8000`) y abre **Ver respuesta técnica (JSON)** para mostrar instancia, zona y tiempo.
   - En el pie de página señala **Acceso técnico** (`Catálogo JSON`, `Metadata JSON`, `Estado del servicio`).
2. En **Cloud Monitoring** (55 s):
   - Abre el tablero de 4 paneles en el intervalo de la prueba de estrés registrada: muestra el escalado del MIG (`2 -> 4 -> 6` y retorno a `2`) y el pico de CPU (`273,76 %`).
   - Pasa a **Uptime checks** (`uptime-andesretail-lb`) y **Alerting**: señala `6/6` ubicaciones globales (`150/150` sondeos `check_passed = True`) y las alertas `CPU > 70%` y `MIG < 2`.

**Qué decir:**
> Desde la consola probamos el balanceo en tiempo real: con seis visitas simultáneas vemos el reparto entre las zonas activas y la latencia real. La prueba de carga ejecuta ocho mil ciclos de CPU en el nodo que responde y devuelve el JSON técnico. Para probar elasticidad real corrimos `stress_test.sh` con veinticuatro hilos durante trescientos segundos. Como se ve en Monitoring, el grupo subió de dos a cuatro y luego a seis réplicas, dos por zona, con un pico de CPU de 273,76 % en `e2-micro`, y regresó solo a dos al bajar la carga. El Uptime Check registró ciento cincuenta sondeos exitosos desde seis ubicaciones globales. Josue explica ahora el control de permisos y el presupuesto.

---

## Escena 5 · IAM mínimo privilegio, FinOps y cierre (5:05 a 6:40 · Josue)

**En pantalla:**
1. En **IAM & Admin -> Roles** y [andesretail_security_iam.png](../diagrams/andesretail_security_iam.png) (25 s): muestra los 3 roles personalizados (`stage=GA`) y sus cuentas de servicio:
   - `andesretailNetworkAdmin` (**16** permisos) -> `sa-perfil-netadmin`
   - `andesretailDeveloper` (**13** permisos) -> `sa-perfil-developer`
   - `andesretailAuditor` (**13** permisos) -> `sa-perfil-auditor`
   - Runtime de VMs `sa-andesretail-web`: solo `logWriter`, `metricWriter` y `storage.objectViewer` en el bucket.
2. En `Tabla 5` de [Informe_Tecnico_AndesRetail_GCP.pdf](Informe_Tecnico_AndesRetail_GCP.pdf) y [evidencia_pricing_calculator.png](evidencia_pricing_calculator.png) (40 s): compara On-Demand (`$268,51 USD/mes`) frente al escenario optimizado (`$191,24 USD/mes`).
3. En el repositorio GitHub (15 s): señala `deploy/deploy_gcp.sh` y `deploy/cleanup_gcp.sh` como respaldo reproducible.

**Qué decir:**
> Separamos los permisos en tres roles personalizados: dieciséis para red, trece para desarrollo y trece para auditoría, sin usar `Owner` ni `Editor`. Cada recurso de red, cómputo, datos y monitoreo lleva las mismas etiquetas FinOps para imputar costos. En Google Cloud Pricing Calculator para producción en `us-central1`, pasamos de 268,51 a 191,24 dólares al mes. Eso ahorra 77,27 dólares mensuales, un 28,8 %, usando compromisos a un año en cómputo y base de datos, horario de encendido para Dev/QA y ciclo de vida a Nearline en Cloud Storage. El entorno sigue en línea para cualquier prueba durante sus preguntas; al cerrar la sustentación ejecutamos `cleanup_gcp.sh` para retirar todos los recursos y evitar cargos posteriores.

---

## Banco de respuestas rápidas (Q&A del docente)

1. **¿Por qué Compute Engine con MIG y no Cloud Run o GKE?** Necesitábamos control directo sobre Debian 12 y servicios `systemd` sin sumar la carga operativa de administrar un clúster Kubernetes. El MIG nos dio balanceo en tres zonas, autoescalado de 2 a 6 réplicas y autorreparación por `/health`.
2. **¿Cómo prueban que las VMs y Cloud SQL no tienen IP pública?** En Compute Engine las VMs tienen IP `10.10.2.x` con `External IP` vacío (`--no-address`). Cloud SQL usa `--no-assign-ip`, opera solo en `10.121.0.3` vía `peering-andesretail-sql`, y los sondeos externos a los puertos `22` y `8080` dieron `TIMEOUT`.
3. **¿Cómo salen a Internet las VMs privadas para actualizar paquetes o leer Cloud Storage?** Las descargas de Debian salen por Cloud NAT (`nat-andesretail-prod`). El acceso a Cloud Storage, Logging y Monitoring va por Private Google Access autenticándose con el token de `sa-andesretail-web`.
4. **¿Por qué Monitoring mostró 273,76 % de CPU y para qué sirve el cool-down de 90 s?** Las `e2-micro` usan CPU compartida con ráfagas por encima de su fracción base, lo que permite picos superiores al 100 % en cargas de 24 hilos. Los `90 s` evitan que el autoescalador cuente el pico de arranque mientras Debian inicia el servicio.
5. **¿Cómo garantizan recuperación ante fallas de zona o de datos?** Si cae una zona, el MIG distribuye tráfico en las otras dos y `hc-andesretail-http` detecta fallas cada `10 s`. Cloud SQL cifra en reposo (AES-256), respalda cada día a las `03:00` y tiene registro binario para recuperación puntual (PITR); el bucket mantiene versionado activo.
6. **¿Cómo demuestran mínimo privilegio en IAM?** Las tres cuentas operativas tienen roles personalizados (`16`, `13` y `13` permisos exactos) sin `Owner` ni `Editor`. `sa-andesretail-web` solo puede escribir logs, métricas y leer objetos de su bucket específico.
7. **¿De dónde sale el ahorro del 28,8 % y cuánto cuesta mantener la demo hoy?** Los CUDs a 1 año reducen `2 × e2-standard-2` en `36,3 %` (`$63,64`) y `db-standard-2` en `22,2 %` (`$86,47`); limitar Dev/QA a `240 h/mes` baja `e2-medium` en `64,5 %` (`$9,04`), y Storage pasa a Nearline a los 30 días. Son `$77,27 USD/mes` (`$927,24 USD/año`). La demo académica usa `e2-micro` y `db-f1-micro` (~`$0,06 USD/h`).
8. **Si ya está todo desplegado en GCP, ¿para qué están los scripts `.sh` en GitHub?** Son Infraestructura como Código reproducible: permiten auditar cada comando por fase ([deploy_gcp.sh](../deploy/deploy_gcp.sh)), volver a desplegar en otro proyecto en minutos y desmantelar limpiamente todo al terminar la exposición ([cleanup_gcp.sh](../deploy/cleanup_gcp.sh)).

---

## Cierre post-exposición (solo al terminar la calificación)

```bash
bash /home/francus/.gemini/antigravity/scratch/andesretail-gcp-cloud/deploy/cleanup_gcp.sh
```

Verifica en Cloud Console tras ver `==> Limpieza completada.` que no queden instancias de Compute Engine, Cloud SQL, Global Load Balancer ni Cloud NAT activos en `project-6cbcc010-facf-444e-a88`.
