#!/usr/bin/env python3
"""
Generador del Informe Técnico de Arquitectura bajo normas APA 7.ª edición
con carátula institucional UTP (logo oficial SVG), índice ordenado de dos
pasadas (números de página exactos), figuras de ancho completo y cero AI-slop.
"""
import base64
import os
import unicodedata
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(DOCS_DIR)
UTP_LOGO = os.path.join(DOCS_DIR, "logo_utp.svg")
DIAG_ARCH = os.path.join(ROOT_DIR, "diagrams", "andesretail_architecture.png")
DIAG_SEC = os.path.join(ROOT_DIR, "diagrams", "andesretail_security_iam.png")
EVIDENCIA_WEB = os.path.join(DOCS_DIR, "evidencia_web_lb.png")
OUT_PDF = os.path.join(DOCS_DIR, "Informe_Tecnico_AndesRetail_GCP.pdf")

TOC_ITEMS = [
    ("toc_resumen", "Resumen", 1, "Resumen"),
    ("toc_sec1", "Contexto Operativo y Análisis de Requerimientos", 1, "Contexto Operativo y Análisis de Requerimientos"),
    ("toc_sec1_1", "Justificación de Compute Engine (MIG) Frente a Alternativas sin Servidor", 2, "Justificación de Compute Engine (MIG)"),
    ("toc_sec2", "Arquitectura Multi-Zona y Topología de Red", 1, "Arquitectura Multi-Zona y Topología de Red"),
    ("toc_sec2_1", "Segmentación de Subredes, Cloud NAT y Conectividad Privada", 2, "Segmentación de Subredes, Cloud NAT"),
    ("toc_sec2_2", "Seguridad Perimetral y Reglas de Firewall", 2, "Seguridad Perimetral y Reglas de Firewall"),
    ("toc_sec3", "Cómputo Elástico, Almacenamiento y Observabilidad", 1, "Cómputo Elástico, Almacenamiento y Observabilidad"),
    ("toc_sec3_1", "Grupo de Instancias Administradas y Balanceo Global", 2, "Grupo de Instancias Administradas y Balanceo Global"),
    ("toc_sec3_2", "Persistencia Gestionada y Copias de Seguridad", 2, "Persistencia Gestionada y Copias de Seguridad"),
    ("toc_sec3_3", "Paneles y Alertas en Cloud Monitoring", 2, "Paneles y Alertas en Cloud Monitoring"),
    ("toc_sec4", "Gobierno en Cloud IAM y Optimización de Costos", 1, "Gobierno en Cloud IAM y Optimización de Costos"),
    ("toc_sec4_1", "Principio de Mínimo Privilegio mediante Roles Personalizados", 2, "Principio de Mínimo Privilegio mediante Roles"),
    ("toc_sec4_2", "Simulación en Google Cloud Pricing Calculator y Estrategia FinOps", 2, "Simulación en Google Cloud Pricing Calculator"),
    ("toc_sec5", "Ejecución Metodológica y Validación Operativa en Vivo", 1, "Ejecución Metodológica y Validación Operativa en Vivo"),
    ("toc_sec5_1", "Mapeo entre las 4 Fases UTP y las 7 Etapas Operativas", 2, "Mapeo entre las 4 Fases UTP y las 7 Etapas Operativas"),
    ("toc_sec5_2", "Resultados de Validación en Vivo, Metadata, Etiquetas FinOps y Estrés", 2, "Resultados de Validación en Vivo, Metadata, Etiquetas FinOps y Estrés"),
    ("toc_conc", "Conclusiones", 1, "Conclusiones"),
    ("toc_refs", "Referencias", 1, "Referencias"),
]

TOC_TABLES = [
    ("tbl1", "Tabla 1. Matriz de correspondencia entre brechas locales y servicios implementados en GCP", "Matriz de correspondencia entre brechas locales"),
    ("tbl2", "Tabla 2. Especificación de recursos de red y conectividad en la VPC personalizada", "Especificación de recursos de red y conectividad"),
    ("tbl3", "Tabla 3. Reglas de firewall restrictivas implementadas en la VPC personalizada", "Reglas de firewall restrictivas implementadas"),
    ("tbl4", "Tabla 4. Matriz de roles personalizados y permisos mínimos asignados en Cloud IAM", "Matriz de roles personalizados y permisos mínimos"),
    ("tbl5", "Tabla 5. Comparativa de costos mensuales estimados en us-central1 (On-Demand vs. Optimizado)", "Comparativa de costos mensuales estimados"),
    ("tbl6", "Tabla 6. Validación en vivo, metadata de cómputo, etiquetas FinOps y prueba de estrés en GCP", "Validación en vivo, metadata de cómputo, etiquetas FinOps y prueba de estrés en GCP"),
]

TOC_FIGURES = [
    ("fig1", "Figura 1. Arquitectura empresarial multi-zona y flujo de tráfico en Google Cloud Platform", "Arquitectura empresarial multi-zona y flujo"),
    ("fig2", "Figura 2. Matriz de seguridad perimetral en firewall VPC y segregación de roles en Cloud IAM", "Matriz de seguridad perimetral en firewall VPC"),
    ("fig3", "Figura 3. Evidencia web en vivo de AndesRetail S.A. detrás del Global HTTP Load Balancer", "Evidencia web en vivo de AndesRetail S.A. detrás del Global HTTP Load Balancer"),
]


def load_b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def render_toc_rows(entries: list, page_map: dict, is_section: bool = False) -> str:
    rows = []
    for key, label, *rest in entries:
        level = rest[0] if is_section else 1
        pg = page_map.get(key, "0")
        cls = "toc-row toc-l1" if (is_section and level == 1) else ("toc-row toc-l2" if is_section else "toc-row toc-l2")
        if not is_section:
            cls = "toc-row toc-sub"
        rows.append(
            f'<div class="{cls}">'
            f'<span class="toc-text">{label}</span>'
            f'<span class="toc-dots"></span>'
            f'<span class="toc-pg">{pg}</span>'
            f'</div>'
        )
    return "\n".join(rows)


