#!/usr/bin/env python3
"""Genera los diagramas editoriales de AndesRetail. Requiere rsvg-convert."""

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
PAPER = "#F7F6F2"
WHITE = "#FFFFFF"
WASH = "#EEF2F6"
INK = "#1B3152"
MUTED = "#45566D"
BORDER = "#CFD6DE"
GREEN = "#166534"
GREEN_WASH = "#EEF5EF"
RUST = "#9E3413"
RUST_WASH = "#F9F0EB"
SANS = "Carlito"
SERIF = "Caladea"
MONO = "Fira Code"
WIDTH = 1640
PROJECT = "project-6cbcc010-facf-444e-a88"
VPC = "vpc-andesretail-prod"
TAG = "andesretail-web"
FRONTEND = "136.81.11.13:80"
NAT = "nat-andesretail-prod"
RUNTIME = "sa-andesretail-web"
BUCKET = f"andesretail-assets-{PROJECT}"

FIREWALL = (
    ("Balanceador y health check", "fw-andesretail-allow-lb-hc",
     "130.211.0.0/22 · 35.191.0.0/16", 900, "ALLOW", "tcp:8080"),
    ("Identity-Aware Proxy (IAP)", "fw-andesretail-allow-iap-ssh",
     "35.235.240.0/20", 950, "ALLOW", "tcp:22"),
    ("SSH directo desde Internet", "fw-andesretail-deny-ssh-internet",
     "0.0.0.0/0", 1000, "DENY", "tcp:22"),
)
IAM = (
    ("Administración de red", "sa-perfil-netadmin", "andesretailNetworkAdmin", 16,
     ("VPC, subredes, firewall y Cloud Router", "Configuración de red y Cloud NAT")),
    ("Desarrollo", "sa-perfil-developer", "andesretailDeveloper", 13,
     ("Consulta de instancias, plantillas y gestión del MIG",
      "Lectura, creación y eliminación de objetos")),
    ("Auditoría", "sa-perfil-auditor", "andesretailAuditor", 13,
     ("Lectura de configuración, registros y métricas", "Consulta de roles y políticas IAM")),
)


class Diagram:
    def __init__(self, height, title, description):
        self.svg = ET.Element("svg", {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": str(WIDTH), "height": str(height),
            "viewBox": f"0 0 {WIDTH} {height}", "role": "img",
            "aria-labelledby": "title description", "font-family": SANS,
        })
        ET.SubElement(self.svg, "title", id="title").text = title
        ET.SubElement(self.svg, "desc", id="description").text = description
        defs = ET.SubElement(self.svg, "defs")
        for name, color in (("http", INK), ("service", GREEN), ("iap", RUST)):
            marker = ET.SubElement(defs, "marker", {
                "id": f"arrow-{name}", "viewBox": "0 0 9 8", "refX": "9",
                "refY": "4", "markerWidth": "9", "markerHeight": "8",
                "orient": "auto", "markerUnits": "userSpaceOnUse",
            })
            ET.SubElement(marker, "path", d="M 0,0 L 9,4 L 0,8 Z", fill=color)
        self.routes = []
        self.boxes = {}
        ET.SubElement(self.svg, "rect", width=str(WIDTH), height=str(height), fill=PAPER)

    def box(self, name, x, y, width, height, *, parent=None, fill=WHITE, stroke=BORDER, radius=10):
        group = ET.SubElement(self.svg if parent is None else self.boxes[parent], "g", id=name)
        ET.SubElement(group, "rect", x=str(x), y=str(y), width=str(width), height=str(height),
                      rx=str(radius), fill=fill, stroke=stroke)
        self.boxes[name] = group

    def text(self, x, y, value, *, box=None, size=17, color=INK, font=SANS, bold=False):
        group = self.svg if box is None else self.boxes[box]
        label = ET.SubElement(group, "text", {
            "x": str(x), "y": str(y), "font-size": str(size),
            "fill": color, "font-family": font,
        })
        if bold:
            label.set("font-weight", "700")
        label.text = value

    def route(self, points, kind="http", *, dashed=False, arrow=True, link=None):
        color = {"http": INK, "service": GREEN, "iap": RUST}[kind]
        self.line(points, color, width=2, dashed=dashed, arrow=kind if arrow else None, link=link)

    def line(self, points, color=BORDER, *, width=1, dashed=False, arrow=None, link=None):
        line = ET.SubElement(self.svg, "polyline", {
            "points": " ".join(f"{x},{y}" for x, y in points),
            "fill": "none", "stroke": color, "stroke-width": str(width),
            "stroke-linecap": "round", "stroke-linejoin": "round",
        })
        if dashed:
            line.set("stroke-dasharray", "6 5")
        if arrow:
            line.set("marker-end", f"url(#arrow-{arrow})")
        self.routes.append((line, points, link))

    def header(self, eyebrow, title):
        self.text(44, 47, eyebrow, size=16, bold=True, color=RUST)
        self.text(42, 99, title, size=50, font=SERIF)
        self.text(1160, 48, "PROYECTO GOOGLE CLOUD", size=14, bold=True, color=MUTED)
        self.text(1160, 72, PROJECT, size=16, font=MONO)
        self.text(1160, 99, "Región  us-central1", size=17, bold=True)
        self.line(((44, 125), (1596, 125)))


