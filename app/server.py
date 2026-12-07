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
PROJECT_ID = get_gcp_metadata("project/project-id", os.environ.get("GCP_PROJECT", "project-6cbcc010-facf-444e-a88"))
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


def _normalize_catalog(catalog: list[dict]) -> list[dict]:
    normalized = []
    for item in catalog:
        normalized.append(
            {
                "id": str(item.get("id", "")),
                "name": str(item.get("name", "")),
                "category": str(item.get("category", "General")),
                "price_pen": round(float(item.get("price_pen", 0.0)), 2),
                "stock": max(0, int(item.get("stock", 0))),
            }
        )
    return normalized


def _render_flagship_block(item: dict | None) -> str:
    if not item:
        return """
        <section class="flagship flagship-empty" aria-labelledby="flagship-heading">
          <div>
            <h2 id="flagship-heading">Producto destacado de campaña</h2>
            <p class="muted-copy">No hay productos registrados en el catálogo actual. Verifica la conexión de Cloud SQL o recarga desde el balanceador.</p>
          </div>
        </section>
        """
    sku_esc = html.escape(item["id"], quote=True)
    name_esc = html.escape(item["name"], quote=True)
    cat_esc = html.escape(item["category"], quote=True)
    stock = item["stock"]
    stock_text = f"{stock} unidades disponibles" if stock > 0 else "Agotado en inventario"
    disabled_attr = " disabled" if stock <= 0 else ""
    cta_label = "Agregar al cotizador" if stock > 0 else "Sin stock disponible"
    return f"""
    <section class="flagship" id="flagship-section" aria-labelledby="flagship-heading">
      <div class="flagship-copy">
        <div class="flagship-meta">
          <span class="tag" id="flagship-category">{cat_esc}</span>
          <span class="mono-id" id="flagship-sku">SKU {sku_esc}</span>
        </div>
        <h2 id="flagship-heading">{name_esc}</h2>
        <p class="flagship-stock" id="flagship-stock">Inventario verificado: {stock_text}.</p>
      </div>
      <div class="flagship-action">
        <div class="price-block">
          <span class="price-caption">Precio unitario referencial (PEN)</span>
          <div class="flagship-price tabular" id="flagship-price">S/ {item['price_pen']:,.2f}</div>
        </div>
        <button type="button" class="btn-primary" id="flagship-add-btn" data-add-sku="{sku_esc}"{disabled_attr}>{cta_label}</button>
        <p class="flagship-quote-note" id="flagship-quote-note" aria-live="polite"></p>
      </div>
    </section>
    """


def _render_catalog_rows(items: list[dict]) -> str:
    if not items:
        return ""
    rows = []
    for item in items:
        sku_esc = html.escape(item["id"], quote=True)
        name_esc = html.escape(item["name"], quote=True)
        cat_esc = html.escape(item["category"], quote=True)
        stock = item["stock"]
        stock_label = f"{stock} uds" if stock > 0 else "Agotado"
        stock_class = "stock-ok" if stock > 0 else "stock-warn"
        disabled_attr = " disabled" if stock <= 0 else ""
        btn_text = "Agregar" if stock > 0 else "Sin stock"
        rows.append(
            f"""
            <tr data-sku="{sku_esc}">
              <td data-label="SKU"><span class="mono-id">{sku_esc}</span></td>
              <td data-label="Producto">
                <div class="prod-name">{name_esc}</div>
                <div class="prod-cat">{cat_esc}</div>
              </td>
              <td data-label="Stock" class="num-col"><span class="{stock_class} tabular">{stock_label}</span></td>
              <td data-label="Precio (PEN)" class="num-col"><span class="row-price tabular">S/ {item['price_pen']:,.2f}</span></td>
              <td data-label="Cotizar" class="action-col">
                <button type="button" class="btn-secondary row-add-btn" data-add-sku="{sku_esc}"{disabled_attr}>{btn_text}</button>
              </td>
            </tr>
            """
        )
    return "\n".join(rows)


