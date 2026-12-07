# Guion de demostración en vivo de AndesRetail S.A.

- **Curso** · Servicios Cloud, sección 43638, UTP Virtual en vivo.
- **Docente** · Christian Alonso Vega Cervantes.
- **Duración** · 6 min 40 s de demostración, más la ronda de preguntas.
- **Entorno de la demo** · Proyecto `project-6cbcc010-facf-444e-a88` en `us-central1`, balanceador `fr-andesretail-http` en `http://136.81.11.13` y Cloud SQL en la IP privada `10.121.0.3`.
- **Evidencia** · [Informe técnico](Informe_Tecnico_AndesRetail_GCP.pdf) y [tablero de Cloud Monitoring](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88).

## Expositores

| Integrante | Código y correo UTP | Escenas | Criterios de la rúbrica |
| --- | --- | --- | --- |
| **Frank Emiliano Vargas Huamán** | `U23243651` · `U23243651@utp.edu.pe` | 1 y 2 | 1 y 2 · Arquitectura, gobernanza, VPC, NAT y firewall |
| **Maricielo Yuriko Caballero Tirado** | `U22241033` · `U22241033@utp.edu.pe` | 3 y 4 | 3 y 4 · Cómputo, datos, metadatos, carga y Monitoring |
| **Josue Fernando Ccama Tacanahui** | `U24263245` · `U24263245@utp.edu.pe` | 5 y cierre | 4 y 5 · IAM, FinOps, presupuesto y limpieza |

## Mapeo de las 4 fases UTP y las 7 etapas operativas

Las fases siguen la [guía del curso](Guia_Proyecto_Servicios_Cloud.pdf). Las etapas muestran cómo las aplicó el equipo y cubren los cinco criterios de la rúbrica. El orden de exposición reúne las pruebas del portal y de Monitoring en las escenas 3 y 4. El orden de despliegue está en el [README](../README.md).

| Fase UTP | Etapa operativa | Escena y expositor | Referencia |
| --- | --- | --- | --- |
| **1. Diseño de Arquitectura y Gobernanza** | **1. Gobernanza y APIs** | 1 · Frank | [Script de gobernanza](../deploy/01_fase1_gobernanza.sh) y [diagrama de arquitectura](../diagrams/andesretail_architecture.drawio) |
| **2. Redes y Conectividad** | **2. Red VPC, Cloud NAT y Firewall** | 2 · Frank | [Script de redes](../deploy/02_fase2_redes_vpc.sh) |
| **3. Cómputo, Autoescalado y Datos** | **3. Cómputo Elástico MIG/LB** | 3 · Maricielo | [Script de cómputo y datos](../deploy/03_fase3_computo_datos.sh) |
| **3. Cómputo, Autoescalado y Datos** | **4. Persistencia Privada Cloud SQL y Storage** | 3 · Maricielo | [Script de cómputo y datos](../deploy/03_fase3_computo_datos.sh) |
| **4. Seguridad, Observabilidad y Presupuesto** | **5. IAM Granular y Etiquetado FinOps** | 5 · Josue | [Script de IAM y Monitoring](../deploy/04_fase4_iam_monitoring.sh) y [evidencia de IAM](../diagrams/andesretail_security_iam.png) |
| **4. Seguridad, Observabilidad y Presupuesto** | **6. Observabilidad, Metadata de Instancia y Pruebas de Estrés** | 4 · Maricielo | [Script de estrés](../deploy/stress_test.sh) y [código de los endpoints](../app/server.py) |
| **4. Seguridad, Observabilidad y Presupuesto** | **7. Optimización FinOps, Limpieza y Sustentación** | 5 y cierre · Josue, con Q&A grupal | [Tabla 5](Informe_Tecnico_AndesRetail_GCP.pdf), [estimación de costos](evidencia_pricing_calculator.png) y [script de limpieza](../deploy/cleanup_gcp.sh) |

## Antes de grabar o exponer