def architecture():
    diagram = Diagram(
        1074, "Arquitectura de producción de AndesRetail en Google Cloud",
        "El balanceador HTTP global distribuye solicitudes a un MIG regional. "
        "La aplicación usa Cloud Storage, Cloud SQL por acceso privado y Cloud NAT para la salida.",
    )
    box, text, route = diagram.box, diagram.text, diagram.route
    diagram.header("ANDESRETAIL  /  GOOGLE CLOUD", "Arquitectura de producción")

    box("project", 270, 148, 1326, 879, fill="#FBFCFD")
    text(290, 180, "COMPONENTES DEL PROYECTO", box="project", size=15, bold=True, color=MUTED)
    text(44, 231, "ACCESO EXTERNO", size=15, bold=True, color=MUTED)

    box("users", 44, 266, 184, 89)
    text(60, 299, "Clientes web", box="users", size=23, bold=True)
    text(60, 328, "HTTP · puerto 80", box="users", color=MUTED)
    box("admin", 44, 604, 184, 95, fill=RUST_WASH)
    text(60, 631, "Administración", box="admin", size=22, bold=True)
    text(60, 656, "SSH vía IAP · tcp:22", box="admin", color=RUST)
    text(60, 680, "Origen IAP  35.235.240.0/20", box="admin", size=14)

    box("lb", 290, 202, 244, 323, parent="project")
    text(306, 231, "Balanceador HTTP", box="lb", size=24, bold=True)
    text(306, 253, "Global externo · IP Anycast", box="lb", color=MUTED)
    chain = (
        ("forward", "REENVÍO  /  " + FRONTEND, "fr-andesretail-http"),
        ("proxy", "PROXY HTTP", "proxy-andesretail-http"),
        ("urlmap", "MAPA DE URL", "urlmap-andesretail"),
        ("backend", "SERVICIO DE BACKEND · TCP 8080", "bs-andesretail-web"),
    )
    for index, (key, caption, resource) in enumerate(chain):
        y = 267 + index * 61
        box(key, 306, y, 212, 47, parent="lb", radius=8, fill=WASH, stroke="none")
        text(317, y + 17, caption, box=key, size=13, bold=True, color=MUTED)
        text(317, y + 36, resource, box=key, size=13, font=MONO)
    for index, (before, after) in enumerate(zip(chain, chain[1:])):
        y = 267 + index * 61
        route(((412, y + 47), (412, y + 61)), link=(before[0], after[0]))
    text(306, 515, "Balanceo por utilización", box="lb", size=15, color=MUTED)

    box("health", 290, 543, 244, 89, parent="project")
    text(306, 568, "Health check HTTP", box="health", size=20, bold=True)
    text(306, 591, "hc-andesretail-http", box="health", size=14, font=MONO)
    text(306, 618, ":8080/health", box="health", size=15, font=MONO, color=GREEN)
    text(428, 618, "Backend y MIG", box="health", size=14, color=MUTED)

    box("vpc", 578, 202, 590, 586, parent="project", fill=WASH, stroke="#A9BACB")
    text(600, 234, "VPC personalizada", box="vpc", size=27, bold=True)
    text(600, 256, f"{VPC} · CUSTOM · BGP REGIONAL", box="vpc", size=15, font=MONO)

    box("edge_subnet", 600, 274, 254, 79, parent="vpc", radius=8)
    text(616, 295, "SUBRED DE BORDE", box="edge_subnet", size=14, bold=True, color=MUTED)
    text(616, 318, "subnet-public-edge", box="edge_subnet", size=16, font=MONO)
    text(616, 340, "10.10.1.0/24", box="edge_subnet", size=14, font=MONO)

    box("firewall", 600, 365, 254, 69, parent="vpc", radius=8)
    text(616, 390, "Firewall VPC", box="firewall", size=20, bold=True)
    text(616, 417, "ALLOW 8080 / 22 · DENY 22", box="firewall", size=14, font=MONO, color=RUST)

    box("nat", 874, 274, 272, 160, parent="vpc", fill=GREEN_WASH)
    text(892, 300, "SALIDA A INTERNET", box="nat", size=14, bold=True, color=GREEN)
    text(892, 330, "Cloud Router y Cloud NAT", box="nat", size=21, bold=True)
    text(892, 355, "router-andesretail", box="nat", size=15, font=MONO)
    text(892, 379, NAT, box="nat", size=15, font=MONO)
    text(892, 408, "AUTO_ONLY", box="nat", size=15, font=MONO, color=GREEN)

    box("private_subnet", 600, 462, 546, 239, parent="vpc", fill="#F8FAFC")
    text(616, 487, "SUBRED PRIVADA DE APLICACIÓN", box="private_subnet",
         size=14, bold=True, color=MUTED)
    text(616, 514, "subnet-private-app", box="private_subnet", size=16, font=MONO)
    text(801, 514, "10.10.2.0/24 · Private Google Access", box="private_subnet", size=16)

    box("mig", 616, 531, 514, 154, parent="private_subnet")
    text(632, 557, "mig-andesretail-web", box="mig", size=23, bold=True)
    text(632, 579, "MIG regional · e2-micro · Debian 12 · tpl-andesretail-web-v1",
         box="mig", size=16, color=MUTED)
    text(632, 600, "Min 2 · Max 6 · CPU objetivo 70 % · Cool-down 90s", box="mig", size=17, bold=True)
    text(632, 622, f"Etiqueta {TAG} · --no-address", box="mig", size=15, font=MONO)
    text(632, 642, "Autorreparación · initialDelay 180s", box="mig", size=16, color=MUTED)
    for index, zone in enumerate(("us-central1-a", "us-central1-b", "us-central1-c")):
        x = 632 + index * 164
        key = f"zone-{index}"
        box(key, x, 651, 154, 24, parent="mig", fill=WASH, stroke="none", radius=8)
        text(x + 16, 668, zone, box=key, size=14, font=MONO)

    box("psa", 600, 720, 546, 50, parent="vpc", fill=GREEN_WASH, radius=8)
    text(616, 742, "Private Service Access", box="psa", size=19, bold=True)
    text(616, 760, "peering-andesretail-sql · /16", box="psa", size=14, font=MONO)
    text(1047, 750, "TCP 3306", box="psa", size=14, font=MONO, color=GREEN)

    text(1206, 234, "SERVICIOS GESTIONADOS", box="project", size=15, bold=True, color=MUTED)
    box("storage", 1206, 265, 368, 175, parent="project")
    text(1226, 300, "Cloud Storage", box="storage", size=26, bold=True)
    text(1226, 333, BUCKET, box="storage", size=15, bold=True)
    text(1226, 360, "US-CENTRAL1 · Acceso uniforme (UBLA)", box="storage", size=17)
    text(1226, 384, "Versionado activo · Activos y artefactos", box="storage", size=17)
    text(1226, 416, "Ruta por Private Google Access", box="storage", color=GREEN)

    box("sql", 1206, 586, 368, 184, parent="project")
    text(1226, 621, "Cloud SQL", box="sql", size=26, bold=True)
    text(1226, 649, "sql-andesretail-prod", box="sql", size=16, font=MONO)
    text(1226, 673, "MySQL 8.0 · db-f1-micro · andesretail_db", box="sql", size=17)
    text(1226, 697, "IP privada 10.121.0.3 · ipv4Enabled: false", box="sql", size=17)
    text(1226, 722, "Backups 03:00 · binlog · retención 7 días", box="sql", size=17)
    text(1226, 748, "Cifrado en reposo AES-256", box="sql", color=MUTED)

    route(((228, 300), (306, 300)), link=("users", "forward"))
    route(((518, 475), (552, 475), (552, 569), (616, 569)), link=("backend", "mig"))
    route(((228, 646), (616, 646)), "iap", dashed=True, link=("admin", "mig"))
    route(((1108, 531), (1108, 434)), "service", dashed=True, link=("mig", "nat"))
    route(((1130, 565), (1187, 565), (1187, 410), (1206, 410)),
          "service", link=("mig", "storage"))
    route(((990, 685), (990, 720)), "service", link=("mig", "psa"))
    route(((1146, 745), (1206, 745)), "service", link=("psa", "sql"))

    box("iam", 290, 810, 623, 194, parent="project")
    text(310, 844, "Cloud IAM", box="iam", size=25, bold=True)
    text(558, 842, "3 roles personalizados · etapa GA", box="iam", color=MUTED)
    for index, (_, account, role, permissions, _) in enumerate(IAM):
        y = 873 + index * 25
        text(310, y, role, box="iam", size=15, font=MONO)
        text(565, y, account, box="iam", size=15, font=MONO)
        text(808, y, f"{permissions} permisos", box="iam", size=15, color=MUTED)
    text(310, 956, f"Cuenta de ejecución  {RUNTIME}", box="iam", size=16, bold=True)
    text(310, 981, "logWriter · metricWriter · storage.objectViewer en el bucket",
         box="iam", size=16, color=MUTED)

    box("monitoring", 933, 810, 641, 194, parent="project")
    text(953, 844, "Cloud Monitoring y Cloud Logging", box="monitoring", size=25, bold=True)
    text(953, 873, "4 paneles · CPU y tamaño del MIG, tráfico del LB y Cloud SQL",
         box="monitoring", size=17)
    text(953, 908, "2 alertas · CPU > 70 % durante 2 min · MIG < 2 durante 60s",
         box="monitoring", size=17, color=RUST)
    text(953, 941, "Uptime Check global · 6/6 ubicaciones · cada 60s · /health",
         box="monitoring", size=17, color=GREEN)
    text(953, 976, "Canal de correo  U23243651@utp.edu.pe", box="monitoring", size=17)

    for x, kind, dashed, label in (
        (290, "http", False, "Tráfico HTTP"),
        (520, "iap", True, "SSH por IAP"),
        (745, "service", False, "Acceso privado a servicios"),
        (1068, "service", True, "Salida por Cloud NAT"),
    ):
        route(((x, 1052), (x + 31, 1052)), kind, dashed=dashed)
        text(x + 44, 1057, label, size=16, color=MUTED)
    return diagram


