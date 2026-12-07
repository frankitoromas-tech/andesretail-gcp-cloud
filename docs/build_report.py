#!/usr/bin/env python3
"""Genera el informe técnico UTP con paginación en dos pasadas de Chromium."""
import base64
import os
import unicodedata
from io import BytesIO

from playwright.sync_api import Page, sync_playwright
from pypdf import PdfReader

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(DOCS_DIR)
UTP_LOGO = os.path.join(DOCS_DIR, "logo_utp.svg")
DIAG_ARCH = os.path.join(ROOT_DIR, "diagrams", "andesretail_architecture.png")
DIAG_SEC = os.path.join(ROOT_DIR, "diagrams", "andesretail_security_iam.png")
EVIDENCIA_WEB = os.path.join(DOCS_DIR, "evidencia_web_lb.png")
OUT_PDF = os.path.join(DOCS_DIR, "Informe_Tecnico_AndesRetail_GCP.pdf")

PRICING_SUMMARY_URL = (
    "https://cloud.google.com/products/calculator/estimate-preview/"
    "CiQ5ZmIwYjNmZS03OGZkLTQ5NmEtOWMzYy0zYTlhN2QwMGQwYWIQAQ%3D%3D"
)
PRICING_INTERACTIVE_URL = (
    "https://cloud.google.com/products/calculator?dl="
    "CjhDaVE1Wm1Jd1lqTm1aUzAzT0daa0xUUTVObUV0T1dNell5MHpZVGxoTjJRd01HUXdZV0lRQVE9PRAOGiQ1MEQ2OTE1NC02MTNFLTRCQjAtQUVEQS0zRDU5OTBGRUI2ODg"
)

TOC_ITEMS = [
    ("toc_resumen", "Resumen", 1),
    ("toc_sec1", "1. Contexto operativo y análisis de requerimientos", 1),
    ("toc_sec1_1", "1.1 Justificación de Compute Engine (MIG) frente a alternativas sin servidor", 2),
    ("toc_sec2", "2. Arquitectura multizona y topología de red", 1),
    ("toc_sec2_1", "2.1 Segmentación de subredes, Cloud NAT y conectividad privada", 2),
    ("toc_sec2_2", "2.2 Seguridad perimetral y reglas de firewall", 2),
    ("toc_sec3", "3. Cómputo elástico, almacenamiento y observabilidad", 1),
    ("toc_sec3_1", "3.1 Grupo de instancias administradas y balanceo global", 2),
    ("toc_sec3_2", "3.2 Persistencia gestionada y copias de seguridad", 2),
    ("toc_sec3_3", "3.3 Paneles y alertas en Cloud Monitoring", 2),
    ("toc_sec4", "4. Gobierno en Cloud IAM y optimización de costos", 1),
    ("toc_sec4_1", "4.1 Mínimo privilegio mediante roles personalizados", 2),
    ("toc_sec4_2", "4.2 Simulación en Google Cloud Pricing Calculator y estrategia FinOps", 2),
    ("toc_sec5", "5. Ejecución metodológica y validación operativa en vivo", 1),
    ("toc_sec5_1", "5.1 Correspondencia entre las 4 fases UTP y las 7 etapas operativas", 2),
    ("toc_sec5_2", "5.2 Interfaz web, etiquetas FinOps y resultados de la prueba de carga", 2),
    ("toc_conc", "Conclusiones", 1),
    ("toc_refs", "Referencias", 1),
]

TOC_TABLES = [
    ("tbl1", "Tabla 1. Brechas locales y servicios implementados en GCP"),
    ("tbl2", "Tabla 2. Recursos y conectividad de la VPC personalizada"),
    ("tbl3", "Tabla 3. Reglas de firewall de la VPC personalizada"),
    ("tbl4", "Tabla 4. Roles personalizados y permisos asignados en Cloud IAM"),
    ("tbl5", "Tabla 5. Costos mensuales estimados por escenario en us-central1"),
    ("tbl6", "Tabla 6. Validación en vivo de infraestructura, etiquetas y autoescalado"),
]

TOC_FIGURES = [
    ("fig1", "Figura 1. Arquitectura multizona y flujo de tráfico en Google Cloud Platform"),
    ("fig2", "Figura 2. Seguridad perimetral y segregación de roles en Cloud IAM"),
    ("fig3", "Figura 3. Aplicación de AndesRetail S.A. detrás del balanceador HTTP global"),
]


def load_b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def render_toc_rows(entries: list, page_map: dict[str, int]) -> str:
    rows = []
    for key, label, *levels in entries:
        cls = f"toc-row toc-l{levels[0]}" if levels else "toc-row"
        number = page_map.get(key, "&nbsp;")
        rows.append(
            f'<a class="{cls}" href="#{key}">'
            f'<span class="toc-text">{label}</span>'
            '<span class="toc-dots" aria-hidden="true"></span>'
            f'<span class="toc-pg">{number}</span>'
            '</a>'
        )
    return "\n".join(rows)