def render_html(catalog: list[dict], db_status: str, gcs_status: str) -> str:
    items = _normalize_catalog(catalog)
    db_state, db_tag, gcs_state, gcs_tag = _classify_status(db_status, gcs_status)
    compute_state = "warn" if db_state == "warn" or gcs_state == "warn" else db_state
    compute_tag = "DEGRADADO" if compute_state == "warn" else ("ACTIVO" if compute_state == "ok" else "LOCAL")

    categories: list[str] = []
    for item in items:
        if item["category"] not in categories:
            categories.append(item["category"])

    filter_buttons = ['<button type="button" class="filter-btn is-active" data-category="ALL" aria-pressed="true">Todos</button>']
    for cat in categories:
        cat_esc = html.escape(cat, quote=True)
        filter_buttons.append(
            f'<button type="button" class="filter-btn" data-category="{cat_esc}" aria-pressed="false">{cat_esc}</button>'
        )

    flagship_html = _render_flagship_block(items[0] if items else None)
    rows_html = _render_catalog_rows(items)
    initial_empty_hidden = " hidden" if items else ""

    catalog_json = (
        json.dumps(items, ensure_ascii=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    inst_esc = html.escape(INSTANCE_NAME, quote=True)
    zone_esc = html.escape(INSTANCE_ZONE, quote=True)
    proj_esc = html.escape(PROJECT_ID, quote=True)
    db_esc = html.escape(db_status, quote=True)
    gcs_esc = html.escape(gcs_status, quote=True)
    total_count = len(items)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AndesRetail S.A. | Catálogo Cyber Days en GCP</title>
  <script>
    (function () {{
      var saved = null;
      try {{ saved = localStorage.getItem("andesretail-theme"); }} catch (e) {{}}
      var theme = (saved === "light" || saved === "dark")
        ? saved
        : (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      document.documentElement.setAttribute("data-theme", theme);
    }})();
  </script>
  <style>
    :root {{
      --bg: #F6F5F0;
      --surface: #FFFFFF;
      --ink: #161615;
      --muted: #52524E;
      --border: #DCD9D0;
      --control-border: #78756E;
      --accent: #9A3412;
      --accent-fill: #9A3412;
      --accent-hover: #7C2D12;
      --accent-ink: #FFFFFF;
      --ok: #15803D;
      --warn: #B45309;
      --focus: #9A3412;
      --font-editorial: Georgia, "Palatino Linotype", "Book Antiqua", serif;
      --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --radius-sm: 2px;
      --radius-md: 4px;
    }}

    :root[data-theme="dark"] {{
      --bg: #141413;
      --surface: #1D1C1A;
      --ink: #F4F2EC;
      --muted: #B8B5AC;
      --border: #383632;
      --control-border: #8E8A80;
      --accent: #FB923C;
      --accent-fill: #F97316;
      --accent-hover: #FB923C;
      --accent-ink: #141413;
      --ok: #4ADE80;
      --warn: #FBBF24;
      --focus: #FB923C;
    }}

    @media (prefers-color-scheme: dark) {{
      :root:not([data-theme="light"]) {{
        --bg: #141413;
        --surface: #1D1C1A;
        --ink: #F4F2EC;
        --muted: #B8B5AC;
        --border: #383632;
        --control-border: #8E8A80;
        --accent: #FB923C;
        --accent-fill: #F97316;
        --accent-hover: #FB923C;
        --accent-ink: #141413;
        --ok: #4ADE80;
        --warn: #FBBF24;
        --focus: #FB923C;
      }}
    }}

    *, *::before, *::after {{
      box-sizing: border-box;
    }}

    html {{
      font-size: 16px;
      background: var(--bg);
      color: var(--ink);
    }}

    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.5;
      overflow-x: hidden;
    }}

    a {{
      color: var(--accent);
      text-decoration-thickness: 1.5px;
      text-underline-offset: 3px;
    }}

    a:hover {{
      color: var(--accent-hover);
    }}

    :focus-visible {{
      outline: 2px solid var(--focus);
      outline-offset: 2px;
    }}

    [hidden] {{
      display: none !important;
    }}

    button, input {{
      font: inherit;
      color: inherit;
    }}

    .skip-link {{
      position: absolute;
      left: 1rem;
      top: -120px;
      z-index: 100;
      background: var(--accent-fill);
      color: var(--accent-ink);
      padding: 0.75rem 1rem;
      font-weight: 600;
      text-decoration: none;
      border-radius: var(--radius-sm);
    }}

    .skip-link:focus {{
      top: 0.75rem;
    }}

    .sr-only {{
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }}

    .tabular {{
      font-variant-numeric: tabular-nums;
    }}

    .mono-id {{
      font-family: var(--font-mono);
      font-size: 0.85rem;
      color: var(--muted);
      overflow-wrap: anywhere;
    }}

    .muted-copy {{
      color: var(--muted);
      margin: 0;
    }}

    .page-shell {{
      max-width: 1220px;
      margin: 0 auto;
      padding: 1rem 1rem 2.5rem;
    }}

    /* Top utility strip */
    .utility-bar {{
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      padding-bottom: 1rem;
      border-bottom: 2px solid var(--ink);
      margin-bottom: 1.5rem;
    }}

    .utility-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      flex-wrap: wrap;
    }}

    .brand-mark {{
      font-family: var(--font-editorial);
      font-size: clamp(1.2rem, 2.4vw, 1.45rem);
      font-weight: 700;
      letter-spacing: -0.01em;
      color: var(--ink);
      text-decoration: none;
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }}

    .utility-nav {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
    }}

    .nav-link {{
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0.45rem 0.75rem;
      border: 1px solid var(--control-border);
      border-radius: var(--radius-sm);
      background: var(--surface);
      color: var(--ink);
      text-decoration: none;
      font-size: 0.9rem;
      font-weight: 500;
      transition: border-color 120ms ease, background-color 120ms ease;
    }}

    .nav-link:hover {{
      border-color: var(--accent);
      color: var(--accent);
    }}

    .utility-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }}

    .btn-primary,
    .btn-secondary,
    .btn-ghost,
    .filter-btn,
    .qty-btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 44px;
      min-width: 44px;
      max-width: 100%;
      padding: 0.5rem 0.95rem;
      border-radius: var(--radius-sm);
      cursor: pointer;
      font-weight: 600;
      font-size: 0.92rem;
      line-height: 1.2;
      text-align: center;
      overflow-wrap: anywhere;
      transition: background-color 120ms ease, border-color 120ms ease, color 120ms ease;
    }}

    .btn-primary {{
      background: var(--accent-fill);
      color: var(--accent-ink);
      border: 1px solid var(--accent-fill);
    }}

    .btn-primary:hover:not(:disabled) {{
      background: var(--accent-hover);
      border-color: var(--accent-hover);
    }}

    .btn-secondary {{
      background: var(--surface);
      color: var(--ink);
      border: 1px solid var(--control-border);
    }}

    .btn-secondary:hover:not(:disabled) {{
      border-color: var(--accent);
      color: var(--accent);
    }}

    .btn-ghost {{
      background: transparent;
      color: var(--muted);
      border: 1px solid var(--control-border);
    }}

    .btn-ghost:hover:not(:disabled) {{
      color: var(--ink);
      border-color: var(--ink);
    }}

    button:disabled,
    .btn-primary:disabled,
    .btn-secondary:disabled,
    .btn-ghost:disabled,
    .qty-btn:disabled {{
      background: var(--bg);
      color: var(--muted);
      border-color: var(--control-border);
      cursor: not-allowed;
    }}

    /* Asymmetric Masthead + Infrastructure Ledger */
    .masthead {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 1.5rem;
      margin-bottom: 2rem;
      align-items: start;
    }}

    .masthead > *,
    .flagship > *,
    .catalog-workbench > * {{
      min-width: 0;
    }}

    .masthead-intro h1 {{
      margin: 0 0 0.65rem;
      font-family: var(--font-editorial);
      font-size: clamp(1.65rem, 4.2vw, 2.75rem);
      line-height: 1.1;
      letter-spacing: -0.02em;
      overflow-wrap: anywhere;
    }}

    .masthead-lead {{
      margin: 0 0 1rem;
      color: var(--muted);
      max-width: 58ch;
      font-size: 1rem;
    }}

    .active-node-line {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem 0.85rem;
      padding: 0.75rem 0.9rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      font-size: 0.92rem;
    }}

    .probe-feedback {{
      margin: 0.6rem 0 0;
      min-height: 1.35rem;
      font-size: 0.88rem;
      color: var(--muted);
    }}

    .probe-feedback.is-error {{
      color: var(--warn);
      font-weight: 600;
    }}

    .infra-ledger {{
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-md);
      padding: 1rem 1.1rem;
    }}

    .infra-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.5rem;
      flex-wrap: wrap;
      padding-bottom: 0.65rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 0.4rem;
    }}

    .infra-header h2 {{
      margin: 0;
      font-size: 1rem;
      font-weight: 700;
    }}

    .ledger-rows {{
      list-style: none;
      margin: 0;
      padding: 0;
    }}

    .ledger-row {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.75rem;
      padding: 0.65rem 0;
      border-bottom: 1px solid var(--border);
    }}

    .ledger-row > div {{
      min-width: 0;
      flex: 1 1 160px;
    }}

    .ledger-row:last-child {{
      border-bottom: 0;
      padding-bottom: 0.15rem;
    }}

    .ledger-key {{
      font-size: 0.86rem;
      color: var(--muted);
      font-weight: 600;
      min-width: 0;
    }}

    .ledger-val {{
      font-size: 0.86rem;
      margin-top: 0.15rem;
      overflow-wrap: anywhere;
    }}

    .state-mark {{
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      font-size: 0.8rem;
      font-weight: 700;
      padding: 0.2rem 0.5rem;
      border: 1px solid currentColor;
      border-radius: var(--radius-sm);
      white-space: nowrap;
      flex-shrink: 0;
    }}

    .state-mark .state-dot {{
      width: 7px;
      height: 7px;
      border-radius: var(--radius-sm);
      background: currentColor;
    }}

    .state-ok {{
      color: var(--ok);
    }}

    .state-warn {{
      color: var(--warn);
    }}

    .state-neutral {{
      color: var(--muted);
    }}

    /* Flagship SKU #1 */
    .flagship {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 1.25rem;
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-top: 3px solid var(--accent-fill);
      border-radius: var(--radius-md);
      padding: 1.25rem;
      margin-bottom: 2.25rem;
    }}

    .flagship-meta {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.65rem;
      margin-bottom: 0.65rem;
    }}

    .tag {{
      display: inline-block;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--ink);
      background: var(--bg);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-sm);
      padding: 0.2rem 0.55rem;
    }}

    .flagship h2 {{
      margin: 0 0 0.5rem;
      font-family: var(--font-editorial);
      font-size: clamp(1.35rem, 2.8vw, 1.85rem);
      line-height: 1.2;
    }}

    .flagship-stock {{
      margin: 0;
      color: var(--muted);
      font-size: 0.94rem;
    }}

    .flagship-action {{
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.85rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
    }}

    .price-caption {{
      display: block;
      font-size: 0.82rem;
      color: var(--muted);
      margin-bottom: 0.2rem;
    }}

    .flagship-price {{
      font-size: clamp(1.6rem, 3vw, 2.05rem);
      font-weight: 700;
      color: var(--ink);
      letter-spacing: -0.01em;
    }}

    .flagship-quote-note {{
      margin: 0;
      min-height: 1.25rem;
      font-size: 0.85rem;
      color: var(--muted);
    }}

    /* Workbench: Catalog + Cotizador */
    .catalog-workbench {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 2rem;
      align-items: start;
    }}

    .section-head {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.75rem;
      flex-wrap: wrap;
      margin-bottom: 1rem;
    }}

    .section-head h2 {{
      margin: 0;
      font-family: var(--font-editorial);
      font-size: clamp(1.35rem, 2.5vw, 1.65rem);
    }}

    .catalog-count {{
      font-size: 0.9rem;
      color: var(--muted);
    }}

    .toolbar {{
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
      margin-bottom: 1rem;
    }}

    .search-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: flex-end;
    }}

    .search-field {{
      flex: 1 1 240px;
      min-width: 0;
    }}

    .search-field label {{
      display: block;
      font-size: 0.86rem;
      font-weight: 600;
      margin-bottom: 0.35rem;
    }}

    .search-field input {{
      width: 100%;
      min-height: 44px;
      padding: 0.5rem 0.75rem;
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-sm);
      color: var(--ink);
    }}

    .filter-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }}

    .filter-btn {{
      background: var(--surface);
      color: var(--ink);
      border: 1px solid var(--control-border);
      font-weight: 500;
    }}

    .filter-btn:hover {{
      border-color: var(--accent);
      color: var(--accent);
    }}

    .filter-btn.is-active {{
      background: var(--ink);
      color: var(--surface);
      border-color: var(--ink);
      font-weight: 600;
    }}

    .status-banner {{
      padding: 0.9rem 1rem;
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-sm);
      margin-bottom: 1rem;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
    }}

    .status-banner[hidden] {{
      display: none;
    }}

    .status-banner-warn {{
      border-color: var(--warn);
      color: var(--ink);
    }}

    .status-banner-warn strong {{
      color: var(--warn);
    }}

    /* Responsive Ledger Table */
    .table-wrap {{
      width: 100%;
    }}

    .catalog-table {{
      width: 100%;
      border-collapse: collapse;
    }}

    /* Mobile-first stacked rows (zero horizontal scroll at 375px) */
    .catalog-table thead {{
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
    }}

    .catalog-table tbody {{
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }}

    .catalog-table tr {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 0.45rem 0.75rem;
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-md);
      padding: 0.9rem;
    }}

    .catalog-table td {{
      display: block;
      min-width: 0;
      padding: 0;
      overflow-wrap: anywhere;
    }}

    .catalog-table td[data-label="Producto"] {{
      grid-column: 1 / -1;
    }}

    .catalog-table td[data-label="Cotizar"] {{
      grid-column: 1 / -1;
      padding-top: 0.35rem;
    }}

    .catalog-table td[data-label="Cotizar"] .row-add-btn {{
      width: 100%;
    }}

    .catalog-table td[data-label="Precio (PEN)"] {{
      text-align: right;
    }}

    .prod-name {{
      font-weight: 600;
      font-size: 1rem;
      color: var(--ink);
    }}

    .prod-cat {{
      font-size: 0.85rem;
      color: var(--muted);
      margin-top: 0.1rem;
    }}

    .row-price {{
      font-weight: 700;
      font-size: 1.02rem;
      color: var(--ink);
    }}

    .stock-ok {{
      color: var(--ok);
      font-weight: 600;
      font-size: 0.88rem;
    }}

    .stock-warn {{
      color: var(--warn);
      font-weight: 600;
      font-size: 0.88rem;
    }}

    /* Cotizador Rapido */
    .cotizador {{
      background: var(--surface);
      border: 1px solid var(--control-border);
      border-radius: var(--radius-md);
      padding: 1.15rem;
    }}

    .cotizador-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      padding-bottom: 0.75rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 0.9rem;
    }}

    .cotizador-head h2 {{
      margin: 0;
      font-family: var(--font-editorial);
      font-size: 1.3rem;
    }}

    .quote-empty {{
      padding: 1rem 0;
      color: var(--muted);
      font-size: 0.92rem;
    }}

    .quote-list {{
      list-style: none;
      margin: 0 0 1rem;
      padding: 0;
    }}

    .quote-item {{
      padding: 0.75rem 0;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 0.55rem;
    }}

    .quote-item-top {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.65rem;
    }}

    .quote-item-name {{
      font-weight: 600;
      font-size: 0.94rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }}

    .quote-item-controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
    }}

    .stepper {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
    }}

    .qty-btn {{
      padding: 0;
      background: var(--surface);
      border: 1px solid var(--control-border);
      color: var(--ink);
      font-weight: 700;
    }}

    .qty-btn:hover:not(:disabled) {{
      border-color: var(--accent);
      color: var(--accent);
    }}

    .qty-val {{
      min-width: 2rem;
      text-align: center;
      font-weight: 700;
    }}

    .quote-totals {{
      border-top: 2px solid var(--ink);
      padding-top: 0.8rem;
      margin-bottom: 0.95rem;
    }}

    .total-row {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      padding: 0.25rem 0;
      font-size: 0.94rem;
    }}

    .total-row-grand {{
      margin-top: 0.35rem;
      padding-top: 0.5rem;
      border-top: 1px solid var(--border);
      font-size: 1.15rem;
      font-weight: 700;
    }}

    .quote-actions {{
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }}

    .quote-actions .btn-primary {{
      width: 100%;
    }}

    .quote-hint {{
      margin: 0.2rem 0 0;
      font-size: 0.82rem;
      color: var(--muted);
    }}

    .quote-feedback {{
      margin: 0.35rem 0 0;
      min-height: 1.2rem;
      font-size: 0.85rem;
      color: var(--ok);
      font-weight: 600;
    }}

    .quote-feedback.is-warn {{
      color: var(--warn);
    }}

    /* Footer */
    .site-footer {{
      margin-top: 3rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      font-size: 0.85rem;
      color: var(--muted);
    }}

    .footer-links {{
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
    }}

    .footer-links a {{
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }}

    /* Tablet breakpoint (>= 680px) */
    @media (min-width: 680px) {{
      .page-shell {{
        padding: 1.25rem 1.5rem 3rem;
      }}

      .utility-bar {{
        flex-direction: row;
        justify-content: space-between;
        align-items: center;
      }}

      .flagship {{
        grid-template-columns: 1.45fr 1fr;
        gap: 1.75rem;
        padding: 1.5rem;
      }}

      .flagship-action {{
        border-top: 0;
        border-left: 1px solid var(--border);
        padding-top: 0;
        padding-left: 1.5rem;
      }}

      /* Switch catalog from stacked blocks to clean ledger table */
      .table-wrap {{
        background: var(--surface);
        border: 1px solid var(--control-border);
        border-radius: var(--radius-md);
      }}

      .catalog-table thead {{
        position: static;
        width: auto;
        height: auto;
        overflow: visible;
        clip: auto;
        white-space: normal;
      }}

      .catalog-table th {{
        text-align: left;
        padding: 0.75rem 0.9rem;
        font-size: 0.84rem;
        font-weight: 700;
        color: var(--muted);
        border-bottom: 2px solid var(--ink);
      }}

      .catalog-table th.num-col {{
        text-align: right;
      }}

      .catalog-table tbody {{
        display: table-row-group;
      }}

      .catalog-table tr {{
        display: table-row;
        border: 0;
        border-radius: 0;
        padding: 0;
      }}

      .catalog-table td {{
        display: table-cell;
        padding: 0.8rem 0.9rem;
        border-bottom: 1px solid var(--border);
        vertical-align: middle;
      }}

      .catalog-table tbody tr:last-child td {{
        border-bottom: 0;
      }}

      .catalog-table td[data-label="Cotizar"] {{
        padding-top: 0.8rem;
        text-align: right;
      }}

      .catalog-table td[data-label="Cotizar"] .row-add-btn {{
        width: auto;
      }}

      .catalog-table td.num-col {{
        text-align: right;
        white-space: nowrap;
      }}
    }}

    /* Desktop breakpoint (>= 980px) */
    @media (min-width: 980px) {{
      .masthead {{
        grid-template-columns: 1.35fr 1fr;
        gap: 2rem;
      }}

      .catalog-workbench {{
        grid-template-columns: minmax(0, 1.75fr) minmax(300px, 1fr);
        gap: 1.75rem;
      }}

      .cotizador {{
        position: sticky;
        top: 1rem;
      }}
    }}

    @media (prefers-reduced-motion: reduce) {{
      * {{
        transition: none !important;
      }}
    }}
  </style>