def build_html(utp_b64: str, arch_b64: str, sec_b64: str, web_b64: str, page_map: dict) -> str:
    toc_sec_html = render_toc_rows(TOC_ITEMS, page_map, is_section=True)
    toc_tbl_html = render_toc_rows(TOC_TABLES, page_map, is_section=False)
    toc_fig_html = render_toc_rows(TOC_FIGURES, page_map, is_section=False)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <style>
    @page {{
      size: A4;
      margin: 25.4mm 25.4mm 25.4mm 25.4mm;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: 'Carlito', 'Liberation Sans', sans-serif;
      color: #111111;
      background: #FFFFFF;
      font-size: 11pt;
      line-height: 1.48;
      text-align: left;
      margin: 0;
    }}

    /* PORTADA INSTITUCIONAL UTP + FORMATO APA 7 */
    .title-page {{
      display: flex;
      flex-direction: column;
      min-height: 242mm;
      page-break-after: always;
    }}
    .utp-header {{
      text-align: center;
      margin-top: 2mm;
      margin-bottom: 14mm;
    }}
    .utp-logo {{
      height: 21mm;
      width: auto;
      display: block;
      margin: 0 auto 8px auto;
    }}
    .utp-univ {{
      font-size: 12.5pt;
      font-weight: 700;
      letter-spacing: 0.6px;
      color: #111111;
      margin: 0 0 2px 0;
    }}
    .utp-fac {{
      font-size: 10.5pt;
      color: #333333;
      margin: 0 0 10px 0;
    }}
    .utp-rule {{
      width: 68%;
      margin: 0 auto;
      border: none;
      border-top: 1.5pt solid #B50D30;
    }}
    .tp-center {{
      text-align: center;
      margin: 6mm 0 10mm 0;
    }}
    .tp-title {{
      font-size: 15pt;
      font-weight: 700;
      line-height: 1.35;
      color: #111111;
      margin: 0 auto 10px auto;
      max-width: 94%;
    }}
    .tp-sub {{
      font-size: 10.5pt;
      font-style: italic;
      color: #333333;
      line-height: 1.4;
      max-width: 90%;
      margin: 0 auto;
      text-align: center;
      text-indent: 0;
    }}
    .tp-acad-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 6mm 0 8mm 0;
      font-size: 9.5pt;
      border-top: 1.5px solid #111111;
      border-bottom: 1.5px solid #111111;
    }}
    .tp-acad-table td {{
      padding: 5.5px 6px;
      border-bottom: 0.6px solid #D1D5DB;
      vertical-align: top;
      text-align: left;
    }}
    .tp-acad-table tr:last-child td {{
      border-bottom: none;
    }}
    .tp-acad-table td.lbl {{
      font-weight: 700;
      width: 17%;
      color: #111111;
    }}
    .tp-acad-table td.val {{
      width: 33%;
      color: #1F2937;
    }}
    .tp-author-note {{
      margin-top: auto;
      padding-top: 8px;
      border-top: 0.75px solid #CBD5E1;
      font-size: 9.8pt;
      line-height: 1.42;
    }}
    .tp-author-note h3 {{
      text-align: center;
      font-size: 10.5pt;
      font-weight: 700;
      font-style: normal;
      margin: 4px 0 6px 0;
    }}
    .tp-author-note p {{
      text-indent: 12.7mm;
      margin: 0 0 4px 0;
    }}

    /* ÍNDICE ORDENADO (PÁGINA 2) */
    .toc-page {{
      page-break-after: always;
    }}
    .toc-block-title {{
      font-size: 11pt;
      font-weight: 700;
      color: #111111;
      margin: 14px 0 6px 0;
      padding-bottom: 3px;
      border-bottom: 1px solid #111111;
    }}
    .toc-row {{
      display: flex;
      align-items: baseline;
      font-size: 10pt;
      line-height: 1.48;
      margin-bottom: 2px;
    }}
    .toc-l1 {{
      font-weight: 700;
      margin-top: 4px;
    }}
    .toc-l2 {{
      padding-left: 8mm;
      font-weight: 400;
    }}
    .toc-sub {{
      font-weight: 400;
      font-size: 9.7pt;
      margin-bottom: 3px;
    }}
    .toc-dots {{
      flex: 1;
      border-bottom: 1px dotted #94A3B8;
      margin: 0 6px;
      min-width: 14px;
    }}
    .toc-pg {{
      font-weight: 600;
      min-width: 18px;
      text-align: right;
    }}

    /* JERARQUÍA DE TÍTULOS APA 7 */
    .page-break {{ page-break-before: always; }}
    h1 {{
      text-align: center;
      font-size: 12pt;
      font-weight: 700;
      margin: 16px 0 10px 0;
      page-break-after: avoid;
    }}
    .page-break > h1:first-child {{
      margin-top: 0;
    }}
    h2 {{
      text-align: left;
      font-size: 11pt;
      font-weight: 700;
      margin: 13px 0 5px 0;
      page-break-after: avoid;
    }}
    h3 {{
      text-align: left;
      font-size: 11pt;
      font-weight: 700;
      font-style: italic;
      margin: 10px 0 4px 0;
      page-break-after: avoid;
    }}

    /* PÁRRAFOS APA 7 */
    p {{
      margin: 0 0 6px 0;
      text-indent: 12.7mm;
      text-align: left;
    }}
    p.no-indent {{
      text-indent: 0;
    }}
    p.keywords {{
      text-indent: 12.7mm;
      margin-top: 10px;
    }}
    ol, ul {{
      margin: 6px 0 10px 12.7mm;
      padding-left: 16px;
    }}
    li {{
      margin-bottom: 4px;
    }}
    code {{
      font-family: 'Fira Code', 'Liberation Mono', monospace;
      font-size: 9pt;
      color: #111111;
    }}

    /* TABLAS APA 7 */
    .apa-table-block {{
      margin: 10px 0 12px 0;
      page-break-inside: avoid;
    }}
    .apa-label {{
      font-weight: 700;
      font-size: 10.5pt;
      margin: 0 0 2px 0;
      text-indent: 0;
      page-break-after: avoid;
    }}
    .apa-title {{
      font-style: italic;
      font-size: 10.5pt;
      margin: 0 0 6px 0;
      text-indent: 0;
      page-break-after: avoid;
    }}
    table.apa {{
      width: 100%;
      border-collapse: collapse;
      font-size: 9.2pt;
      line-height: 1.32;
      border-top: 1.5px solid #000000;
      border-bottom: 1.5px solid #000000;
    }}
    table.apa thead th {{
      font-weight: 700;
      text-align: left;
      padding: 5px 5px;
      border-bottom: 1px solid #000000;
      background: transparent;
      color: #000000;
      vertical-align: bottom;
    }}
    table.apa tbody td {{
      padding: 4.5px 5px;
      vertical-align: top;
      border: none;
      background: transparent;
    }}
    table.apa tbody tr.total-row td {{
      border-top: 1px solid #000000;
      font-weight: 700;
    }}
    .apa-note {{
      font-size: 9.5pt;
      line-height: 1.4;
      margin: 6px 0 0 0;
      text-indent: 0;
      overflow-wrap: anywhere;
    }}

    /* FIGURAS APA 7 */
    .apa-figure-block {{
      margin: 12px 0 14px 0;
      page-break-inside: avoid;
    }}
    .apa-figure-img-wrap {{
      padding: 4px 0;
      background: #FFFFFF;
      text-align: center;
    }}
    .apa-figure-img-wrap img {{
      width: 100%;
      height: auto;
      display: block;
    }}
    .apa-figure-img-wrap img.evidencia-web {{
      width: auto;
      max-width: 100%;
      max-height: 130mm;
      margin: 0 auto;
      border: 0.6px solid #CBD5E1;
    }}

    /* REFERENCIAS APA 7 */
    .ref-item {{
      padding-left: 12.7mm;
      text-indent: -12.7mm;
      margin: 0 0 10px 0;
      text-align: left;
      overflow-wrap: anywhere;
    }}
  </style>
