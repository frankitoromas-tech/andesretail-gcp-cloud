#!/usr/bin/env python3
"""
AndesRetail S.A. - E-Commerce Cloud Service
Integrado con Cloud SQL (MySQL 8.0 Private IP), Cloud Storage JSON API
y telemetría de zona/instancia para Global HTTP(S) Load Balancer + MIG.
"""
import hashlib
import html
import json
import os
import platform
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

try:
    import pymysql
except ImportError:
    pymysql = None


_META_UNAVAILABLE = "__META_UNAVAILABLE__"
_DYNAMIC_META_TTL_SEC = 15.0
_metadata_lock = threading.Lock()
_static_compute_cache: dict | None = None
_dynamic_compute_cache: dict | None = None
_dynamic_compute_ts: float = 0.0

INSTANCE_ATTR_KEYS = (
    "proyecto",
    "entorno",
    "equipo",
    "curso",
    "costo-centro",
    "app-release",
)


def get_gcp_metadata(path: str, default: str = "local-dev", timeout: float = 0.5) -> str:
    """Read a single attribute from the GCE metadata server with a safe fallback."""
    url = f"http://metadata.google.internal/computeMetadata/v1/{path}"
    req = urllib.request.Request(url, headers={"Metadata-Flavor": "Google"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip()
    except Exception:
        return default


def _parse_external_ip_status(raw_access: str) -> str:
    if raw_access == _META_UNAVAILABLE:
        return "Sin IP pública (Entorno Local)"
    if not raw_access:
        return "Ninguna (Subred Privada --no-address)"
    try:
        configs = json.loads(raw_access)
    except Exception:
        return "Ninguna (Subred Privada --no-address)"
    if isinstance(configs, list):
        ext_ips = [
            str(cfg.get("externalIp")).strip()
            for cfg in configs
            if isinstance(cfg, dict) and str(cfg.get("externalIp", "")).strip()
        ]
        if ext_ips:
            return f"Pública ({', '.join(ext_ips)})"
    return "Ninguna (Subred Privada --no-address)"


def _parse_network_tags(raw_tags: str) -> list[str]:
    if raw_tags != _META_UNAVAILABLE and raw_tags:
        try:
            parsed = json.loads(raw_tags)
            if isinstance(parsed, list):
                cleaned = [str(tag).strip() for tag in parsed if str(tag).strip()]
                if cleaned:
                    return cleaned
        except Exception:
            pass
    return ["andesretail-web"]


def _fetch_instance_attributes(is_gce: bool) -> dict[str, str]:
    defaults = {
        "proyecto": "andesretail",
        "entorno": "produccion" if is_gce else "local",
        "equipo": "grupo-3",
        "curso": "servicios-cloud",
        "costo-centro": "ecommerce",
        "app-release": "v2",
    }
    attrs: dict[str, str] = {}
    for key in INSTANCE_ATTR_KEYS:
        if is_gce:
            val = get_gcp_metadata(f"instance/attributes/{key}", _META_UNAVAILABLE)
            attrs[key] = val if (val != _META_UNAVAILABLE and val != "") else defaults[key]
        else:
            attrs[key] = defaults[key]
    return attrs


_FINOPS_HUMAN_MAP = {
    "proyecto": ("Proyecto", {"andesretail": "AndesRetail S.A."}),
    "entorno": (
        "Entorno",
        {
            "produccion": "Producción",
            "production": "Producción",
            "local": "Desarrollo local",
            "staging": "Pruebas (Staging)",
        },
    ),
    "equipo": ("Equipo", {"grupo-3": "Grupo 3 (UTP)"}),
    "curso": ("Curso", {"servicios-cloud": "Servicios Cloud (43638)"}),
    "costo-centro": (
        "Centro de costo",
        {"ecommerce": "Comercio Electrónico", "e-commerce": "Comercio Electrónico"},
    ),
    "app-release": ("Versión", {"v2": "Edición v2", "v1": "Edición v1"}),
}

_NETWORK_TAG_HUMAN_MAP = {
    "andesretail-web": "Tráfico web y SSH restringido (andesretail-web)",
    "http-server": "Tráfico HTTP público (http-server)",
    "https-server": "Tráfico HTTPS público (https-server)",
    "allow-health-check": "Sondeo del balanceador (allow-health-check)",
}


def _humanize_machine_type(raw: str) -> str:
    """Format a GCE or local machine identifier into a human-readable instance label."""
    val = str(raw or "").strip()
    if not val:
        return "No disponible"
    if val.lower().startswith("local-"):
        arch = val[6:].strip()
        return f"Entorno local ({arch})" if arch else "Entorno local"
    return f"Compute Engine {val}"


def _humanize_cpu_platform(raw: str) -> str:
    """Format a CPU platform string into human-friendly processor terminology."""
    val = str(raw or "").strip()
    if not val:
        return "No disponible"
    low = val.lower()
    if low in ("x86_64", "amd64"):
        return "Arquitectura x86_64 (64 bits)"
    if low in ("aarch64", "arm64"):
        return "Arquitectura ARM64 (64 bits)"
    return val


def _humanize_instance_id(raw: str) -> str:
    """Format GCE numeric instance IDs cleanly while humanizing local fallback IDs."""
    val = str(raw or "").strip()
    if not val or val == "local-dev":
        return "Entorno local (sin ID GCE)"
    return val


def _humanize_os_image(raw: str) -> str:
    """Map raw GCE image names like debian-12-bookworm-v... to human OS names."""
    val = str(raw or "").strip()
    if not val:
        return "Linux"
    low = val.lower()
    if low.startswith("debian-12"):
        return "Debian GNU/Linux 12 (Bookworm)"
    if low.startswith("debian-11"):
        return "Debian GNU/Linux 11 (Bullseye)"
    if low.startswith("debian-10"):
        return "Debian GNU/Linux 10 (Buster)"
    if low.startswith("ubuntu-2404"):
        return "Ubuntu 24.04 LTS"
    if low.startswith("ubuntu-2204"):
        return "Ubuntu 22.04 LTS"
    if low.startswith("local-linux"):
        return "Linux (entorno local)"
    if low.startswith("local-darwin"):
        return "macOS (entorno local)"
    if low.startswith("local-windows"):
        return "Windows (entorno local)"
    if low.startswith("local-"):
        return f"{val[6:].capitalize()} (entorno local)"
    return val


def _humanize_external_ip(raw: str) -> str:
    """Translate raw NAT/no-address external IP status into clear Spanish copy."""
    val = str(raw or "").strip()
    low = val.lower()
    if not val or "--no-address" in low or "subred privada" in low or low == "ninguna":
        return "Deshabilitada (solo red interna)"
    if "entorno local" in low or "sin ip" in low:
        return "Deshabilitada (entorno local)"
    return val


def _humanize_network_tag(tag: str) -> str:
    """Map technical GCP network firewall tags into human Spanish descriptions."""
    clean = str(tag or "").strip()
    if not clean:
        return ""
    return _NETWORK_TAG_HUMAN_MAP.get(clean.lower(), f"Regla de firewall ({clean})")


def _humanize_finops_pair(key: str, val: str) -> tuple[str, str]:
    """Translate FinOps key=value instance attributes into natural Spanish pairs."""
    k_clean = str(key or "").strip().lower()
    v_clean = str(val or "").strip()
    spec = _FINOPS_HUMAN_MAP.get(k_clean)
    if spec:
        label, val_map = spec
        human_val = val_map.get(v_clean.lower())
        if human_val:
            return label, human_val
        if k_clean == "app-release" and v_clean.lower().startswith("v"):
            return label, f"Edición {v_clean}"
        return label, v_clean.replace("-", " ").title() if "-" in v_clean else v_clean
    return k_clean.replace("-", " ").capitalize(), v_clean


def get_compute_metadata(force_refresh: bool = False) -> dict:
    """Return structured GCE compute metadata, caching static boot fields and refreshing dynamic tags/attrs."""
    global _static_compute_cache, _dynamic_compute_cache, _dynamic_compute_ts
    with _metadata_lock:
        if force_refresh or _static_compute_cache is None:
            raw_id = get_gcp_metadata("instance/id", _META_UNAVAILABLE)
            is_gce = raw_id != _META_UNAVAILABLE and bool(raw_id)
            default_proj = os.environ.get("GCP_PROJECT", "project-6cbcc010-facf-444e-a88")
            default_zone = os.environ.get("GCP_ZONE", "us-central1-a")
            host_arch = platform.machine() or "x86_64"
            host_os = (platform.system() or "linux").lower()

            if is_gce:
                raw_zone = get_gcp_metadata("instance/zone", f"zones/{default_zone}")
                raw_proj = get_gcp_metadata("project/project-id", default_proj)
                raw_machine = get_gcp_metadata("instance/machine-type", "machineTypes/e2-micro")
                raw_cpu = get_gcp_metadata("instance/cpu-platform", host_arch)
                raw_image = get_gcp_metadata("instance/image", "images/debian-12-bookworm")
                raw_ip = get_gcp_metadata("instance/network-interfaces/0/ip", "127.0.0.1")

                _static_compute_cache = {
                    "instance_name": socket.gethostname(),
                    "instance_id": raw_id,
                    "zone": raw_zone.split("/")[-1] or default_zone,
                    "project_id": raw_proj or default_proj,
                    "machine_type": raw_machine.split("/")[-1] or "e2-micro",
                    "cpu_platform": raw_cpu or host_arch,
                    "image": raw_image.split("/")[-1] or "debian-12-bookworm",
                    "private_ip": raw_ip or "127.0.0.1",
                    "is_gce": True,
                }
            else:
                _static_compute_cache = {
                    "instance_name": socket.gethostname(),
                    "instance_id": "local-dev",
                    "zone": default_zone,
                    "project_id": default_proj,
                    "machine_type": f"local-{host_arch}",
                    "cpu_platform": host_arch,
                    "image": f"local-{host_os}",
                    "private_ip": "127.0.0.1",
                    "is_gce": False,
                }
            _dynamic_compute_cache = None

        now = time.monotonic()
        is_gce = bool(_static_compute_cache["is_gce"])
        if force_refresh or _dynamic_compute_cache is None or (is_gce and (now - _dynamic_compute_ts) >= _DYNAMIC_META_TTL_SEC):
            if is_gce:
                raw_access = get_gcp_metadata(
                    "instance/network-interfaces/0/access-configs/?recursive=true",
                    _META_UNAVAILABLE,
                )
                raw_tags = get_gcp_metadata("instance/tags/?recursive=true", _META_UNAVAILABLE)
                external_ip_status = _parse_external_ip_status(raw_access)
                network_tags = _parse_network_tags(raw_tags)
            else:
                external_ip_status = "Sin IP pública (Entorno Local)"
                network_tags = ["andesretail-web"]

            _dynamic_compute_cache = {
                "external_ip_status": external_ip_status,
                "network_tags": network_tags,
                "instance_labels_attr": _fetch_instance_attributes(is_gce),
            }
            _dynamic_compute_ts = now

        return {
            "instance_name": _static_compute_cache["instance_name"],
            "instance_id": _static_compute_cache["instance_id"],
            "zone": _static_compute_cache["zone"],
            "project_id": _static_compute_cache["project_id"],
            "machine_type": _static_compute_cache["machine_type"],
            "cpu_platform": _static_compute_cache["cpu_platform"],
            "image": _static_compute_cache["image"],
            "private_ip": _static_compute_cache["private_ip"],
            "external_ip_status": _dynamic_compute_cache["external_ip_status"],
            "network_tags": list(_dynamic_compute_cache["network_tags"]),
            "instance_labels_attr": dict(_dynamic_compute_cache["instance_labels_attr"]),
            "source": "gce-metadata" if is_gce else "local-fallback",
        }


_boot_meta = get_compute_metadata()
INSTANCE_NAME = _boot_meta["instance_name"]
INSTANCE_ZONE = _boot_meta["zone"]
PROJECT_ID = _boot_meta["project_id"]
DB_HOST = os.environ.get("DB_HOST", "")
DB_USER = os.environ.get("DB_USER", "andes_app")
DB_PASS = os.environ.get("DB_PASS", "")
DB_NAME = os.environ.get("DB_NAME", "andesretail_db")
BUCKET_NAME = os.environ.get("BUCKET_NAME", f"andesretail-assets-{PROJECT_ID}")

DEFAULT_CATALOG = [
    {
        "id": "AR-101",
        "name": 'Laptop Pro Andes 15"',
        "brand": "AndesTech",
        "category": "Tecnología",
        "warranty": "Garantía 24 meses",
        "price_pen": 4299.00,
        "stock": 42,
        "specs": [
            ["Procesador", "Intel Core Ultra 7 155H (16 núcleos)"],
            ["Memoria RAM", "16 GB LPDDR5x 6400 MT/s"],
            ["Almacenamiento", "SSD 512 GB NVMe PCIe 4.0"],
            ["Pantalla", '15.6" IPS FHD 144 Hz'],
            ["Conectividad", "Wi-Fi 6E · Thunderbolt 4 · HDMI 2.1"],
        ],
        "labels": ["Intel Core Ultra 7", "16 GB RAM", "SSD 512 GB", "Envío en 24 horas"],
    },
    {
        "id": "AR-102",
        "name": 'Monitor 4K UltraWide 34"',
        "brand": "VisionPro",
        "category": "Monitores",
        "warranty": "Garantía 36 meses",
        "price_pen": 1899.00,
        "stock": 18,
        "specs": [
            ["Panel", 'IPS Curvo 34" WQHD+ (3840x1600)'],
            ["Frecuencia y respuesta", "144 Hz / 1 ms GTG"],
            ["Puertos", "USB-C PD 90 W · HDMI 2.1 · DP 1.4"],
            ["Color y brillo", "99% sRGB · DisplayHDR 400"],
        ],
        "labels": ['Pantalla curva 34"', "144 Hz fluido", "Carga USB-C 90 W"],
    },
    {
        "id": "AR-103",
        "name": "Teclado Mecánico Wireless",
        "brand": "KeyForge",
        "category": "Periféricos",
        "warranty": "Garantía 12 meses",
        "price_pen": 349.00,
        "stock": 115,
        "specs": [
            ["Switches", "Switches Táctiles Brown Hot-Swap"],
            ["Conectividad", "Tri-modo BT 5.3 / 2.4 GHz / USB-C"],
            ["Distribución y chasis", "Español Latinoamérica (Ñ) · Aluminio"],
            ["Batería", "Batería 4000 mAh recargable"],
        ],
        "labels": ["Teclas intercambiables", "Bluetooth y USB-C", "Teclado en español"],
    },
    {
        "id": "AR-104",
        "name": "SSD NVMe 2TB Enterprise",
        "brand": "DataCore",
        "category": "Almacenamiento",
        "warranty": "Garantía 60 meses",
        "price_pen": 589.00,
        "stock": 64,
        "specs": [
            ["Formato e interfaz", "M.2 2280 PCIe Gen4 x4"],
            ["Rendimiento secuencial", "7,300 MB/s lectura / 6,600 MB/s escritura"],
            ["Resistencia y NAND", "1,400 TBW · NAND 3D TLC"],
            ["Seguridad", "Cifrado hardware AES-256"],
        ],
        "labels": ["Alta velocidad NVMe", "Uso empresarial", "Cifrado de datos"],
    },
]

_DEFAULT_BY_ID = {item["id"]: item for item in DEFAULT_CATALOG}

# 4100-byte block (>= 2048 bytes) so CPython hashlib releases the GIL across threads/vCPUs
STRESS_BLOCK = b"andesretail-cyberday" * 205

_db_lock = threading.Lock()
_db_initialized = False


def ensure_db_ready() -> None:
    """Thread-safe, idempotent Cloud SQL schema migration and seed (safe across parallel MIG replicas)."""
    global _db_initialized
    if _db_initialized or not (pymysql and DB_HOST and DB_PASS):
        return
    with _db_lock:
        if _db_initialized:
            return
        try:
            conn = pymysql.connect(
                host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME, connect_timeout=3
            )
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS products (
                        id VARCHAR(16) PRIMARY KEY,
                        name VARCHAR(120) NOT NULL,
                        category VARCHAR(60) NOT NULL,
                        price_pen DECIMAL(10,2) NOT NULL,
                        stock INT NOT NULL,
                        brand VARCHAR(80) NOT NULL DEFAULT '',
                        warranty VARCHAR(80) NOT NULL DEFAULT '',
                        specs_json TEXT,
                        labels_json TEXT
                    )
                    """
                )
                cur.execute("SHOW COLUMNS FROM products")
                existing_cols = {
                    (row["Field"] if isinstance(row, dict) else row[0]).lower()
                    for row in cur.fetchall()
                }
                alter_statements = (
                    ("brand", "ALTER TABLE products ADD COLUMN brand VARCHAR(80) NOT NULL DEFAULT ''"),
                    ("warranty", "ALTER TABLE products ADD COLUMN warranty VARCHAR(80) NOT NULL DEFAULT ''"),
                    ("specs_json", "ALTER TABLE products ADD COLUMN specs_json TEXT"),
                    ("labels_json", "ALTER TABLE products ADD COLUMN labels_json TEXT"),
                )
                for col_name, sql_stmt in alter_statements:
                    if col_name not in existing_cols:
                        try:
                            cur.execute(sql_stmt)
                        except Exception as alter_exc:
                            # Concurrent replica start can race between SHOW COLUMNS and ALTER TABLE (1060).
                            if "1060" not in str(alter_exc) and "Duplicate column" not in str(alter_exc):
                                raise

                for p in DEFAULT_CATALOG:
                    cur.execute(
                        """
                        INSERT INTO products (
                            id, name, category, price_pen, stock,
                            brand, warranty, specs_json, labels_json
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            brand = IF(brand = '' OR brand IS NULL, VALUES(brand), brand),
                            warranty = IF(warranty = '' OR warranty IS NULL, VALUES(warranty), warranty),
                            specs_json = IF(specs_json IS NULL OR specs_json = '' OR specs_json = '[]', VALUES(specs_json), specs_json),
                            labels_json = VALUES(labels_json)
                        """,
                        (
                            p["id"],
                            p["name"],
                            p["category"],
                            p["price_pen"],
                            p["stock"],
                            p["brand"],
                            p["warranty"],
                            json.dumps(p["specs"], ensure_ascii=False),
                            json.dumps(p["labels"], ensure_ascii=False),
                        ),
                    )
            conn.commit()
            conn.close()
            _db_initialized = True
        except Exception as exc:
            print(f"[DB INIT WARN] {exc}")


def fetch_catalog() -> tuple[list[dict], str]:
    """Read catalog from Cloud SQL private IP, retrying schema init lazily if needed."""
    if pymysql and DB_HOST and DB_PASS:
        if not _db_initialized:
            ensure_db_ready()
        try:
            conn = pymysql.connect(
                host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME, connect_timeout=2
            )
            with conn.cursor(pymysql.cursors.DictCursor) as cur:
                cur.execute(
                    """
                    SELECT id, name, category, CAST(price_pen AS DOUBLE) AS price_pen, stock,
                           brand, warranty, specs_json, labels_json
                    FROM products
                    ORDER BY id
                    """
                )
                rows = cur.fetchall()
            conn.close()
            if rows:
                return _normalize_catalog(rows), f"CONECTADO (Cloud SQL Private IP: {DB_HOST})"
        except Exception as exc:
            return _normalize_catalog(DEFAULT_CATALOG), f"FALLBACK ({exc})"
    return _normalize_catalog(DEFAULT_CATALOG), "MODO DEMO LOCAL (Sin DB_HOST)"


def check_gcs_bucket() -> str:
    """Verify Cloud Storage access using the VM Service Account OAuth token."""
    token_raw = get_gcp_metadata("instance/service-accounts/default/token", "")
    if not token_raw:
        return "MODO LOCAL"
    try:
        token = json.loads(token_raw)["access_token"]
        url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET_NAME}/o?maxResults=10"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            count = len(data.get("items", []))
            return f"CONECTADO (gs://{BUCKET_NAME} · {count} objetos)"
    except Exception as exc:
        return f"ERROR GCS ({exc})"


def _classify_status(db_status: str, gcs_status: str) -> tuple[str, str, str, str]:
    """Map backend DB/GCS status strings to semantic state keys and short labels."""
    if db_status.startswith("CONECTADO"):
        db_state, db_tag = "ok", "ACTIVO"
    elif db_status.startswith("FALLBACK"):
        db_state, db_tag = "warn", "FALLBACK"
    else:
        db_state, db_tag = "neutral", "LOCAL"

    if gcs_status.startswith("CONECTADO"):
        gcs_state, gcs_tag = "ok", "ACTIVO"
    elif gcs_status.startswith("ERROR"):
        gcs_state, gcs_tag = "warn", "ERROR"
    else:
        gcs_state, gcs_tag = "neutral", "LOCAL"
    return db_state, db_tag, gcs_state, gcs_tag


def _parse_json_list(raw_val) -> list:
    if isinstance(raw_val, list):
        return raw_val
    if isinstance(raw_val, str) and raw_val.strip():
        try:
            parsed = json.loads(raw_val)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
    return []


def _normalize_catalog(catalog: list[dict]) -> list[dict]:
    normalized = []
    for item in catalog:
        sku = str(item.get("id", ""))
        fallback = _DEFAULT_BY_ID.get(sku, {})

        raw_specs = _parse_json_list(item.get("specs") if item.get("specs") is not None else item.get("specs_json"))
        specs: list[list[str]] = []
        for pair in raw_specs:
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                k, v = str(pair[0]).strip(), str(pair[1]).strip()
                if k and v:
                    specs.append([k, v])
            elif isinstance(pair, dict) and pair.get("key") and pair.get("value"):
                specs.append([str(pair["key"]).strip(), str(pair["value"]).strip()])
        if not specs and fallback.get("specs"):
            specs = [list(pair) for pair in fallback["specs"]]

        raw_labels = _parse_json_list(item.get("labels") if item.get("labels") is not None else item.get("labels_json"))
        labels = [str(lbl).strip() for lbl in raw_labels if str(lbl).strip()]
        if not labels and fallback.get("labels"):
            labels = list(fallback["labels"])

        brand = str(item.get("brand") or "").strip() or str(fallback.get("brand") or "AndesRetail")
        warranty = str(item.get("warranty") or "").strip() or str(fallback.get("warranty") or "Garantía 12 meses")

        normalized.append(
            {
                "id": sku,
                "name": str(item.get("name", "")),
                "brand": brand,
                "category": str(item.get("category", "General")),
                "warranty": warranty,
                "price_pen": round(float(item.get("price_pen", 0.0)), 2),
                "stock": max(0, int(item.get("stock", 0))),
                "specs": specs,
                "labels": labels,
            }
        )
    return normalized


# The storefront uses the documented regional MIG topology. Local requests
# display their actual source and never count the metadata fallback as a zone.
CLOUD_REGION = "us-central1"
BALANCER_IP = os.environ.get("LB_IP", "136.81.11.13")
CLOUD_ZONES = (f"{CLOUD_REGION}-a", f"{CLOUD_REGION}-b", f"{CLOUD_REGION}-c")
SELECTOR_NAMES = {
    "AR-101": 'Laptop Pro 15"',
    "AR-102": 'Monitor 34" 4K',
    "AR-103": "Teclado mecánico",
    "AR-104": "SSD NVMe 2 TB",
}

_ICONS = {
    "brand": '<path d="M2 18 9.5 5 17 18M10 18l5-9 7 9M6 18h2"/>',
    "arrow": '<path d="M4 12h15m-6-6 6 6-6 6"/>',
    "moon": '<path d="M20.6 14A8.7 8.7 0 0 1 10 3.4 9 9 0 1 0 20.6 14Z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19m0-14-1.4 1.4M6.4 17.6 5 19"/>',
    "server": '<rect x="3" y="4" width="18" height="6" rx="2"/><rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 7h.01M7 17h.01m5-10h5m-5 10h5"/>',
    "database": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13a8 3 0 0 0 16 0v-13M4 12a8 3 0 0 0 16 0"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
    "browser": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01m3 0h.01"/>',
    "network": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
    "receipt": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6m-6 4h6"/>',
    "shield": '<path d="M12 3 4.5 6v5c0 4.5 3 8 7.5 10 4.5-2 7.5-5.5 7.5-10V6ZM9 12l2 2 4-4"/>',
    "print": '<path d="M6 8V3h12v5M6 17H3V9h18v8h-3M6 14h12v7H6zm11-3h1"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    "bag": '<path d="M5 8h14l2 13H3Zm4 2V6a3 3 0 0 1 6 0v4"/>',
    "grid": '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    "list": '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    "chevron": '<path d="m6 9 6 6 6-6"/>',
}


def _icon(name: str, css: str = "") -> str:
    return (
        f'<svg class="icon {css}" viewBox="0 0 24 24" width="24" height="24"'
        ' fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"'
        f' stroke-linejoin="round" aria-hidden="true">{_ICONS[name]}</svg>'
    )


def _render_product_svg(product_id: str) -> str:
    # Flat contact shadows and warm material tones keep the object legible
    # at both display and thumbnail sizes.
    views = {
        "AR-101": """
            <ellipse class="art-shadow" cx="246" cy="216" rx="154" ry="15"/>
            <path fill="#77716a" d="M127 180 349 181 394 210 78 210Z"/>
            <path fill="#2b2926" d="M128 179 111 55Q110 46 120 44L337 40Q346 40 348 51L353 181Z"/>
            <path fill="#1a1d21" d="m122 56 215-4 5 116-205-1z"/>
            <path fill="#ded3be" d="m123 57 213-4 2 44q-46-25-101 2-53 24-107 5z"/>
            <path fill="#ad5f40" d="M129 104q53 20 108-6 55-27 101-2l3 38-209 4z"/>
            <path fill="#723721" d="M132 133q69-42 126-18 44 18 83-4l2 56-206-1z"/>
            <path fill="#322b28" d="M134 146q53 7 100-14 46-18 107 3l2 32-206-1z"/>
            <circle cx="229" cy="49" r="1.8" fill="#aaa196"/>
            <path fill="#a7a095" d="M79 210h316l-13 10H93q-8-1-14-10"/>
            <path fill="#d5d1c8" d="m128 179 225 2 42 29H79z"/>
            <path fill="#3a3734" d="m142 184 194 1 24 13H118z"/>
            <path stroke="#a49b8f" stroke-width="1.2" d="M140 189h200m-208 4h215"/>
            <path fill="#bcb6ab" d="M210 200h62l10 8h-81z"/>
            <path stroke="#e7e1d7" stroke-width="1.5" d="M94 211h286"/>
        """,
        "AR-102": """
            <ellipse class="art-shadow" cx="252" cy="218" rx="122" ry="14"/>
            <path fill="#827a71" d="m220 197 72 1 38 15-105 6-46-7z"/>
            <path fill="#c5beb3" d="m220 193 72 1 38 17-105 4-46-6z"/>
            <path fill="#4b4741" d="m237 151 25-2 5 55-33 1z"/>
            <path fill="#a9a298" d="m252 150 10-1 5 55-13 1z"/>
            <path fill="#2b2926" d="M63 48Q245 26 416 48L413 153Q240 177 65 154Z"/>
            <path fill="#1a1d21" d="M72 56Q244 36 407 56L405 145Q240 166 74 146Z"/>
            <path fill="#d5c3a5" d="M72 56Q244 36 407 56L406 89Q344 64 280 83 173 106 73 81Z"/>
            <path fill="#ac6145" d="M73 81Q173 106 280 83 344 64 406 89l-1 45L73 116z"/>
            <path fill="#693d32" d="M74 99q79 19 162-2 82-20 169 28l0 20q-165 22-331 1z"/>
            <path fill="#362d2b" d="M74 124q85 10 172 0 64-6 159 14v7q-165 22-331 1z"/>
            <path fill="#c9c2b6" d="M65 150q176 22 348 0v8q-176 24-348 1z"/>
            <circle fill="#b95734" cx="244" cy="168" r="1.5"/>
        """,
        "AR-103": """
            <ellipse class="art-shadow" cx="244" cy="205" rx="166" ry="16"/>
            <path fill="#635b53" d="M104 91 391 96 425 170q4 12-10 17l-342 9q-13-1-14-14v-9Z"/>
            <path fill="#c8c0b5" d="m105 82 284 4q8 0 12 9l24 71q4 9-10 12l-342 9q-15-1-12-11l35-85q3-8 9-9z"/>
            <path fill="#423e3a" d="m109 91 278 4 26 72-340 8z"/>
        """,
        "AR-104": """
            <ellipse class="art-shadow" cx="244" cy="202" rx="158" ry="17"/>
            <g transform="translate(88 89) rotate(-9 152 44)">
              <path fill="#34403a" d="M0 77V12Q0 5 7 5h278v12h23v53h-20v11H7q-7 0-7-4"/>
              <path fill="#535f54" d="M1 8q0-5 7-5h278v7H7v66H1z"/>
              <path fill="#b9a372" d="M285 17h23v15h-12v7h12v31h-23z"/>
              <path stroke="#6c5a37" stroke-width="1.1" d="M288 21h18m-18 5h18m-18 18h18m-18 5h18m-18 5h18m-18 5h18m-18 5h18"/>
              <path fill="none" stroke="#a6a391" stroke-width="1.4" d="M21 21h42l18 10h170m-230 33h43l19-11h179m-30 11h21l12-10h13"/>
              <circle cx="9" cy="43" r="6" fill="#c6b487"/>
              <circle cx="9" cy="43" r="3.5" fill="#34403a"/>
              <rect x="33" y="19" width="52" height="48" rx="3" fill="#262724"/>
              <rect x="90" y="19" width="51" height="48" rx="3" fill="#2c2d29"/>
              <rect x="147" y="14" width="121" height="58" rx="4" fill="#ded6c8"/>
              <path fill="#aa482b" d="M147 19q0-5 5-5h40l-18 58h-22q-5 0-5-5z"/>
              <path stroke="#777065" stroke-width="3" d="M204 29h47m-47 8h32"/>
              <path stroke="#8d8478" stroke-width="1.1" d="M197 59v-13m3 13v-13m4 13v-13m2 13v-13m4 13v-13m4 13v-13m2 13v-13m5 13v-13m3 13v-13m2 13v-13m4 13v-13m4 13v-13m3 13v-13m4 13v-13m2 13v-13m4 13v-13"/>
            </g>
        """,
    }
    art = views.get(product_id)
    if art is None:
        return ""
    if product_id == "AR-103":
        keys = []
        for row, count in enumerate((14, 14, 14, 13, 5)):
            x = 111 - row * 5
            for col in range(count):
                width = 16 if row < 4 else (96 if col == 2 else 31)
                fill = "#ad5439" if (row, col) in {(0, 0), (3, 12)} else (
                    "#dfd8cc" if row < 3 and 0 < col < 13 or row == 4 and col == 2 else "#aaa094"
                )
                if row == 4 and col >= 3:
                    x += 21 if col == 3 else 0
                keys.append(
                    f'<rect x="{x}" y="{98 + row * 14}" width="{width}" height="10"'
                    f' rx="2" fill="{fill}"/>'
                )
                x += width + (3 if row < 4 else 5)
        art += "".join(keys)
    return f'''<svg class="product-art" viewBox="0 0 480 265" aria-hidden="true" focusable="false">
      <path class="art-ring" d="M1 218C68 75 262-29 479 55M1 233C95 75 324-26 479 78"/>
      {art}
    </svg>'''


def _short_node(meta: dict) -> str:
    if meta.get("source") != "gce-metadata":
        return "local"
    name = str(meta.get("instance_name") or "")
    return name.removeprefix("mig-andesretail-web-") or "sin identificar"


def _zone_label(zone: str) -> str:
    if zone in CLOUD_ZONES:
        return f"Zona {zone[-1].upper()}"
    return zone or "Zona sin identificar"


def _cloud_view(compute: dict, db_status: str, gcs_status: str) -> dict:
    db_state, _, gcs_state, _ = _classify_status(db_status, gcs_status)
    cloud = compute.get("source") == "gce-metadata"
    zone = _zone_label(compute["zone"])
    files = gcs_status.rsplit(" · ", 1)[-1].removesuffix(" objetos)")
    file_count = int(files) if gcs_state == "ok" and files.isdecimal() else None
    storage = "Cloud Storage"
    if file_count is not None:
        storage = "1 archivo verificado" if file_count == 1 else f"{file_count} archivos verificados"
    db_copy = {
        "ok": "MySQL 8.0 · Conectada",
        "warn": "Se usa el catálogo de respaldo",
        "neutral": "Catálogo local de respaldo",
    }
    storage_copy = {
        "ok": storage,
        "warn": "Verificación pendiente",
        "neutral": "Sin verificación desde este entorno",
    }
    return {
        "cloud": cloud,
        "zone": zone,
        "node": _short_node(compute),
        "db_state": db_state,
        "db_copy": db_copy[db_state],
        "storage_state": gcs_state,
        "storage_copy": storage_copy[gcs_state],
        "file_count": file_count,
        "status_state": ("ok" if db_state == gcs_state == "ok" else "warn") if cloud else "neutral",
    }


def _status_badge(level: str, label: str, element_id: str = "") -> str:
    identity = f' id="{element_id}"' if element_id else ""
    return f'<span class="status-chip" data-level="{level}"{identity}><i></i>{label}</span>'


def _service_row(icon: str, title: str, subtitle: str, level: str, key: str) -> str:
    label = {"ok": "En línea", "warn": "Revisar", "neutral": "Local"}[level]
    return f'''<li>
      <span class="service-icon">{_icon(icon)}</span>
      <div><strong>{title}</strong><small id="service-{key}">{html.escape(subtitle)}</small></div>
      {_status_badge(level, label, f"badge-{key}")}
    </li>'''


def _plain_grid(pairs, css: str = "", element_id: str = "") -> str:
    cells = "".join(
        f"<div><dt>{html.escape(key)}</dt><dd>{html.escape(str(val or 'No disponible'))}</dd></div>"
        for key, val in pairs
    )
    identity = f' id="{element_id}"' if element_id else ""
    return f'<dl class="{css}"{identity}>{cells}</dl>'


def _os_summary(image: str) -> str:
    value = _humanize_os_image(image)
    if value.startswith("Debian GNU/Linux"):
        return value.replace("Debian GNU/Linux", "Debian").split(" (", 1)[0]
    return value


def _network_summary(tags: list[str]) -> str:
    return " · ".join(_humanize_network_tag(tag).split(" (", 1)[0] for tag in tags)


def _technical_pairs(compute: dict) -> list[tuple[str, str]]:
    return [
        ("Proyecto", compute["project_id"]),
        ("Instancia", compute["instance_name"]),
        ("ID de instancia", compute["instance_id"]),
        ("IP privada del nodo", compute["private_ip"]),
        ("IP privada de Cloud SQL", DB_HOST),
        ("Bucket", f"gs://{BUCKET_NAME}"),
        ("Imagen del sistema", compute["image"]),
        ("Etiquetas de red", ", ".join(compute["network_tags"])),
        ("Identificador del entorno", _humanize_instance_id(compute["instance_id"])),
        ("Atributos", " · ".join(f"{key}={value}" for key, value in compute["instance_labels_attr"].items())),
    ]


def _pen(amount: float) -> str:
    return f"S/ {amount:,.2f}"


def _stock_title(stock: int) -> str:
    return "Disponible" if stock > 10 else "Stock limitado" if stock else "Agotado"


def _stepper(scope: str, name: str, stock: int) -> str:
    safe_name = html.escape(name, quote=True)
    disabled = " disabled" if stock == 0 else ""
    return f'''<div class="stepper" role="group" aria-label="Cantidad de {safe_name}">
      <button type="button" data-step="-1" aria-label="Disminuir cantidad"{disabled}>−</button>
      <input type="number" inputmode="numeric" aria-label="Cantidad de {safe_name}" min="1"
        max="{max(1, stock)}" step="1" value="1"{disabled}>
      <button type="button" data-step="1" aria-label="Aumentar cantidad"{disabled}>+</button>
    </div>
    <button type="button" class="button primary add-product" data-add="{scope}"{disabled}>
      {"Agregar al cotizador" if scope == "featured" else "Agregar"}
    </button>'''


def _render_product(item: dict, featured: bool = False, hidden: bool = False) -> str:
    """Provide the SSR component and the same markup for catalog refreshes."""
    sku, name, category, brand, warranty = (
        html.escape(item[key], quote=True) for key in ("id", "name", "category", "brand", "warranty")
    )
    stock = item["stock"]
    status = _stock_title(stock)
    chips = "".join(f'<span class="chip">{html.escape(label)}</span>' for label in item["labels"])
    meta = f"{category} · {brand}" + (f" · {warranty}" if featured else "")
    scope = "featured" if featured else "catalog"
    stock_class = "ok" if stock > 10 else "warn" if stock else "neutral"
    stock_text = (
        f'{stock:,} {"unidad disponible" if stock == 1 else "unidades disponibles"}'
        if stock else "Agotado"
    )
    stage_badge = "" if featured else _status_badge(stock_class, status)
    stage = f'''<div class="product-stage">
      <span class="sku">{'SKU ' if featured else ''}{sku}</span>{stage_badge}
      <div class="product-visual">{_render_product_svg(item["id"])}</div>
    </div>'''
    body = f'''<p class="eyebrow product-meta">{meta}</p>
      <h3 class="product-title">{name}</h3>'''
    if featured:
        body += f'''{_status_badge(stock_class, stock_text)}
          <div class="chips">{chips}</div>
          {_plain_grid(item["specs"], "spec-grid")}
          <div class="featured-purchase">
            <div><span class="product-price">{_pen(item["price_pen"])}</span>
              <small>Precio referencial · IGV 18 %</small></div>
            <div class="purchase-controls">{_stepper(scope, item["name"], stock)}</div>
          </div>'''
    else:
        summary = item["specs"][0][1] if item["specs"] else ""
        body += f'''<p class="product-summary">{html.escape(summary)}</p>
          <div class="chips">{chips}</div>
          <div class="card-purchase">
            <div class="card-price"><span class="product-price">{_pen(item["price_pen"])}</span>
              <span class="product-stock">{stock:,} uds</span></div>
            <div class="purchase-controls">{_stepper(scope, item["name"], stock)}</div>
            <a class="text-link product-detail" href="#destacado" data-detail>Ver ficha {_icon("arrow")}</a>
          </div>'''
    css = "featured-card" if featured else "product-card"
    visibility = " hidden" if hidden else ""
    return f'''<article class="{css}" data-product="{sku}"{visibility}>
      {stage}<div class="product-info">{body}</div>
    </article>'''


def _selector_name(item: dict) -> str:
    default = _DEFAULT_BY_ID.get(item["id"], {})
    if item["name"] == default.get("name") and item["specs"] == default.get("specs"):
        return SELECTOR_NAMES.get(item["id"], item["name"])
    return item["name"]


def _pill(label: str, key: str, value: str, selected: bool = False) -> str:
    return (
        f'<button class="pill" type="button" data-{key}="{html.escape(value, quote=True)}"'
        f' aria-pressed="{str(selected).lower()}">{html.escape(label)}</button>'
    )


def _arch_node(
    x: int, y: int, width: int, icon: str, title: str, sub: str,
    zone: str = "", active: bool = False,
) -> str:
    zone_attr = f' data-arch-zone="{html.escape(zone, quote=True)}"' if zone else ""
    if active:
        zone_attr += ' data-active="true"'
    return f'''<g class="arch-node" transform="translate({x} {y})"{zone_attr}>
      <rect class="arch-box" width="{width}" height="64" rx="12"/>
      <g class="arch-icon" transform="translate(13 13)">{_icon(icon)}</g>
      <text class="arch-title" x="38" y="26">{html.escape(title)}</text>
      <text class="arch-sub" x="38" y="47">{html.escape(sub)}</text>
      {'<circle class="arch-dot" cx="23" cy="47" r="3.5"/>' if zone else ''}
    </g>'''


def _render_architecture_svg(compute: dict, status: dict) -> str:
    cloud = status["cloud"]
    active = compute["zone"] if cloud else "local"
    zones = CLOUD_ZONES if cloud else ("local",)
    if cloud and active not in zones:
        zones = (*zones, active)
    files = status["file_count"]
    storage = f"Cloud Storage · {files:,}" if files is not None else "Cloud Storage"
    host = BALANCER_IP if cloud else "127.0.0.1"
    title = "Balanceador global" if cloud else "Servicio local"
    def zone_node(x: int, y: int, width: int, zone: str) -> str:
        on = zone == active
        if zone == "local":
            label, detail = "Entorno local", "127.0.0.1"
        else:
            label = f"{_zone_label(zone)} · {'Activa' if on else 'En espera'}"
            detail = f"nodo {status['node']}" if on else zone
        return _arch_node(x, y, width, "server", label, detail, zone, on)

    layouts = []
    for mobile in (False, True):
        paths, nodes = [], []
        width, height = (340, 362 if len(zones) <= 3 else 438) if mobile else (936, 252 if len(zones) <= 3 else 330)
        if mobile:
            nodes.extend([
                _arch_node(6, 8, 148, "browser", "Visitante", "Navegador web"),
                _arch_node(164, 8, 170, "network", title, host),
                _arch_node(6, height - 70, 151, "database", "Base de datos", "MySQL 8.0 privada" if cloud else "Catálogo local"),
                _arch_node(169, height - 70, 165, "folder", "Archivos", storage if cloud else "Sin verificación"),
            ])
            paths.append(("M154 40H164", ""))
            for index, zone in enumerate(zones):
                y = (height - 64) // 2 if len(zones) == 1 else 88 + 68 * index
                mid = y + 32
                nodes.append(zone_node(77, y, 186, zone))
                paths.append((f"M295 72 V{mid-16} Q295 {mid} 279 {mid}H263", zone))
                paths.append((f"M77 {mid}H52Q35 {mid} 35 {mid+16}V{height-87}Q35 {height-78} 45 {height-78}H81V{height-70}", zone))
                paths.append((f"M77 {mid}H52Q35 {mid} 35 {mid+16}V{height-87}Q35 {height-78} 45 {height-78}H254V{height-70}", zone))
        else:
            center = height // 2
            nodes.extend([
                _arch_node(14, center - 32, 160, "browser", "Visitante", "Navegador web"),
                _arch_node(226, center - 32, 195, "network", title, host),
                _arch_node(726, center - 74, 196, "database", "Base de datos", "MySQL 8.0 privada" if cloud else "Catálogo local"),
                _arch_node(726, center + 10, 196, "folder", "Archivos", storage if cloud else "Sin verificación"),
            ])
            paths.append((f"M174 {center}H226", ""))
            for index, zone in enumerate(zones):
                y = center - 32 if len(zones) == 1 else 12 + index * 82
                mid = y + 32
                nodes.append(zone_node(476, y, 195, zone))
                paths.append((f"M421 {center} C448 {center} 444 {mid} 476 {mid}", zone))
                paths += [(f"M671 {mid} C698 {mid} 699 {end} 726 {end}", zone)
                          for end in (center - 42, center + 42)]
        marker = "sm" if mobile else "lg"
        # Paint active paths after quiet paths so shared segments stay highlighted.
        paths.sort(key=lambda path: path[1] in ("", active))
        lines = []
        for path, zone in paths:
            on = zone in ("", active)
            zone_attr = f' data-arch-path="{html.escape(zone, quote=True)}"' if zone else ""
            lines.append(
                f'<path class="arch-path{" is-active" if on else ""}"{zone_attr} d="{path}"'
                f' marker-end="url(#arch-{"active" if on else "idle"}-{marker})"/>'
            )
        layouts.append(f'''<svg class="arch-{marker}" aria-hidden="true" viewBox="0 0 {width} {height}" width="100%" height="100%">
          <defs>
            <marker id="arch-active-{marker}" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="5" markerHeight="5" orient="auto">
              <path d="m0 0 8 4-8 4z" fill="var(--accent-ink)"/>
            </marker>
            <marker id="arch-idle-{marker}" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="5" markerHeight="5" orient="auto">
              <path d="m0 0 8 4-8 4z" fill="var(--diagram-idle)"/>
            </marker>
          </defs>
          {"".join(lines)}{"".join(nodes)}
        </svg>''')
    return f'''<svg id="arch-route-svg" role="img" aria-label="Diagrama de arquitectura"
      data-zones="{len(zones)}" aria-describedby="arch-route-summary">{"".join(layouts)}</svg>'''


def _route_summary(compute: dict, status: dict) -> str:
    if not status["cloud"]:
        return "Ruta activa: Visitante → Servicio local → Catálogo de respaldo."
    return (
        f"Ruta activa: Visitante → Balanceador global ({BALANCER_IP}) → "
        f"{status['zone']} (nodo {status['node']}) → MySQL 8.0 privado + Cloud Storage."
    )


def _safe_json(payload) -> str:
    return json.dumps(payload, ensure_ascii=False).translate(
        str.maketrans({"&": r"\u0026", "<": r"\u003c", ">": r"\u003e"})
    )


def render_html(
    catalog: list[dict],
    db_status: str,
    gcs_status: str,
    compute_meta: dict | None = None,
) -> str:
    items = _normalize_catalog(catalog)
    compute = compute_meta or get_compute_metadata()
    cloud = _cloud_view(compute, db_status, gcs_status)
    online = cloud["cloud"]
    status_text = {"ok": "Operativo", "warn": "Revisión pendiente", "neutral": "Entorno local"}
    region_label = "Google Cloud · EE. UU. Central" if online else "Desarrollo local"
    campaign = "Campaña Cyber Days · En línea en Google Cloud" if online else "Campaña Cyber Days · Catálogo local"
    campaign_copy = (
        "Catálogo oficial Cyber Days con precios en soles (PEN), inventario verificado en base de datos "
        "privada y alta disponibilidad multizona."
        if online and cloud["db_state"] == "ok" else
        "Catálogo oficial Cyber Days con precios en soles (PEN). Se muestran el inventario y los precios del catálogo de respaldo."
    )
    current_node = (
        f"Atendido por servidor {cloud['node']} · {cloud['zone']} (EE. UU. Central)"
        if online else "Atendido por el servidor local"
    )
    model = {
        "items": items, "compute": compute, "status": cloud, "bucket": BUCKET_NAME,
        "dbHost": DB_HOST, "balanceIp": BALANCER_IP, "region": CLOUD_REGION, "zones": CLOUD_ZONES,
        "selectorNames": {item["id"]: _selector_name(item) for item in items},
    }
    categories = dict.fromkeys(item["category"] for item in items)
    filters = _pill("Todos", "category", "", True) + "".join(_pill(cat, "category", cat) for cat in categories)
    selectors = "".join(
        _pill(_selector_name(item), "select", item["id"], index == 0)
        for index, item in enumerate(items)
    )
    cards = "".join(_render_product(item) for item in items)
    featured = "".join(
        _render_product(item, featured=True, hidden=index != 0) for index, item in enumerate(items)
    )
    shown_empty = "" if items else " hidden"
    hidden_empty = " hidden" if items else ""
    stock_sum = sum(item["stock"] for item in items)
    min_price = _pen(min(item["price_pen"] for item in items)) if items else "Sin precio"
    node_copy = f"Réplica {cloud['node']} · {cloud['zone']}" if online else "Entorno de desarrollo"
    server_details = _plain_grid([
        ("Tipo de instancia", _humanize_machine_type(compute["machine_type"]).removeprefix("Compute Engine ")),
        ("Procesador", _humanize_cpu_platform(compute["cpu_platform"])),
        ("Sistema", _os_summary(compute["image"])),
        ("Exposición pública", _humanize_external_ip(compute["external_ip_status"])),
        ("Red y firewall", _network_summary(compute["network_tags"]) if online else "Entorno local"),
        ("Región", CLOUD_REGION if online else "Local"),
    ], "detail-grid", "server-details")
    finops = _plain_grid(
        [_humanize_finops_pair(k, value) for k, value in compute["instance_labels_attr"].items()],
        "detail-grid", "meta-finops-labels",
    )
    technical = _plain_grid(_technical_pairs(compute), "detail-grid technical-grid", "technical-details")
    product_shell = {"id": "", "name": "", "brand": "", "category": "", "warranty": "", "stock": 0,
                     "price_pen": 0, "specs": [], "labels": []}
    visuals = "".join(
        f'<template data-art="{sku}">{_render_product_svg(sku)}</template>' for sku in _DEFAULT_BY_ID
    )
    meters = "".join(
        f'''<div class="zone-meter" data-meter="{key}" hidden>
          <div><span>{label}</span><span class="meter-count">0</span></div>
          <div class="zone-meter-track" aria-hidden="true"><span></span></div>
        </div>'''
        for key, label in [
            *((zone, _zone_label(zone)) for zone in CLOUD_ZONES),
            ("local", "Local"), ("other", "Otra zona"),
        ]
    )

    # Navigation anchors and cloud action IDs are stable for demos and automation.
    return f'''<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cyber Days · AndesRetail S.A.</title>
  <link rel="icon" href="data:,">
  <script>{THEME_BOOT}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500&amp;family=Newsreader:opsz,wght@6..72,500;6..72,600&amp;family=Plus+Jakarta+Sans:wght@400;500;600;700&amp;display=swap">
  <style>{STOREFRONT_CSS}</style>
</head>
<body id="top">
  <a class="skip-link" href="#contenido">Saltar al contenido</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="#top" aria-label="AndesRetail S.A., inicio">
        {_icon("brand")} <span>AndesRetail</span><small>S.A.</small>
      </a>
      <nav class="header-nav" aria-label="Principal">
        <a href="#destacado" aria-current="location">Destacado</a>
        <a href="#catalogo">Catálogo</a>
        <a href="#estado-cloud">Estado Cloud</a>
      </nav>
      <div class="header-actions">
        <button type="button" class="button theme-toggle" id="theme-toggle">
          {_icon("moon", "moon")}<span class="moon-label">Modo oscuro</span>
          {_icon("sun", "sun")}<span class="sun-label">Modo claro</span>
        </button>
        <a class="nav-quote" href="#cotizador" id="nav-quote-link">{_icon("bag")}
          <span>Cotizador</span><span class="nav-count" id="nav-cart-count">0</span>
        </a>
      </div>
    </div>
  </header>

  <main class="wrap" id="contenido">
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-main">
        <p class="campaign-pill" data-level="{'ok' if online else 'neutral'}"><i></i>{campaign}</p>
        <h1 id="hero-title">Tecnología seleccionada para <em>AndesRetail.</em></h1>
        <p class="hero-description" id="hero-description">{campaign_copy}</p>
        <div class="hero-actions">
          <a class="button primary" href="#catalogo">Explorar catálogo {_icon("arrow")}</a>
          <a class="button secondary" href="#consola-mig">Abrir consola en vivo</a>
        </div>
        <div class="current-node" data-level="{'ok' if online else 'neutral'}">
          <i></i><div><strong id="active-node">{html.escape(current_node)}</strong>
            <p id="probe-message" role="status"></p></div>
        </div>
        <dl class="hero-metrics">
          <div><dt>Productos</dt><dd><strong id="metric-products">{len(items):,}</strong><small>En catálogo</small></dd></div>
          <div><dt>Disponibles</dt><dd><strong id="metric-stock">{stock_sum:,}</strong><small>Unidades</small></dd></div>
          <div><dt>Precio desde</dt><dd><strong id="metric-price">{min_price}</strong><small>Soles (PEN)</small></dd></div>
          <div><dt>Respaldo</dt><dd><strong>{f'{len(CLOUD_ZONES)} zonas' if online else 'Local'}</strong>
            <small>{"EE. UU. Central" if online else "Catálogo de respaldo"}</small></dd></div>
        </dl>
        <ul class="assurances">
          <li>{_icon("receipt")} IGV 18 % desglosado</li>
          <li>{_icon("shield")} Garantía oficial</li>
          <li>{_icon("print")} Proforma imprimible</li>
        </ul>
      </div>

      <aside class="service-card" id="estado-cloud" aria-labelledby="service-title">
        <div class="service-head">
          <div class="service-head-top">
            {_status_badge(cloud["status_state"], status_text[cloud["status_state"]], "cloud-status")}
            <button type="button" class="button verify-button" id="probe-mig-btn">Verificar {_icon("arrow")}</button>
          </div>
          <h2 id="service-title">Infraestructura en vivo</h2>
          <p>{region_label}</p>
        </div>
        <ul class="service-list">
          {_service_row("server", "Servidor web", node_copy, "ok" if online else "neutral", "node")}
          {_service_row("database", "Base de datos privada", cloud["db_copy"], cloud["db_state"], "db")}
          {_service_row("folder", "Almacenamiento", cloud["storage_copy"], cloud["storage_state"], "storage")}
        </ul>
        <details class="service-drawer" id="compute-metadata-drawer">
          <summary>Ficha del servidor y FinOps {_icon("chevron")}</summary>
          <div class="drawer-content">{server_details}
            <h3>Gestión FinOps</h3>{finops}
          </div>
        </details>
        <details class="service-drawer tech-ids">
          <summary>Ver identificadores técnicos {_icon("chevron")}</summary>
          <div class="drawer-content">{technical}</div>
        </details>
      </aside>
    </section>

    <section class="showcase" id="destacado" aria-labelledby="showcase-heading">
      <div class="section-head">
        <h2 id="showcase-heading" tabindex="-1">Vitrina destacada</h2>
        <div id="featured-select" class="pill-group" role="group" aria-label="Seleccionar producto destacado">{selectors}</div>
      </div>
      <div id="featured-products">{featured}</div>
      <p id="featured-empty"{hidden_empty}>El catálogo está vacío.</p>
    </section>

    <section class="catalog-layout" id="catalogo" aria-labelledby="catalog-heading">
      <div class="catalog-main">
        <div class="section-head">
          <h2 id="catalog-heading">Catálogo Cyber Days</h2>
          <span id="catalog-count" role="status">{len(items)} {"producto" if len(items) == 1 else "productos"}</span>
        </div>
        <div class="catalog-tools">
          <div class="search-box" role="search">
            {_icon("search")}
            <label class="sr-only" for="catalog-search">Buscar en el catálogo</label>
            <input id="catalog-search" type="search"
              placeholder="Buscar por producto, marca, código o característica…" autocomplete="off">
          </div>
          <div class="catalog-controls">
            <div class="pill-group" id="category-filters" role="group" aria-label="Filtrar por categoría">{filters}</div>
            <div class="view-toggle" role="group" aria-label="Vista del catálogo">
              <button type="button" aria-pressed="true" data-view="grid" aria-label="Cuadrícula" title="Cuadrícula">{_icon("grid")}</button>
              <button type="button" aria-pressed="false" data-view="list" aria-label="Lista" title="Lista">{_icon("list")}</button>
            </div>
          </div>
        </div>
        <div class="product-grid" id="catalog-products"{shown_empty}>{cards}</div>
        <div class="empty-catalog" id="catalog-empty"{hidden_empty}>
          <p>Sin productos para esta búsqueda.</p>
          <button type="button" class="button secondary" id="reset-filters-btn">Restablecer filtros</button>
        </div>
      </div>

      <aside class="quote-card" id="cotizador" tabindex="-1" aria-labelledby="cotizador-heading">
        <div class="print-proforma-header">
          <h2>AndesRetail S.A.</h2>
          <p>Proforma comercial · Cyber Days</p>
          <p id="print-proforma-meta"></p>
        </div>
        <div class="quote-head">
          <div><p class="eyebrow">Proforma</p><h2 id="cotizador-heading">Cotizador rápido</h2></div>
          <button type="button" class="button quiet" id="clear-quote-btn" hidden>Vaciar</button>
        </div>
        <div class="quote-empty" id="quote-empty">
          <span class="service-icon">{_icon("bag")}</span>
          <p>Agrega productos del catálogo para calcular tu proforma con IGV.</p>
        </div>
        <ul class="quote-list" id="quote-list" hidden></ul>
        <div class="quote-fields">
          <label for="quote-client">Cliente o empresa <small>(opcional)</small></label>
          <input id="quote-client" type="text" maxlength="100" autocomplete="organization">
          <label for="quote-ruc">RUC <small>(opcional)</small></label>
          <input id="quote-ruc" type="text" maxlength="11" inputmode="numeric" pattern="[0-9]{{11}}"
            placeholder="11 dígitos" aria-describedby="ruc-error">
          <p id="ruc-error" hidden>Ingresa 11 dígitos o deja el campo vacío.</p>
        </div>
        <dl class="quote-totals">
          <div><dt>Subtotal</dt><dd id="quote-subtotal">S/ 0.00</dd></div>
          <div><dt>IGV (18 %)</dt><dd id="quote-igv">S/ 0.00</dd></div>
          <div class="total"><dt>Total estimado</dt><dd id="quote-total">S/ 0.00</dd></div>
        </dl>
        <div class="quote-actions">
          <button type="button" class="button dark-button" id="print-quote-btn" disabled>{_icon("print")} Imprimir proforma</button>
          <button type="button" class="button secondary" id="copy-quote-btn" disabled>Copiar resumen</button>
        </div>
      </aside>
    </section>

    <section class="ops-console" id="consola-mig" aria-labelledby="console-heading">
      <div class="console-head">
        <h2 id="console-heading">Consola de tráfico multizona y elasticidad</h2>
        <p>Comprueba el balanceo regional y la respuesta de cómputo en tiempo real sobre Google Cloud.</p>
        <div class="console-actions">
          <button class="button secondary" type="button" id="console-probe-btn">Probar nodo activo</button>
          <button class="button primary" type="button" id="burst-mig-btn">Simular 6 visitas simultáneas</button>
          <button class="button secondary" type="button" id="stress-test-btn">Probar carga de procesador</button>
        </div>
        <p id="console-message" role="status"></p>
      </div>
      <figure class="architecture">
        <h3>Arquitectura en vivo</h3>
        {_render_architecture_svg(compute, cloud)}
        <figcaption id="arch-route-summary" aria-live="polite">{html.escape(_route_summary(compute, cloud))}</figcaption>
      </figure>
      <div class="telemetry-grid">
        <article class="telemetry-card">
          <header><h3>Distribución de tráfico por zona</h3><span class="reading" id="burst-badge" role="status">Sin mediciones</span></header>
          <p class="telemetry-empty" id="burst-empty">Simula seis visitas para medir la distribución regional y la latencia.</p>
          <div id="burst-results" hidden>
            <dl class="telemetry-kpis">
              <div><dt>Consultas</dt><dd id="burst-ok-count"></dd></div>
              <div><dt>Servidores</dt><dd id="burst-instances"></dd><dd class="kpi-note" id="burst-nodes"></dd></div>
              <div><dt>Latencia</dt><dd id="burst-latency"></dd><dd class="kpi-note" id="burst-average"></dd></div>
            </dl>
            <div id="zone-meters">{meters}</div>
            <ol class="burst-log" id="burst-log" aria-label="Respuestas de las seis visitas"></ol>
          </div>
          <p class="error-text" id="burst-error" role="alert"></p>
        </article>
        <article class="telemetry-card">
          <header><h3>Prueba de carga de procesador</h3><span class="reading" id="stress-badge" role="status">En espera</span></header>
          <p class="telemetry-empty" id="stress-empty">Ejecuta la prueba para medir cuánto tarda el servidor en completar 8,000 iteraciones.</p>
          <div id="stress-results" hidden>
            <dl class="stress-grid">
              <div><dt>Servidor</dt><dd id="stress-res-instance"></dd></div>
              <div><dt>Zona</dt><dd id="stress-res-zone"></dd></div>
              <div><dt>Iteraciones</dt><dd id="stress-res-iterations"></dd></div>
              <div><dt>Tiempo medido</dt><dd id="stress-res-elapsed"></dd></div>
            </dl>
            <progress class="stress-progress" value="1" max="1" aria-label="Prueba completada"></progress>
            <details class="tech-json">
              <summary>Ver respuesta técnica (JSON) {_icon("chevron")}</summary>
              <pre id="stress-json-raw" tabindex="0" aria-label="Respuesta técnica de la prueba"></pre>
            </details>
          </div>
          <p class="error-text" id="stress-error" role="alert"></p>
        </article>
      </div>
    </section>
  </main>
  <footer class="site-footer">
    <div class="wrap footer-inner">
      <div><strong>AndesRetail S.A.</strong><p>Arquitectura en Google Cloud Platform · UTP Servicios Cloud (Grupo 3)</p></div>
      <nav aria-label="Acceso técnico"><strong>Acceso técnico</strong>
        <div><a href="/api/catalog">Catálogo JSON</a><a href="/api/metadata">Metadata JSON</a><a href="/health">Estado del servicio</a></div>
      </nav>
    </div>
  </footer>
  <div class="toast" id="quote-feedback" role="status" aria-live="polite" aria-atomic="true"></div>
  <template id="card-template">{_render_product(product_shell)}</template>
  <template id="featured-template">{_render_product(product_shell, featured=True)}</template>
  {visuals}
  <script id="page-data" type="application/json">{_safe_json(model)}</script>
  <script>{STOREFRONT_JS}</script>
</body>
</html>'''


THEME_BOOT = """
let initialTheme;
try {
  initialTheme = localStorage.getItem("andesretail-theme");
} catch {}
document.documentElement.dataset.theme = initialTheme === "light" || initialTheme === "dark"
  ? initialTheme : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
"""

STOREFRONT_CSS = """
:root {
  color-scheme: light;
  --canvas: #f5f3ee;
  --paper: #fff;
  --soft: #efeDE6;
  --stage: #efebe2;
  --diagram: #f8f7f3;
  --ink: #181714;
  --muted: #57534b;
  --label: #645d52;
  --line: rgba(24,23,20,.09);
  --control: #81766a;
  --accent: #9e3413;
  --accent-hover: #7d270d;
  --accent-ink: #963412;
  --accent-wash: #f6e4d9;
  --accent-on: #fff;
  --focus: #963412;
  --green: #23613e;
  --green-bg: #e8f1e7;
  --warn: #87431c;
  --warn-bg: #f7eadb;
  --night: #1d1b18;
  --night-text: #f7f5f0;
  --night-muted: #d2c9bc;
  --night-focus: #ffb395;
  --diagram-idle: #80786c;
  --shadow: 0 1px 2px rgba(24,23,20,.04), 0 6px 20px rgba(24,23,20,.03);
  --font: "Plus Jakarta Sans", system-ui, sans-serif;
  --serif: Newsreader, Georgia, serif;
  --mono: "JetBrains Mono", ui-monospace, monospace;
  --anchor: 86px;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --canvas: #141311;
  --paper: #1e1c19;
  --soft: #2b2722;
  --stage: #25211c;
  --diagram: #181613;
  --ink: #f2efe8;
  --muted: #d0c8ba;
  --label: #beb4a6;
  --line: rgba(242,239,232,.10);
  --control: #8e8375;
  --accent: #efa282;
  --accent-hover: #ffc0a6;
  --accent-ink: #ffaf8e;
  --accent-wash: #482a20;
  --accent-on: #251712;
  --focus: #ffaf8e;
  --green: #aaddae;
  --green-bg: #25382b;
  --warn: #ffbc90;
  --warn-bg: #462d21;
  --night: #29241f;
  --diagram-idle: #918879;
  --shadow: 0 1px 2px rgba(0,0,0,.16), 0 6px 20px rgba(0,0,0,.10);
}
*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; scroll-padding-top: var(--anchor); }
body {
  margin: 0;
  background: var(--canvas);
  color: var(--ink);
  font: 400 .92rem/1.55 var(--font);
  font-variant-numeric: tabular-nums;
}
:where(h1,h2,h3,p,figure,dl,dd,ul,ol) { margin: 0; }
:where(h1,h2,h3,p,dd,li) { overflow-wrap: anywhere; }
:where(h1,h2) { font-family: var(--serif); font-weight: 500; line-height: 1.04; letter-spacing: -.025em; }
h2 { font-size: clamp(1.9rem, 3.1vw, 2.65rem); }
:where(ul,ol) { padding: 0; list-style: none; }
a { color: inherit; text-decoration: none; }
button, input { font: inherit; color: inherit; }
button, summary { cursor: pointer; }
button:disabled, input:disabled { color: var(--label); background: var(--soft); cursor: default; }
button:disabled { border-color: transparent; }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 3px; }
[hidden] { display: none !important; }
.icon { width: 18px; height: 18px; display: inline-block; flex: none; vertical-align: middle; }
.sr-only, .skip-link:not(:focus) {
  position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
  overflow: hidden; clip-path: inset(50%); white-space: nowrap;
}
.skip-link { position: fixed; top: 10px; left: 10px; z-index: 10; padding: 12px; border-radius: 8px; background: var(--paper); }
.wrap { width: min(100% - 88px, 1220px); margin-inline: auto; }
.site-header { position: sticky; z-index: 5; top: 0; background: var(--canvas); border-bottom: 1px solid var(--line); }
.header-inner { height: 67px; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 18px; }
.brand, .header-actions, .header-nav, .nav-quote {
  display: flex; align-items: center; min-width: 0;
}
.brand { justify-self: start; gap: 8px; min-height: 44px; line-height: 1; }
.brand .icon { width: 24px; height: 24px; color: var(--accent-ink); stroke-width: 1.9; }
.brand span { font: 600 1.65rem/1 var(--serif); letter-spacing: -.045em; padding-top: 3px; }
.brand small { color: var(--label); font-size: .68rem; margin-left: 1px; }
.header-nav { gap: clamp(18px, 3vw, 38px); }
.header-nav a {
  min-height: 44px; display: inline-flex; align-items: center; color: var(--muted);
  font-size: .84rem; font-weight: 650; white-space: nowrap; position: relative;
}
.header-nav a:hover, .header-nav [aria-current] { color: var(--accent-ink); }
.header-nav [aria-current]::after {
  content: ""; position: absolute; inset: auto 0 3px; height: 2px; border-radius: 999px; background: var(--accent-ink);
}
.header-actions { justify-self: end; gap: 10px; }
.nav-quote {
  min-height: 42px; gap: 8px; padding: 4px 6px 4px 12px; border: 1px solid var(--control);
  border-radius: 999px; font-size: .82rem; font-weight: 700; white-space: nowrap;
}
.nav-quote:hover { background: var(--soft); }
.nav-quote .icon { width: 16px; height: 16px; color: var(--accent-ink); }
.nav-count {
  display: grid; place-items: center; min-width: 26px; height: 26px; padding: 0 4px;
  border-radius: 999px; color: var(--accent-on); background: var(--accent); font-size: .75rem;
}
.button {
  min-height: 44px; display: inline-flex; justify-content: center; align-items: center; gap: 8px;
  border: 1px solid transparent; border-radius: 8px; background: transparent; padding: 7px 14px;
  font-size: .84rem; font-weight: 700; line-height: 1.3; text-align: center;
  transition: background-color 180ms ease-out, color 180ms ease-out, border-color 180ms ease-out;
}
.primary, .dark-button {
  color: var(--accent-on); background: var(--accent); border-color: var(--accent);
}
.primary:not(:disabled):hover { background: var(--accent-hover); border-color: var(--accent-hover); }
.secondary { background: var(--soft); border-color: var(--control); }
.secondary:not(:disabled):hover { border-color: var(--accent-ink); color: var(--accent-ink); }
.dark-button { background: var(--ink); color: var(--paper); border-color: var(--ink); }
.dark-button:not(:disabled):hover { background: var(--accent); color: var(--accent-on); }
.quiet, .theme-toggle { color: var(--muted); }
.quiet:hover, .theme-toggle:hover { color: var(--ink); background: var(--soft); }
.theme-toggle { padding-inline: 8px; white-space: nowrap; }
.theme-toggle .sun, .theme-toggle .sun-label,
[data-theme="dark"] .theme-toggle .moon, [data-theme="dark"] .theme-toggle .moon-label { display: none; }
[data-theme="dark"] .theme-toggle .sun, [data-theme="dark"] .theme-toggle .sun-label { display: inline-block; }

.hero {
  display: grid; grid-template-columns: minmax(0,1.2fr) minmax(0,.95fr);
  align-items: stretch; gap: clamp(32px, 5vw, 78px); padding: 45px 0 48px;
}
.hero-main { align-self: center; }
.hero:has(details[open]) .hero-main, .service-card { align-self: start; }
.campaign-pill, .status-chip {
  display: inline-flex; align-items: center; width: fit-content; gap: 7px;
  border-radius: 999px; font-size: .75rem; line-height: 1.3; font-weight: 700;
}
.campaign-pill { padding: 8px 12px; background: var(--soft); }
[data-level] { --state-ink: var(--muted); --state-bg: var(--soft); }
[data-level="ok"] { --state-ink: var(--green); --state-bg: var(--green-bg); }
[data-level="warn"] { --state-ink: var(--warn); --state-bg: var(--warn-bg); }
:where(.campaign-pill, .status-chip, .current-node) i {
  border-radius: 50%; width: 7px; height: 7px; flex: 0 0 7px; background: var(--state-ink);
}
.hero h1 {
  margin: 22px 0 12px; max-width: 13ch;
  font-size: clamp(2.4rem, 4.2vw, 3.6rem); line-height: 1.04; letter-spacing: -.035em;
}
.hero h1 em { color: var(--accent-ink); font-style: normal; }
.hero-description { max-width: 52ch; color: var(--muted); font-size: 1rem; line-height: 1.62; }
.hero-actions { display: flex; flex-wrap: wrap; gap: 10px; margin: 22px 0 18px; }
.hero-actions .button, .console-actions .button { border-radius: 10px; }
.hero-actions .button { min-height: 46px; }
.current-node {
  display: flex; align-items: baseline; gap: 10px; padding: 11px 13px;
  max-width: 550px; background: var(--paper); border: 1px solid var(--line); border-radius: 10px;
}
.current-node strong { font-size: .81rem; }
.current-node p { color: var(--muted); font-size: .78rem; }
.current-node p:empty, #console-message:empty, .error-text:empty { display: none; }
.hero-metrics { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); margin: 19px 0 17px; }
.hero-metrics div { padding: 2px 9px 2px 14px; border-left: 1px solid var(--line); }
.hero-metrics div:first-child { border-left: 0; padding-left: 0; }
.hero-metrics dt, .hero-metrics small { color: var(--muted); font-size: .72rem; }
.hero-metrics strong { display: block; margin: 3px 0 0; font-size: clamp(1rem,1.48vw,1.26rem); line-height: 1.25; }
.assurances { display: flex; flex-wrap: wrap; gap: 9px 15px; font-size: .72rem; color: var(--muted); }
.assurances li { display: flex; align-items: center; gap: 5px; }
.assurances .icon { color: var(--accent-ink); width: 15px; height: 15px; }

