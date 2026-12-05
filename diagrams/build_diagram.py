#!/usr/bin/env python3
"""
Genera dos diagramas técnicos de alta resolución (SVG + PNG) para AndesRetail S.A.:
1. andesretail_architecture: Topología multi-zona completa en GCP (1600x980).
2. andesretail_security_iam: Matriz visual de Firewall Zero-Trust y Cloud IAM (1600x760).
Estética técnica plana, tipografía Carlito/Fira Code y cero adornos AI-slop.
"""
import os
from playwright.sync_api import sync_playwright

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

ARCH_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 980" width="1600" height="980" font-family="'Carlito', 'Fira Sans', 'DejaVu Sans', sans-serif">
  <defs>
    <marker id="arr-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
    </marker>
    <marker id="arr-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#188038"/>
    </marker>
    <marker id="arr-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#B06000"/>
    </marker>
    <marker id="arr-slate" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/>
    </marker>
  </defs>

  <rect width="1600" height="980" fill="#FFFFFF"/>

  <!-- Usuarios Finales -->
  <rect x="24" y="250" width="176" height="140" rx="6" fill="#FFFFFF" stroke="#64748B" stroke-width="1.8"/>
  <circle cx="112" cy="292" r="22" fill="#E8F0FE" stroke="#1A73E8" stroke-width="1.8"/>
  <path d="M 101 304 C 101 296, 123 296, 123 304" fill="none" stroke="#1A73E8" stroke-width="2"/>
  <circle cx="112" cy="286" r="6" fill="none" stroke="#1A73E8" stroke-width="2"/>
  <text x="112" y="334" fill="#0F172A" font-size="16" font-weight="700" text-anchor="middle">Usuarios Finales</text>
  <text x="112" y="356" fill="#475569" font-size="13" text-anchor="middle">Clientes E-Commerce</text>
  <text x="112" y="375" fill="#1A73E8" font-size="12.5" font-family="'Fira Code', monospace" text-anchor="middle">HTTP/HTTPS (:80/:443)</text>

  <!-- Administrador IAP -->
  <rect x="24" y="540" width="176" height="126" rx="6" fill="#FFFFFF" stroke="#B06000" stroke-width="1.8"/>
  <rect x="64" y="556" width="96" height="24" rx="3" fill="#FEF7E0" stroke="#B06000" stroke-width="1.2"/>
  <text x="112" y="573" fill="#B06000" font-size="12.5" font-weight="700" text-anchor="middle">TÚNEL IAP</text>
  <text x="112" y="605" fill="#0F172A" font-size="15.5" font-weight="700" text-anchor="middle">Administrador</text>
  <text x="112" y="626" fill="#475569" font-size="12.5" text-anchor="middle">SSH autenticado por IAM</text>
  <text x="112" y="646" fill="#B06000" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">35.235.240.0/20</text>

  <!-- Contenedor Proyecto GCP -->
  <rect x="248" y="22" width="1328" height="936" rx="6" fill="#FFFFFF" stroke="#1A73E8" stroke-width="2"/>
  <rect x="248" y="22" width="520" height="34" rx="2" fill="#1A73E8"/>
  <text x="266" y="45" fill="#FFFFFF" font-size="15" font-weight="700">Google Cloud Platform: Proyecto AndesRetail (Región: us-central1)</text>

  <!-- Global External HTTP(S) Load Balancer -->
  <rect x="276" y="232" width="206" height="176" rx="6" fill="#F8FAFC" stroke="#1A73E8" stroke-width="2"/>
  <rect x="292" y="248" width="174" height="28" rx="3" fill="#1A73E8"/>
  <text x="379" y="267" fill="#FFFFFF" font-size="13.5" font-weight="700" text-anchor="middle">Cloud Load Balancing</text>
  <!-- Icono LB -->
  <circle cx="379" cy="296" r="10" fill="#1A73E8"/>
  <path d="M 355 316 L 379 296 L 403 316 M 379 296 L 379 318" stroke="#1A73E8" stroke-width="2.2" fill="none"/>
  <text x="379" y="340" fill="#0F172A" font-size="15.5" font-weight="700" text-anchor="middle">Global HTTP(S) LB</text>
  <text x="379" y="360" fill="#334155" font-size="13" font-family="'Fira Code', monospace" text-anchor="middle">fr-andesretail-http</text>
  <text x="379" y="380" fill="#475569" font-size="12.5" text-anchor="middle">IP Anycast · Probe /health</text>
  <text x="379" y="397" fill="#1A73E8" font-size="12.5" font-weight="700" text-anchor="middle">Balanceo por Utilización</text>

  <!-- Contenedor VPC Personalizada -->
  <rect x="524" y="76" width="738" height="688" rx="6" fill="#FFFFFF" stroke="#188038" stroke-width="2.2" stroke-dasharray="8,5"/>
  <rect x="524" y="76" width="460" height="32" rx="2" fill="#188038"/>
  <text x="542" y="98" fill="#FFFFFF" font-size="14.5" font-weight="700">VPC Personalizada: vpc-andesretail-prod (Modo Custom)</text>

  <!-- Subred Publica / Borde -->
  <rect x="548" y="128" width="690" height="122" rx="6" fill="#F2FBF5" stroke="#188038" stroke-width="1.6"/>
  <text x="566" y="152" fill="#137333" font-size="14.5" font-weight="700">Subred Pública / Borde: subnet-public-edge (10.10.1.0/24)</text>

  <!-- Cloud Router + NAT -->
  <rect x="568" y="168" width="312" height="66" rx="4" fill="#FFFFFF" stroke="#188038" stroke-width="1.5"/>
  <text x="724" y="194" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">Cloud Router + Cloud NAT</text>
  <text x="724" y="214" fill="#475569" font-size="12.5" text-anchor="middle">nat-andesretail-prod · Salida sin IP pública</text>

  <!-- Firewall VPC -->
  <rect x="902" y="168" width="316" height="66" rx="4" fill="#FEF2F2" stroke="#C5221F" stroke-width="1.5"/>
  <text x="1060" y="194" fill="#A50E0E" font-size="14.5" font-weight="700" text-anchor="middle">Firewall VPC Restrictivo</text>
  <text x="1060" y="214" fill="#7F1D1D" font-size="11.2" font-family="'Fira Code', monospace" text-anchor="middle">Allow LB:8080, IAP:22 | Deny 0.0.0.0/0:22</text>

  <!-- Subred Privada App -->
  <rect x="548" y="272" width="690" height="470" rx="6" fill="#F4F8FF" stroke="#1A73E8" stroke-width="1.8"/>
  <text x="566" y="296" fill="#174EA6" font-size="14.5" font-weight="700">Subred Privada: subnet-private-app (10.10.2.0/24 · Private Google Access)</text>

  <!-- Managed Instance Group -->
  <rect x="570" y="316" width="646" height="290" rx="6" fill="#FFFFFF" stroke="#1A73E8" stroke-width="1.8"/>
  <text x="588" y="342" fill="#1A73E8" font-size="15.5" font-weight="700">Compute Engine · Managed Instance Group (mig-andesretail-web)</text>
  <text x="588" y="364" fill="#334155" font-size="13.5">Plantilla: tpl-andesretail-web-v1 (Debian 12) · Autoescalado: Min 2, Max 6 · Umbral CPU &gt; 70% · Cool-down 60s</text>

  <!-- Zona A -->
  <rect x="588" y="384" width="190" height="202" rx="5" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4" stroke-dasharray="5,4"/>
  <text x="683" y="408" fill="#1E293B" font-size="13.5" font-weight="700" text-anchor="middle">Zona: us-central1-a</text>
  <rect x="604" y="424" width="158" height="142" rx="4" fill="#FFFFFF" stroke="#1A73E8" stroke-width="1.6"/>
  <rect x="659" y="438" width="48" height="24" rx="3" fill="#E8F0FE" stroke="#1A73E8" stroke-width="1.2"/>
  <text x="683" y="454" fill="#1A73E8" font-size="11.5" font-weight="700" text-anchor="middle">GCE</text>
  <text x="683" y="484" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">VM e2-micro</text>
  <text x="683" y="505" fill="#475569" font-size="12.5" text-anchor="middle">AndesRetail App</text>
  <text x="683" y="526" fill="#1A73E8" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">TCP :8080 (/health)</text>
  <text x="683" y="547" fill="#188038" font-size="12" font-weight="700" text-anchor="middle">Solo IP Privada</text>

  <!-- Zona B -->
  <rect x="798" y="384" width="190" height="202" rx="5" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4" stroke-dasharray="5,4"/>
  <text x="893" y="408" fill="#1E293B" font-size="13.5" font-weight="700" text-anchor="middle">Zona: us-central1-b</text>
  <rect x="814" y="424" width="158" height="142" rx="4" fill="#FFFFFF" stroke="#1A73E8" stroke-width="1.6"/>
  <rect x="869" y="438" width="48" height="24" rx="3" fill="#E8F0FE" stroke="#1A73E8" stroke-width="1.2"/>
  <text x="893" y="454" fill="#1A73E8" font-size="11.5" font-weight="700" text-anchor="middle">GCE</text>
  <text x="893" y="484" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">VM e2-micro</text>
  <text x="893" y="505" fill="#475569" font-size="12.5" text-anchor="middle">AndesRetail App</text>
  <text x="893" y="526" fill="#1A73E8" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">TCP :8080 (/health)</text>
  <text x="893" y="547" fill="#188038" font-size="12" font-weight="700" text-anchor="middle">Solo IP Privada</text>

  <!-- Zona C (Scale) -->
  <rect x="1008" y="384" width="190" height="202" rx="5" fill="#FEF7E0" stroke="#B06000" stroke-width="1.4" stroke-dasharray="5,4"/>
  <text x="1103" y="408" fill="#B06000" font-size="13.5" font-weight="700" text-anchor="middle">us-central1-c (Escala)</text>
  <rect x="1024" y="424" width="158" height="142" rx="4" fill="#FFFFFF" stroke="#B06000" stroke-width="1.6"/>
  <rect x="1079" y="438" width="48" height="24" rx="3" fill="#FEF7E0" stroke="#B06000" stroke-width="1.2"/>
  <text x="1103" y="454" fill="#B06000" font-size="11.5" font-weight="700" text-anchor="middle">+1..4</text>
  <text x="1103" y="484" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">Réplicas Auto</text>
  <text x="1103" y="505" fill="#475569" font-size="12.5" text-anchor="middle">Cyber Days Peak</text>
  <text x="1103" y="526" fill="#B06000" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">CPU &gt; 70%</text>
  <text x="1103" y="547" fill="#188038" font-size="12" font-weight="700" text-anchor="middle">Solo IP Privada</text>

  <!-- Private Service Access -->
  <rect x="570" y="630" width="646" height="90" rx="5" fill="#FFFFFF" stroke="#475569" stroke-width="1.5"/>
  <text x="893" y="664" fill="#0F172A" font-size="15" font-weight="700" text-anchor="middle">Private Service Access (VPC Peering: peering-andesretail-sql)</text>
  <text x="893" y="688" fill="#475569" font-size="13" text-anchor="middle">Enlace privado /16 cifrado hacia Cloud SQL sin tránsito por Internet público (TCP :3306)</text>

  <!-- Servicios Gestionados Derecha -->
  <!-- Cloud SQL -->
  <rect x="1296" y="290" width="256" height="184" rx="6" fill="#FFFFFF" stroke="#1A73E8" stroke-width="2"/>
  <rect x="1312" y="306" width="224" height="30" rx="3" fill="#1A73E8"/>
  <text x="1424" y="326" fill="#FFFFFF" font-size="14" font-weight="700" text-anchor="middle">Cloud SQL (MySQL 8.0)</text>
  <text x="1424" y="362" fill="#0F172A" font-size="15" font-weight="700" text-anchor="middle">sql-andesretail-prod</text>
  <text x="1424" y="384" fill="#475569" font-size="13" text-anchor="middle">Solo IP Privada (--no-assign-ip)</text>
  <text x="1424" y="406" fill="#475569" font-size="13" text-anchor="middle">Backups 03:00 AM + Binlog PITR</text>
  <text x="1424" y="428" fill="#475569" font-size="13" text-anchor="middle">Cifrado en reposo AES-256</text>
  <text x="1424" y="454" fill="#188038" font-size="13" font-family="'Fira Code', monospace" text-anchor="middle">BD: andesretail_db</text>

  <!-- Cloud Storage -->
  <rect x="1296" y="510" width="256" height="176" rx="6" fill="#FFFFFF" stroke="#188038" stroke-width="2"/>
  <rect x="1312" y="526" width="224" height="30" rx="3" fill="#188038"/>
  <text x="1424" y="546" fill="#FFFFFF" font-size="14" font-weight="700" text-anchor="middle">Cloud Storage</text>
  <text x="1424" y="582" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">andesretail-assets-*</text>
  <text x="1424" y="604" fill="#475569" font-size="13" text-anchor="middle">Activos Estáticos y Artefactos</text>
  <text x="1424" y="626" fill="#475569" font-size="13" text-anchor="middle">Uniform Bucket-Level Access</text>
  <text x="1424" y="648" fill="#475569" font-size="13" text-anchor="middle">Versionado Activo</text>
  <text x="1424" y="670" fill="#137333" font-size="12.5" font-weight="700" text-anchor="middle">Acceso vía Token OAuth2 SA</text>

  <!-- Capa Transversal Inferior: IAM + Monitoring -->
  <rect x="524" y="794" width="504" height="140" rx="6" fill="#FEF7E0" stroke="#B06000" stroke-width="1.6"/>
  <text x="546" y="824" fill="#8A4B00" font-size="15.5" font-weight="700">Cloud IAM: Principio de Mínimo Privilegio</text>
  <text x="546" y="852" fill="#5F370E" font-size="13">• Custom Role Red: andesretailNetworkAdmin (sa-perfil-netadmin)</text>
  <text x="546" y="876" fill="#5F370E" font-size="13">• Custom Role Dev: andesretailDeveloper (sa-perfil-developer)</text>
  <text x="546" y="900" fill="#5F370E" font-size="13">• Custom Role Auditor: andesretailAuditor (sa-perfil-auditor)</text>
  <text x="546" y="922" fill="#5F370E" font-size="12.5">• SA Cómputo: sa-andesretail-web (logWriter, metricWriter, objectViewer)</text>

  <rect x="1048" y="794" width="504" height="140" rx="6" fill="#F2FBF5" stroke="#188038" stroke-width="1.6"/>
  <text x="1070" y="824" fill="#137333" font-size="15.5" font-weight="700">Cloud Monitoring y Cloud Logging</text>
  <text x="1070" y="852" fill="#14532D" font-size="13">• Tablero Unificado: CPU MIG, Tamaño Grupo, RPS LB y Cloud SQL</text>
  <text x="1070" y="876" fill="#14532D" font-size="13">• Alerta 1: Saturación CPU &gt; 70% sostenida durante 2 minutos</text>
  <text x="1070" y="900" fill="#14532D" font-size="13">• Alerta 2: Caída de instancias (réplicas MIG &lt; 2 durante 60 s)</text>
  <text x="1070" y="922" fill="#14532D" font-size="12.5">• Uptime Check HTTP continuo cada 60 s sobre /health</text>

  <!-- Flechas de Flujo Numeradas -->
  <!-- 1. Usuario -> LB -->
  <line x1="200" y1="320" x2="270" y2="320" stroke="#1A73E8" stroke-width="2.5" marker-end="url(#arr-blue)"/>
  <text x="235" y="308" fill="#1A73E8" font-size="12" font-weight="700" text-anchor="middle">1</text>

  <!-- 2. LB -> MIG -->
  <path d="M 482 320 L 538 320 L 538 452 L 564 452" fill="none" stroke="#1A73E8" stroke-width="2.5" marker-end="url(#arr-blue)"/>
  <text x="503" y="308" fill="#1A73E8" font-size="12" font-weight="700" text-anchor="middle">2</text>

  <!-- 3. IAP -> MIG -->
  <path d="M 200 603 L 534 603 L 534 504 L 564 504" fill="none" stroke="#B06000" stroke-width="2" stroke-dasharray="6,4" marker-end="url(#arr-amber)"/>
  <text x="379" y="592" fill="#B06000" font-size="12.5" font-weight="700" text-anchor="middle">3. Túnel SSH IAP (:22)</text>

  <!-- 4. MIG -> Cloud NAT -->
  <path d="M 570 340 L 558 340 L 558 201 L 565 201" fill="none" stroke="#188038" stroke-width="2" stroke-dasharray="5,3" marker-end="url(#arr-green)"/>

  <!-- 5. MIG -> PSA -> Cloud SQL -->
  <line x1="893" y1="606" x2="893" y2="625" stroke="#1A73E8" stroke-width="2.3" marker-end="url(#arr-blue)"/>
  <path d="M 1216 675 L 1272 675 L 1272 382 L 1291 382" fill="none" stroke="#1A73E8" stroke-width="2.3" marker-end="url(#arr-blue)"/>
  <text x="1244" y="663" fill="#1A73E8" font-size="12" font-weight="700" text-anchor="middle">5</text>

  <!-- 6. MIG -> Cloud Storage -->
  <path d="M 1216 490 L 1254 490 L 1254 598 L 1291 598" fill="none" stroke="#188038" stroke-width="2.3" marker-end="url(#arr-green)"/>
  <text x="1235" y="478" fill="#188038" font-size="12" font-weight="700" text-anchor="middle">6</text>