- Dejar abiertas la arquitectura, las subredes y reglas de VPC, el portal en `http://136.81.11.13`, el grupo `mig-andesretail-web`, el tablero de Monitoring, los roles de IAM y la Tabla 5.
- Comprobar `http://136.81.11.13/health` y dejar seleccionado en Monitoring el intervalo de la prueba de estrés registrada. Usar los recursos que ya están desplegados y dejar a mano la [captura del portal](evidencia_web_lb.png).

## Escena 1 · Arquitectura y gobernanza · 0:00 a 0:45 · Frank

> En Cyber Days, AndesRetail sufría caídas y dependía de respaldos en su servidor local. Pasamos la aplicación a Google Cloud en la región `us-central1`. El balanceador recibe las visitas y las reparte entre instancias de Compute Engine en varias zonas. Así conservamos el control de Debian 12 y podemos añadir réplicas según la carga.

- Mostrar el flujo en pantalla. El usuario entra por `fr-andesretail-http`, el balanceador entrega la solicitud al grupo administrado de instancias (MIG) en la subred privada y la aplicación consulta Cloud SQL y Cloud Storage. [Diagrama de arquitectura](../diagrams/andesretail_architecture.drawio), [versión en imagen](../diagrams/andesretail_architecture.png)
- Señalar el proyecto, la facturación activa y las 9 APIs habilitadas. Si piden el detalle, mostrar `billingEnabled=True` y la lista de APIs `compute`, `sqladmin`, `servicenetworking`, `storage`, `monitoring`, `logging`, `iam`, `iap` y `cloudresourcemanager`. [Script de gobernanza](../deploy/01_fase1_gobernanza.sh)

## Escena 2 · Red, acceso y salida a Internet · 0:45 a 1:35 · Frank

> La entrada pública es el balanceador. Las máquinas están en la subred privada y salen por Cloud NAT cuando necesitan descargar actualizaciones. Para acceder a las APIs de Google usan Private Google Access. Administramos por SSH a través de IAP.

- Mostrar `vpc-andesretail-prod` y sus subredes `subnet-public-edge` (`10.10.1.0/24`) y `subnet-private-app` (`10.10.2.0/24`). Señalar `nat-andesretail-prod` en `router-andesretail` y una VM con IP `10.10.2.x` y el campo de IP externa vacío.
- Mostrar las reglas de firewall y reservar sus rangos para preguntas. Con la etiqueta `andesretail-web`, `fw-andesretail-allow-lb-hc` permite `tcp:8080` desde `130.211.0.0/22` y `35.191.0.0/16` con prioridad `900`. `fw-andesretail-allow-iap-ssh` permite `tcp:22` desde `35.235.240.0/20` con prioridad `950`. `fw-andesretail-deny-ssh-internet` deniega SSH desde `0.0.0.0/0` con prioridad `1000`. [Script de redes](../deploy/02_fase2_redes_vpc.sh)

> Maricielo, veamos qué pasa cuando un cliente entra al portal.

## Escena 3 · Portal, cómputo y datos · 1:35 a 3:20 · Maricielo

> Entro por la dirección pública del balanceador. Aquí puedo ver qué nodo atiende la solicitud. La aplicación consulta el catálogo en Cloud SQL por IP privada. Cloud Storage guarda el código de la aplicación y el archivo de metadatos del catálogo.