def security():
    diagram = Diagram(
        835, "Seguridad de red y Cloud IAM de AndesRetail",
        "Las reglas de entrada controlan el acceso web y SSH. Tres roles personalizados "
        "y la cuenta de ejecución delimitan los permisos de administración y operación.",
    )
    box, text, route = diagram.box, diagram.text, diagram.route
    diagram.header("ANDESRETAIL  /  CONTROLES DE PRODUCCIÓN", "Seguridad de red e IAM")

    box("network", 44, 154, 744, 607)
    text(64, 196, "Firewall VPC", box="network", size=31, bold=True)
    text(64, 221, VPC, box="network", size=16, font=MONO)
    text(64, 253, "ORIGEN Y REGLA DE ENTRADA", box="network", size=14, bold=True, color=MUTED)
    text(548, 253, "DESTINO", box="network", size=14, bold=True, color=MUTED)

    for index, (title, rule, cidrs, priority, action, port) in enumerate(FIREWALL):
        y = 267 + index * 117
        allowed = action == "ALLOW"
        key = f"rule-{priority}"
        box(key, 64, y, 421, 106, parent="network", radius=8,
            fill="#F8FAFC" if allowed else RUST_WASH)
        text(80, y + 26, title, box=key, size=21, bold=True)
        text(80, y + 48, rule, box=key, size=15, font=MONO)
        text(80, y + 70, cidrs, box=key, size=15, font=MONO)
        text(80, y + 92, f"{action} {port} · prioridad {priority}", box=key,
             size=16, bold=True, color=GREEN if allowed else RUST)
        if allowed:
            target = f"target-{priority}"
            box(target, 548, y + 11, 220, 84, parent="network", fill=GREEN_WASH, radius=8)
            text(564, y + 36, ("Servicio web", "SSH de administración")[index],
                 box=target, size=19, bold=True)
            text(564, y + 58, ("HTTP y sondeos", "Vía IAP con Cloud IAM")[index],
                 box=target, size=16)
            text(564, y + 80, f"MIG · {TAG}", box=target, size=14, color=GREEN)
            route(((485, y + 53), (548, y + 53)), "service" if index == 0 else "iap",
                  dashed=index == 1)
        else:
            route(((485, y + 53), (533, y + 53)), "iap", arrow=False)
            diagram.line(((533, y + 44), (533, y + 62)), RUST, width=2)
            text(548, y + 49, "SSH directo bloqueado", box="network", size=19, bold=True, color=RUST)
            text(548, y + 74, "Toda la VPC", box="network", size=16, color=MUTED)

    diagram.line(((64, 632), (768, 632)))
    text(64, 665, "Superficie pública", box="network", size=22, bold=True)
    text(64, 695, f"Entrada web  {FRONTEND} · fr-andesretail-http", box="network", size=16)
    text(64, 725, f"VMs con IP privada (--no-address) · salida por {NAT}",
         box="network", size=16, color=MUTED)

    box("iam", 810, 154, 786, 607)
    text(830, 196, "Cloud IAM", box="iam", size=31, bold=True)
    text(830, 221, "Mínimo privilegio · 3 roles personalizados en etapa GA", box="iam", size=17)
    text(830, 253, "CUENTA DE SERVICIO Y ROL", box="iam", size=14, bold=True, color=MUTED)
    text(1187, 253, "ALCANCE DE LOS PERMISOS", box="iam", size=14, bold=True, color=MUTED)
    for index, (title, account, role, permissions, scope) in enumerate(IAM):
        y = 267 + index * 117
        key = f"profile-{index}"
        box(key, 830, y, 746, 106, parent="iam", radius=8, fill=WASH if index % 2 == 0 else WHITE)
        text(846, y + 26, title, box=key, size=22, bold=True)
        text(846, y + 50, account, box=key, size=15, font=MONO)
        text(846, y + 73, role, box=key, size=15, font=MONO)
        text(1187, y + 26, f"GA · {permissions} permisos", box=key, size=16, bold=True, color=GREEN)
        for offset, line in enumerate(scope):
            text(1187, y + 53 + offset * 23, line, box=key, size=16)
    box("runtime", 830, 618, 746, 118, parent="iam", radius=8, fill=WASH)
    text(846, 648, "Cuenta de ejecución del MIG", box="runtime", size=22, bold=True)
    text(846, 673, RUNTIME, box="runtime", size=15, font=MONO)
    text(1187, 647, "Telemetría y lectura de artefactos", box="runtime", size=17, bold=True)
    text(1187, 673, "logWriter · metricWriter", box="runtime", size=15, font=MONO)
    text(1187, 698, "storage.objectViewer", box="runtime", size=15, font=MONO)
    text(1187, 720, "Alcance de lectura limitado al bucket", box="runtime", size=16)

    route(((64, 801), (97, 801)), "service")
    text(110, 807, "Tráfico permitido", size=16, color=MUTED)
    route(((297, 801), (330, 801)), "iap", dashed=True)
    text(343, 807, "Túnel SSH vía IAP", size=16, color=MUTED)
    route(((553, 801), (586, 801)), "iap", arrow=False)
    diagram.line(((586, 793), (586, 809)), RUST, width=2)
    text(600, 807, "Conexión bloqueada", size=16, color=MUTED)
    return diagram