</svg>"""

SECURITY_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 720" width="1600" height="720" font-family="'Carlito', 'Fira Sans', 'DejaVu Sans', sans-serif">
  <defs>
    <marker id="arr-allow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#188038"/>
    </marker>
    <marker id="arr-deny" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#C5221F"/>
    </marker>
    <marker id="arr-iam" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
    </marker>
  </defs>

  <rect width="1600" height="720" fill="#FFFFFF"/>

  <!-- Panel Izquierdo: Matriz de Firewall Zero-Trust -->
  <rect x="24" y="20" width="760" height="680" rx="6" fill="#FFFFFF" stroke="#475569" stroke-width="1.8"/>
  <rect x="24" y="20" width="760" height="36" rx="2" fill="#1E293B"/>
  <text x="44" y="44" fill="#FFFFFF" font-size="15.5" font-weight="700">A. Seguridad Perimetral: Reglas de Firewall VPC (vpc-andesretail-prod)</text>

  <!-- Origen 1: Internet LB/HC -->
  <rect x="48" y="90" width="230" height="128" rx="5" fill="#F2FBF5" stroke="#188038" stroke-width="1.6"/>
  <text x="163" y="118" fill="#137333" font-size="14.5" font-weight="700" text-anchor="middle">Load Balancer y Health Check</text>
  <text x="163" y="144" fill="#0F172A" font-size="13" font-family="'Fira Code', monospace" text-anchor="middle">130.211.0.0/22</text>
  <text x="163" y="164" fill="#0F172A" font-size="13" font-family="'Fira Code', monospace" text-anchor="middle">35.191.0.0/16</text>
  <text x="163" y="192" fill="#188038" font-size="13" font-weight="700" text-anchor="middle">Prioridad 900 · ALLOW TCP:8080</text>

  <!-- Origen 2: IAP -->
  <rect x="48" y="256" width="230" height="128" rx="5" fill="#FEF7E0" stroke="#B06000" stroke-width="1.6"/>
  <text x="163" y="284" fill="#B06000" font-size="14.5" font-weight="700" text-anchor="middle">Identity-Aware Proxy (IAP)</text>
  <text x="163" y="312" fill="#0F172A" font-size="13.5" font-family="'Fira Code', monospace" text-anchor="middle">35.235.240.0/20</text>
  <text x="163" y="336" fill="#475569" font-size="12.5" text-anchor="middle">Requiere autenticación Cloud IAM</text>
  <text x="163" y="362" fill="#B06000" font-size="13" font-weight="700" text-anchor="middle">Prioridad 950 · ALLOW TCP:22</text>

  <!-- Origen 3: Internet SSH -->
  <rect x="48" y="422" width="230" height="128" rx="5" fill="#FEF2F2" stroke="#C5221F" stroke-width="1.6"/>
  <text x="163" y="450" fill="#A50E0E" font-size="14.5" font-weight="700" text-anchor="middle">Internet Público Directo</text>
  <text x="163" y="478" fill="#0F172A" font-size="13.5" font-family="'Fira Code', monospace" text-anchor="middle">0.0.0.0/0</text>
  <text x="163" y="502" fill="#475569" font-size="12.5" text-anchor="middle">Bloqueo explícito contra fuerza bruta</text>
  <text x="163" y="528" fill="#C5221F" font-size="13" font-weight="700" text-anchor="middle">Prioridad 1000 · DENY TCP:22</text>

  <!-- Destino VPC Subred Privada -->
  <rect x="456" y="130" width="300" height="390" rx="6" fill="#F4F8FF" stroke="#1A73E8" stroke-width="1.8"/>
  <text x="606" y="164" fill="#174EA6" font-size="15.5" font-weight="700" text-anchor="middle">Instancias MIG (Subred Privada)</text>
  <text x="606" y="188" fill="#334155" font-size="13" font-family="'Fira Code', monospace" text-anchor="middle">Tag: andesretail-web</text>

  <rect x="482" y="218" width="248" height="74" rx="4" fill="#FFFFFF" stroke="#188038" stroke-width="1.4"/>
  <text x="606" y="246" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">Servicio HTTP (:8080)</text>
  <text x="606" y="268" fill="#188038" font-size="12.5" text-anchor="middle">Recibe solo tráfico del Load Balancer</text>

  <rect x="482" y="314" width="248" height="74" rx="4" fill="#FFFFFF" stroke="#B06000" stroke-width="1.4"/>
  <text x="606" y="342" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">Demonio SSH (:22)</text>
  <text x="606" y="364" fill="#B06000" font-size="12.5" text-anchor="middle">Accesible solo mediante túnel IAP</text>

  <rect x="482" y="410" width="248" height="82" rx="4" fill="#FFFFFF" stroke="#64748B" stroke-width="1.4"/>
  <text x="606" y="438" fill="#0F172A" font-size="14" font-weight="700" text-anchor="middle">Base de Datos (:3306)</text>
  <text x="606" y="460" fill="#475569" font-size="12.5" text-anchor="middle">Aislada en Private Service Access</text>
  <text x="606" y="478" fill="#475569" font-size="12" text-anchor="middle">Sin dirección IP externa</text>

  <!-- Regla resumen inferior izquierda -->
  <rect x="48" y="582" width="708" height="94" rx="5" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.4"/>
  <text x="68" y="610" fill="#0F172A" font-size="14" font-weight="700">Verificación de Superficie Expuesta:</text>
  <text x="68" y="634" fill="#334155" font-size="13">1. Ninguna VM posee IP pública externa (--no-address); la salida ocurre por nat-andesretail-prod.</text>
  <text x="68" y="656" fill="#334155" font-size="13">2. Único punto de entrada público: IP Anycast del balanceador global fr-andesretail-http (puerto 80).</text>

  <!-- Flechas Firewall -->
  <line x1="278" y1="154" x2="450" y2="248" stroke="#188038" stroke-width="2.4" marker-end="url(#arr-allow)"/>
  <text x="366" y="182" fill="#188038" font-size="12.5" font-weight="700" text-anchor="middle">ALLOW</text>

  <line x1="278" y1="320" x2="450" y2="350" stroke="#B06000" stroke-width="2.2" stroke-dasharray="6,4" marker-end="url(#arr-allow)"/>
  <text x="366" y="318" fill="#B06000" font-size="12.5" font-weight="700" text-anchor="middle">IAP ONLY</text>

  <line x1="278" y1="486" x2="416" y2="410" stroke="#C5221F" stroke-width="2.4" marker-end="url(#arr-deny)"/>
  <rect x="330" y="432" width="68" height="24" rx="3" fill="#FEF2F2" stroke="#C5221F" stroke-width="1.3"/>
  <text x="364" y="449" fill="#C5221F" font-size="12" font-weight="700" text-anchor="middle">DENY</text>

  <!-- Panel Derecho: Segregación de Roles en Cloud IAM -->
  <rect x="816" y="20" width="760" height="680" rx="6" fill="#FFFFFF" stroke="#475569" stroke-width="1.8"/>
  <rect x="816" y="20" width="760" height="36" rx="2" fill="#1E293B"/>
  <text x="836" y="44" fill="#FFFFFF" font-size="15.5" font-weight="700">B. Gobierno de Acceso: Roles Personalizados en Cloud IAM (Mínimo Privilegio)</text>

  <!-- Identidades -->
  <rect x="840" y="88" width="320" height="122" rx="5" fill="#FFFFFF" stroke="#1A73E8" stroke-width="1.6"/>
  <text x="858" y="114" fill="#1A73E8" font-size="14.5" font-weight="700">1. Administrador de Red</text>
  <text x="858" y="136" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">SA: sa-perfil-netadmin</text>
  <text x="858" y="156" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">Rol: andesretailNetworkAdmin</text>
  <text x="858" y="182" fill="#475569" font-size="12.5">Permisos: VPC, Subredes, Firewall, Routers</text>
  <text x="858" y="200" fill="#C5221F" font-size="12" font-weight="700">Bloqueado: Datos Cloud SQL y Storage</text>

  <rect x="840" y="228" width="320" height="122" rx="5" fill="#FFFFFF" stroke="#188038" stroke-width="1.6"/>
  <text x="858" y="254" fill="#188038" font-size="14.5" font-weight="700">2. Desarrollador</text>
  <text x="858" y="276" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">SA: sa-perfil-developer</text>
  <text x="858" y="296" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">Rol: andesretailDeveloper</text>
  <text x="858" y="322" fill="#475569" font-size="12.5">Permisos: Instancias/MIG y Storage Objects</text>
  <text x="858" y="340" fill="#C5221F" font-size="12" font-weight="700">Bloqueado: Cambio de IAM y Firewall</text>

  <rect x="840" y="368" width="320" height="122" rx="5" fill="#FFFFFF" stroke="#B06000" stroke-width="1.6"/>
  <text x="858" y="394" fill="#B06000" font-size="14.5" font-weight="700">3. Auditor</text>
  <text x="858" y="416" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">SA: sa-perfil-auditor</text>
  <text x="858" y="436" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">Rol: andesretailAuditor</text>
  <text x="858" y="462" fill="#475569" font-size="12.5">Permisos: Solo lectura de Logs y Métricas</text>
  <text x="858" y="480" fill="#C5221F" font-size="12" font-weight="700">Bloqueado: Toda acción de escritura</text>

  <rect x="840" y="508" width="320" height="122" rx="5" fill="#F8FAFC" stroke="#475569" stroke-width="1.6"/>
  <text x="858" y="534" fill="#0F172A" font-size="14.5" font-weight="700">4. Service Account Cómputo</text>
  <text x="858" y="556" fill="#0F172A" font-size="12.5" font-family="'Fira Code', monospace">SA: sa-andesretail-web</text>
  <text x="858" y="582" fill="#475569" font-size="12.5">Roles: logWriter, metricWriter,</text>
  <text x="858" y="600" fill="#475569" font-size="12.5">       storage.objectViewer</text>
  <text x="858" y="618" fill="#188038" font-size="12" font-weight="700">Cero roles Owner / Editor en VMs</text>

  <!-- Recursos Destino IAM -->
  <rect x="1254" y="100" width="294" height="106" rx="5" fill="#F4F8FF" stroke="#1A73E8" stroke-width="1.5"/>
  <text x="1401" y="138" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">Red VPC y Firewall</text>
  <text x="1401" y="162" fill="#475569" font-size="12.5" text-anchor="middle">Subredes, Cloud NAT, Peering</text>
  <text x="1401" y="182" fill="#1A73E8" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">compute.networks / firewalls</text>

  <rect x="1254" y="238" width="294" height="106" rx="5" fill="#F2FBF5" stroke="#188038" stroke-width="1.5"/>
  <text x="1401" y="276" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">Compute MIG y Storage</text>
  <text x="1401" y="300" fill="#475569" font-size="12.5" text-anchor="middle">Artefactos y estado de réplicas</text>
  <text x="1401" y="320" fill="#188038" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">storage.objects / instances</text>

  <rect x="1254" y="376" width="294" height="106" rx="5" fill="#FEF7E0" stroke="#B06000" stroke-width="1.5"/>
  <text x="1401" y="414" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">Cloud Monitoring y Logging</text>
  <text x="1401" y="438" fill="#475569" font-size="12.5" text-anchor="middle">Paneles, alertas y auditoría</text>
  <text x="1401" y="458" fill="#B06000" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">monitoring / logging.viewer</text>

  <rect x="1254" y="514" width="294" height="106" rx="5" fill="#F8FAFC" stroke="#475569" stroke-width="1.5"/>
  <text x="1401" y="552" fill="#0F172A" font-size="14.5" font-weight="700" text-anchor="middle">Telemetría y Lectura App</text>
  <text x="1401" y="576" fill="#475569" font-size="12.5" text-anchor="middle">Emisión de métricas y despliegue</text>
  <text x="1401" y="596" fill="#334155" font-size="12" font-family="'Fira Code', monospace" text-anchor="middle">Mínimo Privilegio en Ejecución</text>

  <!-- Flechas IAM -->
  <line x1="1160" y1="150" x2="1248" y2="150" stroke="#1A73E8" stroke-width="2.2" marker-end="url(#arr-iam)"/>
  <line x1="1160" y1="290" x2="1248" y2="290" stroke="#188038" stroke-width="2.2" marker-end="url(#arr-allow)"/>
  <line x1="1160" y1="430" x2="1248" y2="430" stroke="#B06000" stroke-width="2.2" marker-end="url(#arr-iam)"/>
  <line x1="1160" y1="568" x2="1248" y2="568" stroke="#475569" stroke-width="2.2" marker-end="url(#arr-iam)"/>

  <text x="1196" y="676" fill="#475569" font-size="12.5" text-anchor="middle">Segregación implementada en modalidad individual mediante identidades de prueba independientes</text>
</svg>"""


def render_diagram(svg_text: str, name: str, width: int, height: int) -> None:
    svg_path = os.path.join(OUT_DIR, f"{name}.svg")
    png_path = os.path.join(OUT_DIR, f"{name}.png")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg_text)

    html = f"<!DOCTYPE html><html><body style='margin:0;padding:0;background:#FFFFFF;'>{svg_text}</body></html>"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
        page.set_content(html)
        page.screenshot(path=png_path, full_page=True)
        browser.close()
    print(f"Generated: {svg_path} & {png_path}")


def main() -> None:
    render_diagram(ARCH_SVG, "andesretail_architecture", 1600, 980)
    render_diagram(SECURITY_SVG, "andesretail_security_iam", 1600, 720)


if __name__ == "__main__":
    main()