</head>
<body id="top">
  <a class="skip-link" href="#main-content">Saltar al catálogo</a>

  <div class="page-shell">
    <header class="utility-bar">
      <div class="utility-top">
        <a class="brand-mark" href="#top">AndesRetail S.A.</a>
        <nav class="utility-nav" aria-label="Navegación principal">
          <a class="nav-link" href="/api/catalog">API Catálogo</a>
          <a class="nav-link" href="/health">Estado /health</a>
          <a class="nav-link" href="#cotizador">Cotizador (<span id="nav-cart-count" class="tabular">0</span>)</a>
        </nav>
      </div>
      <div class="utility-actions">
        <button type="button" class="btn-secondary" id="probe-mig-btn">Probar balanceo MIG</button>
        <button type="button" class="btn-ghost" id="theme-toggle" aria-pressed="false">Modo oscuro</button>
      </div>
    </header>

    <main id="main-content" tabindex="-1">
      <section class="masthead" aria-labelledby="page-title">
        <div class="masthead-intro">
          <h1 id="page-title">AndesRetail Cyber Days</h1>
          <p class="masthead-lead">
            Precios vigentes en soles (PEN) servidos desde réplicas en Google Cloud Platform. Cada carga consulta el catálogo en Cloud SQL y verifica el repositorio en Cloud Storage.
          </p>
          <div class="active-node-line">
            <span>Nodo activo:</span>
            <strong id="active-instance">{inst_esc}</strong>
            <span>en zona</span>
            <span class="mono-id" id="active-zone">{zone_esc}</span>
          </div>
          <p class="probe-feedback" id="mig-probe-feedback" aria-live="polite"></p>
        </div>

        <aside class="infra-ledger" aria-labelledby="infra-heading">
          <div class="infra-header">
            <h2 id="infra-heading">Infraestructura Cloud Activa</h2>
            <span class="mono-id">{proj_esc}</span>
          </div>
          <ul class="ledger-rows">
            <li class="ledger-row">
              <div>
                <div class="ledger-key">Instancia y zona Compute</div>
                <div class="ledger-val mono-id" id="ledger-compute">{inst_esc} ({zone_esc})</div>
              </div>
              <span class="state-mark state-{compute_state}" id="ledger-compute-badge">
                <span class="state-dot" aria-hidden="true"></span>
                <span id="ledger-compute-label">{compute_tag}</span>
              </span>
            </li>
            <li class="ledger-row">
              <div>
                <div class="ledger-key">Cloud SQL (IP privada)</div>
                <div class="ledger-val" id="ledger-db">{db_esc}</div>
              </div>
              <span class="state-mark state-{db_state}" id="ledger-db-badge">
                <span class="state-dot" aria-hidden="true"></span>
                <span id="ledger-db-label">{db_tag}</span>
              </span>
            </li>
            <li class="ledger-row">
              <div>
                <div class="ledger-key">Bucket Cloud Storage</div>
                <div class="ledger-val" id="ledger-gcs">{gcs_esc}</div>
              </div>
              <span class="state-mark state-{gcs_state}" id="ledger-gcs-badge">
                <span class="state-dot" aria-hidden="true"></span>
                <span id="ledger-gcs-label">{gcs_tag}</span>
              </span>
            </li>
          </ul>
        </aside>
      </section>

      {flagship_html}

      <section class="catalog-workbench" aria-labelledby="catalog-heading">
        <div class="catalog-panel">
          <div class="section-head">
            <h2 id="catalog-heading">Catálogo Cyber Days</h2>
            <span class="catalog-count tabular" id="catalog-count">{total_count} de {total_count} productos</span>
          </div>

          <div class="toolbar">
            <div class="search-row">
              <div class="search-field">
                <label for="catalog-search">Buscar por SKU o nombre</label>
                <input id="catalog-search" type="search" placeholder="Ej. AR-102 o Monitor" autocomplete="off" />
              </div>
              <button type="button" class="btn-ghost" id="search-clear-btn" hidden>Limpiar búsqueda</button>
            </div>
            <div class="filter-group" id="category-filters" role="group" aria-label="Filtrar por categoría">
              {"".join(filter_buttons)}
            </div>
          </div>

          <div class="status-banner" id="catalog-loading" role="status" aria-live="polite" hidden>
            <span>Consultando <code>/api/catalog</code> en el balanceador de carga...</span>
          </div>

          <div class="status-banner status-banner-warn" id="catalog-error" role="alert" hidden>
            <div>
              <strong>Error de conexión:</strong>
              <span id="catalog-error-msg">No se pudo consultar /api/catalog.</span>
            </div>
            <button type="button" class="btn-secondary" id="retry-fetch-btn">Reintentar</button>
          </div>

          <div class="table-wrap" id="catalog-table-wrap">
            <table class="catalog-table">
              <caption class="sr-only">Listado de productos disponibles de AndesRetail S.A. con precio en soles</caption>
              <thead>
                <tr>
                  <th scope="col">SKU</th>
                  <th scope="col">Producto</th>
                  <th scope="col" class="num-col">Stock</th>
                  <th scope="col" class="num-col">Precio (PEN)</th>
                  <th scope="col" class="num-col">Acción</th>
                </tr>
              </thead>
              <tbody id="catalog-tbody">
                {rows_html}
              </tbody>
            </table>
          </div>

          <div class="status-banner" id="catalog-empty"{initial_empty_hidden}>
            <span>Sin resultados para el filtro o búsqueda actual.</span>
            <button type="button" class="btn-secondary" id="reset-filters-btn">Restablecer filtros</button>
          </div>
        </div>

        <aside class="cotizador" id="cotizador" aria-labelledby="cotizador-heading" tabindex="-1">
          <div class="cotizador-head">
            <h2 id="cotizador-heading">Cotizador Rápido</h2>
            <button type="button" class="btn-ghost" id="clear-quote-btn" disabled>Vaciar</button>
          </div>

          <div class="quote-empty" id="quote-empty">
            Ningún SKU agregado. Selecciona un producto del catálogo para calcular subtotal e IGV.
          </div>

          <ul class="quote-list" id="quote-list" hidden></ul>

          <div class="quote-totals">
            <div class="total-row">
              <span>Subtotal</span>
              <span class="tabular" id="quote-subtotal">S/ 0.00</span>
            </div>
            <div class="total-row">
              <span>IGV (18%)</span>
              <span class="tabular" id="quote-igv">S/ 0.00</span>
            </div>
            <div class="total-row total-row-grand">
              <span>Total estimado</span>
              <span class="tabular" id="quote-total">S/ 0.00</span>
            </div>
          </div>

          <div class="quote-actions">
            <button type="button" class="btn-primary" id="copy-quote-btn" disabled>Copiar resumen</button>
            <p class="quote-hint">Atajo de teclado: presiona Esc o Vaciar para reiniciar el cotizador.</p>
            <p class="quote-feedback" id="quote-feedback" aria-live="polite"></p>
          </div>
        </aside>
      </section>
    </main>

    <footer class="site-footer">
      <span>AndesRetail S.A. · Global External HTTP Load Balancer · VPC Custom + Cloud NAT · Cloud SQL MySQL 8.0</span>
      <div class="footer-links">
        <a href="#top">Volver arriba</a>
        <a href="/api/catalog">JSON /api/catalog</a>
        <a href="/health">JSON /health</a>
      </div>
    </footer>
  </div>

  <script id="catalog-data" type="application/json">{catalog_json}</script>
  <script>
    (function () {{
      var state = {{
        items: [],
        query: "",
        category: "ALL",
        cart: {{}},
        probeCount: 0,
        activeInstance: {json.dumps(INSTANCE_NAME)},
        activeZone: {json.dumps(INSTANCE_ZONE)}
      }};

      try {{
        var raw = document.getElementById("catalog-data").textContent || "[]";
        state.items = JSON.parse(raw);
      }} catch (err) {{
        state.items = [];
      }}

      var els = {{
        themeToggle: document.getElementById("theme-toggle"),
        probeBtn: document.getElementById("probe-mig-btn"),
        probeFeedback: document.getElementById("mig-probe-feedback"),
        activeInstance: document.getElementById("active-instance"),
        activeZone: document.getElementById("active-zone"),
        ledgerCompute: document.getElementById("ledger-compute"),
        ledgerComputeBadge: document.getElementById("ledger-compute-badge"),
        ledgerComputeLabel: document.getElementById("ledger-compute-label"),
        ledgerDb: document.getElementById("ledger-db"),
        ledgerDbBadge: document.getElementById("ledger-db-badge"),
        ledgerDbLabel: document.getElementById("ledger-db-label"),
        ledgerGcsBadge: document.getElementById("ledger-gcs-badge"),
        flagshipAddBtn: document.getElementById("flagship-add-btn"),
        flagshipNote: document.getElementById("flagship-quote-note"),
        searchInput: document.getElementById("catalog-search"),
        searchClearBtn: document.getElementById("search-clear-btn"),
        categoryFilters: document.getElementById("category-filters"),
        catalogCount: document.getElementById("catalog-count"),
        catalogLoading: document.getElementById("catalog-loading"),
        catalogError: document.getElementById("catalog-error"),
        catalogErrorMsg: document.getElementById("catalog-error-msg"),
        retryFetchBtn: document.getElementById("retry-fetch-btn"),
        catalogTableWrap: document.getElementById("catalog-table-wrap"),
        catalogTbody: document.getElementById("catalog-tbody"),
        catalogEmpty: document.getElementById("catalog-empty"),
        resetFiltersBtn: document.getElementById("reset-filters-btn"),
        navCartCount: document.getElementById("nav-cart-count"),
        cotizador: document.getElementById("cotizador"),
        clearQuoteBtn: document.getElementById("clear-quote-btn"),
        quoteEmpty: document.getElementById("quote-empty"),
        quoteList: document.getElementById("quote-list"),
        quoteSubtotal: document.getElementById("quote-subtotal"),
        quoteIgv: document.getElementById("quote-igv"),
        quoteTotal: document.getElementById("quote-total"),
        copyQuoteBtn: document.getElementById("copy-quote-btn"),
        quoteFeedback: document.getElementById("quote-feedback")
      }};

      function normalizeText(str) {{
        return String(str || "")
          .toLowerCase()
          .normalize("NFD")
          .replace(/[\\u0300-\\u036f]/g, "");
      }}

      function formatPen(amount) {{
        return "S/ " + Number(amount || 0).toLocaleString("en-US", {{
          minimumFractionDigits: 2,
          maximumFractionDigits: 2
        }});
      }}

      function findItem(sku) {{
        for (var i = 0; i < state.items.length; i++) {{
          if (state.items[i].id === sku) return state.items[i];
        }}
        return null;
      }}

      function syncThemeButton() {{
        var current = document.documentElement.getAttribute("data-theme") || "light";
        var isDark = current === "dark";
        els.themeToggle.setAttribute("aria-pressed", isDark ? "true" : "false");
        els.themeToggle.textContent = isDark ? "Modo claro" : "Modo oscuro";
        els.themeToggle.setAttribute(
          "aria-label",
          isDark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"
        );
      }}

      function toggleTheme() {{
        var current = document.documentElement.getAttribute("data-theme") || "light";
        var next = current === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", next);
        try {{ localStorage.setItem("andesretail-theme", next); }} catch (e) {{}}
        syncThemeButton();
      }}

      function setBadgeState(badgeEl, labelEl, level, text) {{
        badgeEl.className = "state-mark state-" + level;
        labelEl.textContent = text;
      }}

      function renderCategories() {{
        var cats = [];
        for (var i = 0; i < state.items.length; i++) {{
          var c = state.items[i].category || "General";
          if (cats.indexOf(c) === -1) cats.push(c);
        }}
        if (state.category !== "ALL" && cats.indexOf(state.category) === -1) {{
          state.category = "ALL";
        }}
        els.categoryFilters.textContent = "";
        var allBtn = document.createElement("button");
        allBtn.type = "button";
        allBtn.className = "filter-btn" + (state.category === "ALL" ? " is-active" : "");
        allBtn.setAttribute("data-category", "ALL");
        allBtn.setAttribute("aria-pressed", state.category === "ALL" ? "true" : "false");
        allBtn.textContent = "Todos";
        els.categoryFilters.appendChild(allBtn);

        for (var j = 0; j < cats.length; j++) {{
          var btn = document.createElement("button");
          btn.type = "button";
          var active = state.category === cats[j];
          btn.className = "filter-btn" + (active ? " is-active" : "");
          btn.setAttribute("data-category", cats[j]);
          btn.setAttribute("aria-pressed", active ? "true" : "false");
          btn.textContent = cats[j];
          els.categoryFilters.appendChild(btn);
        }}
      }}

      function renderCatalog() {{
        var q = normalizeText(state.query.trim());
        var filtered = [];
        for (var i = 0; i < state.items.length; i++) {{
          var item = state.items[i];
          var catOk = state.category === "ALL" || item.category === state.category;
          var textOk = !q ||
            normalizeText(item.id).indexOf(q) !== -1 ||
            normalizeText(item.name).indexOf(q) !== -1 ||
            normalizeText(item.category).indexOf(q) !== -1;
          if (catOk && textOk) filtered.push(item);
        }}

        els.searchClearBtn.hidden = !state.query;
        els.catalogCount.textContent = filtered.length + " de " + state.items.length + " productos";

        els.catalogTbody.textContent = "";
        if (filtered.length === 0) {{
          els.catalogTableWrap.hidden = true;
          els.catalogEmpty.hidden = false;
          return;
        }}

        els.catalogTableWrap.hidden = false;
        els.catalogEmpty.hidden = true;

        for (var j = 0; j < filtered.length; j++) {{
          var prod = filtered[j];
          var tr = document.createElement("tr");
          tr.setAttribute("data-sku", prod.id);

          var tdSku = document.createElement("td");
          tdSku.setAttribute("data-label", "SKU");
          var skuSpan = document.createElement("span");
          skuSpan.className = "mono-id";
          skuSpan.textContent = prod.id;
          tdSku.appendChild(skuSpan);

          var tdName = document.createElement("td");
          tdName.setAttribute("data-label", "Producto");
          var nameDiv = document.createElement("div");
          nameDiv.className = "prod-name";
          nameDiv.textContent = prod.name;
          var catDiv = document.createElement("div");
          catDiv.className = "prod-cat";
          catDiv.textContent = prod.category;
          tdName.appendChild(nameDiv);
          tdName.appendChild(catDiv);

          var tdStock = document.createElement("td");
          tdStock.setAttribute("data-label", "Stock");
          tdStock.className = "num-col";
          var stockSpan = document.createElement("span");
          stockSpan.className = (prod.stock > 0 ? "stock-ok" : "stock-warn") + " tabular";
          stockSpan.textContent = prod.stock > 0 ? (prod.stock + " uds") : "Agotado";
          tdStock.appendChild(stockSpan);

          var tdPrice = document.createElement("td");
          tdPrice.setAttribute("data-label", "Precio (PEN)");
          tdPrice.className = "num-col";
          var priceSpan = document.createElement("span");
          priceSpan.className = "row-price tabular";
          priceSpan.textContent = formatPen(prod.price_pen);
          tdPrice.appendChild(priceSpan);

          var tdAction = document.createElement("td");
          tdAction.setAttribute("data-label", "Cotizar");
          tdAction.className = "action-col";
          var addBtn = document.createElement("button");
          addBtn.type = "button";
          addBtn.className = "btn-secondary row-add-btn";
          addBtn.setAttribute("data-add-sku", prod.id);
          var inCartQty = state.cart[prod.id] || 0;
          if (prod.stock <= 0) {{
            addBtn.disabled = true;
            addBtn.textContent = "Sin stock";
          }} else {{
            addBtn.textContent = inCartQty > 0 ? ("Agregar (" + inCartQty + ")") : "Agregar";
          }}
          tdAction.appendChild(addBtn);

          tr.appendChild(tdSku);
          tr.appendChild(tdName);
          tr.appendChild(tdStock);
          tr.appendChild(tdPrice);
          tr.appendChild(tdAction);
          els.catalogTbody.appendChild(tr);
        }}
      }}

      function updateFlagship() {{
        var first = state.items[0];
        if (!first || !els.flagshipAddBtn) return;
        var skuEl = document.getElementById("flagship-sku");
        var catEl = document.getElementById("flagship-category");
        var headEl = document.getElementById("flagship-heading");
        var stockEl = document.getElementById("flagship-stock");
        var priceEl = document.getElementById("flagship-price");
        if (skuEl) skuEl.textContent = "SKU " + first.id;
        if (catEl) catEl.textContent = first.category;
        if (headEl) headEl.textContent = first.name;
        if (stockEl) {{
          stockEl.textContent = "Inventario verificado: " +
            (first.stock > 0 ? (first.stock + " unidades disponibles.") : "Agotado en inventario.");
        }}
        if (priceEl) priceEl.textContent = formatPen(first.price_pen);
        els.flagshipAddBtn.setAttribute("data-add-sku", first.id);
        els.flagshipAddBtn.disabled = first.stock <= 0;
        var qty = state.cart[first.id] || 0;
        if (first.stock <= 0) {{
          els.flagshipAddBtn.textContent = "Sin stock disponible";
        }} else {{
          els.flagshipAddBtn.textContent = qty > 0
            ? ("Agregar al cotizador (" + qty + ")")
            : "Agregar al cotizador";
        }}
        if (els.flagshipNote) {{
          els.flagshipNote.textContent = qty > 0 ? ("En cotizador: " + qty + " ud(s).") : "";
        }}
      }}

      function setQuoteFeedback(text, isWarn) {{
        els.quoteFeedback.textContent = text || "";
        els.quoteFeedback.className = "quote-feedback" + (isWarn ? " is-warn" : "");
      }}

      function renderQuote() {{
        var skus = Object.keys(state.cart);
        var totalUnits = 0;
        var subtotal = 0;
        els.quoteList.textContent = "";

        for (var i = 0; i < skus.length; i++) {{
          var sku = skus[i];
          var qty = state.cart[sku];
          var item = findItem(sku);
          if (!item || qty <= 0) continue;

          totalUnits += qty;
          var lineTotal = qty * item.price_pen;
          subtotal += lineTotal;

          var li = document.createElement("li");
          li.className = "quote-item";

          var top = document.createElement("div");
          top.className = "quote-item-top";

          var nameSpan = document.createElement("span");
          nameSpan.className = "quote-item-name";
          nameSpan.textContent = item.name + " (" + item.id + ")";

          var linePrice = document.createElement("span");
          linePrice.className = "tabular";
          linePrice.textContent = formatPen(lineTotal);

          top.appendChild(nameSpan);
          top.appendChild(linePrice);

          var controls = document.createElement("div");
          controls.className = "quote-item-controls";

          var stepper = document.createElement("div");
          stepper.className = "stepper";

          var decBtn = document.createElement("button");
          decBtn.type = "button";
          decBtn.className = "qty-btn";
          decBtn.setAttribute("data-quote-op", "dec");
          decBtn.setAttribute("data-sku", item.id);
          decBtn.setAttribute("aria-label", "Disminuir cantidad de " + item.name);
          decBtn.textContent = "-";

          var qtySpan = document.createElement("span");
          qtySpan.className = "qty-val tabular";
          qtySpan.textContent = String(qty);

          var incBtn = document.createElement("button");
          incBtn.type = "button";
          incBtn.className = "qty-btn";
          incBtn.setAttribute("data-quote-op", "inc");
          incBtn.setAttribute("data-sku", item.id);
          incBtn.setAttribute("aria-label", "Aumentar cantidad de " + item.name);
          incBtn.textContent = "+";
          if (qty >= item.stock) incBtn.disabled = true;

          stepper.appendChild(decBtn);
          stepper.appendChild(qtySpan);
          stepper.appendChild(incBtn);

          var removeBtn = document.createElement("button");
          removeBtn.type = "button";
          removeBtn.className = "btn-ghost";
          removeBtn.setAttribute("data-quote-op", "remove");
          removeBtn.setAttribute("data-sku", item.id);
          removeBtn.setAttribute("aria-label", "Quitar " + item.name + " del cotizador");
          removeBtn.textContent = "Quitar";

          controls.appendChild(stepper);
          controls.appendChild(removeBtn);

          li.appendChild(top);
          li.appendChild(controls);
          els.quoteList.appendChild(li);
        }}

        var igv = subtotal * 0.18;
        var total = subtotal + igv;
        var hasItems = totalUnits > 0;

        els.navCartCount.textContent = String(totalUnits);
        els.quoteEmpty.hidden = hasItems;
        els.quoteList.hidden = !hasItems;
        els.clearQuoteBtn.disabled = !hasItems;
        els.copyQuoteBtn.disabled = !hasItems;
        els.quoteSubtotal.textContent = formatPen(subtotal);
        els.quoteIgv.textContent = formatPen(igv);
        els.quoteTotal.textContent = formatPen(total);
        updateFlagship();
      }}

      function addSku(sku) {{
        var item = findItem(sku);
        if (!item) return;
        var current = state.cart[sku] || 0;
        if (item.stock <= 0) {{
          setQuoteFeedback("SKU " + sku + " sin stock disponible.", true);
          return;
        }}
        if (current >= item.stock) {{
          setQuoteFeedback("Stock máximo alcanzado para " + sku + " (" + item.stock + " uds).", true);
          return;
        }}
        state.cart[sku] = current + 1;
        setQuoteFeedback("Agregado: " + item.name + ".", false);
        renderCatalog();
        renderQuote();
      }}

      function resetQuote(announceText) {{
        state.cart = {{}};
        setQuoteFeedback(announceText || "", false);
        renderCatalog();
        renderQuote();
      }}

      function copyQuoteSummary() {{
        var skus = Object.keys(state.cart);
        if (skus.length === 0) {{
          setQuoteFeedback("No hay productos para copiar.", true);
          return;
        }}
        var lines = [
          "AndesRetail S.A. | Cotización Cyber Days",
          "Nodo GCP: " + state.activeInstance + " (" + state.activeZone + ")"
        ];
        var subtotal = 0;
        for (var i = 0; i < skus.length; i++) {{
          var item = findItem(skus[i]);
          var qty = state.cart[skus[i]];
          if (!item || qty <= 0) continue;
          var lineTotal = qty * item.price_pen;
          subtotal += lineTotal;
          lines.push("- " + item.id + " | " + item.name + " x" + qty + " = " + formatPen(lineTotal));
        }}
        var igv = subtotal * 0.18;
        lines.push("Subtotal: " + formatPen(subtotal));
        lines.push("IGV (18%): " + formatPen(igv));
        lines.push("Total estimado: " + formatPen(subtotal + igv));
        var payload = lines.join("\\n");

        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(payload).then(function () {{
            setQuoteFeedback("Resumen copiado al portapapeles.", false);
          }}).catch(function () {{
            fallbackCopy(payload);
          }});
        }} else {{
          fallbackCopy(payload);
        }}
      }}

      function fallbackCopy(text) {{
        var area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.left = "-9999px";
        document.body.appendChild(area);
        area.select();
        var copied = false;
        try {{ copied = document.execCommand("copy"); }} catch (e) {{}}
        document.body.removeChild(area);
        setQuoteFeedback(
          copied ? "Resumen copiado al portapapeles." : "No fue posible acceder al portapapeles.",
          !copied
        );
      }}

      function probeMig() {{
        els.probeBtn.disabled = true;
        els.probeBtn.setAttribute("aria-busy", "true");
        els.probeBtn.textContent = "Consultando nodo...";
        els.catalogLoading.hidden = false;
        els.catalogError.hidden = true;
        els.probeFeedback.className = "probe-feedback";
        els.probeFeedback.textContent = "Ejecutando GET /api/catalog sin caché...";

        var started = performance.now();
        fetch("/api/catalog", {{ cache: "no-store" }})
          .then(function (resp) {{
            if (!resp.ok) {{
              throw new Error("HTTP " + resp.status);
            }}
            return resp.json();
          }})
          .then(function (data) {{
            var elapsedMs = Math.round(performance.now() - started);
            state.probeCount += 1;
            state.activeInstance = data.instance || state.activeInstance;
            state.activeZone = data.zone || state.activeZone;

            els.activeInstance.textContent = state.activeInstance;
            els.activeZone.textContent = state.activeZone;
            els.ledgerCompute.textContent = state.activeInstance + " (" + state.activeZone + ")";

            var dbStr = String(data.db || "");
            var gcsWarn = els.ledgerGcsBadge.classList.contains("state-warn");
            els.ledgerDb.textContent = dbStr;
            if (dbStr.indexOf("CONECTADO") === 0) {{
              setBadgeState(els.ledgerDbBadge, els.ledgerDbLabel, "ok", "ACTIVO");
              setBadgeState(
                els.ledgerComputeBadge,
                els.ledgerComputeLabel,
                gcsWarn ? "warn" : "ok",
                gcsWarn ? "DEGRADADO" : "ACTIVO"
              );
            }} else if (dbStr.indexOf("FALLBACK") === 0) {{
              setBadgeState(els.ledgerDbBadge, els.ledgerDbLabel, "warn", "FALLBACK");
              setBadgeState(els.ledgerComputeBadge, els.ledgerComputeLabel, "warn", "DEGRADADO");
            }} else {{
              setBadgeState(els.ledgerDbBadge, els.ledgerDbLabel, "neutral", "LOCAL");
              setBadgeState(
                els.ledgerComputeBadge,
                els.ledgerComputeLabel,
                gcsWarn ? "warn" : "neutral",
                gcsWarn ? "DEGRADADO" : "LOCAL"
              );
            }}

            if (Array.isArray(data.items)) {{
              state.items = data.items.map(function (it) {{
                return {{
                  id: String(it.id || ""),
                  name: String(it.name || ""),
                  category: String(it.category || "General"),
                  price_pen: Math.round(Number(it.price_pen || 0) * 100) / 100,
                  stock: Math.max(0, parseInt(it.stock || 0, 10))
                }};
              }});
              renderCategories();
              renderCatalog();
              renderQuote();
            }}

            els.probeFeedback.textContent =
              "Consulta #" + state.probeCount + ": " + state.activeInstance +
              " (" + state.activeZone + ") respondió en " + elapsedMs + " ms · " +
              state.items.length + " SKUs.";
          }})
          .catch(function (err) {{
            var msg = "Error al consultar /api/catalog (" + (err && err.message ? err.message : "red") + ").";
            els.probeFeedback.className = "probe-feedback is-error";
            els.probeFeedback.textContent = msg;
            els.catalogErrorMsg.textContent = msg;
            els.catalogError.hidden = false;
          }})
          .finally(function () {{
            els.catalogLoading.hidden = true;
            els.probeBtn.disabled = false;
            els.probeBtn.removeAttribute("aria-busy");
            els.probeBtn.textContent = "Probar balanceo MIG";
          }});
      }}

      els.themeToggle.addEventListener("click", toggleTheme);
      els.probeBtn.addEventListener("click", probeMig);
      els.retryFetchBtn.addEventListener("click", probeMig);

      els.searchInput.addEventListener("input", function (ev) {{
        state.query = ev.target.value;
        renderCatalog();
      }});

      els.searchInput.addEventListener("keydown", function (ev) {{
        if (ev.key === "Escape" && state.query) {{
          ev.preventDefault();
          ev.stopPropagation();
          state.query = "";
          els.searchInput.value = "";
          renderCatalog();
        }}
      }});

      els.searchClearBtn.addEventListener("click", function () {{
        state.query = "";
        els.searchInput.value = "";
        renderCatalog();
        els.searchInput.focus();
      }});

      els.categoryFilters.addEventListener("click", function (ev) {{
        var btn = ev.target.closest("button[data-category]");
        if (!btn) return;
        state.category = btn.getAttribute("data-category") || "ALL";
        renderCategories();
        renderCatalog();
      }});

      els.resetFiltersBtn.addEventListener("click", function () {{
        state.query = "";
        state.category = "ALL";
        els.searchInput.value = "";
        renderCategories();
        renderCatalog();
        els.searchInput.focus();
      }});

      document.addEventListener("click", function (ev) {{
        var addBtn = ev.target.closest("button[data-add-sku]");
        if (addBtn && !addBtn.disabled) {{
          addSku(addBtn.getAttribute("data-add-sku"));
        }}
      }});

      els.quoteList.addEventListener("click", function (ev) {{
        var btn = ev.target.closest("button[data-quote-op]");
        if (!btn) return;
        var op = btn.getAttribute("data-quote-op");
        var sku = btn.getAttribute("data-sku");
        var item = findItem(sku);
        if (!item) return;
        var cur = state.cart[sku] || 0;
        if (op === "inc") {{
          if (cur < item.stock) {{
            state.cart[sku] = cur + 1;
            setQuoteFeedback("", false);
          }} else {{
            setQuoteFeedback("Stock máximo alcanzado para " + sku + ".", true);
          }}
        }} else if (op === "dec") {{
          if (cur <= 1) {{
            delete state.cart[sku];
          }} else {{
            state.cart[sku] = cur - 1;
          }}
          setQuoteFeedback("", false);
        }} else if (op === "remove") {{
          delete state.cart[sku];
          setQuoteFeedback("Eliminado: " + item.name + ".", false);
        }}
        renderCatalog();
        renderQuote();
        if (op === "remove" || (op === "dec" && cur <= 1)) {{
          var nextBtn = els.quoteList.querySelector("button");
          if (nextBtn) {{
            nextBtn.focus();
          }} else {{
            els.cotizador.focus();
          }}
        }}
      }});

      els.clearQuoteBtn.addEventListener("click", function () {{
        resetQuote("Cotizador reiniciado.");
      }});

      els.copyQuoteBtn.addEventListener("click", copyQuoteSummary);

      document.addEventListener("keydown", function (ev) {{
        if (ev.key === "Escape" && ev.target !== els.searchInput) {{
          if (Object.keys(state.cart).length > 0) {{
            resetQuote("Cotizador reiniciado con Esc.");
          }}
        }}
      }});

      syncThemeButton();
      renderCategories();
      renderCatalog();
      renderQuote();
    }})();
  </script>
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