.service-card, .featured-card, .quote-card, .ops-console {
  background: var(--paper); border: 1px solid var(--line); border-radius: 16px; box-shadow: var(--shadow);
}
.service-head {
  background: var(--night); color: var(--night-text); border-radius: 15px 15px 0 0;
  padding: 16px 22px 18px;
}
.service-head h2 { font-size: clamp(1.6rem,2.5vw,2.1rem); margin: 4px 0 3px; }
.service-head p { color: var(--night-muted); font-size: .82rem; }
.service-head-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.status-chip { color: var(--state-ink); background: var(--state-bg); padding: 5px 9px; }
.service-head .status-chip { --state-ink: #efe8db; --state-bg: #414036; }
.service-head [data-level="ok"] { --state-ink: #bfe9bf; --state-bg: #294236; }
.service-head [data-level="warn"] { --state-ink: #ffd0ab; --state-bg: #503527; }
.verify-button { align-self: start; color: var(--night-text); padding-inline: 8px; }
.verify-button:hover, .verify-button:disabled { color: var(--night-text); background: #443a32; }
.verify-button:focus-visible { outline-color: var(--night-focus); }
.verify-button .icon { width: 15px; height: 15px; }
.service-list, .service-drawer { margin-inline: 20px; }
.service-list li {
  display: grid; grid-template-columns: auto minmax(0,1fr) auto; align-items: center;
  gap: 11px; padding: 11px 0; border-bottom: 1px solid var(--line);
}
.service-icon { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%; background: var(--soft); color: var(--muted); }
.service-icon .icon { width: 17px; height: 17px; }
.service-list strong { display: block; font-size: .88rem; }
.service-list small { display: block; color: var(--muted); font-size: .76rem; }
.service-drawer + .service-drawer { border-top: 1px solid var(--line); }
summary {
  list-style: none; display: flex; align-items: center; justify-content: space-between;
  gap: 10px; min-height: 44px; color: var(--muted); font-size: .81rem; font-weight: 700;
}
summary::-webkit-details-marker { display: none; }
summary:hover { color: var(--accent-ink); }
details[open] > summary .icon { transform: rotate(180deg); }
.drawer-content { padding-bottom: 14px; }
.drawer-content h3 { font-size: .8rem; margin: 14px 0 5px; }
.detail-grid, .spec-grid, .stress-grid {
  display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 0 15px;
}
.detail-grid div, .spec-grid div, .stress-grid div { padding: 8px 0; border-bottom: 1px solid var(--line); min-width: 0; }
.detail-grid dt, .spec-grid dt, .stress-grid dt { font-size: .72rem; color: var(--label); }
.detail-grid dd, .spec-grid dd, .stress-grid dd { font-size: .8rem; font-weight: 650; margin-top: 2px; }
.technical-grid dd { font: 400 .71rem/1.5 var(--mono); }

.showcase { margin-bottom: 55px; }
.section-head {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
  gap: 14px; margin-bottom: 16px;
}
.pill-group { display: flex; flex-wrap: wrap; gap: 6px; }
.pill {
  min-height: 34px; border: 1px solid transparent; border-radius: 999px; background: var(--soft);
  color: var(--muted); padding: 3px 11px; font-size: .77rem; font-weight: 650; line-height: 1.4;
}
.pill:hover { color: var(--accent-ink); border-color: var(--control); }
.pill[aria-pressed="true"] { background: var(--accent-wash); color: var(--accent-ink); border-color: var(--accent-ink); }
.featured-card { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); }
.product-stage { position: relative; background: var(--stage); display: grid; place-items: center; min-width: 0; overflow: hidden; }
.featured-card .product-stage { border-radius: 15px 0 0 15px; min-height: 340px; }
.product-stage .sku { position: absolute; top: 14px; left: 15px; z-index: 1; }
.sku {
  padding: 3px 7px; border-radius: 6px; background: var(--paper); color: var(--muted);
  font: 500 .69rem/1.45 var(--mono); overflow-wrap: anywhere; max-width: calc(100% - 30px);
}
.product-visual { width: 100%; }
.product-art { display: block; width: 100%; height: auto; }
.art-shadow { fill: #4b4136; opacity: .14; }
.art-ring { fill: none; stroke: var(--ink); stroke-width: .7; opacity: .12; }
[data-theme="dark"] .art-shadow { fill: #000; opacity: .42; }
.featured-card .product-info { padding: clamp(22px,3.2vw,42px); }
.eyebrow { font-size: .71rem; font-weight: 700; color: var(--label); }
.product-meta { margin-bottom: 6px; }
.product-title { font: 600 1.41rem/1.12 var(--serif); letter-spacing: -.016em; }
.featured-card .product-title { font-size: clamp(1.9rem, 3.15vw, 2.8rem); margin-bottom: 10px; }
.chips { display: flex; align-items: flex-start; flex-wrap: wrap; gap: 5px; margin-top: 10px; }
.chip { background: var(--soft); color: var(--muted); border-radius: 999px; font-size: .68rem; font-weight: 650; padding: 3px 8px; overflow-wrap: anywhere; max-width: 100%; }
.spec-grid { margin-top: 13px; }
.featured-purchase {
  display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 14px; margin-top: 15px;
}
.product-price { display: block; font-size: 1.16rem; font-weight: 700; color: var(--ink); line-height: 1.25; }
.featured-purchase .product-price { font-size: clamp(1.35rem,2vw,1.75rem); }
.featured-purchase small { color: var(--muted); font-size: .72rem; }
.purchase-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.stepper {
  display: inline-grid; grid-template-columns: 30px 30px 30px; min-height: 44px; align-items: stretch;
  border: 1px solid var(--control); border-radius: 8px; color: var(--ink); background: var(--paper);
}
.stepper > :where(button,input,span) { display: grid; align-items: center; justify-content: center; min-width: 0; padding: 0; border: 0; background: transparent; text-align: center; }
.stepper button { border-radius: 7px; font-size: 1rem; }
.stepper button:hover:not(:disabled) { background: var(--soft); }
.stepper :focus-visible { outline-offset: -2px; }
.stepper input, .stepper span { width: 100%; font-size: .76rem; border-radius: 0; }
.stepper input { appearance: textfield; }
.stepper input::-webkit-inner-spin-button { appearance: none; margin: 0; }

.catalog-layout { display: grid; grid-template-columns: minmax(0,1fr) 340px; gap: 24px; align-items: start; margin-bottom: 58px; }
#catalog-count { color: var(--label); font-size: .8rem; }
.catalog-tools { margin-bottom: 15px; }
.search-box { position: relative; }
.search-box .icon { position: absolute; top: 13px; left: 13px; color: var(--muted); pointer-events: none; }
.search-box input, .quote-fields input {
  min-height: 44px; width: 100%; min-width: 0; border-radius: 8px; border: 1px solid var(--control);
  background: var(--paper); padding: 8px 12px; font-size: .83rem;
}
.search-box input { padding-left: 40px; }
input::placeholder { color: var(--label); opacity: 1; }
.catalog-controls { display: flex; align-items: start; justify-content: space-between; gap: 8px; margin-top: 11px; }
.view-toggle { display: flex; flex: 0 0 auto; gap: 2px; }
.view-toggle button {
  display: grid; place-items: center; width: 34px; height: 34px;
  border-radius: 8px; border: 1px solid transparent; background: transparent; color: var(--muted);
}
.view-toggle button:hover, .view-toggle button[aria-pressed="true"] { background: var(--soft); color: var(--ink); border-color: var(--control); }
.view-toggle button .icon { width: 16px; height: 16px; }
.product-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 20px; }
.product-card {
  display: flex; flex-direction: column; min-width: 0; border-radius: 14px;
  background: var(--paper); border: 1px solid var(--line); box-shadow: var(--shadow);
  transition: transform 180ms ease-out, border-color 180ms ease-out;
}
.product-card:hover { transform: translateY(-2px); border-color: var(--control); }
.product-card .product-stage { aspect-ratio: 1.9; border-radius: 13px 13px 0 0; }
.product-card .product-stage .status-chip { position: absolute; z-index: 1; top: 13px; right: 13px; }
.product-card .product-visual { width: min(88%,370px); margin-top: 4%; }
.product-card .product-info { padding: 16px; flex: 1; display: flex; flex-direction: column; min-width: 0; }
.product-summary { margin: 6px 0 0; color: var(--muted); font-size: .76rem; }
.card-purchase {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 10px;
  padding-top: 11px; margin-top: auto;
}
.product-card .chips { padding-bottom: 13px; border-bottom: 1px solid var(--line); margin-bottom: 0; }
.card-price { margin-right: auto; }
.product-stock { color: var(--muted); font-size: .73rem; }
.text-link {
  min-height: 32px; display: inline-flex; align-items: center; gap: 5px;
  color: var(--accent-ink); font-size: .77rem; font-weight: 700;
}
.text-link:hover { text-decoration: underline; text-underline-offset: 3px; }
.text-link .icon { width: 15px; height: 15px; }
.product-detail { flex-basis: 100%; }
.product-grid.is-list { grid-template-columns: minmax(0,1fr); }
.is-list .product-card { display: grid; grid-template-columns: minmax(180px,.65fr) minmax(0,1fr); }
.is-list .product-stage { aspect-ratio: auto; border-radius: 13px 0 0 13px; }
.empty-catalog { padding: 22px; border-radius: 12px; background: var(--paper); }
.empty-catalog p { margin-bottom: 10px; }

.quote-card {
  position: sticky; top: 88px; padding: 19px;
  max-height: calc(100dvh - 104px); overflow-y: auto;
}
.quote-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.quote-head h2 { font-size: 1.65rem; margin-top: 3px; }
.quote-empty {
  display: flex; align-items: center; gap: 10px; padding: 12px 10px; margin: 14px 0;
  border-radius: 10px; font-size: .8rem; color: var(--muted); background: var(--diagram);
}
.quote-empty .service-icon { flex: none; }
.quote-fields { display: grid; gap: 5px; margin-top: 14px; }
.quote-fields label { font-weight: 650; font-size: .78rem; }
.quote-fields label:not(:first-child) { margin-top: 5px; }
.quote-fields small { color: var(--label); font-size: .72rem; font-weight: 400; }
.quote-fields input[aria-invalid="true"] { border-color: var(--warn); }
#ruc-error, .error-text { font-size: .76rem; color: var(--warn); }
.quote-list { max-height: min(32vh, 260px); overflow: auto; margin-top: 12px; padding: 0 4px; }
.quote-item { padding: 8px 0; border-bottom: 1px solid var(--line); }
.quote-item-head, .quote-item-actions { display: flex; justify-content: space-between; align-items: start; gap: 7px; }
.quote-item-head strong { font-size: .77rem; }
.quote-item-head small { display: block; color: var(--muted); font-size: .7rem; }
.quote-item-head .line-total { flex: none; }
.quote-item-actions { align-items: center; margin-top: 5px; }
.quote-item-actions .stepper, .quote-item-actions .quiet { min-height: 34px; }
.quote-item-actions .quiet { font-size: 1.1rem; line-height: 1; }
.quote-totals { margin-top: 15px; padding: 12px 0; border-top: 1px solid var(--line); }
.quote-totals div { display: flex; justify-content: space-between; gap: 7px; margin-bottom: 5px; font-size: .83rem; }
.quote-totals .total { margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--line); font-weight: 700; font-size: 1rem; }
.quote-actions { display: grid; gap: 6px; }
.print-proforma-header { display: none; }
.toast {
  position: fixed; z-index: 8; right: 16px; bottom: 16px; max-width: min(380px,calc(100% - 32px));
  border: 1px solid var(--control); border-radius: 10px; background: var(--paper); color: var(--ink);
  padding: 12px 15px; box-shadow: var(--shadow); font-size: .83rem;
}
.toast:empty { clip-path: inset(50%); }
.toast[data-level="warn"] { border-color: var(--warn); color: var(--warn); }

.ops-console { padding: clamp(16px,3.2vw,34px); margin-bottom: 45px; }
.console-head > p { margin: 7px 0 14px; color: var(--muted); }
.console-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.console-actions [aria-disabled="true"], .verify-button[aria-disabled="true"] { cursor: progress; }
#console-message { padding: 7px 0 0; margin: 0; font-size: .82rem; }
.architecture { margin-top: 18px; padding: 14px; background: var(--diagram); border-radius: 12px; border: 1px solid var(--line); }
.architecture h3 { font-size: .86rem; font-weight: 700; }
#arch-route-svg { display: block; width: 100%; aspect-ratio: 936/252; margin-block: 4px; color: var(--muted); }
#arch-route-svg[data-zones="4"] { aspect-ratio: 936/330; }
.arch-sm { display: none; }
.arch-icon .icon { width: 19px; height: 19px; }
.arch-box { fill: var(--paper); stroke: var(--line); }
.arch-title { font: 700 13px var(--font); fill: var(--ink); }
.arch-sub { font: 500 11px var(--font); fill: var(--muted); }
.arch-path {
  fill: none; stroke: var(--diagram-idle); stroke-width: 1.2; stroke-dasharray: 3 4;
  transition: stroke 180ms ease-out;
}
.arch-path.is-active { stroke: var(--accent-ink); stroke-dasharray: none; stroke-width: 2.1; }
.arch-dot { fill: var(--green); display: none; }
[data-active="true"] .arch-box { fill: var(--accent-wash); stroke: var(--accent-ink); }
[data-active="true"] .arch-dot { display: block; }
.architecture figcaption { border-top: 1px solid var(--line); padding-top: 9px; font-size: .82rem; color: var(--muted); }
.telemetry-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 20px; margin-top: 20px; }
.telemetry-card { min-width: 0; min-height: 130px; padding: 15px; border: 1px solid var(--line); border-radius: 12px; }
.telemetry-card header { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 5px 12px; }
.telemetry-card h3 { font-size: .96rem; }
.reading { font-size: .75rem; color: var(--muted); }
.telemetry-empty { margin: 8px 0 0; font-size: .82rem; color: var(--muted); }
.telemetry-kpis { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 8px; margin: 12px 0; }
.telemetry-kpis div { border-left: 1px solid var(--line); padding-left: 9px; }
.telemetry-kpis div:first-child { border-left: 0; padding-left: 0; }
.telemetry-kpis dt, .kpi-note { font-size: .7rem; color: var(--label); }
.telemetry-kpis dd:not(.kpi-note) { font-size: .92rem; font-weight: 700; line-height: 1.4; }
.zone-meter { padding: 5px 0; }
.zone-meter > div:first-child { display: flex; justify-content: space-between; gap: 8px; margin-bottom: 3px; font-size: .74rem; }
.zone-meter-track { border-radius: 999px; background: var(--soft); height: 8px; overflow: hidden; }
.zone-meter-track span { display: block; width: 0; height: 100%; border-radius: inherit; background: var(--accent); transition: width 180ms ease-out; }
.burst-log {
  height: auto; max-height: 260px; overflow-y: auto; margin-top: 10px; padding: 4px 8px;
  background: var(--diagram); border-radius: 8px; font-size: .73rem;
}
.burst-log li { padding: 4px 0; }
.burst-log li + li { border-top: 1px solid var(--line); }
.stress-grid { margin: 10px 0 8px; }
.stress-progress { display: block; width: 100%; height: 8px; border: 0; border-radius: 999px; accent-color: var(--green); }
.tech-json { margin-top: 8px; }
.tech-json pre {
  margin: 0; padding: 10px; max-height: 260px; overflow-y: auto; border-radius: 8px;
  background: var(--diagram); color: var(--ink); white-space: pre-wrap; overflow-wrap: anywhere;
  font: 400 .72rem/1.55 var(--mono);
}

.site-footer { border-top: 1px solid var(--line); }
.footer-inner {
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 16px 28px;
  padding: 23px 0 28px; font-size: .79rem; color: var(--muted);
}
.footer-inner strong { display: block; color: var(--ink); }
.footer-inner > div strong { font: 600 1.2rem/1.2 var(--serif); }
.footer-inner nav div { display: flex; flex-wrap: wrap; gap: 5px 16px; }
.footer-inner a { display: inline-flex; min-height: 27px; align-items: center; }
.footer-inner a:hover { color: var(--accent-ink); text-decoration: underline; }

@media (max-width: 1050px) {
  .wrap { width: min(100% - 56px, 1220px); }
  .hero { gap: 25px; }
  .catalog-layout { grid-template-columns: minmax(0,1fr) 305px; gap: 20px; }
  .product-card .product-info { padding: 12px; }
}
@media (max-width: 860px) {
  .wrap { width: calc(100% - 40px); }
  .header-inner { gap: 12px; }
  .header-nav { gap: 14px; }
  .theme-toggle span { position: absolute; width: 1px; height: 1px; clip-path: inset(50%); overflow: hidden; }
  .catalog-layout { grid-template-columns: minmax(0,1fr); }
  .quote-card { position: static; max-height: none; overflow: visible; }
  .quote-list { max-height: none; }
  .hero { gap: 20px; padding-block: 31px 36px; }
  .hero-metrics { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 8px 0; }
  .hero-metrics div:nth-child(3) { border-left: 0; padding-left: 0; }
  .service-head { padding: 11px 14px 14px; }
  .service-list, .service-drawer { margin-inline: 13px; }
  .pill, .text-link { min-height: 44px; padding-inline: 13px; }
  .stepper { min-height: 46px; }
  .stepper button { min-height: 44px; }
}
@media (max-width: 650px) {
  :root { --anchor: 112px; }
  .wrap { width: calc(100% - 32px); }
  .header-inner { height: auto; min-height: 94px; gap: 0 8px; grid-template-columns: 1fr auto; padding-block: 5px 0; }
  .header-nav { grid-row: 2; grid-column: 1 / -1; justify-content: space-between; gap: 8px; border-top: 1px solid var(--line); }
  .header-nav a { min-height: 44px; }
  .brand span { font-size: 1.4rem; }
  .brand { gap: 4px; }
  .brand .icon { width: 21px; height: 21px; }
  .nav-quote { padding-left: 9px; gap: 5px; }
  .nav-quote .icon { display: none; }
  .header-actions { gap: 3px; }
  .hero { grid-template-columns: minmax(0,1fr); padding-block: 24px 34px; }
  .hero h1 { margin-top: 16px; }
  .hero-description { font-size: .93rem; }
  .hero-actions { margin-block: 16px; }
  .hero-metrics { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .service-head { padding-inline: 16px; }
  .service-list, .service-drawer { margin-inline: 16px; }
  .featured-card { grid-template-columns: minmax(0,1fr); }
  .featured-card .product-stage { border-radius: 15px 15px 0 0; min-height: 0; }
  .featured-card .product-info { padding: 17px; }
  .section-head { margin-bottom: 12px; }
  .showcase, .catalog-layout { margin-bottom: 36px; }
  .catalog-controls { flex-wrap: wrap; }
  .product-grid { grid-template-columns: minmax(0,1fr); gap: 14px; }
  .is-list .product-card { grid-template-columns: minmax(0,1fr); }
  .is-list .product-stage { display: none; }
  .product-card .product-info { padding: 15px; }
  .console-actions { display: grid; grid-template-columns: minmax(0,1fr); }
  .telemetry-grid { grid-template-columns: minmax(0,1fr); gap: 12px; }
  .architecture { padding: 9px; }
  .arch-lg { display: none; }
  .arch-sm { display: block; }
  #arch-route-svg { aspect-ratio: 340/362; }
  #arch-route-svg[data-zones="4"] { aspect-ratio: 340/438; }
  .quote-item-actions .stepper, .quote-item-actions .quiet { min-height: 44px; }
}
@media (max-width: 360px) {
  .brand small { display: none; }
  .wrap { width: calc(100% - 24px); }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; transition: none !important; }
  .product-card:hover { transform: none; }
}
@page { size: A4; margin: 18mm; }
@media print {
  :root { color-scheme: light; }
  body { background: #fff; color: #181714; font: 11pt/1.4 system-ui,sans-serif; }
  .site-header, .site-footer, .hero, .showcase, .catalog-main, .ops-console, .quote-head,
  .quote-actions, .quote-item-actions, .quote-fields, .quote-empty, .toast, .skip-link { display: none !important; }
  .wrap, .catalog-layout, .quote-card { display: block; width: 100%; position: static; margin: 0; padding: 0; background: #fff; border: 0; box-shadow: none; }
  .quote-card { max-height: none; overflow: visible; }
  .print-proforma-header { display: block; border-bottom: 1pt solid #181714; padding-bottom: 12pt; }
  .print-proforma-header h2 { font: 500 29pt/1.1 Georgia,serif; }
  .print-proforma-header p { margin-top: 5pt; }
  #print-proforma-meta { white-space: pre-line; }
  .quote-list { max-height: none; overflow: visible; padding: 0; }
  .quote-item { break-inside: avoid; padding: 8pt 0; border-bottom: .5pt solid #bbb; }
  .quote-item-head strong, .quote-item-head small { color: #181714; font-size: 10pt; }
  .quote-totals { break-inside: avoid; margin-left: auto; max-width: 82mm; border-color: #aaa; }
  .quote-totals .total { border-color: #aaa; }
}
"""

STOREFRONT_JS = r"""
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const put = (id, value) => { byId(id).textContent = value; };
  const page = JSON.parse(byId("page-data").textContent);
  const state = {
    items: new Map(page.items.map((item) => [item.id, item])),
    selected: page.items[0]?.id,
    category: "",
    query: "",
    quote: new Map(),
    compute: page.compute,
    db: page.status.db_state,
    busy: false,
  };
  const featured = byId("featured-products");
  const cards = byId("catalog-products");
  const selectors = byId("featured-select");
  const categories = byId("category-filters");
  const quote = byId("cotizador");
  const quoteList = byId("quote-list");
  const client = byId("quote-client");
  const ruc = byId("quote-ruc");
  const themeToggle = byId("theme-toggle");
  const number = new Intl.NumberFormat("en-US");
  const currency = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const pen = (amount) => "S/ " + currency.format(amount);
  const normalize = (text) => String(text).toLocaleLowerCase("es").normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim();
  const isCloud = (compute) => compute.source === "gce-metadata";
  const shortNode = (compute) => isCloud(compute)
    ? (compute.instance_name || "").replace(/^mig-andesretail-web-/, "") || "sin identificar"
    : "local";
  const zoneLabel = (zone) => page.zones.includes(zone)
    ? "Zona " + zone.slice(-1).toUpperCase()
    : zone || "Zona sin identificar";

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function setBadge(node, level, label) {
    node.dataset.level = level;
    node.replaceChildren(element("i"), label);
  }

  function fillGrid(parent, pairs) {
    parent.replaceChildren(...pairs.map(([key, value]) => {
      const cell = element("div");
      cell.append(element("dt", "", key), element("dd", "", value || "No disponible"));
      return cell;
    }));
  }

  var FINOPS_HUMAN_MAP = {
    "proyecto": { label: "Proyecto", values: { "andesretail": "AndesRetail S.A." } },
    "entorno": {
      label: "Entorno",
      values: {
        "produccion": "Producción",
        "production": "Producción",
        "local": "Desarrollo local",
        "staging": "Pruebas (Staging)"
      }
    },
    "equipo": { label: "Equipo", values: { "grupo-3": "Grupo 3 (UTP)" } },
    "curso": { label: "Curso", values: { "servicios-cloud": "Servicios Cloud (43638)" } },
    "costo-centro": {
      label: "Centro de costo",
      values: { "ecommerce": "Comercio Electrónico", "e-commerce": "Comercio Electrónico" }
    },
    "app-release": { label: "Versión", values: { "v2": "Edición v2", "v1": "Edición v1" } }
  };

  var NETWORK_TAG_HUMAN_MAP = {
    "andesretail-web": "Tráfico web y SSH restringido (andesretail-web)",
    "http-server": "Tráfico HTTP público (http-server)",
    "https-server": "Tráfico HTTPS público (https-server)",
    "allow-health-check": "Sondeo del balanceador (allow-health-check)"
  };

  function humanizeMachineType(raw) {
    var val = String(raw || "").trim();
    if (!val) return "No disponible";
    if (val.toLowerCase().indexOf("local-") === 0) {
      var arch = val.slice(6).trim();
      return arch ? ("Entorno local (" + arch + ")") : "Entorno local";
    }
    return "Compute Engine " + val;
  }

  function humanizeCpuPlatform(raw) {
    var val = String(raw || "").trim();
    if (!val) return "No disponible";
    var low = val.toLowerCase();
    if (low === "x86_64" || low === "amd64") return "Arquitectura x86_64 (64 bits)";
    if (low === "aarch64" || low === "arm64") return "Arquitectura ARM64 (64 bits)";
    return val;
  }

  function humanizeInstanceId(raw) {
    var val = String(raw || "").trim();
    if (!val || val === "local-dev") return "Entorno local (sin ID GCE)";
    return val;
  }

  function humanizeOsImage(raw) {
    var val = String(raw || "").trim();
    if (!val) return "Linux";
    var low = val.toLowerCase();
    if (low.indexOf("debian-12") === 0) return "Debian GNU/Linux 12 (Bookworm)";
    if (low.indexOf("debian-11") === 0) return "Debian GNU/Linux 11 (Bullseye)";
    if (low.indexOf("debian-10") === 0) return "Debian GNU/Linux 10 (Buster)";
    if (low.indexOf("ubuntu-2404") === 0) return "Ubuntu 24.04 LTS";
    if (low.indexOf("ubuntu-2204") === 0) return "Ubuntu 22.04 LTS";
    if (low.indexOf("local-linux") === 0) return "Linux (entorno local)";
    if (low.indexOf("local-darwin") === 0) return "macOS (entorno local)";
    if (low.indexOf("local-windows") === 0) return "Windows (entorno local)";
    if (low.indexOf("local-") === 0) {
      var osName = val.slice(6);
      return osName.charAt(0).toUpperCase() + osName.slice(1) + " (entorno local)";
    }
    return val;
  }

  function humanizeExternalIp(raw) {
    var val = String(raw || "").trim();
    var low = val.toLowerCase();
    if (!val || low.indexOf("--no-address") !== -1 || low.indexOf("subred privada") !== -1 || low === "ninguna") {
      return "Deshabilitada (solo red interna)";
    }
    if (low.indexOf("entorno local") !== -1 || low.indexOf("sin ip") !== -1) {
      return "Deshabilitada (entorno local)";
    }
    return val;
  }

  function humanizeNetworkTag(tag) {
    var clean = String(tag || "").trim();
    if (!clean) return "";
    return NETWORK_TAG_HUMAN_MAP[clean.toLowerCase()] || ("Regla de firewall (" + clean + ")");
  }

  function humanizeFinopsPair(key, val) {
    var kClean = String(key || "").trim().toLowerCase();
    var vClean = String(val || "").trim();
    var spec = FINOPS_HUMAN_MAP[kClean];
    if (spec) {
      var mapped = spec.values[vClean.toLowerCase()];
      if (mapped) return { label: spec.label, value: mapped };
      if (kClean === "app-release" && vClean.toLowerCase().indexOf("v") === 0) {
        return { label: spec.label, value: "Edición " + vClean };
      }
      var fallbackVal = vClean.indexOf("-") !== -1
        ? vClean.split("-").map(function (part) {
            return part ? (part.charAt(0).toUpperCase() + part.slice(1)) : "";
          }).join(" ")
        : vClean;
      return { label: spec.label, value: fallbackVal };
    }
    var fallbackKey = kClean.replace(/-/g, " ");
    fallbackKey = fallbackKey.charAt(0).toUpperCase() + fallbackKey.slice(1);
    return { label: fallbackKey, value: vClean };
  }


  function renderComputeMetadata(meta) {
    if (!meta) return;
    state.compute = meta;
    const cloud = isCloud(meta);
    const node = shortNode(meta);
    const zone = zoneLabel(meta.zone);
    const tags = meta.network_tags || [];
    const attrs = Object.entries(meta.instance_labels_attr || {});
    const image = humanizeOsImage(meta.image);
    const machine = humanizeMachineType(meta.machine_type);
    put("active-node", cloud ? "Atendido por servidor " + node + " · " + zone + " (EE. UU. Central)" : "Atendido por el servidor local");
    put("service-node", cloud ? "Réplica " + node + " · " + zone : "Entorno de desarrollo");
    setBadge(byId("badge-node"), cloud ? "ok" : "neutral", cloud ? "En línea" : "Local");
    fillGrid(byId("server-details"), [
      ["Tipo de instancia", machine.replace(/^Compute Engine /, "")],
      ["Procesador", humanizeCpuPlatform(meta.cpu_platform)],
      ["Sistema", image.startsWith("Debian GNU/Linux") ? image.replace("Debian GNU/Linux", "Debian").split(" (")[0] : image],
      ["Exposición pública", humanizeExternalIp(meta.external_ip_status)],
      ["Red y firewall", cloud ? tags.map((tag) => humanizeNetworkTag(tag).split(" (")[0]).join(" · ") : "Entorno local"],
      ["Región", cloud ? page.region : "Local"],
    ]);
    fillGrid(byId("meta-finops-labels"), attrs.map(([key, value]) => {
      const pair = humanizeFinopsPair(key, value);
      return [pair.label, pair.value];
    }));
    fillGrid(byId("technical-details"), [
      ["Proyecto", meta.project_id], ["Instancia", meta.instance_name], ["ID de instancia", meta.instance_id],
      ["IP privada del nodo", meta.private_ip], ["IP privada de Cloud SQL", page.dbHost],
      ["Bucket", "gs://" + page.bucket], ["Imagen del sistema", meta.image],
      ["Etiquetas de red", tags.join(", ")],
      ["Identificador del entorno", humanizeInstanceId(meta.instance_id)],
      ["Atributos", attrs.map(([key, value]) => key + "=" + value).join(" · ")],
    ]);
    updateArchitectureTrace(meta);
  }

  function updateArchitectureTrace(meta) {
    const cloud = isCloud(meta);
    const active = cloud ? meta.zone : "local";
    const node = shortNode(meta);
    const diagram = byId("arch-route-svg");
    for (const group of diagram.querySelectorAll("[data-arch-zone]")) {
      const zone = group.dataset.archZone;
      const on = zone === active;
      if (on) group.dataset.active = "true";
      else delete group.dataset.active;
      if (zone !== "local") {
        group.querySelector(".arch-title").textContent = zoneLabel(zone) + (on ? " · Activa" : " · En espera");
        group.querySelector(".arch-sub").textContent = on ? "nodo " + node : zone;
      }
    }
    for (const path of diagram.querySelectorAll("[data-arch-path]")) {
      const on = path.dataset.archPath === active;
      const scale = path.closest("svg").classList.contains("arch-sm") ? "sm" : "lg";
      path.classList.toggle("is-active", on);
      path.setAttribute("marker-end", "url(#arch-" + (on ? "active" : "idle") + "-" + scale + ")");
      if (on) path.parentNode.insertBefore(path, path.parentNode.querySelector(".arch-node"));
    }
    put("arch-route-summary", cloud
      ? "Ruta activa: Visitante → Balanceador global (" + page.balanceIp + ") → " + zoneLabel(meta.zone) +
        " (nodo " + node + ") → MySQL 8.0 privado + Cloud Storage."
      : "Ruta activa: Visitante → Servicio local → Catálogo de respaldo.");
  }

  themeToggle.addEventListener("click", () => {
    const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("andesretail-theme", theme); } catch {}
  });

  function syncNav() {
    const hash = location.hash || "#destacado";
    for (const link of document.querySelectorAll(".header-nav a")) {
      if (link.hash === hash || (link.hash === "#estado-cloud" && hash === "#consola-mig")) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    }
  }
  window.addEventListener("hashchange", syncNav);
  syncNav();

  function renderFiltered() {
    let count = 0;
    for (const card of cards.children) {
      const item = state.items.get(card.dataset.product);
      const searchable = [item.id, item.name, item.brand, item.category, ...item.labels, ...item.specs.flat()].join(" ");
      const match = (!state.category || item.category === state.category) &&
        state.query.split(/\s+/).every((token) => normalize(searchable).includes(token));
      card.hidden = !match;
      if (match) count++;
    }
    cards.hidden = count === 0;
    byId("catalog-empty").hidden = count > 0;
    const total = state.items.size;
    put("catalog-count", count === total
      ? number.format(count) + (count === 1 ? " producto" : " productos")
      : number.format(count) + " de " + number.format(total) + " productos");
    for (const button of categories.children) {
      button.setAttribute("aria-pressed", String(button.dataset.category === state.category));
    }
  }

  function selectProduct(sku) {
    if (!state.items.has(sku)) return;
    state.selected = sku;
    for (const panel of featured.children) panel.hidden = panel.dataset.product !== sku;
    for (const button of selectors.children) button.setAttribute("aria-pressed", String(button.dataset.select === sku));
  }

  function makePill(label, key, value) {
    const button = element("button", "pill", label);
    button.type = "button";
    button.dataset[key] = value;
    return button;
  }

  function makeProduct(item, isFeatured) {
    const template = byId(isFeatured ? "featured-template" : "card-template");
    const card = template.content.firstElementChild.cloneNode(true);
    const field = (name) => card.querySelector(name);
    card.dataset.product = item.id;
    field(".sku").textContent = (isFeatured ? "SKU " : "") + item.id;
    const art = Array.from(document.querySelectorAll("template[data-art]")).find((entry) => entry.dataset.art === item.id);
    if (art) field(".product-visual").append(art.content.cloneNode(true));
    field(".product-meta").textContent = [item.category, item.brand, ...(isFeatured ? [item.warranty] : [])].join(" · ");
    field(".product-title").textContent = item.name;
    field(".chips").replaceChildren(...item.labels.map((label) => element("span", "chip", label)));
    field(".product-price").textContent = pen(item.price_pen);
    const stock = item.stock;
    const available = stock > 10 ? "Disponible" : stock > 0 ? "Stock limitado" : "Agotado";
    const units = number.format(stock) + (stock === 1 ? " unidad disponible" : " unidades disponibles");
    setBadge(field(".status-chip"), stock > 10 ? "ok" : stock > 0 ? "warn" : "neutral",
      isFeatured && stock ? units : available);
    if (isFeatured) {
      fillGrid(field(".spec-grid"), item.specs);
    } else {
      field(".product-summary").textContent = item.specs[0]?.[1] || "";
      field(".product-stock").textContent = number.format(stock) + " uds";
    }
    field(".stepper").setAttribute("aria-label", "Cantidad de " + item.name);
    field(".stepper input").setAttribute("aria-label", "Cantidad de " + item.name);
    return card;
  }

  function refreshCatalog(items) {
    const updated = new Map(items.map((item) => [item.id, item]));
    const changed = JSON.stringify(Array.from(state.items.values())) !== JSON.stringify(items);
    if (!changed) return;
    const active = document.activeElement;
    const oldCard = active?.closest("[data-product]");
    const focusedSku = oldCard?.dataset.product;
    const wasFeatured = oldCard?.classList.contains("featured-card");
    const action = active?.matches("[data-detail]") ? "[data-detail]"
      : active?.matches("[data-step]") ? '[data-step="' + active.dataset.step + '"]'
      : active?.matches("input") ? "input" : "[data-add]";
    state.items = updated;
    for (const [sku, qty] of state.quote) {
      const remaining = Math.min(qty, updated.get(sku)?.stock || 0);
      if (remaining > 0) state.quote.set(sku, remaining);
      else state.quote.delete(sku);
      if (remaining < qty) announce("La proforma se ajustó al inventario actualizado.", true);
    }
    cards.replaceChildren(...items.map((item) => makeProduct(item, false)));
    featured.replaceChildren(...items.map((item) => makeProduct(item, true)));
    selectors.replaceChildren(...items.map((item) => {
      const initialItem = page.items.find((entry) => entry.id === item.id);
      const sameIdentity = initialItem?.name === item.name &&
        JSON.stringify(initialItem.specs) === JSON.stringify(item.specs);
      const label = sameIdentity ? page.selectorNames[item.id] : item.name;
      return makePill(label, "select", item.id);
    }));
    const availableCategories = new Set(items.map((item) => item.category));
    categories.replaceChildren(makePill("Todos", "category", ""),
      ...Array.from(availableCategories, (group) => makePill(group, "category", group)));
    if (!availableCategories.has(state.category)) state.category = "";
    if (state.selected && !updated.has(state.selected)) state.selected = undefined;
    selectProduct(state.selected || items[0]?.id);
    byId("featured-empty").hidden = items.length > 0;
    const stocks = items.map((item) => item.stock);
    const prices = items.map((item) => item.price_pen);
    put("metric-products", number.format(items.length));
    put("metric-stock", number.format(stocks.reduce((sum, stock) => sum + stock, 0)));
    put("metric-price", prices.length ? pen(Math.min(...prices)) : "Sin precio");
    renderFiltered();
    renderQuote();
    if (focusedSku) {
      const host = wasFeatured ? featured : cards;
      const replacement = Array.from(host.children).find((card) => !card.hidden && card.dataset.product === focusedSku);
      (replacement?.querySelector(action) || byId(wasFeatured ? "showcase-heading" : "catalog-search"))
        .focus({preventScroll: true});
    } else if (active?.dataset.select) {
      (Array.from(selectors.children).find((button) => button.dataset.select === state.selected) || byId("showcase-heading")).focus({preventScroll: true});
    } else if (active?.matches("[data-category]")) {
      Array.from(categories.children).find((button) => button.dataset.category === state.category)?.focus({preventScroll: true});
    }
  }

  const search = byId("catalog-search");
  search.addEventListener("input", () => {
    state.query = normalize(search.value);
    renderFiltered();
  });
  search.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && search.value) {
      search.value = "";
      state.query = "";
      renderFiltered();
    }
  });
  categories.addEventListener("click", (event) => {
    const button = event.target.closest("[data-category]");
    if (!button) return;
    state.category = button.dataset.category;
    renderFiltered();
  });
  byId("reset-filters-btn").addEventListener("click", () => {
    state.query = "";
    state.category = "";
    search.value = "";
    renderFiltered();
    search.focus();
  });
  selectors.addEventListener("click", (event) => {
    const button = event.target.closest("[data-select]");
    if (button) selectProduct(button.dataset.select);
  });
  document.querySelector(".view-toggle").addEventListener("click", (event) => {
    const button = event.target.closest("[data-view]");
    if (!button) return;
    cards.classList.toggle("is-list", button.dataset.view === "list");
    for (const option of button.parentNode.children) option.setAttribute("aria-pressed", String(option === button));
  });
  byId("nav-quote-link").addEventListener("click", () => quote.focus({preventScroll: true}));

  let toastTimer;
  function announce(message, warning = false) {
    const toast = byId("quote-feedback");
    toast.dataset.level = warning ? "warn" : "neutral";
    toast.textContent = message;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.textContent = ""; }, 4200);
  }

  function limitQuantity(input) {
    input.value = String(Math.max(1, Math.min(Number(input.max), Math.trunc(Number(input.value) || 1))));
  }

  function syncProductControls() {
    for (const card of [...featured.children, ...cards.children]) {
      const item = state.items.get(card.dataset.product);
      const remaining = item.stock - (state.quote.get(item.id) || 0);
      const input = card.querySelector("input");
      input.max = String(Math.max(remaining, 1));
      limitQuantity(input);
      input.disabled = remaining <= 0;
      for (const button of card.querySelectorAll("[data-step], [data-add]")) button.disabled = remaining <= 0;
    }
  }

  function amounts() {
    const subtotal = Array.from(state.quote).reduce((sum, [sku, qty]) => {
      return sum + Math.round(state.items.get(sku).price_pen * 100) * qty;
    }, 0);
    const tax = Math.round(subtotal * 18 / 100);
    return [subtotal / 100, tax / 100, (subtotal + tax) / 100];
  }

  function renderQuote() {
    const lastControl = quoteList.contains(document.activeElement) ? document.activeElement : null;
    const [subtotal, tax, total] = amounts();
    let count = 0;
    const rows = [];
    for (const [sku, qty] of state.quote) {
      const item = state.items.get(sku);
      count += qty;
      const row = element("li", "quote-item");
      const head = element("div", "quote-item-head");
      const about = element("div");
      about.append(element("strong", "", item.name), element("small", "", sku + " · " + qty + " × " + pen(item.price_pen)));
      head.append(about, element("strong", "line-total", pen(Math.round(item.price_pen * 100) * qty / 100)));
      const controls = element("div", "quote-item-actions");
      const step = element("div", "stepper");
      step.setAttribute("role", "group");
      step.setAttribute("aria-label", "Cantidad de " + item.name);
      const operation = (amount, label, caption) => {
        const button = element("button", amount === "remove" ? "button quiet" : "", caption);
        button.type = "button";
        button.dataset.quoteSku = sku;
        button.dataset.quoteOp = amount;
        button.setAttribute("aria-label", label + " " + item.name);
        return button;
      };
      const plus = operation("up", "Aumentar cantidad de", "+");
      plus.disabled = qty >= item.stock;
      step.append(operation("down", "Disminuir cantidad de", "−"), element("span", "", String(qty)), plus);
      controls.append(step, operation("remove", "Quitar del cotizador:", "×"));
      row.append(head, controls);
      rows.push(row);
    }
    quoteList.replaceChildren(...rows);
    quoteList.hidden = count === 0;
    byId("quote-empty").hidden = count > 0;
    byId("clear-quote-btn").hidden = count === 0;
    byId("print-quote-btn").disabled = count === 0;
    byId("copy-quote-btn").disabled = count === 0;
    put("nav-cart-count", number.format(count));
    put("quote-subtotal", pen(subtotal));
    put("quote-igv", pen(tax));
    put("quote-total", pen(total));
    syncProductControls();
    if (lastControl) {
      const controls = Array.from(quoteList.querySelectorAll("button:not(:disabled)"));
      const next = controls.find((button) => button.dataset.quoteSku === lastControl.dataset.quoteSku &&
        button.dataset.quoteOp === lastControl.dataset.quoteOp) ||
        controls.find((button) => button.dataset.quoteSku === lastControl.dataset.quoteSku) || quote;
      next.focus({preventScroll: true});
    }
  }

  function changeQuantity(sku, qty, adding) {
    const item = state.items.get(sku);
    if (!item) return;
    if (qty > item.stock) {
      announce("El inventario disponible para " + item.name + " es de " + item.stock + " unidades.", true);
      syncProductControls();
      return;
    }
    if (qty > 0) state.quote.set(sku, qty);
    else state.quote.delete(sku);
    renderQuote();
    if (adding) announce("Añadido a la proforma: " + item.name + ".");
    else if (!qty) announce("Retirado de la proforma: " + item.name + ".");
  }

  for (const host of [cards, featured]) {
    host.addEventListener("change", (event) => {
      if (event.target.matches(".stepper input")) limitQuantity(event.target);
    });
    host.addEventListener("click", (event) => {
      const current = event.target.closest("[data-product]");
      if (!current) return;
      const sku = current.dataset.product;
      if (event.target.closest("[data-detail]")) {
        selectProduct(sku);
        byId("showcase-heading").focus({preventScroll: true});
        return;
      }
      const step = event.target.closest("[data-step]");
      const add = event.target.closest("[data-add]");
      if (!step && !add) return;
      const input = current.querySelector(".stepper input");
      if (step) {
        input.value = String((Number(input.value) || 1) + Number(step.dataset.step));
        limitQuantity(input);
      } else {
        limitQuantity(input);
        const qty = Number(input.value);
        input.value = "1";
        changeQuantity(sku, (state.quote.get(sku) || 0) + qty, true);
        if (add.disabled) byId("nav-quote-link").focus({preventScroll: true});
      }
    });
  }

  quoteList.addEventListener("click", (event) => {
    const button = event.target.closest("[data-quote-op]");
    if (!button) return;
    const {quoteSku: sku, quoteOp: op} = button.dataset;
    const qty = state.quote.get(sku);
    changeQuantity(sku, op === "remove" ? 0 : qty + (op === "up" ? 1 : -1), false);
  });
  byId("clear-quote-btn").addEventListener("click", () => {
    state.quote.clear();
    renderQuote();
    quote.focus({preventScroll: true});
    announce("Proforma vaciada.");
  });

  function validateRuc() {
    const valid = !ruc.value || /^[0-9]{11}$/.test(ruc.value);
    ruc.setAttribute("aria-invalid", String(!valid));
    byId("ruc-error").hidden = valid;
    return valid;
  }
  ruc.addEventListener("input", () => {
    ruc.value = ruc.value.replace(/[^0-9]/g, "");
    if (ruc.getAttribute("aria-invalid") === "true" || ruc.value.length === 11 || !ruc.value) validateRuc();
  });
  ruc.addEventListener("blur", validateRuc);

  function proformaMetadata() {
    return [
      "Emisión: " + new Date().toLocaleString("es-PE"),
      ...(client.value.trim() ? ["Cliente: " + client.value.trim()] : []),
      ...(ruc.value ? ["RUC: " + ruc.value] : []),
    ];
  }
  window.addEventListener("beforeprint", () => put("print-proforma-meta", proformaMetadata().join("\n")));
  byId("print-quote-btn").addEventListener("click", () => {
    if (!validateRuc()) { ruc.focus(); return; }
    put("print-proforma-meta", proformaMetadata().join("\n"));
    window.print();
  });
  byId("copy-quote-btn").addEventListener("click", async () => {
    if (!validateRuc()) { ruc.focus(); return; }
    const [subtotal, tax, total] = amounts();
    const rows = Array.from(state.quote, ([sku, qty]) => {
      const item = state.items.get(sku);
      return sku + " · " + item.name + " · " + qty + " × " + pen(item.price_pen) + " = " + pen(qty * item.price_pen);
    });
    const payload = ["AndesRetail S.A. · Proforma Cyber Days", ...proformaMetadata(), "", ...rows, "",
      "Subtotal: " + pen(subtotal), "IGV (18 %): " + pen(tax), "Total estimado: " + pen(total)].join("\n");
    try {
      if (!navigator.clipboard) throw new Error("Clipboard no disponible");
      await navigator.clipboard.writeText(payload);
      announce("Resumen copiado.");
    } catch {
      const field = element("textarea", "sr-only");
      field.value = payload;
      field.readOnly = true;
      document.body.append(field);
      field.select();
      let copied = false;
      try { copied = document.execCommand("copy"); } catch {}
      field.remove();
      byId("copy-quote-btn").focus({preventScroll: true});
      announce(copied ? "Resumen copiado." : "No se pudo acceder al portapapeles.", !copied);
    }
  });

  const cloudButtons = ["probe-mig-btn", "console-probe-btn", "burst-mig-btn", "stress-test-btn"].map(byId);
  function withMeasurement(button, task, onError) {
    button.addEventListener("click", async () => {
      if (state.busy) return;
      state.busy = true;
      for (const control of cloudButtons) control.setAttribute("aria-disabled", "true");
      try {
        await task();
      } catch {
        onError();
      } finally {
        state.busy = false;
        for (const control of cloudButtons) control.removeAttribute("aria-disabled");
      }
    });
  }

  async function measure(url) {
    const started = performance.now();
    const response = await fetch(url, {cache: "no-store", signal: AbortSignal.timeout(18000)});
    if (!response.ok) throw new Error("HTTP " + response.status);
    return {data: await response.json(), ms: Math.round(performance.now() - started)};
  }

  function applyCatalogResponse(data) {
    const db = typeof data.db === "string" ? data.db : "";
    const level = db.startsWith("CONECTADO") ? "ok" : db.startsWith("FALLBACK") ? "warn" : "neutral";
    if (level !== state.db) {
      state.db = level;
      put("service-db", {ok: "MySQL 8.0 · Conectada", warn: "Se usa el catálogo de respaldo", neutral: "Catálogo local de respaldo"}[level]);
      setBadge(byId("badge-db"), level, {ok: "En línea", warn: "Revisar", neutral: "Local"}[level]);
      const cloud = isCloud(data.compute);
      const status = cloud ? level === "ok" && page.status.storage_state === "ok" ? "ok" : "warn" : "neutral";
      setBadge(byId("cloud-status"), status, {ok: "Operativo", warn: "Revisión pendiente", neutral: "Entorno local"}[status]);
      put("hero-description", cloud && level === "ok"
        ? "Catálogo oficial Cyber Days con precios en soles (PEN), inventario verificado en base de datos privada y alta disponibilidad multizona."
        : "Catálogo oficial Cyber Days con precios en soles (PEN). Se muestran el inventario y los precios del catálogo de respaldo.");
    }
    renderComputeMetadata(data.compute);
    refreshCatalog(data.items);
  }

  for (const source of ["probe-mig-btn", "console-probe-btn"]) {
    const message = source === "probe-mig-btn" ? "probe-message" : "console-message";
    withMeasurement(byId(source), async () => {
      put(message, "Verificando el servicio…");
      const {data, ms} = await measure("/api/catalog");
      applyCatalogResponse(data);
      put(message, "Respuesta recibida en " + number.format(ms) + " ms.");
    }, () => put(message, "No se pudo verificar el servicio. Intenta de nuevo."));
  }

  function drawBurst(results) {
    const successful = results.flatMap((result) => result.status === "fulfilled" ? [result.value] : []);
    const total = results.length;
    const nodes = new Map(successful.map(({data}) => [data.instance, shortNode(data.compute)]));
    const timings = successful.map(({ms}) => ms);
    const zones = new Map();
    for (const {data} of successful) {
      const key = !isCloud(data.compute) ? "local" : page.zones.includes(data.zone) ? data.zone : "other";
      zones.set(key, (zones.get(key) || 0) + 1);
    }

    put("burst-ok-count", successful.length + " / " + total);
    put("burst-badge", successful.length + " de " + total + " respuestas");
    put("burst-instances", nodes.size + (nodes.size === 1 ? " nodo" : " nodos"));
    put("burst-nodes", Array.from(nodes.values()).join(" · "));
    put("burst-latency", timings.length
      ? number.format(Math.min(...timings)) + "–" + number.format(Math.max(...timings)) + " ms" : "Sin datos");
    put("burst-average", timings.length
      ? "prom. " + number.format(Math.round(timings.reduce((sum, ms) => sum + ms, 0) / timings.length)) + " ms" : "");
    for (const meter of byId("zone-meters").children) {
      const key = meter.dataset.meter;
      meter.hidden = key === "local" || key === "other" ? !zones.has(key)
        : !isCloud(state.compute) && !page.zones.some((zone) => zones.has(zone));
      const count = zones.get(key) || 0;
      const percent = Math.round(100 * count / total);
      meter.querySelector(".meter-count").textContent = count + " / " + total + " (" + percent + " %)";
      meter.querySelector(".zone-meter-track span").style.width = percent + "%";
    }
    byId("burst-log").replaceChildren(...results.map((result, index) => {
      let text = "Sin respuesta";
      if (result.status === "fulfilled") {
        const {data, ms} = result.value;
        text = isCloud(data.compute)
          ? "nodo " + shortNode(data.compute) + " · " + zoneLabel(data.zone) + " · " + number.format(ms) + " ms"
          : "servidor local · " + number.format(ms) + " ms";
      }
      return element("li", "", "#" + (index + 1) + " · " + text);
    }));
    byId("burst-results").hidden = false;
  }

  withMeasurement(byId("burst-mig-btn"), async () => {
    put("burst-error", "");
    put("burst-badge", "Midiendo…");
    byId("burst-empty").hidden = true;
    byId("burst-results").hidden = true;
    const results = await Promise.allSettled(Array.from({length: 6}, (_, index) =>
      measure("/api/catalog?visita=" + (index + 1))));
    const last = results.findLast((result) => result.status === "fulfilled");
    if (last) applyCatalogResponse(last.value.data);
    drawBurst(results);
    if (!last) put("burst-error", "No se obtuvo respuesta. Intenta de nuevo.");
  }, () => {
    put("burst-badge", "Error de medición");
    put("burst-error", "No se pudieron mostrar las mediciones. Intenta de nuevo.");
  });

  withMeasurement(byId("stress-test-btn"), async () => {
    put("stress-error", "");
    put("stress-badge", "En curso…");
    byId("stress-empty").hidden = true;
    byId("stress-results").hidden = true;
    document.querySelector(".tech-json").open = false;
    const {data} = await measure("/stress?n=8000");
    renderComputeMetadata(data.compute);
    put("stress-res-instance", isCloud(data.compute) ? "nodo " + shortNode(data.compute) : "Servidor local");
    put("stress-res-zone", isCloud(data.compute) ? zoneLabel(data.zone) : "Local");
    put("stress-res-iterations", number.format(data.iterations));
    put("stress-res-elapsed", Number(data.elapsed_sec).toFixed(3) + " s");
    put("stress-json-raw", JSON.stringify(data, null, 2));
    put("stress-badge", "Completada");
    byId("stress-results").hidden = false;
  }, () => {
    put("stress-badge", "Error de medición");
    put("stress-error", "La prueba de procesador no respondió. Intenta de nuevo.");
  });
})();
"""


class AndesRetailServer(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True


class AndesRetailHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        compute = get_compute_metadata()
        if parsed.path == "/health":
            self._send_json(
                200,
                {
                    "status": "UP",
                    "instance": compute["instance_name"],
                    "zone": compute["zone"],
                    "compute": compute,
                },
            )
            return

        if parsed.path == "/api/metadata":
            self._send_json(
                200,
                {
                    "status": "OK",
                    "project_id": compute["project_id"],
                    "instance": compute["instance_name"],
                    "zone": compute["zone"],
                    "bucket": BUCKET_NAME,
                    "compute": compute,
                },
            )
            return

        if parsed.path == "/api/catalog":
            catalog, db_status = fetch_catalog()
            self._send_json(
                200,
                {
                    "instance": compute["instance_name"],
                    "zone": compute["zone"],
                    "db": db_status,
                    "compute": compute,
                    "items": catalog,
                },
            )
            return

        if parsed.path == "/stress":
            params = parse_qs(parsed.query)
            try:
                requested = int(params.get("n", ["25000"])[0])
            except ValueError:
                requested = 25000
            iterations = max(100, min(requested, 250000))
            start = time.monotonic()
            acc = STRESS_BLOCK
            for _ in range(iterations):
                # Hashing >= 4KB releases CPython's GIL so multi-vCPU instances saturate >70% CPU
                acc = hashlib.sha256(acc + STRESS_BLOCK).digest()
            elapsed = round(time.monotonic() - start, 3)
            self._send_json(
                200,
                {
                    "status": "cpu_load_completed",
                    "iterations": iterations,
                    "elapsed_sec": elapsed,
                    "instance": compute["instance_name"],
                    "zone": compute["zone"],
                    "compute": compute,
                },
            )
            return

        catalog, db_status = fetch_catalog()
        gcs_status = check_gcs_bucket()
        page_bytes = render_html(catalog, db_status, gcs_status, compute).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page_bytes)))
        self.end_headers()
        self.wfile.write(page_bytes)

    def log_message(self, format: str, *args) -> None:
        print(f"[{INSTANCE_ZONE}/{INSTANCE_NAME}] {self.address_string()} - {format % args}")


if __name__ == "__main__":
    ensure_db_ready()
    port = int(os.environ.get("PORT", "8080"))
    server = AndesRetailServer(("0.0.0.0", port), AndesRetailHandler)
    print(f"AndesRetail Cloud Service listening on 0.0.0.0:{port} (zone={INSTANCE_ZONE})")
    server.serve_forever()