def drawio(diagram):
    """Traslada el plano SVG a figuras, etiquetas y conexiones editables."""
    width, height = diagram.svg.get("width"), diagram.svg.get("height")
    file = ET.Element("mxfile", host="app.diagrams.net")
    page = ET.SubElement(file, "diagram", id="andesretail-gcp", name="Arquitectura AndesRetail GCP")
    graph = ET.SubElement(page, "mxGraphModel", {
        "dx": width, "dy": height, "pageWidth": width, "pageHeight": height,
        "page": "1", "pageScale": "1", "grid": "0", "fold": "0",
        "background": PAPER,
    })
    root = ET.SubElement(graph, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    bounds = {key: tuple(int(group[0].get(attr)) for attr in ("x", "y", "width", "height"))
              for key, group in diagram.boxes.items()}

    def vertex(key, parent, value, style, x, y, w, h):
        cell = ET.SubElement(root, "mxCell", id=key, parent=parent, vertex="1", value=value, style=style)
        ET.SubElement(cell, "mxGeometry", {
            "x": str(x), "y": str(y), "width": str(w), "height": str(h), "as": "geometry",
        })

    def add_vertices(group, parent="1", frame=(0, 0, int(width), int(height))):
        left, top, w, _ = frame
        for index, element in enumerate(group):
            if element.tag == "g":
                key = element.get("id")
                x, y, w_box, h_box = bounds[key]
                rect = element[0]
                style = (f"rounded=1;absoluteArcSize=1;arcSize={int(rect.get('rx')) * 2};"
                         f"fillColor={rect.get('fill')};strokeColor={rect.get('stroke')};"
                         "strokeWidth=1;dropTarget=0;recursiveResize=0;")
                vertex(key, parent, "", style, x - left, y - top, w_box, h_box)
                add_vertices(element, key, bounds[key])
            elif element.tag == "text":
                x = int(element.get("x")) - left
                y = int(element.get("y")) - top
                size = int(element.get("font-size"))
                bold = int(element.get("font-weight") == "700")
                style = ("text;html=0;align=left;verticalAlign=middle;spacing=0;connectable=0;"
                         f"fontSize={size};fontStyle={bold};fontColor={element.get('fill')};"
                         f"fontFamily={element.get('font-family')};")
                vertex(f"label-{parent}-{index}", parent, element.text, style,
                       x, y - size, w - x - 7, round(size * 1.25))

    def pin(key, point, name):
        x, y, w, h = bounds[key]
        return f"{name}X={(point[0] - x) / w:.6f};{name}Y={(point[1] - y) / h:.6f};{name}Perimeter=0;"

    add_vertices(diagram.svg)
    for index, (line, points, link) in enumerate(diagram.routes):
        style = ("html=0;rounded=0;startArrow=none;"
                 f"strokeColor={line.get('stroke')};strokeWidth={line.get('stroke-width')};")
        style += "endArrow=block;endFill=1;endSize=5;" if "marker-end" in line.attrib else "endArrow=none;"
        if "stroke-dasharray" in line.attrib:
            style += "dashed=1;dashPattern=6 5;fixDash=1;"
        attributes = {"id": f"path-{index}", "parent": "1", "edge": "1"}
        if link:
            attributes.update(source=link[0], target=link[1])
            style += pin(link[0], points[0], "exit") + pin(link[1], points[-1], "entry")
        edge = ET.SubElement(root, "mxCell", attributes, style=style)
        geometry = ET.SubElement(edge, "mxGeometry", {"relative": "1", "as": "geometry"})
        if not link:
            for name, (x, y) in (("sourcePoint", points[0]), ("targetPoint", points[-1])):
                ET.SubElement(geometry, "mxPoint", {"x": str(x), "y": str(y), "as": name})
        if points[1:-1]:
            bends = ET.SubElement(geometry, "Array", {"as": "points"})
            for x, y in points[1:-1]:
                ET.SubElement(bends, "mxPoint", x=str(x), y=str(y))
    return file


def xml_bytes(root):
    ET.indent(root, space="  ")
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    ET.fromstring(data)
    if any(dash in data.decode("utf-8") for dash in ("\u2014", "\u2015")):
        raise ValueError("Se encontró una raya larga en el diagrama")
    return data


def main():
    converter = shutil.which("rsvg-convert")
    if converter is None:
        raise SystemExit("Se requiere rsvg-convert (librsvg) para exportar los PNG a 2x.")

    arch = architecture()
    architecture_name = "andesretail_architecture"
    outputs = {f"{architecture_name}.drawio": xml_bytes(drawio(arch))}
    for name, diagram in ((architecture_name, arch), ("andesretail_security_iam", security())):
        svg = xml_bytes(diagram.svg)
        outputs[f"{name}.svg"] = svg
        outputs[f"{name}.png"] = subprocess.run(
            [converter, "--zoom=2"], input=svg, stdout=subprocess.PIPE, check=True,
        ).stdout

    for name, data in outputs.items():
        (OUT_DIR / name).write_bytes(data)
        print(f"Generado {name}")


if __name__ == "__main__":
    main()
