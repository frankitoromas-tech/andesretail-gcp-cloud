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


def get_gcp_metadata(path: str, default: str = "local-dev") -> str:
    url = f"http://metadata.google.internal/computeMetadata/v1/{path}"
    req = urllib.request.Request(url, headers={"Metadata-Flavor": "Google"})
    try:
        with urllib.request.urlopen(req, timeout=0.5) as resp:
            return resp.read().decode("utf-8").strip()
    except Exception:
        return default


INSTANCE_NAME = socket.gethostname()
INSTANCE_ZONE = get_gcp_metadata("instance/zone", "zones/us-central1-a").split("/")[-1]
PROJECT_ID = get_gcp_metadata("project/project-id", os.environ.get("GCP_PROJECT", "andesretail-prod"))
DB_HOST = os.environ.get("DB_HOST", "")
DB_USER = os.environ.get("DB_USER", "andes_app")
DB_PASS = os.environ.get("DB_PASS", "")
DB_NAME = os.environ.get("DB_NAME", "andesretail_db")
BUCKET_NAME = os.environ.get("BUCKET_NAME", f"andesretail-assets-{PROJECT_ID}")

DEFAULT_CATALOG = [
    {"id": "AR-101", "name": "Laptop Pro Andes 15\"", "category": "Tecnología", "price_pen": 4299.00, "stock": 42},
    {"id": "AR-102", "name": "Monitor 4K UltraWide 34\"", "category": "Monitores", "price_pen": 1899.00, "stock": 18},
    {"id": "AR-103", "name": "Teclado Mecánico Wireless", "category": "Periféricos", "price_pen": 349.00, "stock": 115},
    {"id": "AR-104", "name": "SSD NVMe 2TB Enterprise", "category": "Almacenamiento", "price_pen": 589.00, "stock": 64},
]

# 4100-byte block (>= 2048 bytes) so CPython hashlib releases the GIL across threads/vCPUs
STRESS_BLOCK = b"andesretail-cyberday" * 205

_db_lock = threading.Lock()
_db_initialized = False


def ensure_db_ready() -> None:
    """Thread-safe, idempotent Cloud SQL schema creation and seed (safe across parallel MIG replicas)."""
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
                        stock INT NOT NULL
                    )
                    """
                )
                for p in DEFAULT_CATALOG:
                    cur.execute(
                        "INSERT IGNORE INTO products (id, name, category, price_pen, stock) VALUES (%s, %s, %s, %s, %s)",
                        (p["id"], p["name"], p["category"], p["price_pen"], p["stock"]),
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
                cur.execute("SELECT id, name, category, CAST(price_pen AS DOUBLE) AS price_pen, stock FROM products ORDER BY id")
                rows = cur.fetchall()
            conn.close()
            if rows:
                return rows, f"CONECTADO (Cloud SQL Private IP: {DB_HOST})"
        except Exception as exc:
            return DEFAULT_CATALOG, f"FALLBACK ({exc})"
    return DEFAULT_CATALOG, "MODO DEMO LOCAL (Sin DB_HOST)"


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


def render_html(catalog: list[dict], db_status: str, gcs_status: str) -> str:
    cards = "\n".join(
        f"""
        <div class="card">
          <span class="badge">{html.escape(str(item['category']))}</span>
          <h3>{html.escape(str(item['name']))}</h3>
          <p class="sku">SKU: {html.escape(str(item['id']))} · Stock: {int(item['stock'])} uds</p>
          <div class="price">S/ {float(item['price_pen']):,.2f}</div>
        </div>
        """
        for item in catalog
    )
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AndesRetail S.A. | Plataforma Cloud GCP</title>
  <style>
    :root {{
      --bg: #0f172a; --card: #1e293b; --accent: #38bdf8;
      --text: #f8fafc; --muted: #94a3b8; --ok: #22c55e;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding: 2rem; }}
    .container {{ max-width: 1050px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155; padding-bottom: 1rem; margin-bottom: 2rem; flex-wrap: wrap; gap: 1rem; }}
    .brand h1 {{ font-size: 1.6rem; color: var(--accent); }}
    .brand p {{ color: var(--muted); font-size: 0.9rem; }}
    .telemetry {{ background: #0b1120; border: 1px solid #334155; padding: 0.75rem 1rem; border-radius: 8px; font-family: monospace; font-size: 0.82rem; line-height: 1.45; }}
    .dot {{ display: inline-block; width: 8px; height: 8px; background: var(--ok); border-radius: 50%; margin-right: 6px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1.2rem; }}
    .card {{ background: var(--card); border: 1px solid #334155; border-radius: 10px; padding: 1.25rem; }}
    .badge {{ font-size: 0.72rem; text-transform: uppercase; background: rgba(56,189,248,0.15); color: var(--accent); padding: 0.2rem 0.5rem; border-radius: 4px; }}
    .card h3 {{ margin: 0.75rem 0 0.35rem; font-size: 1.05rem; }}
    .sku {{ color: var(--muted); font-size: 0.82rem; margin-bottom: 1rem; }}
    .price {{ font-size: 1.25rem; font-weight: 700; color: var(--ok); }}
    footer {{ margin-top: 2.5rem; color: var(--muted); font-size: 0.82rem; text-align: center; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <h1>AndesRetail S.A. — Cyber Days Cloud</h1>
        <p>Infraestructura Alta Disponibilidad en Google Cloud Platform</p>
      </div>
      <div class="telemetry">
        <div><span class="dot"></span><strong>Instancia:</strong> {html.escape(INSTANCE_NAME)} ({html.escape(INSTANCE_ZONE)})</div>
        <div><strong>Proyecto:</strong> {html.escape(PROJECT_ID)}</div>
        <div><strong>Cloud SQL:</strong> {html.escape(db_status)}</div>
        <div><strong>Cloud Storage:</strong> {html.escape(gcs_status)}</div>
      </div>
    </header>
    <section class="grid">
      {cards}
    </section>
    <footer>
      Global External HTTP Load Balancer · VPC Custom + Cloud NAT · Mínimo Privilegio Cloud IAM
    </footer>
  </div>
</body>
</html>"""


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
        if parsed.path == "/health":
            self._send_json(200, {"status": "UP", "instance": INSTANCE_NAME, "zone": INSTANCE_ZONE})
            return

        if parsed.path == "/api/catalog":
            catalog, db_status = fetch_catalog()
            self._send_json(200, {"instance": INSTANCE_NAME, "zone": INSTANCE_ZONE, "db": db_status, "items": catalog})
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
                    "instance": INSTANCE_NAME,
                    "zone": INSTANCE_ZONE,
                },
            )
            return

        catalog, db_status = fetch_catalog()
        gcs_status = check_gcs_bucket()
        page_bytes = render_html(catalog, db_status, gcs_status).encode("utf-8")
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