1. **Hero y tarjeta Infraestructura en vivo** (25 s). Señalar el nodo y la zona activos, y leer en español el estado de cómputo, la conexión a Cloud SQL y el acceso a Cloud Storage según lo que indique la tarjeta. En **Gestión FinOps**, mostrar «Proyecto: AndesRetail S.A.», «Entorno: Producción» y «Curso: Servicios Cloud (43638)».
2. **Ver identificadores técnicos** (hasta 15 s). Abrir el desplegable si el docente pide el detalle. Mostrar el ID de proyecto `project-6cbcc010-facf-444e-a88`, la IP privada de Cloud SQL `10.121.0.3`, la IP privada del nodo `10.10.2.x`, el bucket `gs://andesretail-assets-project-6cbcc010-facf-444e-a88` y pares como `proyecto=andesretail`, `entorno=produccion` y `seccion=43638`.
3. **Vitrina destacada** (15 s). Mostrar el selector de cuatro productos, de `AR-101` a `AR-104`. Cambiar entre dos para que se vea cómo se actualizan la ilustración vectorial y la ficha.
4. **Catálogo Cyber Days** (20 s). Alternar entre cuadrícula y lista, buscar `AR-102`, limpiar la búsqueda y aplicar un filtro de categoría.
5. **Cotizador Rápido / Proforma** (25 s). Agregar un producto y señalar el subtotal, el IGV del 18 % y el total en soles. Pulsar **Imprimir proforma**, mostrar la vista previa y volver al portal.

**Si piden detalle de la infraestructura.**

- `mig-andesretail-web` usa la plantilla `tpl-andesretail-web-v1` con Debian 12 y VMs `e2-micro` sin IP pública. Opera con 2 a 6 réplicas, objetivo de CPU del 70 %, período de inicialización de 90 s y chequeo `hc-andesretail-http` en `:8080/health` con `initialDelaySec=180`.
- `sql-andesretail-prod` usa MySQL 8.0 (`db-f1-micro`) y la base `andesretail_db`. Accede por Private Service Access (`peering-andesretail-sql`, `/16`) y tiene respaldos diarios a las `03:00` y registro binario activo.
- El bucket tiene versionado y Uniform Bucket-Level Access. `sa-andesretail-web` lee `app/server.py` y `static/catalog_meta.json` con `roles/storage.objectViewer` acotado a ese bucket. En **Metadata JSON** se puede comprobar el tipo de VM, la plataforma de CPU, el ID de instancia y la etiqueta de red `andesretail-web`.
- Productos del catálogo para referencia. `AR-101` Laptop Pro Andes 15", `AR-102` Monitor 4K UltraWide 34", `AR-103` Teclado Mecánico Wireless y `AR-104` SSD NVMe 2TB Enterprise.

## Escena 4 · Tráfico multizona y Monitoring · 3:20 a 5:05 · Maricielo

