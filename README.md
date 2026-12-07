# AndesRetail S.A. en Google Cloud

Proyecto integrador de Servicios Cloud sobre la migración de una tienda en línea desde servidores locales a Google Cloud Platform (GCP). El entorno académico está desplegado en `us-central1`.

| Campo | Detalle |
| --- | --- |
| Universidad | Universidad Tecnológica del Perú (UTP) |
| Curso | Servicios Cloud |
| Sección y modalidad | 43638 · Virtual en vivo · Campus Virtual |
| Docente | Christian Alonso Vega Cervantes |

| Integrante | Código | Correo UTP |
| --- | --- | --- |
| Frank Emiliano Vargas Huamán | `U23243651` | `U23243651@utp.edu.pe` |
| Maricielo Yuriko Caballero Tirado | `U22241033` | `U22241033@utp.edu.pe` |
| Josue Fernando Ccama Tacanahui | `U24263245` | `U24263245@utp.edu.pe` |

## Entorno desplegado

| Recurso | Identificador |
| --- | --- |
| Proyecto GCP | `project-6cbcc010-facf-444e-a88` |
| Región | `us-central1` |
| Balanceador HTTP global | `fr-andesretail-http` · [http://136.81.11.13](http://136.81.11.13) |
| Cloud SQL | `sql-andesretail-prod` · IP privada `10.121.0.3` |

La tienda en servidores locales sufría caídas en campañas como Cyber Days. La infraestructura local carecía de redundancia entre zonas y tenía respaldos sin cifrado ni recuperación a un punto en el tiempo.

### Arquitectura y seguridad

- **Red.** La VPC `vpc-andesretail-prod` usa la subred de borde `10.10.1.0/24` y la privada `10.10.2.0/24`. Cloud NAT permite la salida a Internet y Private Google Access habilita el acceso a servicios de Google desde la subred privada.
- **Firewall.** Las reglas para `andesretail-web` aceptan TCP `8080` desde el balanceador y sus verificadores de estado (`130.211.0.0/22`, `35.191.0.0/16`). SSH por TCP `22` queda restringido a Identity-Aware Proxy (`35.235.240.0/20`), con un bloqueo explícito para Internet.
- **Cómputo.** El grupo regional `mig-andesretail-web` usa la plantilla `tpl-andesretail-web-v1` con Debian 12 e instancias `e2-micro` sin IP pública. Opera en `us-central1-a`, `us-central1-b` y `us-central1-c`, escala de 2 a 6 réplicas con un objetivo de CPU del 70 % y tiene un *cool-down* de `90 s`. El balanceador usa `/health` para comprobar las instancias.
- **Datos.** Cloud SQL ejecuta MySQL 8.0 en `db-f1-micro`, con acceso privado por `peering-andesretail-sql`, respaldos diarios a las `03:00` y registro binario. El bucket `andesretail-assets-project-6cbcc010-facf-444e-a88` usa versionado y acceso uniforme.
- **IAM.** La aplicación se ejecuta con `sa-andesretail-web`. Los roles `andesretailNetworkAdmin`, `andesretailDeveloper` y `andesretailAuditor` aplican el principio de mínimo privilegio.
- **FinOps.** Cómputo, base de datos, almacenamiento y alertas usan las etiquetas `proyecto=andesretail`, `entorno=produccion`, `curso=servicios-cloud`, `seccion=43638`, `equipo=grupo-3` y `capa`.

![Arquitectura multizona y flujo de tráfico](diagrams/andesretail_architecture.png)

![Reglas de firewall y roles de Cloud IAM](diagrams/andesretail_security_iam.png)

### Interfaz web

- **Gestión FinOps.** El portal muestra las etiquetas **Proyecto**, **Entorno**, **Equipo**, **Curso**, **Área / Centro de costo** y **Versión**. El bloque colapsable *Ver identificadores técnicos* reúne el ID del proyecto, las IP privadas y los valores originales de las etiquetas para auditoría.
- **Vitrina y catálogo.** La vitrina de producto destacado permite elegir entre cuatro productos, de `AR-101` a `AR-104`. El catálogo se presenta en cuadrícula o lista, con chips de color suave y una *Ficha técnica* con marca, garantía y especificaciones por producto.
- **Cotizador Rápido (Proforma).** Calcula el subtotal, el IGV (18 %) y el total en soles. La acción *Imprimir proforma* genera la versión para impresión.

La consola multizona reúne tres acciones para la demostración.

| Acción | Resultado |
| --- | --- |
| *Probar nodo activo* | Identifica la instancia y la zona que atienden la consulta. |
| *Simular 6 visitas simultáneas* | Muestra la distribución por zona, los servidores que respondieron y la latencia. |
| *Probar carga de procesador* | Mide el tiempo de 8 000 ciclos de cómputo en la instancia que responde. |

El bloque colapsable *Ver respuesta técnica (JSON)* muestra la respuesta de la prueba de procesador.

![Captura del portal a través del balanceador HTTP](docs/evidencia_web_lb.png)

### Disponibilidad y autoescalado

- **Uptime Check.** `uptime-andesretail-lb` consulta `/health` cada 60 s. La validación registró `6/6` ubicaciones activas y `150/150` comprobaciones exitosas.
- **Prueba de estrés.** La carga de 24 hilos durante 300 s llevó al grupo de instancias de `2 -> 4 -> 6` réplicas. Cloud Monitoring registró un pico de CPU de `273,76 %`. El grupo regresó a 2 réplicas y tenía un *cool-down* configurado de `90 s`.
- **Alertas.** Cloud Monitoring notifica por correo cuando la CPU supera el 70 % o el grupo baja de 2 instancias.

El tablero tiene cuatro paneles y se identifica en la API como `projects/475091095904/dashboards/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d`. [Tablero de Cloud Monitoring](https://console.cloud.google.com/monitoring/dashboards/custom/f26748bd-70ae-44af-a8d2-4f0ab4e8f12d?project=project-6cbcc010-facf-444e-a88)

## Costos estimados en Google Cloud Pricing Calculator

La estimación para producción en `us-central1` compara el precio bajo demanda con un escenario que aplica descuentos por compromiso de uso de un año en Compute Engine y Cloud SQL, operación de Dev/QA durante 240 h/mes y reglas de ciclo de vida hacia Nearline.

| Indicador | Estimación en USD |
| --- | ---: |
| Costo mensual bajo demanda | $268,51 |
| Costo mensual optimizado | $191,24 |
| Ahorro mensual | $77,27 (28,8 %) |
| Ahorro anual proyectado | $927,24 |
| Costo anual optimizado | $2.294,88 |

- [Resumen de la estimación](https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D)
- [Calculadora interactiva](https://cloud.google.com/products/calculator?dl=CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg)
- [Captura de la cotización](docs/evidencia_pricing_calculator.png)

## Correspondencia entre las 4 fases oficiales UTP y las 7 etapas operativas

La [guía del proyecto](docs/Guia_Proyecto_Servicios_Cloud.pdf) define las cuatro fases. El [guion de la demostración](docs/Guion_Video_Demo_GCP.md) las desglosa en siete etapas.

| Fase oficial UTP | Etapas operativas | Script o evidencia |
| --- | --- | --- |
| **1. Diseño de Arquitectura y Gobernanza** | **1.** Gobernanza y APIs | [Gobernanza](deploy/01_fase1_gobernanza.sh) · [Diagrama editable](diagrams/andesretail_architecture.drawio) |
| **2. Redes y Conectividad** | **2.** Red VPC, Cloud NAT y firewall | [Redes](deploy/02_fase2_redes_vpc.sh) |
| **3. Cómputo, Autoescalado y Datos** | **3.** Cómputo elástico con MIG y balanceador<br>**4.** Persistencia en Cloud SQL privado y Cloud Storage | [Cómputo y datos](deploy/03_fase3_computo_datos.sh) |
| **4. Seguridad, Observabilidad y Presupuesto** | **5.** IAM y etiquetas FinOps<br>**6.** Observabilidad, metadatos y prueba de estrés<br>**7.** Optimización FinOps, limpieza y sustentación | [IAM](deploy/04_fase4_iam_monitoring.sh) y [etiquetado de recursos](deploy/03_fase3_computo_datos.sh)<br>[Prueba de estrés](deploy/stress_test.sh)<br>[Cotización](docs/evidencia_pricing_calculator.png) y [limpieza](deploy/cleanup_gcp.sh) |

## Scripts de operación (`deploy/*.sh`)

> **El entorno ya está desplegado y operativo en Google Cloud.** El portal está disponible en [http://136.81.11.13](http://136.81.11.13). Los scripts Bash son Infraestructura como Código (IaC) para auditar, reproducir el despliegue o limpiar los recursos después de la sustentación con [`cleanup_gcp.sh`](deploy/cleanup_gcp.sh).

### Preparación para un nuevo despliegue

Usa Google Cloud Shell o `gcloud` autenticado con facturación o créditos educativos activos. Ejecuta los comandos desde la raíz del repositorio.

```bash
gcloud config set project project-6cbcc010-facf-444e-a88
chmod +x deploy/*.sh
```

Antes del despliegue puedes definir `DB_PASS`, `REGION` y `NOTIFICATION_EMAIL`. Los valores predeterminados de región y correo son `us-central1` y `U23243651@utp.edu.pe`. [Configuración de entorno](deploy/00_env.sh)

### Despliegue por fase

```bash
./deploy/01_fase1_gobernanza.sh
./deploy/02_fase2_redes_vpc.sh
./deploy/03_fase3_computo_datos.sh
./deploy/04_fase4_iam_monitoring.sh
```

El orquestador [`deploy_gcp.sh`](deploy/deploy_gcp.sh) ejecuta las cuatro fases en ese orden.

### Prueba de estrés y limpieza posterior

| Comando | Función |
| --- | --- |
| `./deploy/stress_test.sh` | Envía carga a `/stress?n=25000` con 24 hilos durante 300 s por defecto y registra el número de réplicas cada 15 s. |
| `./deploy/cleanup_gcp.sh` | Retira los recursos desplegados para la demostración después de la sustentación. |

La limpieza incluye el balanceador, el grupo de instancias, Cloud SQL, el bucket, la red y los recursos de IAM y monitoreo.

## Archivos para revisión y sustentación

| Archivo | Contenido |
| --- | --- |
| [Aplicación web](app/server.py) | Servicio en Python con catálogo de Cloud SQL, verificación de Cloud Storage y metadatos de Compute Engine. Rutas `/`, `/health`, `/api/catalog`, `/api/metadata` y `/stress`. |
| [Tablero](monitoring/dashboard.json), [alerta de CPU](monitoring/alert_cpu_high.json) y [alerta de instancias](monitoring/alert_instance_down.json) | Definiciones JSON de Cloud Monitoring. |
| [Arquitectura en SVG](diagrams/andesretail_architecture.svg) y [seguridad en SVG](diagrams/andesretail_security_iam.svg) | Diagramas vectoriales de la topología y de las reglas de firewall e IAM. |
| [Informe técnico](docs/Informe_Tecnico_AndesRetail_GCP.pdf) | Documento en formato APA 7 con arquitectura, seguridad, costos y resultados de las pruebas. |
| [Guion grupal](docs/Guion_Video_Demo_GCP.md) | Cinco escenas para grabar y sustentar la demostración en 5 a 7 minutos, con un banco de preguntas. |