</head>
<body>

  <!-- PÁGINA 1: CARÁTULA INSTITUCIONAL UTP EN FORMATO APA 7 -->
  <section class="title-page">
    <div class="utp-header">
      <img class="utp-logo" src="data:image/svg+xml;base64,{utp_b64}" alt="Logo Oficial UTP" />
      <div class="utp-univ">UNIVERSIDAD TECNOLÓGICA DEL PERÚ</div>
      <div class="utp-fac">Facultad de Ingeniería · Carrera de Ingeniería de Sistemas e Informática</div>
      <hr class="utp-rule" />
    </div>

    <div class="tp-center">
      <div class="tp-title">Diseño e Implementación de Infraestructura Empresarial en Google Cloud Platform para el Comercio Electrónico de AndesRetail S.A.</div>
      <p class="tp-sub">Arquitectura multi-zona, conectividad VPC privada, cómputo autoescalable, seguridad IAM, observabilidad y optimización FinOps</p>
    </div>

    <table class="tp-acad-table">
      <tbody>
        <tr>
          <td class="lbl">Asignatura:</td>
          <td class="val">Servicios Cloud</td>
          <td class="lbl">Sección / Mod.:</td>
          <td class="val">43638 · Virtual en vivo</td>
        </tr>
        <tr>
          <td class="lbl">Docente:</td>
          <td class="val">Christian Alonso Vega Cervantes</td>
          <td class="lbl">Período:</td>
          <td class="val">2026-II · Diciembre de 2026</td>
        </tr>
        <tr>
          <td class="lbl">Estudiantes:</td>
          <td colspan="3" style="width:83%;color:#1F2937;">Vargas Huamán, Frank Emiliano (<code>U23243651</code>)<br/>Caballero Tirado, Maricielo Yuriko (<code>U22241033</code>)<br/>Ccama Tacanahui, Josue Fernando (<code>U24263245</code>)</td>
        </tr>
        <tr>
          <td class="lbl">Correos UTP:</td>
          <td class="val"><code>U23243651@utp.edu.pe</code><br/><code>U22241033@utp.edu.pe</code><br/><code>U24263245@utp.edu.pe</code></td>
          <td class="lbl">Modalidad:</td>
          <td class="val">Grupal (3 integrantes)</td>
        </tr>
        <tr>
          <td class="lbl">Sede:</td>
          <td colspan="3" style="width:83%;color:#1F2937;">Virtual</td>
        </tr>
      </tbody>
    </table>

    <div class="tp-author-note">
      <h3>Nota del Autor</h3>
      <p>Informe técnico elaborado en modalidad grupal (3 integrantes) por Frank Emiliano Vargas Huamán (código <code>U23243651</code>), Maricielo Yuriko Caballero Tirado (código <code>U22241033</code>) y Josue Fernando Ccama Tacanahui (código <code>U24263245</code>), estudiantes de la carrera de Ingeniería de Sistemas e Informática en la Universidad Tecnológica del Perú, como trabajo integrador final del curso de Servicios Cloud (Sección 43638). Los scripts declarativos de infraestructura por fases, el servicio web de demostración y las definiciones de monitoreo residen en el repositorio del proyecto <code>andesretail-gcp-cloud</code>.</p>
      <p>Correspondencia académica: <code>U23243651@utp.edu.pe</code>, <code>U22241033@utp.edu.pe</code>, <code>U24263245@utp.edu.pe</code>.</p>
    </div>
  </section>

  <!-- PÁGINA 2: ÍNDICE ORDENADO -->
  <section class="toc-page">
    <h1 style="margin-top:0;">Índice General</h1>
    {toc_sec_html}

    <div class="toc-block-title">Índice de Tablas</div>
    {toc_tbl_html}

    <div class="toc-block-title">Índice de Figuras</div>
    {toc_fig_html}
  </section>

  <!-- PÁGINA 3: RESUMEN -->
  <section class="page-break">
    <h1>Resumen</h1>
    <p class="no-indent">La empresa comercial AndesRetail S.A. enfrenta interrupciones operativas durante campañas de alta concurrencia como Cyber Days debido a las limitaciones de capacidad fija, ausencia de redundancia multizona y vulnerabilidad de respaldos en su centro de datos físico local. El presente informe técnico especifica el diseño, el aprovisionamiento por fases y la validación de una arquitectura moderna en Google Cloud Platform (GCP) dentro de la región <code>us-central1</code>. La topología propuesta emplea una red privada virtual (VPC) personalizada con subredes de borde y aplicación aisladas, enrutamiento saliente mediante Cloud NAT y reglas de firewall restrictivas que eliminan el acceso SSH directo desde Internet en favor de Identity-Aware Proxy (IAP). En la capa de cómputo y datos se implementa un Grupo de Instancias Administradas (MIG) multizona con autoescalado automático al superar el 70 % de utilización de CPU detrás de un balanceador de carga HTTP(S) global, conectado por Private Service Access a una instancia privada de Cloud SQL (MySQL 8.0) y a Cloud Storage con versionado. Asimismo, se definen tres roles personalizados en Cloud IAM bajo el principio de mínimo privilegio, paneles y alertas activas en Cloud Monitoring, y una estrategia FinOps basada en descuentos por uso comprometido que reduce el gasto mensual proyectado en un 28,8 %.</p>
    <p class="keywords"><em>Palabras clave:</em> Google Cloud Platform, arquitectura multi-zona, VPC personalizada, autoescalado, Cloud IAM, optimización de costos.</p>
  </section>

  <!-- PÁGINA 4+: CUERPO DEL INFORME -->
  <section class="page-break">
    <h1>Contexto Operativo y Análisis de Requerimientos</h1>
    <p>El entorno físico local (<em>On-Premise</em>) de AndesRetail S.A. concentra los servicios web y transaccionales en servidores sin elasticidad horizontal. Cuando el tráfico de usuarios crece de manera abrupta durante eventos promocionales, la saturación de procesador y memoria provoca caídas del catálogo en línea. Al mismo tiempo, mantener infraestructura física dimensionada para el pico máximo anual genera costos fijos improductivos durante los meses de demanda regular.</p>
    <p>La migración hacia Google Cloud Platform adopta un enfoque de modernización por capas (<em>Lift-and-Modernize</em>). La aplicación web se desacopla en instancias sin estado replicables, mientras la persistencia relacional y los archivos estáticos se delegan a servicios gestionados de plataforma (PaaS), eliminando la administración manual de parches de motor de base de datos y copias de respaldo locales. En la Tabla 1 se sintetiza la correspondencia entre los problemas actuales y los servicios seleccionados en la nube.</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 1</p>
      <p class="apa-title">Matriz de correspondencia entre brechas locales y servicios implementados en GCP</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:24%;">Problemática On-Premise</th>
            <th style="width:24%;">Requerimiento Técnico</th>
            <th style="width:39%;">Solución Arquitectónica en GCP</th>
            <th style="width:13%;">Modelo</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Caídas durante picos de tráfico en Cyber Days</td>
            <td>Elasticidad horizontal automática y balanceo</td>
            <td>Global External HTTP(S) Load Balancer y Compute Engine MIG con escalado al superar 70 % de CPU</td>
            <td>IaaS</td>
          </tr>
          <tr>
            <td>Punto único de falla en centro de datos físico</td>
            <td>Alta disponibilidad distribuida por zonas</td>
            <td>MIG regional repartido entre <code style="white-space:nowrap">us-central1-a</code>, <code style="white-space:nowrap">us-central1-b</code> y <code style="white-space:nowrap">us-central1-c</code> con autorreparación</td>
            <td>IaaS</td>
          </tr>
          <tr>
            <td>Exposición de red y acceso SSH sin control</td>
            <td>Aislamiento perimetral y túnel administrativo</td>
            <td>VPC personalizada, subred privada sin IPs públicas, Cloud NAT y acceso restringido vía IAP</td>
            <td>Red / Sec</td>
          </tr>
          <tr>
            <td>Respaldos locales vulnerables y sin cifrado</td>
            <td>Persistencia aislada y recuperación puntual</td>
            <td>Cloud SQL (MySQL 8.0) con IP privada, respaldo diario a las 03:00 y registro binario (PITR)</td>
            <td>PaaS</td>
          </tr>
          <tr>
            <td>Ausencia de métricas y exceso de privilegios</td>
            <td>Mínimo privilegio y alertas tempranas</td>
            <td>Roles personalizados en Cloud IAM y políticas de alerta en Cloud Monitoring</td>
            <td>Gobierno</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Elaboración propia con base en los requerimientos técnicos del proyecto AndesRetail S.A. IaaS = Infraestructura como Servicio; PaaS = Plataforma como Servicio; PITR = Recuperación a un punto en el tiempo.</p>
    </div>

    <h2>Justificación de Compute Engine (MIG) Frente a Alternativas sin Servidor</h2>
    <p>Se evaluaron tres opciones de cómputo en GCP: Cloud Run, Google Kubernetes Engine (GKE) y Compute Engine con Managed Instance Group (MIG) (Google Cloud, 2026a). Se seleccionó Compute Engine MIG porque permite migrar cargas empresariales tradicionales conservando control directo sobre el sistema operativo Debian 12 y servicios <code>systemd</code>, sin introducir la sobrecarga de administración de un clúster Kubernetes en la etapa inicial.</p>
    <p>Cada nodo se aprovisiona desde la plantilla inmutable <code>tpl-andesretail-web-v1</code> sin dirección IP externa (<code>--no-address</code>). Durante el arranque, la instancia descarga el servicio desde Cloud Storage, instala el controlador MySQL a través de Cloud NAT y expone el puerto 8080 exclusivamente para las verificaciones de salud (<code>/health</code>) y el tráfico proveniente del balanceador global.</p>

    <h1>Arquitectura Multi-Zona y Topología de Red</h1>
    <p>El diseño separa los planos de exposición pública, cómputo privado y persistencia gestionada dentro de una única red privada virtual personalizada (<code>vpc-andesretail-prod</code>). La Figura 1 ilustra la arquitectura completa y el recorrido secuencial de las peticiones desde el usuario final hasta los servicios de datos.</p>

    <div class="apa-figure-block">
      <p class="apa-label">Figura 1</p>
      <p class="apa-title">Arquitectura empresarial multi-zona y flujo de tráfico en Google Cloud Platform</p>
      <div class="apa-figure-img-wrap">
        <img src="data:image/png;base64,{arch_b64}" alt="Arquitectura GCP AndesRetail S.A." />
      </div>
      <p class="apa-note"><em>Nota.</em> El diagrama representa el flujo de ingreso web (1-2), administración remota segura mediante túnel IAP (3), salida controlada por Cloud NAT (4), enlace privado hacia Cloud SQL mediante Private Service Access (5) y consumo de objetos en Cloud Storage (6). Archivo fuente editable en <code>diagrams/andesretail_architecture.drawio</code>.</p>
    </div>

    <h2>Segmentación de Subredes, Cloud NAT y Conectividad Privada</h2>
    <p>Para evitar la permisividad por defecto de la red predeterminada de GCP, se crea una VPC en modo personalizado (<code>--subnet-mode=custom</code>) con enrutamiento regional en <code>us-central1</code> (Google Cloud, 2026h). Esta red se divide en dos subredes funcionales: una subred de borde (<code>subnet-public-edge</code>) destinada a alojar el Gateway de Cloud NAT junto al Cloud Router para salidas sin IP pública (Google Cloud, 2026c), y una subred privada de aplicación (<code>subnet-private-app</code>) con Private Google Access habilitado para las máquinas virtuales del MIG.</p>
    <p>Adicionalmente, la comunicación hacia Cloud SQL evita el direccionamiento público mediante la reserva de un bloque <code>/16</code> interno (<code>peering-andesretail-sql</code>) enlazado al servicio gestionado <code>servicenetworking.googleapis.com</code>. En la Tabla 2 se detallan los parámetros de red configurados en la Fase 2 del despliegue.</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 2</p>
      <p class="apa-title">Especificación de recursos de red y conectividad en la VPC personalizada</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:20%;">Componente</th>
            <th style="width:25%;">Identificador en GCP</th>
            <th style="width:25%;">Rango CIDR / Parámetro</th>
            <th style="width:30%;">Función en la Topología</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>VPC Custom</td>
            <td><code>vpc-andesretail-prod</code></td>
            <td>Modo Custom · Regional</td>
            <td>Aislamiento lógico total de la infraestructura</td>
          </tr>
          <tr>
            <td>Subred Borde</td>
            <td><code>subnet-public-edge</code></td>
            <td><code>10.10.1.0/24</code></td>
            <td>Aloja <code>router-andesretail</code> y Cloud NAT</td>
          </tr>
          <tr>
            <td>Subred Privada</td>
            <td><code>subnet-private-app</code></td>
            <td><code>10.10.2.0/24</code> · PGA</td>
            <td>Aloja instancias MIG sin IP pública externa</td>
          </tr>
          <tr>
            <td>Cloud NAT</td>
            <td><code>nat-andesretail-prod</code></td>
            <td>IPs NAT automáticas</td>
            <td>Tráfico saliente para actualizaciones Debian/APT</td>
          </tr>
          <tr>
            <td>VPC Peering</td>
            <td><code>peering-andesretail-sql</code></td>
            <td>Prefijo <code>/16</code> privado</td>
            <td>Canal cifrado hacia Cloud SQL (TCP 3306)</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> PGA = Private Google Access habilitado en subred privada para consumir APIs de Cloud Storage y Cloud Logging sin atravesar Internet.</p>
    </div>

    <h2>Seguridad Perimetral y Reglas de Firewall</h2>
    <p>El tráfico entrante hacia las instancias con etiqueta <code>andesretail-web</code> se gobierna mediante reglas explícitas de menor privilegio (Google Cloud, 2026h). Se autoriza únicamente el puerto TCP 8080 desde los rangos oficiales de Google Cloud Load Balancing y Health Checks (<code>130.211.0.0/22</code> y <code>35.191.0.0/16</code>), se restringe el acceso administrativo SSH (puerto 22) al rango de Identity-Aware Proxy (<code>35.235.240.0/20</code>) (Google Cloud, 2026g) y se impone una regla de denegación explícita contra cualquier origen en Internet (<code>0.0.0.0/0</code>). La Tabla 3 detalla las reglas configuradas y la Figura 2 contrasta esta matriz de filtrado perimetral con la segregación de identidades en Cloud IAM.</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 3</p>
      <p class="apa-title">Reglas de firewall restrictivas implementadas en la VPC personalizada</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:31%;">Nombre de la Regla</th>
            <th style="width:11%;">Prioridad</th>
            <th style="width:28%;">Origen Permitido / Bloqueado</th>
            <th style="width:19%;">Puerto / Etiqueta</th>
            <th style="width:11%;">Acción</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><code>fw-andesretail-allow-lb-hc</code></td>
            <td>900</td>
            <td><code>130.211.0.0/22</code>, <code>35.191.0.0/16</code></td>
            <td>TCP <code>8080</code> (web)</td>
            <td>ALLOW</td>
          </tr>
          <tr>
            <td><code>fw-andesretail-allow-iap-ssh</code></td>
            <td>950</td>
            <td><code>35.235.240.0/20</code> (IAP)</td>
            <td>TCP <code>22</code> (web)</td>
            <td>ALLOW</td>
          </tr>
          <tr>
            <td><code>fw-andesretail-deny-ssh-internet</code></td>
            <td>1000</td>
            <td><code>0.0.0.0/0</code> (Internet público)</td>
            <td>TCP <code>22</code> (VPC)</td>
            <td>DENY</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Las reglas de permiso aplican exclusivamente sobre instancias con etiqueta de red <code>andesretail-web</code>.</p>
    </div>

    <div class="apa-figure-block">
      <p class="apa-label">Figura 2</p>
      <p class="apa-title">Matriz de seguridad perimetral en firewall VPC y segregación de roles en Cloud IAM</p>
      <div class="apa-figure-img-wrap">
        <img src="data:image/png;base64,{sec_b64}" alt="Matriz de Firewall y Cloud IAM" />
      </div>
      <p class="apa-note"><em>Nota.</em> El panel izquierdo muestra la evaluación de prioridades de firewall (900, 950 y 1000). El panel derecho ilustra el aislamiento de permisos entre los tres roles personalizados de gestión y la cuenta de servicio de ejecución.</p>
    </div>

    <h1>Cómputo Elástico, Almacenamiento y Observabilidad</h1>
    <h2>Grupo de Instancias Administradas y Balanceo Global</h2>
    <p>El grupo regional <code>mig-andesretail-web</code> mantiene un mínimo de dos réplicas activas repartidas entre zonas distintas de <code>us-central1</code> y escala automáticamente hasta seis instancias cuando la utilización promedio de CPU excede el umbral del 70 %, aplicando un periodo de estabilización de 90 segundos para evitar oscilaciones rápidas (Google Cloud, 2026a). Frente al grupo opera un balanceador externo HTTP(S) compuesto por la verificación de estado <code>hc-andesretail-http</code>, el servicio backend <code>bs-andesretail-web</code>, el mapa de URL <code>urlmap-andesretail</code> y la regla de reenvío global <code>fr-andesretail-http</code>.</p>

    <h2>Persistencia Gestionada y Copias de Seguridad</h2>
    <p>La base de datos relacional <code>sql-andesretail-prod</code> ejecuta MySQL 8.0 en modo exclusivamente privado (<code>--no-assign-ip</code>), cifrada en reposo mediante AES-256 (Google Cloud, 2026d). La aplicación web se conecta a la base de datos <code>andesretail_db</code> usando el usuario dedicado <code>andes_app</code> y consulta en tiempo real la tabla de catálogo <code>products</code>. La instancia conserva copias de seguridad automáticas programadas diariamente a las 03:00 horas junto con <em>binary logging</em> habilitado para restauración puntual. De forma complementaria, el depósito <code>andesretail-assets-project-6cbcc010-facf-444e-a88</code> en Cloud Storage almacena los artefactos de despliegue y activos estáticos bajo control uniforme de acceso (<em>Uniform Bucket-Level Access</em>) y versionado activo.</p>

    <h2>Paneles y Alertas en Cloud Monitoring</h2>
    <p>La observabilidad operativa se articula mediante un tablero personalizado (<code>monitoring/dashboard.json</code>) que reúne en una sola vista la utilización de CPU del MIG frente al límite de 70 %, el número de réplicas activas del grupo, las solicitudes y latencia del balanceador, y la carga y conexiones de Cloud SQL (Google Cloud, 2026b). Sobre esta telemetría operan una comprobación de disponibilidad (<em>Uptime Check</em>) cada 60 segundos contra <code>/health</code> y dos políticas de alerta vinculadas a notificación por correo electrónico: saturación de CPU superior al 70 % sostenida durante 2 minutos (<code>alert_cpu_high.json</code>) y caída de capacidad por debajo de dos instancias activas (<code>alert_instance_down.json</code>).</p>

    <h1>Gobierno en Cloud IAM y Optimización de Costos</h1>
    <h2>Principio de Mínimo Privilegio mediante Roles Personalizados</h2>
    <p>Para garantizar una estricta separación de responsabilidades dentro del equipo de 3 integrantes, el diseño implementa tres roles personalizados en Cloud IAM vinculados a cuentas de servicio dedicadas (<code>sa-perfil-*</code>) que segregan los perfiles operativos y el perfil de auditoría sin recurrir a roles básicos excesivos como <code>Owner</code> o <code>Editor</code> (Google Cloud, 2026e). En la Tabla 4 se especifica el alcance de permisos de cada perfil.</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 4</p>
      <p class="apa-title">Matriz de roles personalizados y permisos mínimos asignados en Cloud IAM</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:22%;">Perfil / Identidad</th>
            <th style="width:28%;">Rol en Cloud IAM</th>
            <th style="width:50%;">Permisos Concedidos y Restricciones</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Administrador de Red<br/><code>sa-perfil-netadmin</code></td>
            <td>Custom Role:<br/><code>andesretailNetworkAdmin</code></td>
            <td>Lectura y gestión de redes VPC, subredes, reglas de firewall y enrutadores. Sin acceso a instancias ni objetos de datos.</td>
          </tr>
          <tr>
            <td>Desarrollador<br/><code>sa-perfil-developer</code></td>
            <td>Custom Role:<br/><code>andesretailDeveloper</code></td>
            <td>Consulta de instancias y plantillas MIG; lectura y carga de objetos en Cloud Storage. Impedido de alterar red o políticas IAM.</td>
          </tr>
          <tr>
            <td>Auditor<br/><code>sa-perfil-auditor</code></td>
            <td>Custom Role:<br/><code>andesretailAuditor</code></td>
            <td>Solo lectura de configuraciones de red/cómputo, series de métricas en Cloud Monitoring, registros de Cloud Logging y roles IAM.</td>
          </tr>
          <tr>
            <td>Cómputo (VMs MIG)<br/><code>sa-andesretail-web</code></td>
            <td>Roles predefinidos granulares</td>
            <td>Únicamente <code>roles/logging.logWriter</code>, <code>roles/monitoring.metricWriter</code> y <code>roles/storage.objectViewer</code>.</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> La creación de los roles personalizados y sus asignaciones se automatiza en el script <code>deploy/04_fase4_iam_monitoring.sh</code>.</p>
    </div>

    <h2>Simulación en Google Cloud Pricing Calculator y Estrategia FinOps</h2>
    <p>Utilizando las tarifas vigentes de referencia para la región <code>us-central1</code> en Google Cloud Pricing Calculator (Google Cloud, 2026f), la Tabla 5 compara el presupuesto mensual de operación continua bajo demanda (<em>On-Demand</em>) frente a un escenario optimizado mediante descuentos por uso comprometido a un año (CUDs), programación de encendido en desarrollo y políticas de ciclo de vida en almacenamiento.</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 5</p>
      <p class="apa-title">Comparativa de costos mensuales estimados en us-central1 (On-Demand vs. Optimizado)</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:20%;">Servicio GCP</th>
            <th style="width:25%;">Especificación Producción</th>
            <th style="width:12%;">On-Demand</th>
            <th style="width:12%;">Optimizado</th>
            <th style="width:31%;">Estrategia de Optimización</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Compute Engine (MIG)</td>
            <td>2 × <code>e2-standard-2</code> (730 h, 10 GiB Balanced persistent disk)</td>
            <td>$99,84</td>
            <td>$63,64</td>
            <td>Resource-based CUD 1 año (-36,3 % en carga base continua) y escalado en picos</td>
          </tr>
          <tr>
            <td>Compute Engine (Dev/QA)</td>
            <td>1 × <code>e2-medium</code> (10 GiB Balanced persistent disk)</td>
            <td>$25,46<br/>(730 h)</td>
            <td>$9,04<br/>(240 h)</td>
            <td>Programación de encendido 240 h/mes (8 h diarias en pruebas, -64,5 %)</td>
          </tr>
          <tr>
            <td>Cloud SQL (MySQL 8.0)</td>
            <td><code>db-standard-2</code> (2 vCPU, 7,5 GB), 50 GiB SSD + 50 GiB backup</td>
            <td>$111,12</td>
            <td>$86,47</td>
            <td>Cloud SQL CUD 1 año (-22,2 %) en instancia única (Single Zone)</td>
          </tr>
          <tr>
            <td>Global HTTP(S) LB</td>
            <td>1 regla de reenvío global y 500 GiB de ingreso</td>
            <td>$22,25</td>
            <td>$22,25</td>
            <td>Distribución global HTTP(S) y caché de estáticos en Cloud Storage</td>
          </tr>
          <tr>
            <td>Cloud NAT (Public NAT)</td>
            <td>1 Gateway NAT, 2 VMs asignadas, 50 GiB y 1 IP</td>
            <td>$7,94</td>
            <td>$7,94</td>
            <td>Salida controlada de subred privada sin exponer IPs públicas</td>
          </tr>
          <tr>
            <td>Cloud Storage</td>
            <td>100 GiB Standard regional (<code>us-central1</code>)</td>
            <td>$1,90</td>
            <td>$1,90</td>
            <td>Versionado activo y política Lifecycle hacia Nearline tras 30 días</td>
          </tr>
          <tr class="total-row">
            <td>Total Mensual</td>
            <td>Plataforma AndesRetail S.A. (Monitoring en capa gratuita base)</td>
            <td>$268,51</td>
            <td>$191,24</td>
            <td>Ahorro neto mensual: $77,27 USD (28,8 %)</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Valores expresados en dólares estadounidenses (USD) para la región <code>us-central1</code> según cotización oficial en Google Cloud Pricing Calculator (resumen verificado en <a href="https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D" style="color:inherit;text-decoration:none;overflow-wrap:anywhere;">https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D</a>). Para la validación académica en vivo, los scripts despliegan instancias <code>e2-micro</code> y Cloud SQL <code>db-f1-micro</code> conservando idéntica topología de red, firewall, IAM y autoescalado con un consumo aproximado de $0,05 USD por hora de prueba.</p>
    </div>

    <h1>Ejecución Metodológica y Validación Operativa en Vivo</h1>
    <h2>Mapeo entre las 4 Fases UTP y las 7 Etapas Operativas</h2>
    <p>Para garantizar trazabilidad directa entre los requerimientos de la guía académica y las compuertas reales de aprovisionamiento en la nube, las cuatro fases oficiales de la guía UTP (Fase 1 a Fase 4) se ejecutaron en orden secuencial mediante siete etapas operativas del ciclo Cloud. Cada etapa agrupa controles declarativos idempotentes, etiquetado de gobierno y verificación en vivo:</p>
    <ol>
      <li><strong>Gobernanza y APIs (Fase 1 UTP):</strong> validación de facturación activa en <code>project-6cbcc010-facf-444e-a88</code> y habilitación de las 9 APIs de GCP mediante <code>deploy/01_fase1_gobernanza.sh</code>.</li>
      <li><strong>Redes VPC, NAT y Firewall (Fase 2 UTP):</strong> creación de <code>vpc-andesretail-prod</code>, subredes aisladas, Cloud Router, Cloud NAT y reglas restrictivas mediante <code>deploy/02_fase2_redes_vpc.sh</code>.</li>
      <li><strong>Cómputo Elástico MIG y Load Balancer (Fase 3 UTP):</strong> definición de <code>tpl-andesretail-web-v1</code>, grupo regional <code>mig-andesretail-web</code> (<code>2</code> a <code>6</code> réplicas en <code>us-central1-a/b/c</code>), <code>hc-andesretail-http</code> y balanceador global <code>fr-andesretail-http</code>.</li>
      <li><strong>Persistencia Cloud SQL y Storage (Fase 3 UTP):</strong> aprovisionamiento privado de <code>sql-andesretail-prod</code> (MySQL 8.0 sin IP pública en <code>10.121.0.3</code>), enlace <code>peering-andesretail-sql</code> y bucket versionado con el catálogo <code>AR-101</code> a <code>AR-104</code>.</li>
      <li><strong>IAM Granular y Etiquetado FinOps (Fase 4 UTP):</strong> creación de tres roles personalizados de mínimo privilegio (<code>andesretailNetworkAdmin</code>, <code>andesretailDeveloper</code>, <code>andesretailAuditor</code>) y asignación uniforme de etiquetas FinOps en almacenamiento, datos, cómputo y observabilidad.</li>
      <li><strong>Observabilidad, Metadata y Stress Test (Fase 4 UTP):</strong> despliegue del tablero de 4 paneles, alertas, <em>Uptime Check</em> global, lectura de metadata GCE en vivo en <code>/health</code> y <code>/api/metadata</code>, y prueba de carga con <code>deploy/stress_test.sh</code>.</li>
      <li><strong>Optimización FinOps y Sustentación (Fase 4 UTP):</strong> contraste presupuestal en Google Cloud Pricing Calculator, protocolo de desmantelamiento con <code>deploy/cleanup_gcp.sh</code> y sustentación técnica del entorno funcional.</li>
    </ol>

    <h2>Resultados de Validación en Vivo, Metadata, Etiquetas FinOps y Estrés</h2>
    <p>Una vez completado el despliegue en <code>project-6cbcc010-facf-444e-a88</code> (región <code>us-central1</code>), se ejecutaron pruebas funcionales de conectividad perimetral, inspección de metadata de instancia GCE y etiquetas FinOps, prueba de carga sostenida sobre el balanceador global y verificación de telemetría en Cloud Monitoring. La Tabla 6 resume las evidencias medidas en vivo y la Figura 3 muestra la interfaz productiva servida detrás del Global HTTP Load Balancer.</p>
    <p>En el plano de aplicación y persistencia, el servicio <code>app/server.py</code> consulta directamente el servidor local de metadata GCE (<code>metadata.google.internal</code>) para exponer tipo de máquina (<code>e2-micro</code>), plataforma de CPU, identificador de instancia, dirección privada sin IP externa, etiquetas de red y atributos FinOps a través de <code>/health</code>, <code>/api/catalog</code> y <code>/api/metadata</code>. De forma paralela, la tabla <code>products</code> en Cloud SQL incorpora marca, garantía, especificaciones técnicas (<code>specs_json</code>) y etiquetas funcionales (<code>labels_json</code>) para los productos <code>AR-101</code> a <code>AR-104</code>, habilitando filtrado por categorías, ficha técnica desplegable y cotización interactiva con cálculo de IGV (18 %).</p>

    <div class="apa-table-block">
      <p class="apa-label">Tabla 6</p>
      <p class="apa-title">Validación en vivo, metadata de cómputo, etiquetas FinOps y prueba de estrés en GCP (<code>project-6cbcc010-facf-444e-a88</code>)</p>
      <table class="apa">
        <thead>
          <tr>
            <th style="width:21%;">Componente / Prueba</th>
            <th style="width:24%;">Recurso / Endpoint</th>
            <th style="width:55%;">Resultado Verificado en Vivo</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Global HTTP LB y Perímetro</td>
            <td><code>fr-andesretail-http</code><br/><code>http://136.81.11.13</code></td>
            <td><code>HTTP 200</code> en <code>/</code>, <code>/health</code>, <code>/api/catalog</code> y <code>/api/metadata</code> (puerto <code>80</code> abierto); sondeo externo a <code>:22</code> y <code>:8080</code> bloqueado por firewall (<code>TIMEOUT</code>).</td>
          </tr>
          <tr>
            <td>Cloud SQL Privado</td>
            <td><code>sql-andesretail-prod</code><br/>IP <code>10.121.0.3</code></td>
            <td><code>ipv4Enabled: false</code>, MySQL 8.0 con respaldo <code>03:00</code> y <em>binary log</em>; catálogo <code>AR-101</code> a <code>AR-104</code> con especificaciones técnicas y etiquetas FinOps.</td>
          </tr>
          <tr>
            <td>Metadata GCE y Etiquetas FinOps</td>
            <td><code>tpl-andesretail-web-v1</code>, <code>gs://</code>, Cloud SQL y alertas</td>
            <td>Etiquetas <code>proyecto=andesretail</code>, <code>entorno=produccion</code>, <code>curso=servicios-cloud</code>, <code>seccion=43638</code>, <code>equipo=grupo-3</code> (más <code>capa</code>). Metadata GCE en vivo: <code>e2-micro</code>, <code>cpu-platform</code>, <code>instance-id</code>, <code>private-ip</code> y <code>network-tags</code>.</td>
          </tr>
          <tr>
            <td>Autoescalado bajo Carga</td>
            <td><code>mig-andesretail-web</code><br/><code>deploy/stress_test.sh</code></td>
            <td><code>24</code> hilos / <code>300 s</code> en <code>/stress?n=25000</code>: escalamiento <code>2 -&gt; 4 -&gt; 6</code> réplicas en <code>us-central1-a/b/c</code>, pico <code>273,76 %</code> CPU en Cloud Monitoring y retorno a <code>2</code> tras <em>cool-down</em> (<code>90 s</code>).</td>
          </tr>
          <tr>
            <td>Observabilidad y <em>Uptime Check</em></td>
            <td><code>monitoring/dashboard.json</code><br/><code>uptime-andesretail-lb</code></td>
            <td>Canal <code>U23243651@utp.edu.pe</code>, tablero de <code>4</code> paneles con ejes <code>Y1/Y2</code>, 2 alertas activas y <em>Uptime Check</em> global <code>6/6</code> ubicaciones (<code>150/150</code> exitosos).</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Valores medidos sobre los recursos activos en <code>project-6cbcc010-facf-444e-a88</code>. El pico de <code>273,76 %</code> en Cloud Monitoring refleja la ráfaga temporal de vCPU compartida en <code>e2-micro</code>.</p>
    </div>

    <div class="apa-figure-block">
      <p class="apa-label">Figura 3</p>
      <p class="apa-title">Evidencia web en vivo de AndesRetail S.A. detrás del Global HTTP Load Balancer</p>
      <div class="apa-figure-img-wrap">
        <img class="evidencia-web" src="data:image/png;base64,{web_b64}" alt="Evidencia web en vivo de AndesRetail S.A." />
      </div>
      <p class="apa-note"><em>Nota.</em> Captura de la aplicación web productiva servida desde <code>http://136.81.11.13</code> (<code>fr-andesretail-http</code>) sobre <code>mig-andesretail-web</code> en <code>us-central1</code>. Se observa el nodo Compute Engine activo, el enlace privado a Cloud SQL (<code>10.121.0.3</code>), el estado de Cloud Storage, el catálogo con especificaciones y el cotizador en soles (PEN).</p>
    </div>

    <h1>Conclusiones</h1>
    <p>La arquitectura diseñada resuelve las causas raíz de indisponibilidad de AndesRetail S.A. mediante un Grupo de Instancias Administradas multi-zona capaz de absorber eventos como Cyber Days escalando automáticamente entre dos y seis réplicas según la carga de CPU. La eliminación de IPs públicas en cómputo y base de datos, el bloqueo explícito de SSH desde <code>0.0.0.0/0</code> y la definición de tres roles personalizados granulares en Cloud IAM consolidan una postura de mínimo privilegio verificable.</p>
    <p>En el plano financiero, la adopción de compromisos a un año (CUDs) sobre los componentes permanentes y la automatización de horarios de apagado en entornos de prueba establecen un gasto optimizado anualizado de $2.294,88 USD/año y generan un ahorro proyectado de $927,24 USD anuales (28,8 %) respecto al consumo bajo demanda, preservando la observabilidad continua mediante tableros y alertas activas en Cloud Monitoring.</p>

    <!-- REFERENCIAS APA 7 -->
    <div class="page-break">
      <h1>Referencias</h1>
      <p class="ref-item">Google Cloud. (2026a). <em>Autoscaling groups of instances: Compute Engine documentation</em>. Google LLC. https://cloud.google.com/compute/docs/autoscaler</p>
      <p class="ref-item">Google Cloud. (2026b). <em>Cloud Monitoring alerting and dashboards overview</em>. Google LLC. https://cloud.google.com/monitoring/alerts</p>
      <p class="ref-item">Google Cloud. (2026c). <em>Cloud NAT overview and private subnet connectivity</em>. Google LLC. https://cloud.google.com/nat/docs/overview</p>
      <p class="ref-item">Google Cloud. (2026d). <em>Cloud SQL for MySQL: Private IP and automated backups</em>. Google LLC. https://cloud.google.com/sql/docs/mysql/private-ip</p>
      <p class="ref-item">Google Cloud. (2026e). <em>Creating and managing custom roles: Identity and Access Management (IAM)</em>. Google LLC. https://cloud.google.com/iam/docs/creating-custom-roles</p>
      <p class="ref-item">Google Cloud. (2026f). <em>Google Cloud Pricing Calculator</em>. Google LLC. <a href="https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D" style="color:inherit;text-decoration:none;overflow-wrap:anywhere;">https://cloud.google.com/products/calculator/estimate-preview/CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D</a></p>
      <p class="ref-item">Google Cloud. (2026g). <em>Using Identity-Aware Proxy (IAP) for TCP forwarding</em>. Google LLC. https://cloud.google.com/iap/docs/using-tcp-forwarding</p>
      <p class="ref-item">Google Cloud. (2026h). <em>Virtual Private Cloud (VPC) network overview and firewall rules</em>. Google LLC. https://cloud.google.com/vpc/docs/vpc</p>
    </div>
  </section>