def build_html(utp_b64: str, arch_b64: str, sec_b64: str, web_b64: str, page_map: dict[str, int]) -> str:
    toc_sec_html = render_toc_rows(TOC_ITEMS, page_map)
    toc_tbl_html = render_toc_rows(TOC_TABLES, page_map)
    toc_fig_html = render_toc_rows(TOC_FIGURES, page_map)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <title>AndesRetail S.A. | Informe técnico de arquitectura cloud</title>
  <style>
    @page {{
      size: A4;
      margin: 25.4mm;
      @top-left {{
        content: "ARQUITECTURA CLOUD  /  ANDESRETAIL S.A.";
        font: 8pt 'Carlito', 'Liberation Sans', sans-serif;
        color: #475569;
        letter-spacing: .08em;
      }}
      @bottom-right {{
        content: "Página " counter(page) " de " counter(pages);
        font: 8.5pt 'Carlito', 'Liberation Sans', sans-serif;
        font-variant-numeric: tabular-nums;
        color: #475569;
      }}
    }}
    @page :first {{
      @top-left {{ content: none; }}
    }}
    :root {{
      --serif: 'Caladea', 'Cambria', 'Liberation Serif', serif;
      --sans: 'Carlito', 'Calibri', 'Liberation Sans', sans-serif;
      --ink: #1A202C;
      --navy: #1B3152;
      --accent: #8B2635;
      --muted: #475569;
      --rule: #CDD3DB;
      --tint: #F7F8FA;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #FFF;
      color: var(--ink);
      font: 11pt/1.53 var(--serif);
    }}
    h1, h2, h3 {{
      color: var(--navy);
      line-height: 1.25;
      font-weight: 700;
      break-after: avoid;
    }}
    h1 {{ margin: 15pt 0 7pt; font-size: 13pt; text-align: center; }}
    h2, h3 {{ margin: 10pt 0 5pt; font-size: 11.5pt; }}
    h3 {{ font-style: italic; }}
    p {{
      margin: 0 0 5pt;
      text-indent: 12.7mm;
      orphans: 3;
      widows: 3;
    }}
    p.no-indent {{ text-indent: 0; }}
    p.keywords {{ margin-top: 7pt; }}
    a {{ color: var(--navy); text-decoration-thickness: .45pt; }}
    code {{
      font: .86em 'Liberation Mono', monospace;
      background: #F1F2F4;
      padding-inline: .12em;
      overflow-wrap: anywhere;
    }}
    .nowrap {{ white-space: nowrap; }}

    /* Carátula institucional. */
    .title-page {{
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 222mm;
      padding-top: 10mm;
      border-top: 2pt solid var(--accent);
      text-align: center;
      break-after: page;
    }}
    .utp-logo {{ display: block; height: 20mm; width: auto; margin: 0 auto 4mm; }}
    .utp-univ {{ color: var(--navy); font: 700 12pt/1.25 var(--sans); letter-spacing: .09em; }}
    .utp-fac {{ color: var(--muted); font: 10.5pt/1.4 var(--sans); margin-top: 2mm; }}
    .tp-title {{
      max-width: 144mm;
      margin: 0 auto 4mm;
      font-size: 21pt;
      line-height: 1.16;
      text-wrap: balance;
    }}
    .tp-sub {{
      max-width: 123mm;
      margin: 0 auto;
      color: var(--muted);
      font-size: 11.5pt;
      font-style: italic;
      line-height: 1.35;
      text-indent: 0;
      text-wrap: balance;
    }}
    .cover-team {{
      width: 100%;
      border-collapse: collapse;
      font: 10.5pt/1.25 var(--sans);
      font-variant-numeric: tabular-nums;
    }}
    .cover-team th, .cover-team td {{ padding: 2.5mm 3mm; }}
    .cover-team thead {{ border-block: .65pt solid var(--navy); }}
    .cover-team th {{ color: var(--navy); }}
    .cover-team th:first-child, .cover-team tbody td:first-child {{ text-align: left; }}
    .cover-team tbody tr {{ border-bottom: .45pt solid var(--rule); }}
    .cover-team tbody tr:nth-child(even) {{ background: var(--tint); }}
    .cover-team a {{ color: var(--muted); text-decoration: none; }}
    .cover-details {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      row-gap: 4mm;
      margin: 0;
      font: 10.5pt/1.28 var(--sans);
    }}
    .cover-details dt {{ color: var(--muted); font-size: 9pt; margin-bottom: 1mm; }}
    .cover-details dd {{ margin: 0; font-weight: 700; }}
    .cover-project {{
      padding-top: 4mm;
      border-top: .65pt solid var(--navy);
      font: 10pt/1.45 var(--sans);
      color: var(--muted);
    }}
    .cover-project strong {{ color: var(--navy); }}

    /* Índice. Los números ocupan el mismo ancho en ambas pasadas. */
    .toc-page {{ break-after: page; font-family: var(--sans); }}
    .toc-page h1 {{ margin-top: 0; font-family: var(--serif); font-size: 17pt; }}
    .toc-block-title {{
      margin: 11pt 0 5pt;
      padding-bottom: 3pt;
      border-bottom: .55pt solid var(--rule);
      font: 700 12pt/1.25 var(--serif);
    }}
    .toc-row {{
      display: flex;
      align-items: baseline;
      margin-bottom: 2.2pt;
      color: var(--ink);
      text-decoration: none;
      font-size: 10.4pt;
      line-height: 1.36;
    }}
    .toc-l1 {{ margin-top: 3.5pt; font-weight: 700; color: var(--navy); }}
    .toc-l2 {{ padding-left: 6mm; }}
    .toc-dots {{
      flex: 1;
      min-width: 8pt;
      margin-inline: 5pt;
      border-bottom: .7pt dotted #8995A5;
    }}
    .toc-pg {{
      flex: 0 0 3ch;
      color: var(--navy);
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      text-align: right;
    }}
    .report-body > h1:first-child, .references h1 {{ margin-top: 0; }}

    /* Tablas y figuras. */
    .apa-table-block, .apa-figure-block {{ margin: 8pt 0 10pt; }}
    .apa-table-head {{ break-inside: avoid; break-after: avoid; }}
    .apa-label, .apa-title, .apa-note {{ text-indent: 0; }}
    .apa-label {{
      margin: 0 0 2pt;
      color: var(--navy);
      font: 700 10.5pt/1.25 var(--sans);
      break-after: avoid;
    }}
    .apa-title {{
      margin: 0 0 5pt;
      font: italic 10.8pt/1.3 var(--serif);
      break-after: avoid;
    }}
    table.apa {{
      width: 100%;
      border-collapse: collapse;
      border-block: .95pt solid var(--navy);
      font: 9.65pt/1.25 var(--sans);
      font-variant-numeric: tabular-nums;
    }}
    table.apa thead {{ display: table-header-group; }}
    table.apa tr {{ break-inside: avoid; }}
    table.apa tbody tr:last-child {{ break-after: avoid; }}
    table.apa th, table.apa td {{ padding: 3.5pt 4.5pt; text-align: left; vertical-align: top; }}
    table.apa th {{
      color: var(--navy);
      border-bottom: .55pt solid var(--navy);
      vertical-align: bottom;
    }}
    table.apa tbody tr:nth-child(even) {{ background: var(--tint); }}
    table.apa tbody tr.total-row td {{
      border-top: .65pt solid var(--navy);
      color: var(--navy);
      font-weight: 700;
    }}
    table.apa .amount {{ text-align: right; white-space: nowrap; }}
    .apa-note {{
      margin: 4.5pt 0 0;
      color: var(--muted);
      font: 8.9pt/1.39 var(--sans);
      overflow-wrap: anywhere;
    }}
    .apa-figure-block {{ break-inside: avoid; }}
    .apa-figure-img-wrap {{ padding: 1.2mm; border: .55pt solid var(--rule); background: #FFF; }}
    .apa-figure-img-wrap img {{ display: block; width: 100%; height: auto; }}
    .web-frame {{ width: fit-content; max-width: 100%; margin-inline: auto; }}
    img.evidencia-web {{ width: auto; max-width: 100%; max-height: 175mm; margin-inline: auto; }}

    /* Cifras de referencia y correspondencia de fases. */
    .callout {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      align-items: stretch;
      margin: 7pt 0 9pt;
      padding: 6pt 0;
      border: .55pt solid var(--rule);
      border-left: 2pt solid var(--accent);
      background: var(--tint);
      font: 9.3pt/1.25 var(--sans);
      font-variant-numeric: tabular-nums;
      break-inside: avoid;
    }}
    .callout div {{ padding: 0 7pt; text-align: center; }}
    .callout div + div {{ border-left: .45pt solid var(--rule); }}
    .callout dt {{ color: var(--muted); }}
    .callout dd {{ margin: 2pt 0 0; color: var(--navy); font: 700 15pt/1.1 var(--sans); }}
    .phase-map {{ margin: 5pt 0 8pt; padding-left: 2em; }}
    .phase-map li {{ margin-bottom: 4pt; padding-left: 3pt; break-inside: avoid; }}
    .phase-map li::marker {{ color: var(--accent); font-weight: 700; }}

    /* Referencias. */
    .references {{ break-before: page; }}
    .references h1 {{ margin-bottom: 11pt; }}
    .ref-item {{
      padding-left: 12.7mm;
      text-indent: -12.7mm;
      margin: 0 0 7pt;
      line-height: 2;
      overflow-wrap: anywhere;
      break-inside: avoid;
    }}
    .ref-item a {{ font-size: 9.4pt; }}
    .ref-item a {{ overflow-wrap: anywhere; }}
  </style>
</head>
<body>

  <section class="title-page" aria-labelledby="report-title">
    <header>
      <img class="utp-logo" src="data:image/svg+xml;base64,{utp_b64}" alt="Logo de la UTP" />
      <div class="utp-univ">UNIVERSIDAD TECNOLÓGICA DEL PERÚ</div>
      <div class="utp-fac">Facultad de Ingeniería · Carrera de Ingeniería de Sistemas e Informática</div>
    </header>

    <div>
      <h1 id="report-title" class="tp-title">Diseño e implementación de infraestructura empresarial en Google Cloud Platform para el comercio electrónico de AndesRetail S.A.</h1>
      <p class="tp-sub">Arquitectura multizona, red privada, autoescalado, seguridad IAM, observabilidad y optimización FinOps</p>
    </div>

    <table class="cover-team" aria-label="Integrantes del equipo">
      <thead>
        <tr>
          <th scope="col">Integrantes</th>
          <th scope="col">Código UTP</th>
          <th scope="col">Correo institucional</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Frank Emiliano Vargas Huamán</td>
          <td>U23243651</td>
          <td><a href="mailto:U23243651@utp.edu.pe">U23243651@utp.edu.pe</a></td>
        </tr>
        <tr>
          <td>Maricielo Yuriko Caballero Tirado</td>
          <td>U22241033</td>
          <td><a href="mailto:U22241033@utp.edu.pe">U22241033@utp.edu.pe</a></td>
        </tr>
        <tr>
          <td>Josue Fernando Ccama Tacanahui</td>
          <td>U24263245</td>
          <td><a href="mailto:U24263245@utp.edu.pe">U24263245@utp.edu.pe</a></td>
        </tr>
      </tbody>
    </table>

    <dl class="cover-details">
      <div><dt>Curso</dt><dd>Servicios Cloud</dd></div>
      <div><dt>Docente</dt><dd>Christian Alonso Vega Cervantes</dd></div>
      <div><dt>Sección</dt><dd>43638</dd></div>
      <div><dt>Modalidad</dt><dd>Virtual en vivo</dd></div>
      <div><dt>Período</dt><dd>2026-II · Diciembre de 2026</dd></div>
      <div><dt>Campus</dt><dd>Virtual</dd></div>
    </dl>

    <div class="cover-project">
      <div><strong>Proyecto GCP</strong> &nbsp; <code class="nowrap">project-6cbcc010-facf-444e-a88</code> · <span class="nowrap">475091095904</span></div>
      <div>Repositorio <code>andesretail-gcp-cloud</code></div>
    </div>
  </section>

  <nav class="toc-page" aria-labelledby="toc-title">
    <h1 id="toc-title">Índice de Contenido</h1>
    {toc_sec_html}

    <h2 class="toc-block-title">Índice de Tablas</h2>
    {toc_tbl_html}

    <h2 class="toc-block-title">Índice de Figuras</h2>
    {toc_fig_html}
  </nav>

  <!-- PÁGINA 3+: RESUMEN Y CUERPO DEL INFORME -->
  <section class="report-body">
    <h1 id="toc_resumen">Resumen</h1>
    <p class="no-indent">Las campañas de Cyber Days exponen tres límites del centro de datos de AndesRetail S.A.: capacidad fija, falta de redundancia entre zonas y respaldos locales vulnerables. El equipo diseñó, desplegó y probó una arquitectura en <code class="nowrap">us-central1</code>, en Google Cloud Platform (GCP). Una VPC personalizada separa la subred de borde de la subred de aplicación. Cloud NAT permite el tráfico saliente de las instancias privadas e Identity-Aware Proxy (IAP) concentra el acceso administrativo por SSH. El balanceador HTTP global distribuye las solicitudes entre las instancias del grupo administrado (MIG), cuya política de autoescalado tiene un objetivo de CPU del 70&nbsp;%. Cloud SQL (MySQL 8.0) se conecta por Private Service Access y Cloud Storage conserva versiones de sus objetos. El equipo definió tres roles personalizados de mínimo privilegio y configuró paneles y alertas en Cloud Monitoring. La estimación con descuentos por uso comprometido reduce el costo mensual proyectado en 28,8&nbsp;%.</p>
    <p class="keywords"><em>Palabras clave:</em> Google Cloud Platform, arquitectura multizona, VPC personalizada, autoescalado, Cloud IAM, optimización de costos.</p>
    <dl class="callout" aria-label="Resultados de la validación">
      <div><dt>Réplicas durante la prueba</dt><dd>2 → 4 → 6</dd></div>
      <div><dt>Ubicaciones con respuesta</dt><dd>6 de 6</dd></div>
      <div><dt>Ahorro mensual estimado</dt><dd>$77,27 USD</dd></div>
    </dl>

    <h1 id="toc_sec1">1. Contexto operativo y análisis de requerimientos</h1>
    <p>El centro de datos de AndesRetail S.A. concentra los servicios web y transaccionales en servidores de capacidad fija. Durante las campañas promocionales, los picos de tráfico saturan el procesador y la memoria y provocan caídas del catálogo. Mantener capacidad suficiente para el pico anual también genera costos fijos durante los meses de demanda regular.</p>
    <p>La migración combina el traslado de la aplicación y la adopción de servicios gestionados (<em>Lift-and-Modernize</em>). Las instancias web sin estado atienden las solicitudes. Cloud SQL y Cloud Storage se encargan de la persistencia relacional y los archivos estáticos. Este diseño delega la administración de parches del motor y las copias de respaldo. La Tabla 1 vincula las brechas del centro de datos con los servicios seleccionados.</p>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl1" class="apa-label">Tabla 1</p>
        <p class="apa-title">Brechas locales y servicios implementados en GCP</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:23%;">Brecha local</th>
            <th scope="col" style="width:23%;">Requerimiento técnico</th>
            <th scope="col" style="width:41%;">Servicio y configuración en GCP</th>
            <th scope="col" style="width:13%;">Modelo</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Caídas durante picos de tráfico en Cyber Days</td>
            <td>Elasticidad horizontal automática y balanceo</td>
            <td>Global External HTTP(S) Load Balancer y Compute Engine MIG con escalado al superar 70&nbsp;% de CPU</td>
            <td>IaaS</td>
          </tr>
          <tr>
            <td>Punto único de falla en centro de datos físico</td>
            <td>Alta disponibilidad distribuida por zonas</td>
            <td>MIG regional repartido entre <code class="nowrap">us-central1-a</code>, <code class="nowrap">us-central1-b</code> y <code class="nowrap">us-central1-c</code> con autorreparación</td>
            <td>IaaS</td>
          </tr>
          <tr>
            <td>Exposición de red y acceso SSH sin control</td>
            <td>Aislamiento perimetral y túnel administrativo</td>
            <td>VPC personalizada, subred privada sin IPs públicas, Cloud NAT y acceso restringido vía IAP</td>
            <td>Red y seguridad</td>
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
      <p class="apa-note"><em>Nota.</em> Elaboración propia con base en los requerimientos técnicos del proyecto AndesRetail S.A. IaaS = infraestructura como servicio. PaaS = plataforma como servicio. PITR = recuperación a un punto en el tiempo.</p>
    </div>

    <h2 id="toc_sec1_1">1.1 Justificación de Compute Engine (MIG) frente a alternativas sin servidor</h2>
    <p>El equipo evaluó Cloud Run, Google Kubernetes Engine (GKE) y Compute Engine con un grupo de instancias administradas (MIG). Eligió Compute Engine por su control sobre Debian 12 y los servicios <code>systemd</code>, así como por el autoescalado del MIG (Google Cloud, 2026a). Esta configuración permite trasladar la aplicación sin administrar un clúster de Kubernetes durante la primera etapa.</p>
    <p>Cada nodo se aprovisiona desde la plantilla inmutable <code>tpl-andesretail-web-v1</code> sin dirección IP externa (<code>--no-address</code>). Durante el arranque, la instancia descarga el servicio desde Cloud Storage, instala el controlador MySQL a través de Cloud NAT y expone el puerto 8080 exclusivamente para las verificaciones de salud (<code>/health</code>) y el tráfico proveniente del balanceador global.</p>

    <h1 id="toc_sec2">2. Arquitectura multizona y topología de red</h1>
    <p>La VPC personalizada <code class="nowrap">vpc-andesretail-prod</code> separa la exposición pública, el cómputo y la persistencia. El balanceador recibe el tráfico en el borde, las instancias sin estado lo procesan en la subred privada y la aplicación accede a los servicios gestionados mediante enlaces internos.</p>

    <h2 id="toc_sec2_1">2.1 Segmentación de subredes, Cloud NAT y conectividad privada</h2>
    <p>El equipo configuró una VPC personalizada (<code>--subnet-mode=custom</code>) con enrutamiento regional en <code class="nowrap">us-central1</code> (Google Cloud, 2026h). El diseño identifica una subred de borde (<code class="nowrap">subnet-public-edge</code>) y una subred privada de aplicación (<code class="nowrap">subnet-private-app</code>). Cloud Router y Cloud NAT operan a escala regional para dar salida a las máquinas virtuales sin IP pública (Google Cloud, 2026c). La subred de aplicación tiene habilitado Private Google Access.</p>
    <p>La VPC reserva un prefijo interno <code>/16</code> (<code class="nowrap">peering-andesretail-sql</code>) para la conexión privada con Cloud SQL mediante <code>servicenetworking.googleapis.com</code>. La Figura 1 muestra el recorrido de las solicitudes y la Tabla 2 detalla la configuración de red aplicada en la fase 2.</p>

    <div class="apa-figure-block">
      <p id="fig1" class="apa-label">Figura 1</p>
      <p class="apa-title">Arquitectura multizona y flujo de tráfico en Google Cloud Platform</p>
      <div class="apa-figure-img-wrap">
        <img src="data:image/png;base64,{arch_b64}" alt="Arquitectura GCP AndesRetail S.A." />
      </div>
      <p class="apa-note"><em>Nota.</em> El diagrama muestra el ingreso HTTP por el balanceador, el acceso SSH por IAP y la salida por Cloud NAT. El MIG accede a Cloud SQL mediante Private Service Access y a Cloud Storage mediante Private Google Access. Archivo editable en <code class="nowrap">diagrams/andesretail_architecture.drawio</code>.</p>
    </div>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl2" class="apa-label">Tabla 2</p>
        <p class="apa-title">Recursos y conectividad de la VPC personalizada</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:16%;">Componente</th>
            <th scope="col" style="width:31%;">Identificador en GCP</th>
            <th scope="col" style="width:23%;">Rango CIDR o parámetro</th>
            <th scope="col" style="width:30%;">Función en la topología</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>VPC personalizada</td>
            <td><code class="nowrap">vpc-andesretail-prod</code></td>
            <td>Modo personalizado · Regional</td>
            <td>Aislamiento lógico total de la infraestructura</td>
          </tr>
          <tr>
            <td>Subred de borde</td>
            <td><code class="nowrap">subnet-public-edge</code></td>
            <td><code class="nowrap">10.10.1.0/24</code></td>
            <td>Subred de borde del diseño de red</td>
          </tr>
          <tr>
            <td>Subred privada</td>
            <td><code class="nowrap">subnet-private-app</code></td>
            <td><code class="nowrap">10.10.2.0/24</code> · PGA</td>
            <td>Aloja instancias MIG sin IP pública externa</td>
          </tr>
          <tr>
            <td>Cloud NAT</td>
            <td><code class="nowrap">nat-andesretail-prod</code></td>
            <td>IPs NAT automáticas</td>
            <td>Salida para actualizaciones Debian/APT mediante <code class="nowrap">router-andesretail</code></td>
          </tr>
          <tr>
            <td>VPC Peering</td>
            <td><code class="nowrap">peering-andesretail-sql</code></td>
            <td>Prefijo <code>/16</code> privado</td>
            <td>Conexión privada a Cloud SQL (TCP 3306)</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> PGA = Private Google Access habilitado en subred privada para consumir APIs de Cloud Storage y Cloud Logging sin atravesar Internet.</p>
    </div>

    <h2 id="toc_sec2_2">2.2 Seguridad perimetral y reglas de firewall</h2>
    <p>Las reglas de firewall limitan el tráfico entrante a las instancias con la etiqueta <code class="nowrap">andesretail-web</code> (Google Cloud, 2026h). Solo los rangos de Google Cloud Load Balancing y sus comprobaciones de salud (<code class="nowrap">130.211.0.0/22</code> y <code class="nowrap">35.191.0.0/16</code>) pueden acceder al puerto TCP 8080. El acceso SSH por el puerto 22 se admite desde el rango de Identity-Aware Proxy <code class="nowrap">35.235.240.0/20</code> (Google Cloud, 2026g). Una regla explícita deniega SSH desde <code class="nowrap">0.0.0.0/0</code>. La Tabla 3 detalla las reglas. La Figura 2 relaciona el filtrado de tráfico con los permisos de Cloud IAM.</p>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl3" class="apa-label">Tabla 3</p>
        <p class="apa-title">Reglas de firewall de la VPC personalizada</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:39%;">Regla de firewall</th>
            <th scope="col" style="width:10%;">Prioridad</th>
            <th scope="col" style="width:25%;">Rango de origen</th>
            <th scope="col" style="width:17%;">Puerto y destino</th>
            <th scope="col" style="width:9%;">Acción</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><code class="nowrap">fw-andesretail-allow-lb-hc</code></td>
            <td>900</td>
            <td><code class="nowrap">130.211.0.0/22</code>, <code class="nowrap">35.191.0.0/16</code></td>
            <td><span class="nowrap">TCP <code>8080</code> (web)</span></td>
            <td>ALLOW</td>
          </tr>
          <tr>
            <td><code class="nowrap">fw-andesretail-allow-iap-ssh</code></td>
            <td>950</td>
            <td><code class="nowrap">35.235.240.0/20</code> (IAP)</td>
            <td><span class="nowrap">TCP <code>22</code> (web)</span></td>
            <td>ALLOW</td>
          </tr>
          <tr>
            <td><code class="nowrap">fw-andesretail-deny-ssh-internet</code></td>
            <td>1000</td>
            <td><code class="nowrap">0.0.0.0/0</code> (Internet público)</td>
            <td><span class="nowrap">TCP <code>22</code> (VPC)</span></td>
            <td>DENY</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Las reglas de permiso aplican exclusivamente sobre instancias con etiqueta de red <code>andesretail-web</code>.</p>
    </div>

    <div class="apa-figure-block">
      <p id="fig2" class="apa-label">Figura 2</p>
      <p class="apa-title">Seguridad perimetral y segregación de roles en Cloud IAM</p>
      <div class="apa-figure-img-wrap">
        <img src="data:image/png;base64,{sec_b64}" alt="Matriz de Firewall y Cloud IAM" />
      </div>
      <p class="apa-note"><em>Nota.</em> El panel izquierdo muestra la evaluación de prioridades de firewall (900, 950 y 1000). El panel derecho ilustra el aislamiento de permisos entre los tres roles personalizados de gestión y la cuenta de servicio de ejecución.</p>
    </div>

    <h1 id="toc_sec3">3. Cómputo elástico, almacenamiento y observabilidad</h1>
    <h2 id="toc_sec3_1">3.1 Grupo de instancias administradas y balanceo global</h2>
    <p>El grupo regional <code class="nowrap">mig-andesretail-web</code> usa instancias <code class="nowrap">e2-micro</code> en <code class="nowrap">us-central1</code>. Mantiene un mínimo de dos réplicas y escala hasta seis con un objetivo de CPU del 70&nbsp;% y un período de inicialización (<em>cool-down</em>) de 90&nbsp;s (Google Cloud, 2026a). El balanceador HTTP externo utiliza el chequeo <code class="nowrap">hc-andesretail-http</code>, el servicio de backend <code class="nowrap">bs-andesretail-web</code>, el mapa de URL <code class="nowrap">urlmap-andesretail</code> y la regla global <code class="nowrap">fr-andesretail-http</code>.</p>

    <h2 id="toc_sec3_2">3.2 Persistencia gestionada y copias de seguridad</h2>
    <p>Cloud SQL aloja la instancia <code class="nowrap">sql-andesretail-prod</code> en <code class="nowrap">10.121.0.3</code>, con MySQL <code class="nowrap">MYSQL_8_0_46</code>, tipo <code class="nowrap">db-f1-micro</code> y sin IP pública (<code>--no-assign-ip</code>). La instancia cifra los datos en reposo con AES-256 (Google Cloud, 2026d). La aplicación consulta la tabla <code>products</code> de <code>andesretail_db</code> con el usuario dedicado <code>andes_app</code>. Cloud SQL realiza respaldos automáticos a las 03:00 y conserva el registro binario para la recuperación a un punto en el tiempo. El bucket <code>andesretail-assets-project-6cbcc010-facf-444e-a88</code> almacena los archivos del despliegue y los recursos estáticos, con control uniforme de acceso y versionado activo.</p>

    <h2 id="toc_sec3_3">3.3 Paneles y alertas en Cloud Monitoring</h2>
    <p>El tablero de Cloud Monitoring (<code>monitoring/dashboard.json</code>) reúne cuatro paneles: utilización de CPU del MIG frente al 70&nbsp;%, réplicas activas, solicitudes y latencia del balanceador, y CPU y conexiones de Cloud SQL (Google Cloud, 2026b). Un <em>Uptime Check</em> consulta <code>/health</code> cada 60 segundos. Dos alertas envían avisos por correo si la CPU supera el 70&nbsp;% durante dos minutos (<code>alert_cpu_high.json</code>) o si el grupo baja de dos instancias activas (<code>alert_instance_down.json</code>).</p>

    <h1 id="toc_sec4">4. Gobierno en Cloud IAM y optimización de costos</h1>
    <h2 id="toc_sec4_1">4.1 Mínimo privilegio mediante roles personalizados</h2>
    <p>El equipo asignó tres roles personalizados de Cloud IAM a cuentas de servicio dedicadas (<code>sa-perfil-*</code>). Los permisos corresponden a las tareas de red, desarrollo y auditoría, conforme al principio de mínimo privilegio (Google Cloud, 2026e). La Tabla 4 muestra el alcance de cada rol y los permisos de la cuenta de ejecución de las máquinas virtuales.</p>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl4" class="apa-label">Tabla 4</p>
        <p class="apa-title">Roles personalizados y permisos asignados en Cloud IAM</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:25%;">Perfil e identidad</th>
            <th scope="col" style="width:29%;">Rol en Cloud IAM</th>
            <th scope="col" style="width:46%;">Alcance y restricciones</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Administrador de Red<br/><code class="nowrap">sa-perfil-netadmin</code></td>
            <td><code class="nowrap">andesretailNetworkAdmin</code><br/>16 permisos</td>
            <td>Lectura y gestión de redes VPC, subredes, reglas de firewall y enrutadores. Sin acceso a instancias ni objetos de datos.</td>
          </tr>
          <tr>
            <td>Desarrollador<br/><code class="nowrap">sa-perfil-developer</code></td>
            <td><code class="nowrap">andesretailDeveloper</code><br/>13 permisos</td>
            <td>Consulta de instancias, creación de plantillas y actualización del MIG. Lectura, carga y eliminación de objetos en Cloud Storage. Sin permisos para modificar la red ni las políticas IAM.</td>
          </tr>
          <tr>
            <td>Auditor<br/><code class="nowrap">sa-perfil-auditor</code></td>
            <td><code class="nowrap">andesretailAuditor</code><br/>13 permisos</td>
            <td>Solo lectura de configuraciones de red/cómputo, series de métricas en Cloud Monitoring, registros de Cloud Logging y roles IAM.</td>
          </tr>
          <tr>
            <td>Cómputo (VMs MIG)<br/><code class="nowrap">sa-andesretail-web</code></td>
            <td>Roles predefinidos granulares</td>
            <td>Únicamente <code class="nowrap">roles/logging.logWriter</code>, <code class="nowrap">roles/monitoring.metricWriter</code> y <code class="nowrap">roles/storage.objectViewer</code>.</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> La creación de los roles personalizados y sus asignaciones se automatiza en el script <code>deploy/04_fase4_iam_monitoring.sh</code>.</p>
    </div>

    <h2 id="toc_sec4_2">4.2 Simulación en Google Cloud Pricing Calculator y estrategia FinOps</h2>
    <p>La Tabla 5 compara dos presupuestos mensuales para <code class="nowrap">us-central1</code> con Google Cloud Pricing Calculator (Google Cloud, 2026f). El escenario optimizado combina compromisos de uso a un año, horarios de encendido para desarrollo y una política de ciclo de vida para el almacenamiento.</p>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl5" class="apa-label">Tabla 5</p>
        <p class="apa-title">Costos mensuales estimados por escenario en us-central1</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:19%;">Servicio de GCP</th>
            <th scope="col" style="width:25%;">Configuración estimada</th>
            <th scope="col" class="amount" style="width:13%;">On-Demand</th>
            <th scope="col" class="amount" style="width:13%;">Optimizado</th>
            <th scope="col" style="width:30%;">Estrategia de optimización</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Compute Engine (MIG)</td>
            <td>2 × <code class="nowrap">e2-standard-2</code> (730&nbsp;h, 10&nbsp;GiB Balanced persistent disk)</td>
            <td class="amount">$99,84</td>
            <td class="amount">$63,64</td>
            <td>Resource-based CUD 1 año (-36,3&nbsp;% en carga base continua) y escalado en picos</td>
          </tr>
          <tr>
            <td>Compute Engine (Dev/QA)</td>
            <td>1 × <code class="nowrap">e2-medium</code> (10&nbsp;GiB Balanced persistent disk)</td>
            <td class="amount">$25,46<br/>(730&nbsp;h)</td>
            <td class="amount">$9,04<br/>(240&nbsp;h)</td>
            <td>Programación de encendido 240&nbsp;h/mes (8&nbsp;h diarias en pruebas, -64,5&nbsp;%)</td>
          </tr>
          <tr>
            <td>Cloud SQL (MySQL 8.0)</td>
            <td><code class="nowrap">db-standard-2</code> (2&nbsp;vCPU, 7,5&nbsp;GB), 50&nbsp;GiB SSD + 50&nbsp;GiB backup</td>
            <td class="amount">$111,12</td>
            <td class="amount">$86,47</td>
            <td>Cloud SQL CUD 1 año (-22,2&nbsp;%) en instancia única (Single Zone)</td>
          </tr>
          <tr>
            <td>Global HTTP(S) LB</td>
            <td>1 regla de reenvío global y 500&nbsp;GiB de ingreso</td>
            <td class="amount">$22,25</td>
            <td class="amount">$22,25</td>
            <td>Distribución global HTTP(S) y caché de estáticos en Cloud Storage</td>
          </tr>
          <tr>
            <td>Cloud NAT (Public NAT)</td>
            <td>1 Gateway NAT, 2 VMs asignadas, 50&nbsp;GiB y 1 IP</td>
            <td class="amount">$7,94</td>
            <td class="amount">$7,94</td>
            <td>Salida controlada de subred privada sin exponer IPs públicas</td>
          </tr>
          <tr>
            <td>Cloud Storage</td>
            <td>100&nbsp;GiB Standard regional (<code class="nowrap">us-central1</code>)</td>
            <td class="amount">$1,90</td>
            <td class="amount">$1,90</td>
            <td>Versionado activo y política Lifecycle hacia Nearline tras 30 días</td>
          </tr>
          <tr class="total-row">
            <td>Total mensual</td>
            <td>Plataforma AndesRetail S.A. (Monitoring en capa gratuita base)</td>
            <td class="amount">$268,51</td>
            <td class="amount">$191,24</td>
            <td>Ahorro neto mensual: $77,27 USD (28,8&nbsp;%)</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Importes en USD para <code class="nowrap">us-central1</code>. La cotización está disponible en el <a href="{PRICING_SUMMARY_URL}">resumen oficial</a> y en la <a href="{PRICING_INTERACTIVE_URL}">calculadora interactiva</a>. La validación académica conserva la topología de red, firewall, IAM y autoescalado con instancias <code class="nowrap">e2-micro</code> y <code class="nowrap">db-f1-micro</code>. El costo estimado de la prueba es de $0,05 USD por hora.</p>
    </div>

    <h1 id="toc_sec5">5. Ejecución metodológica y validación operativa en vivo</h1>
    <h2 id="toc_sec5_1">5.1 Correspondencia entre las 4 fases UTP y las 7 etapas operativas</h2>
    <p>Las cuatro fases de la guía UTP se ejecutaron en siete etapas. Diseño de Arquitectura y Gobernanza (fase 1) corresponde a la etapa 1. Redes y Conectividad (fase 2) se ejecutó en la etapa 2. Cómputo, Autoescalado y Datos (fase 3) abarca las etapas 3 y 4. Seguridad, Observabilidad y Presupuesto (fase 4) reúne las etapas 5, 6 y 7.</p>
    <ol class="phase-map">
      <li><strong>Gobernanza y APIs (fase 1).</strong> Diseño de la arquitectura (Figura 1), verificación de facturación en <code class="nowrap">project-6cbcc010-facf-444e-a88</code> y habilitación de 9 APIs con <code class="nowrap">deploy/01_fase1_gobernanza.sh</code>.</li>
      <li><strong>VPC, NAT y firewall (fase 2).</strong> Creación de <code class="nowrap">vpc-andesretail-prod</code>, subredes, Cloud Router, Cloud NAT y reglas de firewall con <code class="nowrap">deploy/02_fase2_redes_vpc.sh</code>.</li>
      <li><strong>Cómputo y balanceo (fase 3).</strong> Configuración de la plantilla <code class="nowrap">tpl-andesretail-web-v1</code>, el grupo <code class="nowrap">mig-andesretail-web</code> (2 a 6 réplicas en <code class="nowrap">us-central1-a/b/c</code>), la comprobación <code class="nowrap">hc-andesretail-http</code> y el balanceador <code class="nowrap">fr-andesretail-http</code>.</li>
      <li><strong>Persistencia (fase 3).</strong> Aprovisionamiento de <code class="nowrap">sql-andesretail-prod</code> (MySQL 8.0 en <code class="nowrap">10.121.0.3</code>), enlace <code class="nowrap">peering-andesretail-sql</code> y bucket versionado. El catálogo contiene los productos <code class="nowrap">AR-101</code> a <code class="nowrap">AR-104</code>.</li>
      <li><strong>IAM y etiquetado FinOps (fase 4).</strong> Creación de <code class="nowrap">andesretailNetworkAdmin</code>, <code class="nowrap">andesretailDeveloper</code> y <code class="nowrap">andesretailAuditor</code>. Etiquetado de los recursos de almacenamiento, datos, cómputo y observabilidad.</li>
      <li><strong>Monitoreo y prueba de carga (fase 4).</strong> Configuración de cuatro paneles, alertas y <em>Uptime Check</em>. Consulta de metadatos GCE en <code class="nowrap">/health</code> y <code class="nowrap">/api/metadata</code> y ejecución de <code class="nowrap">deploy/stress_test.sh</code>.</li>
      <li><strong>Costos y sustentación (fase 4).</strong> Comparación de escenarios en Google Cloud Pricing Calculator, preparación del retiro de recursos con <code class="nowrap">deploy/cleanup_gcp.sh</code> y sustentación del entorno.</li>
    </ol>

    <h2 id="toc_sec5_2">5.2 Interfaz web, etiquetas FinOps y resultados de la prueba de carga</h2>
    <p>La Figura 3 muestra la interfaz de AndesRetail S.A. en el balanceador HTTP global (<code class="nowrap">136.81.11.13</code>). La Tabla 6 reúne las mediciones de conectividad, cómputo y disponibilidad.</p>
    <p>La interfaz presenta las etiquetas FinOps en español. Muestra <em>Proyecto: AndesRetail S.A.</em>, <em>Entorno: Producción</em>, <em>Equipo: Grupo 3 (UTP)</em>, <em>Curso: Servicios Cloud (43638)</em>, <em>Centro de costo: Comercio Electrónico</em> y <em>Versión: Edición v2</em>. La ficha de red traduce <code class="nowrap">andesretail-web</code> como <em>Tráfico web y SSH restringido</em>. La consola permite <em>Probar nodo activo</em>, <em>Simular 6 visitas simultáneas</em> y <em>Probar carga de procesador</em>.</p>

    <div class="apa-figure-block">
      <p id="fig3" class="apa-label">Figura 3</p>
      <p class="apa-title">Aplicación de AndesRetail S.A. detrás del balanceador HTTP global</p>
      <div class="apa-figure-img-wrap web-frame">
        <img class="evidencia-web" src="data:image/png;base64,{web_b64}" alt="Evidencia web en vivo de AndesRetail S.A." />
      </div>
      <p class="apa-note"><em>Nota.</em> Captura compuesta de <code class="nowrap">http://136.81.11.13</code> (<code class="nowrap">fr-andesretail-http</code>) servida por <code class="nowrap">mig-andesretail-web-0h74</code> en <code class="nowrap">us-central1-b</code> (panel superior con ficha FinOps humanizada expandida) y consola multizona (panel inferior). La VM <code class="nowrap">e2-micro</code> usa <code class="nowrap">AMD Rome</code> y la IP privada <code class="nowrap">10.10.2.25</code>, sin IP pública. Se observan Cloud SQL (<code class="nowrap">10.121.0.3</code>), dos archivos en Cloud Storage, seis de seis respuestas exitosas entre <code class="nowrap">0h74</code> (zona <code>b</code>, 2/6) y <code class="nowrap">csqc</code> (zona <code>c</code>, 4/6; 211 a 277 ms) y la prueba de carga de 8&nbsp;000 iteraciones en 0,026 s.</p>
    </div>

    <p>El desplegable <em>Ver identificadores técnicos</em> conserva la etiqueta de red y pares como <code class="nowrap">proyecto=andesretail</code> y <code class="nowrap">entorno=produccion</code> para la auditoría y el seguimiento de costos en GCP. El objeto JSON <code>compute</code> de <code class="nowrap">/health</code>, <code class="nowrap">/api/metadata</code>, <code class="nowrap">/api/catalog</code> y <code class="nowrap">/stress</code> conserva los mismos datos. La prueba de carga también devuelve las iteraciones y el tiempo transcurrido.</p>
    <p>El servicio <code>app/server.py</code> consulta <code class="nowrap">metadata.google.internal</code>. El catálogo de Cloud SQL guarda marca, garantía, especificaciones (<code>specs_json</code>) y etiquetas (<code>labels_json</code>) de los productos <code class="nowrap">AR-101</code> a <code class="nowrap">AR-104</code>. La aplicación incluye ilustraciones vectoriales, filtros por categoría y etiqueta, un trazado SVG de las solicitudes por zona y una proforma imprimible con subtotal e IGV del 18&nbsp;%.</p>

    <div class="apa-table-block">
      <div class="apa-table-head">
        <p id="tbl6" class="apa-label">Tabla 6</p>
        <p class="apa-title">Validación en vivo de infraestructura, etiquetas y autoescalado</p>
      </div>
      <table class="apa">
        <thead>
          <tr>
            <th scope="col" style="width:19%;">Componente o prueba</th>
            <th scope="col" style="width:31%;">Recurso o ruta</th>
            <th scope="col" style="width:50%;">Resultado observado</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Balanceador HTTP global y firewall</td>
            <td><code class="nowrap">fr-andesretail-http</code><br/><code class="nowrap">http://136.81.11.13</code></td>
            <td><code class="nowrap">HTTP 200</code> por el puerto 80 en <code>/</code>, <code>/health</code>, <code class="nowrap">/api/catalog</code> y <code class="nowrap">/api/metadata</code>. El firewall bloqueó los sondeos externos a los puertos 22 y 8080 (<code>TIMEOUT</code>).</td>
          </tr>
          <tr>
            <td>Cloud SQL privado</td>
            <td><code class="nowrap">sql-andesretail-prod</code><br/>IP <code class="nowrap">10.121.0.3</code></td>
            <td><code>ipv4Enabled: false</code>, MySQL 8.0 con respaldo <code>03:00</code> y <em>binary log</em>. Catálogo <code class="nowrap">AR-101</code> a <code class="nowrap">AR-104</code> con especificaciones técnicas y etiquetas funcionales.</td>
          </tr>
          <tr>
            <td>Metadatos GCE y etiquetas FinOps</td>
            <td><code class="nowrap">tpl-andesretail-web-v1</code><br/>Cloud Storage, Cloud SQL y alertas</td>
            <td>Etiquetas <code class="nowrap">proyecto=andesretail</code>, <code class="nowrap">entorno=produccion</code>, <code class="nowrap">curso=servicios-cloud</code>, <code class="nowrap">seccion=43638</code>, <code class="nowrap">equipo=grupo-3</code> y <code>capa</code>. Atributos <code class="nowrap">costo-centro=ecommerce</code> y <code class="nowrap">app-release=v2</code>. Nodos activos <code class="nowrap">0h74</code> (<code class="nowrap">10.10.2.25</code>, zona <code>b</code>, <code class="nowrap">AMD Rome</code>) y <code class="nowrap">csqc</code> (<code class="nowrap">10.10.2.24</code>, zona <code>c</code>) con <code class="nowrap">debian-12-bookworm-v20261202</code>, sin IP pública y etiqueta <code class="nowrap">andesretail-web</code>.</td>
          </tr>
          <tr>
            <td>Autoescalado bajo carga</td>
            <td><code class="nowrap">mig-andesretail-web</code><br/><code class="nowrap">deploy/stress_test.sh</code></td>
            <td>24 hilos durante 300&nbsp;s en <code class="nowrap">/stress?n=25000</code>. El MIG escaló <span class="nowrap">2 → 4 → 6</span>, con dos réplicas por zona al llegar a seis (<code class="nowrap">us-central1-a/b/c</code>). Pico de CPU de <span class="nowrap">273,76&nbsp;%</span> en Cloud Monitoring. Retorno automático a 2 réplicas y <em>cool-down</em> de 90&nbsp;s.</td>
          </tr>
          <tr>
            <td>Observabilidad y <em>Uptime Check</em></td>
            <td><code class="nowrap">monitoring/dashboard.json</code><br/><code class="nowrap">uptime-andesretail-lb</code></td>
            <td>Tablero de 4 paneles con ejes <code>Y1/Y2</code> y 2 alertas activas al correo <code class="nowrap">U23243651@utp.edu.pe</code>. <em>Uptime Check</em> en 6/6 ubicaciones globales, con 150/150 comprobaciones exitosas.</td>
          </tr>
        </tbody>
      </table>
      <p class="apa-note"><em>Nota.</em> Valores medidos sobre los recursos activos en <code>project-6cbcc010-facf-444e-a88</code>. El pico de <code>273,76 %</code> en Cloud Monitoring refleja la ráfaga temporal de vCPU compartida en <code>e2-micro</code>.</p>
    </div>

    <h1 id="toc_conc">Conclusiones</h1>
    <p>La prueba de carga mostró que el MIG pasó de dos a seis réplicas en tres zonas y volvió automáticamente a dos al cesar la carga. Este resultado verifica el escalado horizontal bajo las condiciones de la prueba. Las instancias web y la base de datos operaron con IP privada. El acceso SSH quedó restringido a IAP y los tres roles de Cloud IAM limitaron los permisos por función.</p>
    <p>Con compromisos de uso a un año y horarios de encendido para desarrollo, la estimación baja de $268,51 a $191,24 USD al mes. El escenario optimizado equivale a $2.294,88 USD al año y proyecta un ahorro anual de $927,24 USD (28,8&nbsp;%). Las comprobaciones de disponibilidad y las alertas de Cloud Monitoring permanecieron activas durante la validación.</p>

    <!-- REFERENCIAS APA 7 -->
    <div class="references">
      <h1 id="toc_refs">Referencias</h1>
      <p class="ref-item">Google Cloud. (2026a). <em>Autoscaling groups of instances: Compute Engine documentation</em>. Google LLC. <a href="https://cloud.google.com/compute/docs/autoscaler">https://cloud.google.com/compute/docs/autoscaler</a></p>
      <p class="ref-item">Google Cloud. (2026b). <em>Cloud Monitoring alerting and dashboards overview</em>. Google LLC. <a href="https://cloud.google.com/monitoring/alerts">https://cloud.google.com/monitoring/alerts</a></p>
      <p class="ref-item">Google Cloud. (2026c). <em>Cloud NAT overview and private subnet connectivity</em>. Google LLC. <a href="https://cloud.google.com/nat/docs/overview">https://cloud.google.com/nat/docs/overview</a></p>
      <p class="ref-item">Google Cloud. (2026d). <em>Cloud SQL for MySQL: Private IP and automated backups</em>. Google LLC. <a href="https://cloud.google.com/sql/docs/mysql/private-ip">https://cloud.google.com/sql/docs/mysql/private-ip</a></p>
      <p class="ref-item">Google Cloud. (2026e). <em>Creating and managing custom roles: Identity and Access Management (IAM)</em>. Google LLC. <a href="https://cloud.google.com/iam/docs/creating-custom-roles">https://cloud.google.com/iam/docs/creating-custom-roles</a></p>
      <p class="ref-item">Google Cloud. (2026f). <em>Google Cloud Pricing Calculator</em>. Google LLC. <a href="{PRICING_SUMMARY_URL}">{PRICING_SUMMARY_URL}</a></p>
      <p class="ref-item">Google Cloud. (2026g). <em>Using Identity-Aware Proxy (IAP) for TCP forwarding</em>. Google LLC. <a href="https://cloud.google.com/iap/docs/using-tcp-forwarding">https://cloud.google.com/iap/docs/using-tcp-forwarding</a></p>
      <p class="ref-item">Google Cloud. (2026h). <em>Virtual Private Cloud (VPC) network overview and firewall rules</em>. Google LLC. <a href="https://cloud.google.com/vpc/docs/vpc">https://cloud.google.com/vpc/docs/vpc</a></p>
    </div>
  </section>

</body>
</html>"""


def render_pdf(page: Page, html: str) -> bytes:
    page.set_content(html, wait_until="load")
    page.evaluate("document.fonts.ready")
    return page.pdf(prefer_css_page_size=True, print_background=True)


def normalize_pdf_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def extract_page_map(pdf: bytes) -> dict[str, int]:
    reader = PdfReader(BytesIO(pdf))
    page_texts = [normalize_pdf_text(page.extract_text() or "") for page in reader.pages]
    # Chromium sitúa cada ancla del índice en el inicio de su título o rótulo.
    destinations = reader.named_destinations
    targets = [(key, label) for key, label, _ in TOC_ITEMS]
    targets.extend((key, label.replace(". ", " ", 1)) for key, label in TOC_TABLES + TOC_FIGURES)
    page_map = {}
    for key, label in targets:
        if key in destinations:
            destination_page = reader.get_destination_page_number(destinations[key])
            if destination_page is not None and destination_page >= 2:
                page_map[key] = destination_page + 1
                continue
        needle = normalize_pdf_text(label)
        for number, page_text in enumerate(page_texts[2:], start=3):
            if not page_text.startswith("Índice de") and needle in page_text:
                page_map[key] = number
                break
        else:
            raise ValueError(f"No se encontró la entrada del índice: {label}")
    return page_map


def main() -> None:
    images = [load_b64(path) for path in (UTP_LOGO, DIAG_ARCH, DIAG_SEC, EVIDENCIA_WEB)]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            first_pass = render_pdf(page, build_html(*images, {}))
            page_map = extract_page_map(first_pass)
            final_pdf = render_pdf(page, build_html(*images, page_map))
        finally:
            browser.close()

    if extract_page_map(final_pdf) != page_map:
        raise ValueError("La segunda pasada cambió la paginación del índice.")
    with open(OUT_PDF, "wb") as output:
        output.write(final_pdf)

    print(f"PDF UTP + APA 7 generado con éxito: {OUT_PDF}")
    print("Mapa de páginas resuelto:", page_map)


if __name__ == "__main__":
    main()