1. **Consola de Tráfico Multizona y Elasticidad** (15 s). Pulsar **Probar nodo activo** y seguir en el diagrama de ruta en vivo el trayecto del usuario por el balanceador hacia el nodo que responde en Zona A / B / C (`us-central1-a/b/c)) y de ahí a Cloud SQL y Cloud Storage.
2. **Simular 6 visitas simultáneas** (15 s). Señalar cuántas consultas respondieron, en qué zonas, desde cuántas instancias y con qué latencia. Leer la distribución que resulte en ese momento.
3. **Probar carga de procesador** (15 s). Mostrar la instancia, la zona y el tiempo medido para los 8 000 ciclos de `/stress?n=8000`. Abrir **Ver respuesta técnica (JSON)**. Explicar que las seis visitas permiten observar el reparto de solicitudes y que el cambio en el número de réplicas se comprueba en Monitoring.
4. **Acceso técnico** (10 s). En el pie de página, señalar **Catálogo JSON** (`/api/catalog`), **Metadata JSON** (`/api/metadata`) y **Estado del servicio** (`/health`). Si piden ver uno, abrirlo desde el pie.
5. **Evidencia de estrés y disponibilidad** (50 s). Abrir el intervalo preparado en Monitoring. Mostrar primero el tamaño del MIG y el pico de CPU. Pasar al Uptime Check y señalar los resultados registrados. [Tablero de Cloud Monitoring](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88)

> En la prueba registrada usamos 24 hilos durante 300 segundos. El grupo pasó de dos a cuatro y luego a seis réplicas, con dos por zona, y volvió a dos al bajar la carga. Monitoring registró un pico de CPU de 273,76 %. El período de inicialización está configurado en 90 segundos. En la evidencia del Uptime Check se ven 6 de 6 ubicaciones activas y 150 de 150 sondeos exitosos.

**Si piden detalle de Monitoring.**

- [stress_test.sh](../deploy/stress_test.sh) consulta `/stress?n=25000` y reporta cada `15 s` el estado del MIG. La métrica registrada es `compute.googleapis.com/instance/cpu/utilization`. El tablero tiene cuatro paneles que cubren CPU del MIG, peticiones y latencia p95 del balanceador, tamaño del MIG y CPU y conexiones de Cloud SQL.
- `uptime-andesretail-lb` consulta `GET http://136.81.11.13:80/health` cada `60 s`. La evidencia muestra `6/6` ubicaciones y `150/150` sondeos con `check_passed = True`. Las ubicaciones son `eur-belgium`, `sa-brazil-sao_paulo`, `usa-oregon`, `apac-singapore`, `usa-iowa` y `usa-virginia`.
- Las alertas «AndesRetail - Alerta Saturación CPU > 70% (MIG)» y «AndesRetail - Alerta Caída de Instancias (MIG < 2)» usan el canal de correo «Alertas AndesRetail». El correo predeterminado figura en [00_env.sh](../deploy/00_env.sh).

> Josue, ¿cómo controlamos los permisos y el gasto de estos recursos?

## Escena 5 · IAM y FinOps · 5:05 a 6:20 · Josue

1. **Roles** (25 s). En IAM & Admin, mostrar los tres roles personalizados y sus permisos. Red tiene **16**, desarrollo tiene **13** y auditoría tiene **13**. [Evidencia de IAM](../diagrams/andesretail_security_iam.png)
2. **Etiquetado** (15 s). Volver a **Gestión FinOps** y vincular las etiquetas de proyecto, entorno y sección con el bucket, Cloud SQL y la plantilla de instancias. Si solicitan los pares originales, abrir **Ver identificadores técnicos**.
3. **Presupuesto** (35 s). Mostrar la Tabla 5 y señalar los dos totales, el ahorro mensual y las medidas que lo explican. [Tabla 5](Informe_Tecnico_AndesRetail_GCP.pdf), [captura de la estimación](evidencia_pricing_calculator.png), [Google Cloud Pricing Calculator](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D)

> Separamos los permisos de red, desarrollo y auditoría. Las etiquetas nos permiten identificar a qué proyecto y entorno pertenece cada recurso. En la estimación de producción en `us-central1`, pasamos de 268,51 a 191,24 dólares al mes. Ahorramos 77,27 dólares mensuales, un 28,8 %, con compromisos de un año para la carga permanente, horarios para Dev/QA y el cambio a Nearline después de 30 días.

**Si piden los identificadores de IAM.**

| Rol personalizado | ID y permisos | Cuenta de servicio |
| --- | --- | --- |
| AndesRetail Administrador de Red | `andesretailNetworkAdmin` · 16 | `sa-perfil-netadmin@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com` |
| AndesRetail Desarrollador | `andesretailDeveloper` · 13 | `sa-perfil-developer@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com` |
| AndesRetail Auditor | `andesretailAuditor` · 13 | `sa-perfil-auditor@project-6cbcc010-facf-444e-a88.iam.gserviceaccount.com` |

## Cierre · 6:20 a 6:40 · Josue

> En la demo vimos el catálogo, la respuesta de los nodos y el escalado registrado. Dejaremos el entorno disponible durante las preguntas. Al terminar la sustentación, conservaremos la evidencia y retiraremos los recursos de la demo para evitar cargos posteriores.

## Banco de preguntas para la sustentación

1. **¿Por qué eligieron Compute Engine con MIG frente a Cloud Run o GKE?** Necesitábamos conservar Debian 12 y los servicios `systemd` durante la migración. Con el MIG pudimos distribuir la aplicación entre zonas, autoescalar de 2 a 6 réplicas y comprobar la salud de las instancias con `/health`.
2. **¿Cómo comprueban que las VMs y Cloud SQL están en red privada?** En la lista de instancias se ve una IP `10.10.2.x` y el campo de IP externa vacío. La plantilla usa `--no-address`. Cloud SQL usa `--no-assign-ip`, tiene la IP `10.121.0.3` y se conecta por Private Service Access. El punto de entrada público es el balanceador HTTP en el puerto `80`.
3. **¿Cómo actualizan Debian y acceden a Cloud Storage desde la subred privada?** Cloud NAT permite la salida hacia los repositorios de Debian. Private Google Access permite llegar a las APIs de Google y la aplicación usa el token OAuth de `sa-andesretail-web` que obtiene del servicio de metadatos.
4. **¿Qué muestran el pico de `273,76 %` y el ajuste de `90 s`?** El pico quedó registrado en Monitoring durante la prueba con 24 hilos en VMs `e2-micro` de CPU compartida. El grupo pasó de `2 -> 4 -> 6` réplicas con un objetivo de CPU del 70 %. Los 90 segundos son el período de inicialización configurado para que el autoescalador tenga en cuenta el arranque de las nuevas VMs. El retorno a dos réplicas se ve en la gráfica del grupo.
5. **¿Cómo recuperan el servicio o los datos ante una falla?** El MIG distribuye instancias en tres zonas y el chequeo `hc-andesretail-http` se ejecuta cada `10 s`. Cloud SQL cifra los datos en reposo (AES-256), hace respaldos a las `03:00` y usa registro binario para recuperar a un punto en el tiempo. El bucket conserva versiones de los objetos y usa acceso uniforme a nivel de bucket.
6. **¿Cómo demuestran el mínimo privilegio?** Los perfiles de red, desarrollo y auditoría tienen roles personalizados de 16, 13 y 13 permisos. Las cuentas operativas y de aplicación prescinden de `Owner` y `Editor`. La cuenta `sa-andesretail-web` tiene `roles/logging.logWriter`, `roles/monitoring.metricWriter` y `roles/storage.objectViewer`, este último limitado al bucket.
7. **¿De dónde sale el ahorro del `28,8 %` y cómo evitan sobrecostos en la demo?** La Tabla 5 estima una reducción de `$268,51 USD/mes` a `$191,24 USD/mes`. Los CUDs a un año reducen el costo de `2 × e2-standard-2` en `36,3 %` (a `$63,64`) y de `db-standard-2` en `22,2 %` (a `$86,47`). Programar Dev/QA a `240 h/mes` reduce `e2-medium` en `64,5 %` (a `$9,04`). Cloud Storage pasa a Nearline a los 30 días. Son `$77,27 USD/mes` de ahorro, o `$927,24 USD/año`, para un gasto optimizado de `$2.294,88 USD/año`. La demo académica usa `e2-micro` y `db-f1-micro` (aprox. `$0,05 USD/hora`) y se limpia al terminar.
8. **Si todo ya está desplegado en Google Cloud, ¿para qué están los scripts `.sh` en GitHub?** Son nuestra Infraestructura como Código. Versionan los pasos y parámetros para reproducir el entorno en otro proyecto configurado para la práctica. Si el docente quiere auditar qué habilitamos, qué reglas creamos o qué permisos asignamos, puede revisar el historial y los scripts de cada fase. Después de la exposición usamos el script de limpieza sobre el proyecto de la demo y comprobamos qué recursos se retiraron. [Despliegue por fases](../deploy/deploy_gcp.sh) y [limpieza](../deploy/cleanup_gcp.sh)

## Después de la grabación y la sustentación

Guardar las evidencias y confirmar el proyecto `project-6cbcc010-facf-444e-a88` antes de ejecutar [cleanup_gcp.sh](../deploy/cleanup_gcp.sh). El script retira el balanceador y sus componentes, el MIG y su plantilla, Cloud SQL, el bucket, el peering, Cloud NAT y su router, las reglas de firewall, las subredes y la VPC. También retira el tablero, alertas, Uptime Check, canal de correo, cuatro cuentas de servicio y tres roles personalizados. Al ver `==> Limpieza completada.`, comprobar en la consola que se retiraron los recursos del entorno de la demo.