</body>
</html>"""


def render_pdf(html: str) -> None:
    header_tpl = (
        '<div style="width:100%;font-size:9pt;color:#222222;padding:10mm 25.4mm 0 25.4mm;'
        'display:flex;justify-content:space-between;font-family:\'Carlito\',\'Liberation Sans\',sans-serif;">'
        '<span style="letter-spacing:0.3px;">ARQUITECTURA CLOUD PARA ANDESRETAIL S.A.</span>'
        '<span class="pageNumber"></span>'
        '</div>'
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html)
        page.pdf(
            path=OUT_PDF,
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template=header_tpl,
            footer_template="<div></div>",
        )
        browser.close()


def extract_page_map(pdf_path: str) -> dict:
    reader = PdfReader(pdf_path)
    page_texts = [unicodedata.normalize("NFKC", p.extract_text() or "") for p in reader.pages]
    body_start = next(
        (
            i
            for i, txt in enumerate(page_texts)
            if i >= 2 and "Índice General" not in txt and "Índice de Tablas" not in txt
        ),
        2,
    )
    targets = TOC_ITEMS + [(k, t, 0, s) for k, t, s in TOC_TABLES] + [(k, t, 0, s) for k, t, s in TOC_FIGURES]
    page_map = {}
    for key, _, _, needle in targets:
        norm_needle = unicodedata.normalize("NFKC", needle)
        for idx in range(body_start, len(page_texts)):
            normalized = " ".join(page_texts[idx].split())
            if norm_needle in normalized:
                page_map[key] = str(idx + 1)
                break
    return page_map


def main() -> None:
    utp_b64 = load_b64(UTP_LOGO)
    arch_b64 = load_b64(DIAG_ARCH)
    sec_b64 = load_b64(DIAG_SEC)
    web_b64 = load_b64(EVIDENCIA_WEB)

    # Pass 1: render to resolve exact page numbers
    render_pdf(build_html(utp_b64, arch_b64, sec_b64, web_b64, {}))
    page_map = extract_page_map(OUT_PDF)
    # Pass 2: render final PDF with exact page numbers in Índice General
    render_pdf(build_html(utp_b64, arch_b64, sec_b64, web_b64, page_map))

    print(f"PDF UTP + APA 7 generado con éxito: {OUT_PDF}")
    print("Mapa de páginas resuelto:", page_map)


if __name__ == "__main__":
    main()
