"""Payments and collections call centre on EDB Postgres Distributed: demo backend.

Serves the UI and a small JSON API. The data lives in a real PGD cluster of three nodes (one per bank site of the
country chosen when the app opens, each node encrypted with TDE on Postgres Extended). The app connects to the node of
its own site and fails over to the nearest surviving one. Stop/Start node, scaling, patching and the major upgrade
drive the node containers through the Docker socket.

Customer issues (phone calls and chats) are answered with the help of AIDB: the resolution table is indexed as an AIDB
knowledge base (pgvector embeddings), a RAG step retrieves the matching resolutions and a model drafts the reply. The AI
only ever *proposes*: a suggestion changes nothing until a human agent approves it.
"""
import collections
import json
import math
import mimetypes
import os
import random
import re
import shlex
import socket
import subprocess
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import psycopg
from psycopg.rows import dict_row

import i18n

STATIC = Path(__file__).parent / "static"
STATE_FILE = Path(os.environ.get("STATE_DIR", "/state")) / "country"
LANG_FILE = STATE_FILE.parent / "lang"
PGUSER = os.environ.get("PGUSER", "postgres")
PGPASSWORD = os.environ.get("PGPASSWORD", "secret")
PGDATABASE = os.environ.get("PGDATABASE", "pgddb")
GROUP = "group-1"
MULTI = "multi:"  # a multi-country network is stored and sent as "multi:es,mx,au": one site per country

# The same countries as the health demo (tools/build_countries.py there): code -> name, flag, view box (lon0, lat0, lon1, lat1),
# phone prefix, tax-id label, five sites (city, lon, lat; the first three form the PGD cluster, the last two are spares for
# "Add node"), first and last names. Used when static/countries.json (copied from the health demo, it also carries the map
# outlines) is missing: the picker and the data are the same, the map then shows the sites on a plain grid.
_C = {
    "es": ("Spain", "🇪🇸", (-10.5, 35.5, 4.8, 44.3), "+34 6", "DNI",
           [("Madrid", -3.70, 40.42), ("Barcelona", 2.17, 41.39), ("Sevilla", -5.98, 37.39), ("Valencia", -0.38, 39.47), ("Bilbao", -2.93, 43.26)],
           "Lucía Álvaro Carmen Pablo Marta Iker Sofía Jorge Elena Hugo Irene Raúl",
           "Navarro Iglesias Ortega Castillo Ferrer Molina Vidal Campos Serrano Lozano Pastor Cano"),
    "pt": ("Portugal", "🇵🇹", (-10.6, 36.6, -5.4, 42.4), "+351 9", "NIF",
           [("Lisbon", -9.14, 38.72), ("Porto", -8.61, 41.15), ("Coimbra", -8.42, 40.21), ("Faro", -7.93, 37.02), ("Braga", -8.42, 41.55)],
           "Inês João Beatriz Tiago Mariana Rúben Matilde Diogo Leonor Nuno Carolina Rui",
           "Carvalho Teixeira Monteiro Pinto Barbosa Nogueira Rocha Azevedo Faria Coelho Sampaio Matos"),
    "fr": ("France", "🇫🇷", (-5.5, 41.0, 9.8, 51.5), "+33 6", "NIR",
           [("Paris", 2.35, 48.86), ("Lyon", 4.84, 45.76), ("Marseille", 5.37, 43.30), ("Toulouse", 1.44, 43.60), ("Lille", 3.06, 50.63)],
           "Camille Louis Manon Hugo Léa Théo Chloé Nathan Inès Lucas Jade Maxime",
           "Lefèvre Moreau Fournier Girard Bonnet Dupuis Lambert Fontaine Rousseau Blanc Garnier Chevalier"),
    "it": ("Italy", "🇮🇹", (6.0, 36.3, 19.0, 47.3), "+39 3", "Codice fiscale",
           [("Rome", 12.50, 41.90), ("Milan", 9.19, 45.46), ("Naples", 14.27, 40.85), ("Turin", 7.69, 45.07), ("Bari", 16.87, 41.12)],
           "Giulia Luca Sara Marco Chiara Matteo Francesca Andrea Elisa Davide Alice Stefano",
           "Bianchi Romano Colombo Ricci Marino Greco Bruno Gallo Conti De-Luca Mancini Costa"),
    "de": ("Germany", "🇩🇪", (5.5, 47.0, 15.5, 55.3), "+49 15", "Versichertennr.",
           [("Berlin", 13.40, 52.52), ("Munich", 11.58, 48.14), ("Hamburg", 9.99, 53.55), ("Frankfurt", 8.68, 50.11), ("Cologne", 6.96, 50.94)],
           "Anna Lukas Laura Jonas Lena Felix Julia Maximilian Katharina Paul Sophie Tim",
           "Schneider Fischer Weber Meyer Wagner Becker Schulz Hoffmann Koch Richter Klein Wolf"),
    "ch": ("Switzerland", "🇨🇭", (5.8, 45.7, 10.6, 47.9), "+41 7", "AHV-Nr.",
           [("Zurich", 8.54, 47.38), ("Geneva", 6.14, 46.20), ("Bern", 7.45, 46.95), ("Basel", 7.59, 47.56), ("Lugano", 8.95, 46.01)],
           "Lea Noah Mia Luca Emma Elias Anna Nico Lara Jan Sarah Reto",
           "Müller Meier Schmid Keller Weber Huber Schneider Steiner Fischer Gerber Brunner Baumann"),
    "gb": ("United Kingdom", "🇬🇧", (-8.6, 49.8, 2.2, 59.0), "+44 7", "NHS number",
           [("London", -0.13, 51.51), ("Manchester", -2.24, 53.48), ("Edinburgh", -3.19, 55.95), ("Birmingham", -1.90, 52.49), ("Cardiff", -3.18, 51.48)],
           "Olivia Oliver Amelia George Isla Harry Ava Jack Emily Noah Grace Charlie",
           "Taylor Davies Evans Thomas Roberts Walker Wright Robinson Thompson Hughes Edwards Green"),
    "ma": ("Morocco", "🇲🇦", (-17.5, 20.5, -0.5, 36.2), "+212 6", "CIN",
           [("Casablanca", -7.59, 33.57), ("Rabat", -6.84, 34.02), ("Marrakech", -8.00, 31.63), ("Tangier", -5.80, 35.76), ("Dakhla", -15.96, 23.68)],
           "Yasmine Youssef Salma Amine Imane Karim Nadia Omar Hajar Bilal Sara Rachid",
           "El-Idrissi Benali Haddad Mansouri Bennani Alaoui Tazi Chraibi Fassi Lahlou Berrada Saidi"),
    "nl": ("Netherlands", "🇳🇱", (3.0, 50.6, 7.5, 53.7), "+31 6", "BSN",
           [("Amsterdam", 4.90, 52.37), ("Rotterdam", 4.48, 51.92), ("Groningen", 6.57, 53.22), ("Eindhoven", 5.47, 51.44), ("Utrecht", 5.12, 52.09)],
           "Emma Daan Julia Sem Sophie Finn Tess Bram Lotte Thijs Noor Ruben",
           "de-Vries Jansen van-den-Berg Bakker Visser Smit Meijer de-Boer Mulder Bos Vos Peters"),
    "eu": ("European Union", "🇪🇺", (-11.0, 34.0, 35.0, 70.0), "+32 4", "Tax id",
           [("Brussels", 4.35, 50.85), ("Madrid", -3.70, 40.42), ("Warsaw", 21.01, 52.23), ("Rome", 12.50, 41.90), ("Stockholm", 18.07, 59.33)],
           "Emma Lucas Sofía Mateo Zofia Jan Giulia Luca Astrid Elias Chloé Noah",
           "Peeters García Kowalski Rossi Lindberg Dubois Nowak Ferrari Andersson Janssens Wiśniewski Moreno"),
    "mx": ("Mexico", "🇲🇽", (-118.5, 14.3, -86.5, 32.8), "+52 1", "CURP",
           [("Mexico City", -99.13, 19.43), ("Guadalajara", -103.35, 20.67), ("Monterrey", -100.32, 25.67), ("Mérida", -89.62, 20.97), ("Tijuana", -117.04, 32.51)],
           "Valentina Santiago Ximena Mateo Regina Emiliano Camila Diego Renata Leonardo Fernanda Axel",
           "Hernández López Martínez González Pérez Ramírez Flores Gómez Morales Jiménez Reyes Cruz"),
    "br": ("Brazil", "🇧🇷", (-74.0, -34.0, -34.0, 5.6), "+55 11 9", "CPF",
           [("São Paulo", -46.63, -23.55), ("Rio de Janeiro", -43.17, -22.91), ("Brasília", -47.93, -15.78), ("Salvador", -38.50, -12.97), ("Manaus", -60.02, -3.12)],
           "Maria Gabriel Alice Miguel Helena Arthur Laura Heitor Manuela Davi Valentina Bernardo",
           "Silva Santos Oliveira Souza Pereira Costa Rodrigues Almeida Nascimento Lima Araújo Ribeiro"),
    "il": ("Israel", "🇮🇱", (34.1, 29.3, 36.0, 33.4), "+972 5", "Teudat Zehut",
           [("Jerusalem", 35.21, 31.77), ("Tel Aviv", 34.78, 32.08), ("Haifa", 34.99, 32.79), ("Beersheba", 34.79, 31.25), ("Eilat", 34.95, 29.56)],
           "Noa Daniel Yael David Maya Itai Tamar Omer Shira Eitan Lior Amit",
           "Cohen Levi Mizrahi Peretz Biton Dahan Avraham Friedman Katz Azoulay Shapiro Golan"),
    "ae": ("United Arab Emirates", "🇦🇪", (51.0, 22.3, 56.6, 26.4), "+971 5", "Emirates ID",
           [("Abu Dhabi", 54.37, 24.45), ("Dubai", 55.27, 25.20), ("Ras Al Khaimah", 55.94, 25.79), ("Al Ain", 55.76, 24.21), ("Fujairah", 56.33, 25.12)],
           "Mohammed Fatima Ahmed Mariam Khalid Aisha Omar Noura Saeed Latifa Hamad Shamsa",
           "Al-Mazrouei Al-Suwaidi Al-Nuaimi Al-Hashimi Al-Shamsi Al-Kaabi Al-Dhaheri Al-Falasi Al-Mansoori Al-Ketbi Al-Marri Al-Zaabi"),
    "sa": ("Saudi Arabia", "🇸🇦", (34.3, 15.8, 56.0, 32.4), "+966 5", "National ID",
           [("Riyadh", 46.68, 24.71), ("Jeddah", 39.17, 21.54), ("Dammam", 50.10, 26.43), ("Medina", 39.61, 24.47), ("Abha", 42.51, 18.22)],
           "Abdullah Nourah Faisal Sarah Fahad Reem Turki Lama Sultan Hessa Nawaf Abeer",
           "Al-Otaibi Al-Qahtani Al-Ghamdi Al-Harbi Al-Zahrani Al-Shehri Al-Dossari Al-Mutairi Al-Anazi Al-Shammari Al-Subaie Al-Rashid"),
    "eg": ("Egypt", "🇪🇬", (24.5, 21.7, 37.0, 31.9), "+20 1", "National ID",
           [("Cairo", 31.24, 30.04), ("Alexandria", 29.92, 31.20), ("Luxor", 32.64, 25.69), ("Aswan", 32.90, 24.09), ("Hurghada", 33.81, 27.26)],
           "Mohamed Nour Ahmed Salma Mahmoud Mariam Youssef Hana Omar Farida Karim Laila",
           "Hassan Ibrahim Mostafa Abdelrahman Farouk Soliman Fahmy Nasser Hegazy Shehata Mansour Gamal"),
    "in": ("India", "🇮🇳", (67.5, 6.0, 98.0, 36.0), "+91 9", "Aadhaar",
           [("Delhi", 77.21, 28.61), ("Mumbai", 72.88, 19.08), ("Chennai", 80.27, 13.08), ("Kolkata", 88.36, 22.57), ("Bengaluru", 77.59, 12.97)],
           "Aarav Ananya Vivaan Diya Arjun Isha Rohan Priya Kabir Meera Aditya Kavya",
           "Sharma Patel Iyer Reddy Nair Gupta Singh Kapoor Mehta Banerjee Desai Joshi"),
    "my": ("Malaysia", "🇲🇾", (99.4, 0.7, 119.5, 7.5), "+60 1", "MyKad",
           [("Kuala Lumpur", 101.69, 3.14), ("George Town", 100.33, 5.41), ("Kota Kinabalu", 116.07, 5.98), ("Johor Bahru", 103.74, 1.49), ("Kuching", 110.35, 1.55)],
           "Muhammad Nur Ahmad Siti Wei Mei Raj Priya Aiman Aisyah Jun Li",
           "Tan Lim Lee Wong Abdullah Ismail Ibrahim Krishnan Rahman Hassan Chong Nair"),
    "au": ("Australia", "🇦🇺", (112.5, -44.5, 154.5, -10.0), "+61 4", "Medicare number",
           [("Sydney", 151.21, -33.87), ("Melbourne", 144.96, -37.81), ("Perth", 115.86, -31.95), ("Brisbane", 153.03, -27.47), ("Adelaide", 138.60, -34.93)],
           "Charlotte Oliver Mia Jack Chloe William Ruby Thomas Matilda Lachlan Isla Cooper",
           "Smith Jones Williams Brown Wilson Taylor Anderson Campbell Mitchell Kelly Ryan Murray"),
}
BUILTIN_COUNTRIES = {
    code: {"code": code, "name": n, "flag": flag, "view": list(view), "phone": phone, "nid": nid,
           "sites": [{"city": c, "lon": lo, "lat": la} for c, lo, la in sites],
           "first": first.split(), "last": [x.replace("-", " ") for x in last.split()], "outline": [], "neighbours": []}
    for code, (n, flag, view, phone, nid, sites, first, last) in _C.items()}
CURRENCY = {"gb": "GBP", "ma": "MAD", "mx": "MXN", "br": "BRL", "il": "ILS", "ae": "AED", "sa": "SAR", "eg": "EGP", "in": "INR",
            "my": "MYR", "au": "AUD"}  # everything else: EUR


def load_json(name, default):
    try:
        return json.loads((STATIC / name).read_text())
    except (OSError, ValueError):
        print(f"static/{name} not found: using the built-in fallback (see README)", flush=True)
        return default


COUNTRIES = load_json("countries.json", BUILTIN_COUNTRIES)
WORLD = load_json("world.json", {})  # coarse outlines: the backdrop of the multi-country map

# Five identical containers: 1-3 form the cluster, 4-5 are spares for "Add node".
NODE_IDS = ["1", "2", "3", "4", "5"]
CORE = NODE_IDS[:3]
NODES = {}  # filled by set_country(): id -> site and container details
KINDS = ("transfer", "supplier", "payroll", "collection", "direct_debit")
STATUSES = ("pending", "executed", "failed", "returned", "rejected")
ACTIONS = ("none", "retry_payment", "recall_payment", "refund_fee", "refund_payment", "revoke_mandate",
           "refund_and_revoke_mandate", "escalate")


def km(a, b):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dl = math.radians(b["lon"] - a["lon"])
    return 6371 * math.acos(min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))


def slug(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().replace(" ", "-")


def resolve_country(code):
    """The country config for a code: one of COUNTRIES, or the config of a multi-country network ("multi:es,mx,au")."""
    if code in COUNTRIES:
        return COUNTRIES[code]
    if not (isinstance(code, str) and code.startswith(MULTI)):
        raise KeyError(code)
    codes = code[len(MULTI):].split(",")
    if not 3 <= len(codes) <= 5 or len(set(codes)) != len(codes) or any(c not in COUNTRIES or c == "eu" for c in codes):
        raise KeyError(code)
    picked = [COUNTRIES[c] for c in codes]
    sites = []
    # the capital (first site) of each country, in the order picked; the first three form the cluster, the rest are spares.
    # With fewer than five countries the spares are filled with the second city of the countries picked.
    for rank in (0, 1):
        for c in picked:
            if len(sites) < 5 and (rank == 0 or len(picked) < 5):
                sites.append({**c["sites"][rank], "country": c["name"], "first": c["first"], "last": c["last"], "phone": c["phone"]})
    lons, lats = [s["lon"] for s in sites], [s["lat"] for s in sites]
    pad_x, pad_y = max(6, (max(lons) - min(lons)) * 0.08), max(6, (max(lats) - min(lats)) * 0.12)
    view = [round(max(-180, min(lons) - pad_x - 4), 1), round(max(-85, min(lats) - pad_y), 1),
            round(min(180, max(lons) + pad_x + 4), 1), round(min(85, max(lats) + pad_y), 1)]
    chosen = set(codes)  # WORLD is keyed by country code, plus "other" for the rest of the world
    rings = lambda keys: [r for k, rs in WORLD.items() if k in keys for r in rs]
    return {"code": code, "multi": True, "name": " · ".join(c["name"] for c in picked), "flag": "🌍", "view": view,
            "phone": picked[0]["phone"], "nid": "Tax id", "sites": sites, "first": picked[0]["first"], "last": picked[0]["last"],
            "outline": rings(chosen), "neighbours": rings(set(WORLD) - chosen), "countries": codes}


def valid_country(code):
    try:
        resolve_country(code)
        return True
    except KeyError:
        return False


def currency_of(code):
    first = code[len(MULTI):].split(",")[0] if isinstance(code, str) and code.startswith(MULTI) else code
    return CURRENCY.get(first, "EUR")


def pack():
    """The texts of the data language of the running cluster (see i18n.py)."""
    return i18n.pack(CFG["lang"])


def set_country(code, lang=None):
    """Name the five nodes after the five sites of the country; remember the data language."""
    c = resolve_country(code)
    lang = lang if lang and i18n.valid_lang(code, lang) else i18n.default_lang(code)
    NODES.clear()
    for i, nid in enumerate(NODE_IDS):
        s = c["sites"][i]
        NODES[nid] = {"id": nid, "city": s["city"], "lon": s["lon"], "lat": s["lat"], "branch": f"{s['city']} branch", "country": s.get("country"),
                      "spare": i >= 3, "host": f"host-{nid}", "container": f"bk-host-{nid}",
                      "node_name": f"node-{slug(s['city'])}"}
    CFG["country"] = code
    CFG["currency"] = currency_of(code)
    CFG["lang"] = lang
    CFG["multilingual"] = i18n.multilingual_embeddings(code, lang)


def placeholder_nodes():
    for nid in NODE_IDS:
        NODES[nid] = {"id": nid, "city": f"Site {nid}", "lon": 0, "lat": 0, "branch": "", "spare": nid not in CORE,
                      "host": f"host-{nid}", "container": f"bk-host-{nid}", "node_name": f"node-{nid}"}


LOCK = threading.Lock()
CFG = {"country": None, "currency": "EUR", "lang": "en", "multilingual": False}
STATE = {"nodes": {}, "boot": "Choose the country of the bank network.", "ready": False, "polled": 0}
CLIENT = {"node": "1"}
OP = {"kind": None, "status": "idle", "node": None, "step": "", "log": [], "steps": [], "started": 0}
SAMPLES = collections.deque(maxlen=90)
STATS = {"ok": 0, "fail": 0, "switches": 0, "last_node": None}
CACHE = {"versions": (0, None)}
placeholder_nodes()


# --------------------------------------------------------------------------- docker / postgres helpers
def sh(*args, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def connect(nid, timeout=2, autocommit=True):
    return psycopg.connect(host=NODES[nid]["host"], user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE,
                           connect_timeout=timeout, autocommit=autocommit, row_factory=dict_row,
                           application_name="bank-app")


def container_running():
    r = sh("docker", "inspect", "-f", "{{.Name}} {{.State.Running}}", *[n["container"] for n in NODES.values()])
    out = {}
    for line in r.stdout.splitlines():
        name, running = line.split()
        out[name.lstrip("/")] = running == "true"
    return out


def has_data(container):
    return sh("docker", "exec", container, "sh", "-c", "ls /var/lib/edb-pge/*/data/PG_VERSION").returncode == 0


# Poll queries carry this comment so Monitoring can leave the app's own bookkeeping out of the rankings.
POLL = "/* poll */ "


def probe(nid):
    """What one node looks like right now (never raises)."""
    info = {"reachable": False, "joined": False, "version": None, "payments": None, "messages": None, "tde": None}
    try:
        with connect(nid) as c:
            info["reachable"] = True
            info["version"] = c.execute(POLL + "show server_version").fetchone()["server_version"].split()[0]
            try:
                info["tde"] = c.execute(POLL + "select data_encryption_version v from pg_control_init()").fetchone()["v"] > 0
            except psycopg.Error:
                pass
            try:
                info["joined"] = c.execute(POLL + "select 1 from bdr.local_node_summary").fetchone() is not None
            except psycopg.Error:
                info["joined"] = False
            if info["joined"]:
                try:
                    r = c.execute(POLL + "select (select count(*) from payments) p, (select count(*) from issue_messages) m").fetchone()
                    info["payments"], info["messages"] = r["p"], r["m"]
                except psycopg.Error:
                    pass
    except psycopg.Error:
        pass
    return info


def poll_loop():
    pool = ThreadPoolExecutor(max_workers=8)
    while True:
        try:
            nodes_now = dict(NODES)
            running = container_running()
            ids = list(nodes_now)
            probes = dict(zip(ids, pool.map(lambda i: probe(i) if running.get(nodes_now[i]["container"]) else None, ids)))
            nodes = {}
            for nid, n in nodes_now.items():
                p = probes[nid]
                if not running.get(n["container"]):
                    status = "down"
                elif p and p["reachable"] and p["joined"]:
                    status = "up"
                elif p and p["reachable"]:
                    status = "spare"
                elif not has_data(n["container"]):
                    status = "spare"  # idle container, nothing initialised yet
                else:
                    status = "starting"
                nodes[nid] = {**n, "status": status, "running": running.get(n["container"], False),
                              "version": p and p["version"], "payments": p and p["payments"],
                              "messages": p and p["messages"], "tde": p and p["tde"]}
            with LOCK:
                STATE["nodes"] = nodes
                STATE["polled"] = time.time()
        except Exception as e:  # keep polling whatever happens
            print("poll error:", e, flush=True)
        time.sleep(1.2)


def node_status(nid):
    with LOCK:
        n = STATE["nodes"].get(nid)
    return n["status"] if n else "unknown"


def ordered_candidates(home=None):
    """Joined nodes, the app's own site first, then nearest by distance."""
    home = NODES[home or CLIENT["node"]]
    with LOCK:
        live = [n for n in STATE["nodes"].values() if n["status"] == "up"]
    return [n["id"] for n in sorted(live, key=lambda n: (n["id"] != home["id"], km(home, n)))]


def run_sql(sql, params=None, fetch=True):
    """Run on the app's nearest live node, retrying elsewhere once if it dies mid-request."""
    last = None
    for nid in ordered_candidates() or CORE:
        try:
            with connect(nid) as c:
                cur = c.execute(sql, params)
                return (cur.fetchall() if fetch and cur.description else []), nid
        except psycopg.OperationalError as e:
            last = e
    raise RuntimeError(f"no node reachable: {last}")


def run_tx(fn):
    """Run fn(connection) in one transaction on the nearest live node; retry on another node only if it was unreachable."""
    last = None
    for nid in ordered_candidates() or CORE:
        try:
            with connect(nid, autocommit=False) as c:
                out = fn(c)
                c.commit()
                return out, nid
        except psycopg.OperationalError as e:
            last = e
    raise RuntimeError(f"no node reachable: {last}")


# --------------------------------------------------------------------------- schema + seed
SCHEMA = """
create extension if not exists pg_stat_statements;
create extension if not exists vector;

create table if not exists customers (
    id bigint generated by default as identity primary key,
    name text not null, kind text not null default 'business', tax_id text, email text, phone text, branch text);
create table if not exists accounts (
    id bigint generated by default as identity primary key,
    customer_id bigint not null references customers(id), iban text not null unique,
    currency text not null default 'EUR', balance numeric(14,2) not null default 0);
create table if not exists payments (
    id bigint generated by default as identity primary key,
    account_id bigint not null references accounts(id),
    kind text not null check (kind in ('transfer','supplier','payroll','collection','direct_debit')),
    direction text not null check (direction in ('debit','credit')),
    counterparty text not null, amount numeric(14,2) not null check (amount > 0), currency text not null default 'EUR',
    status text not null default 'pending' check (status in ('pending','executed','failed','returned','rejected')),
    reason_code text, reference text, value_date date not null default current_date,
    created_at timestamptz not null default now(), updated_at timestamptz not null default now(), updated_via text);
create table if not exists mandates (
    id bigint generated by default as identity primary key,
    customer_id bigint not null references customers(id), creditor text not null, mandate_ref text not null,
    status text not null default 'active' check (status in ('active','revoked')),
    updated_at timestamptz not null default now());

-- The issue resolution table: what the call centre does for each kind of problem. Its rows are also the
-- source of the AIDB knowledge base (kb_articles), so the AI can only suggest what is written here.
create table if not exists resolutions (
    id bigint generated by default as identity primary key,
    category text not null, symptom text not null, resolution text not null,
    action text not null default 'none', active boolean not null default true);
create table if not exists kb_articles (
    id bigint generated by default as identity primary key,
    resolution_id bigint references resolutions(id) on delete cascade,
    title text not null, content text not null);

create table if not exists issues (
    id bigint generated by default as identity primary key,
    customer_id bigint not null references customers(id), payment_id bigint references payments(id),
    channel text not null check (channel in ('phone','chat')), subject text not null,
    status text not null default 'open' check (status in ('open','resolved','escalated')),
    created_at timestamptz not null default now(), updated_at timestamptz not null default now());
create table if not exists issue_messages (
    id bigint generated by default as identity primary key,
    issue_id bigint not null references issues(id) on delete cascade,
    sender text not null check (sender in ('customer','agent','system')), body text not null,
    created_at timestamptz not null default now());
create table if not exists ai_suggestions (
    id bigint generated by default as identity primary key,
    issue_id bigint not null references issues(id) on delete cascade,
    article_ids bigint[] not null default '{}', retrieval text, draft_reply text not null, draft_source text,
    proposed_action text not null default 'none',
    status text not null default 'proposed' check (status in ('proposed','applied','rejected')),
    decided_by text, decided_at timestamptz, final_reply text, created_at timestamptz not null default now());
create table if not exists app_heartbeat (
    id bigint generated by default as identity primary key,
    ts timestamptz not null default now(), via text, client text);

-- One searchable text per payment: the source of the payment_kb knowledge base. A trigger keeps it in step with
-- payments, so every new or changed payment is embedded by AIDB without anyone doing anything.
create table if not exists payment_docs (
    id bigint primary key references payments(id) on delete cascade, content text not null);
create or replace function payment_doc_sync() returns trigger language plpgsql as $f$
begin
    insert into payment_docs (id, content) values (new.id,
        'Payment ' || new.id || ': ' || replace(new.kind, '_', ' ') || ' (' || new.direction || ') of ' || new.amount || ' ' || new.currency ||
        ' with ' || new.counterparty || ', status ' || new.status || coalesce(', reason code ' || new.reason_code, '') ||
        coalesce(', reference ' || new.reference, '') || ', value date ' || new.value_date)
    on conflict (id) do update set content = excluded.content;
    return new;
end $f$;
drop trigger if exists payments_doc_sync on payments;
create trigger payments_doc_sync after insert or update on payments for each row execute function payment_doc_sync();
-- payments that existed before the trigger (an older cluster)
insert into payment_docs (id, content)
    select id, 'Payment ' || id || ': ' || replace(kind, '_', ' ') || ' (' || direction || ') of ' || amount || ' ' || currency ||
           ' with ' || counterparty || ', status ' || status || coalesce(', reason code ' || reason_code, '') ||
           coalesce(', reference ' || reference, '') || ', value date ' || value_date
    from payments on conflict (id) do nothing;
"""

# (category, symptom, resolution, action)
RESOLUTIONS = [
    ("transfer", "Transfer rejected because the account had insufficient funds (reason AM04)",
     "Explain that the transfer was rejected for lack of funds and nothing was debited. Once the account is topped up the transfer can be sent again; we can re-submit it for the customer.", "retry_payment"),
    ("transfer", "Transfer returned because the beneficiary IBAN is invalid or closed (reason AC01/AC04)",
     "Ask the customer to confirm the beneficiary IBAN with the beneficiary, then create a new transfer. The returned amount is already back in the account.", "none"),
    ("transfer", "Beneficiary says the transfer has not arrived, transfer still pending",
     "Domestic transfers settle within one business day. Share the payment reference, check the value date, and ask the customer to wait until the end of the next business day before we open a trace.", "none"),
    ("transfer", "Customer was charged a fee on a transfer that should be free of charge",
     "Apologise, confirm the fee does not apply to this product and refund the fee to the account.", "refund_fee"),
    ("supplier", "Supplier was paid twice for the same invoice",
     "Confirm the duplicate payment and start a recall request with the supplier's bank. The recall takes up to ten business days; the customer will be told as soon as the funds return.", "recall_payment"),
    ("supplier", "Supplier payment blocked by the daily payment limit",
     "Explain the daily limit on the account. After the limit is raised or the next day starts, the payment can be released again; we re-submit it.", "retry_payment"),
    ("payroll", "Payroll file partially rejected, some employees were not paid",
     "Identify the rejected lines (usually invalid IBANs or insufficient funds on the batch). Fix the data and re-submit only the rejected payments so nobody is paid twice.", "retry_payment"),
    ("payroll", "Payroll executed late after the cut-off time",
     "Payroll files received after the 14:00 cut-off are executed the next business day. Explain the cut-off and recommend sending files earlier on pay days.", "none"),
    ("collection", "Collection returned by the debtor's bank for insufficient funds",
     "The debtor's account had no funds on the due date. The collection can be presented again after five business days; we re-present it.", "retry_payment"),
    ("collection", "Debtor disputes the collection and the bank returned it",
     "Explain that the debtor has the right to return a collection and that the creditor must settle the matter with the debtor directly. No action on the payment; offer a copy of the mandate.", "none"),
    ("direct_debit", "Customer does not recognise a direct debit charge (unauthorised)",
     "A customer can ask for a refund of an unauthorised direct debit within 13 months. Refund the charge, revoke the mandate so it cannot be charged again, and tell the customer.", "refund_and_revoke_mandate"),
    ("direct_debit", "Customer was charged twice by the same creditor (duplicate direct debit)",
     "Confirm the duplicate and refund the duplicated charge; the authorised mandate stays active.", "refund_payment"),
    ("direct_debit", "Customer wants to cancel a direct debit mandate",
     "Revoke the mandate. Remind the customer to also tell the creditor, and that charges already in process may still be debited.", "revoke_mandate"),
    ("security", "Customer suspects fraud or a payment they did not make",
     "Do not promise a refund. Block further activity, take the details and escalate to the fraud team, which will contact the customer within one business day.", "escalate"),
]

# The eight sample issues: (predicate on a payment, channel); the subject and what the customer says come from the language pack.
SCENARIOS = [
    (lambda p: p["kind"] == "transfer" and p["status"] == "failed", "chat"),
    (lambda p: p["kind"] == "direct_debit" and p["status"] == "executed", "phone"),
    (lambda p: p["kind"] == "payroll" and p["status"] in ("failed", "rejected"), "phone"),
    (lambda p: p["kind"] == "collection" and p["status"] in ("returned", "failed"), "chat"),
    (lambda p: p["kind"] == "supplier" and p["status"] == "executed", "chat"),
    (lambda p: p["kind"] == "transfer" and p["status"] == "pending", "phone"),
    (lambda p: p["kind"] == "direct_debit" and p["status"] == "executed", "chat"),
    (lambda p: p["kind"] == "transfer" and p["status"] == "executed", "chat"),
]


def localized_resolutions(lang):
    """(category, symptom, resolution, action) in the data language; category and action stay codes."""
    res = i18n.pack(lang)["res"]
    if not res:
        return RESOLUTIONS
    return [(cat, s, r, action) for (cat, _, _, action), (s, r) in zip(RESOLUTIONS, res)]


def add_article(c, resolution_id, category, symptom, resolution, gloss=None):
    """The text AIDB embeds. A seeded non-English row also carries its English symptom (gloss), so a question typed in
    another language, or in Latin letters, still lands near it."""
    content = f"Category: {category}. Problem: {symptom}. Resolution: {resolution}" + (f" (English: {gloss})" if gloss else "")
    c.execute("insert into kb_articles (resolution_id, title, content) values (%s,%s,%s)",
              (resolution_id, f"[{category}] {symptom}", content))


def seed_data(c, code, rnd):
    """Customers, accounts, payments, mandates, the resolution table and a few open issues. One transaction."""
    cfg, cur = resolve_country(code), currency_of(code)
    tx = pack()
    BUSINESS, SUPPLIERS, CREDITORS, DEBTORS = tx["business"], tx["suppliers"], tx["creditors"], tx["debtors"]
    sites = cfg["sites"][:3]
    prefix = cfg["code"].upper()[:2] if len(cfg["code"]) == 2 and cfg["code"] != "eu" else "XX"
    accounts = []
    for i in range(24):
        site = sites[i % 3]  # in a multi-country network each site has the name pool and phone prefix of its own country
        first, last = site.get("first", cfg["first"]), site.get("last", cfg["last"])
        business = i % 2 == 0
        name = BUSINESS[i // 2] if business else f"{rnd.choice(first)} {rnd.choice(last)}"
        email = re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()) or f"customer{i + 1}"
        cid = c.execute("insert into customers (name, kind, tax_id, email, phone, branch) values (%s,%s,%s,%s,%s,%s) returning id",
                        (name, "business" if business else "individual", f"{'B' if business else 'N'}{rnd.randint(10**7, 10**8 - 1)}",
                         f"{email}@customer.example", f"{site.get('phone', cfg['phone'])}{rnd.randint(10000000, 99999999)}", site["city"])).fetchone()["id"]
        aid = c.execute("insert into accounts (customer_id, iban, currency, balance) values (%s,%s,%s,%s) returning id",
                        (cid, f"{prefix}{rnd.randint(10, 99)}{rnd.randint(10**15, 10**16 - 1)}", cur, rnd.randint(2000, 90000))).fetchone()["id"]
        accounts.append((aid, cid, first, last))

    mandates = {}
    for aid, cid, _, _ in accounts:
        for cred in rnd.sample(CREDITORS, 2):
            c.execute("insert into mandates (customer_id, creditor, mandate_ref) values (%s,%s,%s)", (cid, cred, f"MND-{rnd.randint(10**6, 10**7 - 1)}"))
            mandates[(cid, cred)] = True

    pays = []
    now = datetime.now()
    for _ in range(160):
        aid, cid, first, last = rnd.choice(accounts)
        kind = rnd.choice(KINDS)
        direction = "credit" if kind == "collection" else "debit"
        cp = {"transfer": lambda: f"{rnd.choice(first)} {rnd.choice(last)}", "supplier": lambda: rnd.choice(SUPPLIERS),
              "payroll": lambda: tx["payroll"].format(month=tx["months"][now.month - 1], name=f"{rnd.choice(first)} {rnd.choice(last)}"), "collection": lambda: rnd.choice(DEBTORS),
              "direct_debit": lambda: next((cr for (mc, cr) in mandates if mc == cid), rnd.choice(CREDITORS))}[kind]()
        status = rnd.choices(STATUSES, [1, 12, 2, 1, 1])[0]
        reason = {"failed": "AM04", "returned": rnd.choice(["AC04", "MD06"]), "rejected": "AG01"}.get(status)
        when = now - timedelta(days=rnd.randint(0, 40), hours=rnd.randint(0, 23))
        pid = c.execute("""insert into payments (account_id, kind, direction, counterparty, amount, currency, status, reason_code, reference,
                           value_date, created_at, updated_at, updated_via)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'seed') returning id""",
                        (aid, kind, direction, cp, rnd.randint(40, 9000) + rnd.choice([0, 0.5, 0.99]), cur, status, reason,
                         f"REF{rnd.randint(10**8, 10**9 - 1)}", when.date(), when, when)).fetchone()["id"]
        pays.append({"id": pid, "cid": cid, "kind": kind, "status": status})

    for (cat, symptom, resolution, action), (_, en_symptom, _, _) in zip(localized_resolutions(CFG["lang"]), RESOLUTIONS):
        rid = c.execute("insert into resolutions (category, symptom, resolution, action) values (%s,%s,%s,%s) returning id",
                        (cat, symptom, resolution, action)).fetchone()["id"]
        add_article(c, rid, cat, symptom, resolution, en_symptom if symptom != en_symptom else None)

    used = set()
    for (pred, channel), (subject, said) in zip(SCENARIOS, tx["scenarios"]):
        p = next((x for x in pays if x["id"] not in used and pred(x)), None)
        if not p:
            continue
        used.add(p["id"])
        iid = c.execute("insert into issues (customer_id, payment_id, channel, subject) values (%s,%s,%s,%s) returning id",
                        (p["cid"], p["id"], channel, subject)).fetchone()["id"]
        c.execute("insert into issue_messages (issue_id, sender, body) values (%s,'customer',%s)", (iid, said))


def bootstrap():
    """Wait for the 3 nodes, create the schema through PGD DDL replication, load the demo data, set up AIDB."""
    code = CFG["country"]
    while CFG["country"] == code:
        try:
            with connect("1", 3) as c:
                active = c.execute(POLL + "select count(*) n from bdr.node_summary where peer_state_name = 'ACTIVE'").fetchone()["n"]
                if active < 3:
                    STATE["boot"] = f"Waiting for the 3 PGD nodes to join ({active}/3 active)..."
                    time.sleep(3)
                    continue
                STATE["boot"] = "Creating the schema (replicated to every node by PGD DDL replication)..."
                c.execute(SCHEMA)
                if c.execute(POLL + "select count(*) n from customers").fetchone()["n"] == 0:
                    STATE["boot"] = "Loading customers, payments and the resolution table..."
                    with connect("1", 3, autocommit=False) as t:
                        seed_data(t, code, random.Random(f"bank-{code}"))
                        t.commit()
                want = c.execute(POLL + "select count(*) n from payments").fetchone()["n"]
            STATE["boot"] = "Waiting for the data to reach the other nodes..."
            if not all((probe(n)["payments"] or 0) >= want for n in CORE[1:]):
                time.sleep(2)
                continue
            STATE["boot"] = "Ready"
            STATE["ready"] = True
            threading.Thread(target=aidb_setup_retry, daemon=True).start()
            return
        except psycopg.Error as e:
            STATE["boot"] = f"Waiting for the PGD cluster ({str(e).splitlines()[0][:70]})..."
            time.sleep(3)


# --------------------------------------------------------------------------- availability workload
def heartbeat_loop():
    """The 'application': one write per second through the failover path."""
    while True:
        time.sleep(1)
        if not STATE["ready"]:
            continue
        t0 = time.time()
        try:
            _, nid = run_sql("insert into app_heartbeat (client) values (%s) returning id", (CLIENT["node"],))
            ok = True
        except Exception:
            ok, nid = False, None
        ms = round((time.time() - t0) * 1000)
        with LOCK:
            SAMPLES.append({"t": t0, "ok": ok, "node": nid, "ms": ms})
            STATS["ok" if ok else "fail"] += 1
            if ok and STATS["last_node"] not in (None, nid):
                STATS["switches"] += 1
            if ok:
                STATS["last_node"] = nid


# --------------------------------------------------------------------------- long-running operations
def op_log(line):
    with LOCK:
        OP["log"].append(line.rstrip())
        del OP["log"][:-400]


def op_begin(kind, node=None, steps=None):
    with LOCK:
        if OP["status"] == "running":
            raise RuntimeError(f"another operation is running ({OP['kind']})")
        OP.update(kind=kind, status="running", node=node, step="", log=[], steps=steps or [], started=time.time())


def op_end(ok, msg):
    op_log(msg)
    with LOCK:
        OP["status"] = "done" if ok else "failed"
        OP["step"] = msg
        OP["node"] = None
    CACHE["versions"] = (0, None)


def op_step(msg):
    with LOCK:
        OP["step"] = msg


def docker_exec(container, script, env=None, user="postgres"):
    cmd = ["docker", "exec", "-u", user]
    for k, v in (env or {}).items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [container, "bash", "-c", script]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        if line.strip():
            op_log(line)
    return p.wait()


def live_core(exclude=None):
    with LOCK:
        up = [n for n in STATE["nodes"].values() if n["status"] == "up" and n["id"] != exclude]
    return sorted(up, key=lambda n: n["spare"])


def cluster_major():
    for n in live_core():
        if n["version"]:
            return int(n["version"].split(".")[0])
    return 17


def wait_node(nid, want_status="up", prefix=None, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        n = STATE["nodes"].get(nid) or {}
        if n.get("status") == want_status and (prefix is None or (n.get("version") or "").startswith(prefix)):
            return True
        time.sleep(1.5)
    return False


def join_dsn(src):
    return f"port=5432 dbname={PGDATABASE} host={src['host']} user={PGUSER}"


def background(fn):
    threading.Thread(target=fn, daemon=True).start()


def write_leader():
    for n in live_core():
        try:
            with connect(n["id"]) as c:
                r = c.execute(POLL + "select write_lead from bdr.node_group_routing_summary where node_group_name = %s", (GROUP,)).fetchone()
                if r and r["write_lead"]:
                    return r["write_lead"]
        except psycopg.Error:
            continue
    return None


def step_down_leader(nid):
    """Before taking the write leader out of service, hand the leadership to another live node (planned switchover)."""
    name = NODES[nid]["node_name"]
    if write_leader() != name:
        return
    other = next((n for n in live_core(exclude=nid)), None)
    if not other:
        return
    op_log(f"=== {name} is the write leader: pgd group {GROUP} set-leader {other['node_name']} ===")
    docker_exec(other["container"], f"pgd group {GROUP} set-leader {other['node_name']}")
    for _ in range(20):
        if write_leader() != name:
            return
        time.sleep(1)


def rolling_order():
    """Followers first, the write leader last (it hands over leadership right before its own turn)."""
    lead = write_leader()
    ids = [n["id"] for n in live_core()]
    return sorted(ids, key=lambda i: (NODES[i]["node_name"] == lead, NODE_IDS.index(i)))


def reset_cluster():
    """Wipe every node back to idle and forget the country (so a different one can be chosen)."""
    try:
        op_begin("reset", None, ["Stop and wipe the nodes"])
    except RuntimeError as e:
        return str(e)

    def work():
        try:
            STATE["ready"] = False
            for nid in NODE_IDS:
                if not container_running().get(NODES[nid]["container"]):
                    sh("docker", "start", NODES[nid]["container"])
                    time.sleep(1)
                docker_exec(NODES[nid]["container"], "/var/lib/postgresql/docker-node-reset.sh")
            CFG["country"] = None
            CFG.update(lang="en", multilingual=False)
            STATE_FILE.unlink(missing_ok=True)
            LANG_FILE.unlink(missing_ok=True)
            placeholder_nodes()
            with LOCK:
                SAMPLES.clear()
                STATS.update(ok=0, fail=0, switches=0, last_node=None)
            CLIENT["node"] = "1"
            AI.update(model="unknown", kb="unknown", detail="")
            STATE["boot"] = "Choose the country of the bank network."
            op_end(True, "Cluster removed. Choose a country.")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


def choose_country(code, lang=None):
    if not valid_country(code):
        return f"unknown country {code!r}"
    if lang and not i18n.valid_lang(code, lang):
        return f"language {lang!r} is not available for this country"
    if CFG["country"]:
        return "A country is already active; change it first."
    c = resolve_country(code)
    try:
        op_begin("setup", None, ["Create node 1 (TDE)", "Join node 2", "Join node 3", "Schema and data"])
    except RuntimeError as e:
        return str(e)
    set_country(code, lang)
    STATE["boot"] = f"Creating the {c['name']} bank cluster ({i18n.LANG_NAMES[CFG['lang']]})..."

    def work():
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(code)
            LANG_FILE.write_text(CFG["lang"])
            n1 = NODES["1"]
            with LOCK:
                OP["node"] = "1"
            op_step(f"Creating {n1['node_name']} ({n1['branch']}) with TDE")
            rc = docker_exec(n1["container"], "/var/lib/postgresql/docker-node-init.sh", {"PGD_NODE_NAME": n1["node_name"]})
            if rc != 0:
                return op_end(False, f"creating the first node failed (exit {rc})")
            for nid in ("2", "3"):
                n = NODES[nid]
                with LOCK:
                    OP["node"] = nid
                op_step(f"Joining {n['node_name']} ({n['branch']}): physical join from {n1['node_name']}")
                rc = docker_exec(n["container"], "/var/lib/postgresql/docker-node-join.sh",
                                 {"PGD_NODE_NAME": n["node_name"], "PGD_JOIN_NODE_DSN": join_dsn(n1), "PG_MAJOR": 17})
                if rc != 0:
                    return op_end(False, f"joining {n['node_name']} failed (exit {rc})")
            with LOCK:
                OP["node"] = None
            op_step("Creating the schema and loading customers, payments and the resolution table")
            threading.Thread(target=bootstrap, daemon=True).start()
            for _ in range(180):
                if STATE["ready"]:
                    return op_end(True, f"{c['name']} network ready: 3 PGD nodes, TDE on.")
                time.sleep(1)
            op_end(False, "timed out waiting for the data")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


def pick_spare():
    return next((i for i in NODE_IDS[3:] if node_status(i) == "spare"), None)


def pick_joined_extra():
    return next((i for i in reversed(NODE_IDS[3:]) if node_status(i) == "up"), None)


def scale_add():
    nid = pick_spare()
    if not nid:
        return "The network already has 5 nodes."
    try:
        op_begin("scale-add", nid, ["Start node", "Clone data from a live peer", "Join the PGD group", "Replicating"])
    except RuntimeError as e:
        return str(e)

    def work():
        try:
            src = live_core()
            if not src:
                return op_end(False, "no live node to join through")
            major, n = cluster_major(), NODES[nid]
            op_step(f"Joining {n['city']} ({n['branch']}) on Postgres {major}")
            rc = docker_exec(n["container"], "/var/lib/postgresql/docker-node-join.sh",
                             {"PGD_NODE_NAME": n["node_name"], "PGD_JOIN_NODE_DSN": join_dsn(src[0]), "PG_MAJOR": major})
            if rc != 0:
                return op_end(False, f"join failed (exit {rc})")
            wait_node(nid, "up", timeout=60)
            op_end(True, f"{n['node_name']} joined the network (Postgres {major}).")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


def scale_remove(nid):
    if nid not in NODE_IDS[3:]:
        return "Only the extra nodes can be removed."
    try:
        op_begin("scale-remove", nid)
    except RuntimeError as e:
        return str(e)

    def work():
        try:
            src = live_core(exclude=nid)
            if not src:
                return op_end(False, "no live node to coordinate the removal")
            step_down_leader(nid)
            rc = docker_exec(NODES[nid]["container"], "/var/lib/postgresql/docker-node-part.sh", {"PGD_JOIN_NODE_DSN": join_dsn(src[0])})
            wait_node(nid, "spare", timeout=30)
            op_end(rc == 0, f"{NODES[nid]['node_name']} removed." if rc == 0 else f"part failed (exit {rc})")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


# ---- versions and patching ---------------------------------------------------------------------------
def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v.split("-")[0])) + tuple(int(x) for x in re.findall(r"\d+", v.split("-")[-1])[:1])


def short(v):
    """'0:17.12-1.bookworm' -> '17.12-1'"""
    return re.sub(r"\.bookworm$", "", re.sub(r"^\d+:", "", v.strip()))


def apt_version(v):
    return f"0:{v}.bookworm"


def available_versions(force=False):
    """Versions of Postgres Extended offered by the EDB repository, newest first, per major."""
    ts, data = CACHE["versions"]
    if data and not force and time.time() - ts < 120:
        return data
    src = live_core()
    if not src:
        return data or {}
    r = sh("docker", "exec", "-u", "root", src[0]["container"], "bash", "-c",
           "apt-get update -qq >/dev/null 2>&1; apt-cache madison edb-postgresextended-17 edb-postgresextended-18 | awk -F'|' '{gsub(/ /,\"\",$1); gsub(/ /,\"\",$2); print $1, $2}'",
           timeout=90)
    out = {"17": [], "18": []}
    for line in r.stdout.splitlines():
        pkg, ver = line.split()
        out[pkg.rsplit("-", 1)[1]].append(short(ver))
    for k in out:
        out[k] = sorted(set(out[k]), key=vkey, reverse=True)
    CACHE["versions"] = (time.time(), out)
    return out


def installed_packages(container):
    r = sh("docker", "exec", container, "dpkg-query", "-W", "-f", "${Package} ${Version}\n",
           "edb-postgresextended-17", "edb-postgresextended-18", "edb-pgd6-expanded-pgextended17", timeout=20)
    out = {}
    for line in r.stdout.splitlines():
        p, v = line.split()
        out[p] = short(v)
    return {"pge17": out.get("edb-postgresextended-17"), "pge18": out.get("edb-postgresextended-18"),
            "pgd": out.get("edb-pgd6-expanded-pgextended17")}


def api_versions(refresh=False):
    avail = available_versions(refresh)
    with LOCK:
        nodes = [dict(n) for n in STATE["nodes"].values() if n["status"] in ("up", "down", "starting")]
    rows = []
    for n in nodes:
        row = {"id": n["id"], "running": n["running"], "status": n["status"], "server_version": n["version"], "packages": None, "pgd": None}
        if n["running"]:
            row["packages"] = installed_packages(n["container"])
            if n["status"] == "up":
                try:
                    with connect(n["id"]) as c:
                        row["pgd"] = c.execute(POLL + "select bdr.bdr_version() v").fetchone()["v"].split()[1]
                except psycopg.Error:
                    pass
        rows.append(row)
    return {"available": avail, "nodes": rows, "major": cluster_major(), "leader": write_leader()}


def install_pkg(nid, major, version):
    """apt-get install the given release of Postgres Extended <major> on one node (as root)."""
    v = apt_version(version)
    pkgs = " ".join(f"{p}-{major}={v}" for p in ("edb-postgresextended", "edb-postgresextended-client", "edb-postgresextended-libpq5"))
    return docker_exec(NODES[nid]["container"], f"apt-get install -y --allow-downgrades {pkgs}", user="root")


def minor_patch(version):
    major = cluster_major()
    with LOCK:
        down = [n["id"] for n in STATE["nodes"].values() if n["status"] in ("down", "starting") and not n["spare"]]
    if down:
        return "Start every node first: all nodes must be up to patch."
    avail = available_versions()
    if version not in avail.get(str(major), []):
        return f"{version} is not an available Postgres {major} release."
    todo = [i for i in rolling_order() if (STATE["nodes"][i]["version"] or "").split(".")[:2] != version.split("-")[0].split(".")[:2]]
    if not todo:
        return f"Every node already runs {version.split('-')[0]}."
    try:
        op_begin("minor", None, [NODES[i]["node_name"] for i in todo])
    except RuntimeError as e:
        return str(e)

    def work():
        try:
            for nid in todo:
                n = NODES[nid]
                with LOCK:
                    OP["node"] = nid
                op_step(f"Patching {n['node_name']} ({n['city']}) to {version}; the other nodes keep serving the app")
                op_log(f"=== {n['node_name']}: apt-get install edb-postgresextended-{major}={version}, restart ===")
                step_down_leader(nid)
                if install_pkg(nid, major, version) != 0:
                    return op_end(False, f"package install on {n['node_name']} failed")
                if docker_exec(n["container"], "/var/lib/postgresql/docker-node-minor.sh") != 0:
                    return op_end(False, f"restart of {n['node_name']} failed")
                want = version.split("-")[0]
                if not wait_node(nid, "up", prefix=want, timeout=120):
                    return op_end(False, f"{n['node_name']} did not come back on {want}")
                op_log(f"=== {n['node_name']} runs {want} and has caught up ===")
            op_end(True, f"Rolling minor patch complete: every node runs {version.split('-')[0]}.")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


def rolling_upgrade(version=None):
    with LOCK:
        down = [n["id"] for n in STATE["nodes"].values() if n["status"] in ("down", "starting") and not n["spare"]]
    if down:
        return "Start every node first: all nodes must be up to upgrade."
    avail = available_versions().get("18", [])
    version = version or (avail[0] if avail else None)
    if version and version not in avail:
        return f"{version} is not an available Postgres 18 release."
    todo = [i for i in rolling_order() if (STATE["nodes"][i]["version"] or "").startswith("17.")]
    if not todo:
        return "Every node is already on Postgres 18."
    try:
        op_begin("upgrade", None, [NODES[i]["node_name"] for i in todo])
    except RuntimeError as e:
        return str(e)

    def work():
        try:
            for nid in todo:
                n = NODES[nid]
                with LOCK:
                    OP["node"] = nid
                op_step(f"Upgrading {n['node_name']} ({n['city']}) 17 -> {version.split('-')[0]}; the other nodes keep serving the app")
                op_log(f"=== {n['node_name']}: pgd node upgrade 17 -> 18 ===")
                step_down_leader(nid)
                if version and installed_packages(n["container"])["pge18"] != version and install_pkg(nid, 18, version) != 0:
                    return op_end(False, f"installing Postgres {version} on {n['node_name']} failed")
                if docker_exec(n["container"], "/var/lib/postgresql/docker-node-upgrade.sh") != 0:
                    return op_end(False, f"upgrade of {n['node_name']} failed")
                if not wait_node(nid, "up", prefix="18.", timeout=120):
                    return op_end(False, f"{n['node_name']} did not come back on 18")
                op_log(f"=== {n['node_name']} is back on Postgres 18 and caught up ===")
            op_end(True, "Rolling upgrade complete: every node runs Postgres 18.")
        except Exception as e:
            op_end(False, f"error: {e}")

    background(work)


def node_action(nid, action):
    if nid not in NODES:
        return f"unknown node {nid!r}"
    st = node_status(nid)
    if st == "spare":
        return f"{NODES[nid]['node_name']} is not part of the cluster."
    with LOCK:
        busy = OP["status"] == "running"
    if busy:
        return "Wait for the running operation to finish first."
    if action == "stop":
        if st != "down":
            sh("docker", "kill", NODES[nid]["container"])  # abrupt: a real outage, not a clean shutdown
    else:
        sh("docker", "start", NODES[nid]["container"])
    return None


# --------------------------------------------------------------------------- monitoring (pg_stat_statements)
NOISE = r"(^/\* poll \*/|bdr\.|pg_stat_statements|pg_control_init|pg_catalog|information_schema|current_timestamp|pg_settings|current_setting|timestamp with time zone|aidb\.|^(begin|commit|rollback|set|show|checkpoint|deallocate|create|alter|drop))"
RANKINGS = {"mean": "mean_exec_time", "total": "total_exec_time", "calls": "calls"}


def api_monitor(node):
    node = node if node in NODES else (ordered_candidates() or CORE)[0]
    out = {"node": node}
    with connect(node, 3) as c:
        for key, col in RANKINGS.items():
            out[key] = [dict(r) for r in c.execute(f"""
                select left(regexp_replace(query, '\\s+', ' ', 'g'), 150) as query, calls,
                       round(total_exec_time::numeric, 2)::float as total_ms, round(mean_exec_time::numeric, 3)::float as mean_ms,
                       round(max_exec_time::numeric, 2)::float as max_ms, rows
                from pg_stat_statements
                where dbid = (select oid from pg_database where datname = current_database())
                  and query !~* %s
                order by {col} desc limit 5""", (NOISE,)).fetchall()]
    return out


def monitor_reset(node):
    with connect(node, 3) as c:
        c.execute("select pg_stat_statements_reset()")


def monitor_workload(node):
    """A mix of statements so the three rankings differ: many cheap lookups, a few heavy reports, a handful of writes."""
    t0 = time.time()
    with connect(node, 5) as c:
        ids = [r["id"] for r in c.execute("select id from payments order by id limit 100").fetchall()]
        for _ in range(300):
            c.execute("select * from payments where id = %s", (random.choice(ids),)).fetchall()
        for _ in range(60):
            c.execute("select kind, count(*), sum(amount) from payments where status = 'executed' group by kind").fetchall()
        for term in ("a", "e", "o", "i", "n", "r", "s", "l"):
            for _ in range(2):
                c.execute("select * from payments where counterparty ilike %s order by created_at desc limit 20", (f"%{term}%",)).fetchall()
        for _ in range(5):
            c.execute("""select p.kind, count(*), avg(extract(epoch from (now() - p.created_at)))
                         from payments p cross join generate_series(1, 30000) g group by p.kind""").fetchall()
        for _ in range(3):
            c.execute("""select count(*) from payments a join payments b on a.kind = b.kind and a.status <> b.status
                         cross join generate_series(1, 300) g""").fetchall()
        for _ in range(25):
            c.execute("update payments set updated_at = now(), updated_via = 'workload' where id = %s", (random.choice(ids),))
    return {"seconds": round(time.time() - t0, 1)}


# --------------------------------------------------------------------------- security (TDE)
def api_security():
    out = []
    with LOCK:
        nodes = [dict(n) for n in STATE["nodes"].values() if n["status"] == "up"]
    for n in nodes:
        row = {"id": n["id"], "tde": n["tde"], "version": n["version"]}
        try:
            with connect(n["id"]) as c:
                r = c.execute(POLL + "select data_encryption_version v, data_encryption_keylen k from pg_control_init()").fetchone()
                row.update(tde=r["v"] > 0, keylen=r["k"])
        except psycopg.Error:
            pass
        out.append(row)
    return {"nodes": out}


def security_inspect(node):
    node = node if node in NODES and node_status(node) == "up" else (ordered_candidates() or CORE)[0]
    with connect(node, 3) as c:
        row = c.execute("select name, tax_id, email from customers order by id limit 1").fetchone()
        rel = c.execute("select pg_relation_filepath('customers') p").fetchone()["p"]
        c.execute("checkpoint")  # flush the table to disk so the data file holds the row
    r = subprocess.run(["docker", "exec", "-u", "postgres", "-e", f"PGPASSWORD={PGPASSWORD}", NODES[node]["container"],
                        "/var/lib/postgresql/docker-node-tde-check.sh", rel, row["name"]],
                       capture_output=True, text=True, timeout=90)
    kv = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    return {"node": node, "customer": row, "sql_sees": f"{row['name']} · {row['tax_id']} · {row['email']}", **kv}


# --------------------------------------------------------------------------- AIDB: models, knowledge base (RAG), agent
# provider -> (aidb config helper, label). Any model server that speaks one of these APIs can back the chat model.
PROVIDERS = {
    "openai_responses": ("openai_responses_config", "OpenAI Responses API (OpenAI, LM Studio, Ollama, vLLM...)"),
    "openai_completions": ("completions_config", "OpenAI Chat Completions API (any compatible server)"),
    "anthropic_messages": ("anthropic_messages_config", "Anthropic Messages API"),
    "gemini": ("gemini_config", "Google Gemini"),
    "openrouter_chat": ("openrouter_chat_config", "OpenRouter"),
    "nim_completions": ("completions_config", "NVIDIA NIM"),
}
SETTINGS_FILE = STATE_FILE.parent / "chat.json"
MODEL, EMBED_MODEL_NAME, KB, AGENT = "chat_model", "embed_model", "payments_kb", "payments_chatbot"
PKB = "payment_kb"  # knowledge base over every payment (payment_docs)
EMBED = {"model": os.environ.get("EMBED_MODEL", "text-embedding-nomic-embed-text-v1.5"),
         "url": os.environ.get("EMBED_URL", "http://host.docker.internal:1234/v1/embeddings"),
         # Morocco (Darija, Arabic, French) and every non-English data language: nomic-embed is English-centred, so use a multilingual model
         "multi": os.environ.get("EMBED_MODEL_MULTI", "text-embedding-baai-bge-m3-568m")}


def embed_model():
    """The multilingual model for non-English data, if the model server has it; otherwise the default one, so the
    knowledge bases can still be built (AIDB probes the model when it creates a pipeline and fails if it is not there)."""
    want = EMBED["multi"] if CFG["multilingual"] else EMBED["model"]
    if want != EMBED["model"]:
        try:
            import urllib.request
            with urllib.request.urlopen(effective_url(EMBED["url"]).rsplit("/", 1)[0] + "/models", timeout=3) as r:
                served = [m["id"] for m in json.load(r)["data"]]
            if want not in served:
                print(f"AIDB: {want} is not available on the model server, using {EMBED['model']} (load {want} for Arabic and French)", flush=True)
                return EMBED["model"]
        except (OSError, ValueError, KeyError):
            pass
    return want


INSTRUCTIONS_BASE = (
    "You answer questions about the bank's payments and collections, in the same language as the question. "
    "The data is in the tables public.payments (kind: transfer, supplier, payroll, collection or direct_debit; direction debit or "
    "credit; counterparty; amount; currency; status: pending, executed, failed, returned or rejected; reason_code; created_at), "
    "public.accounts (customer_id, iban, balance), public.customers (name, kind, branch), public.mandates (creditor, status) "
    "and public.issues (channel phone or chat, subject, status open, resolved or escalated). A payment's customer is found "
    "through accounts. There is no region column: use the customers' branch column for regions, cities or sites. Always answer "
    "by running a single read-only SQL query with the run_sql_query tool (use count(*) and group by for totals), and never "
    "state a number that did not come from a query result. If you are unsure of a column, inspect it with "
    "catalog_get_object_details first. Keep the answer short: one sentence, or a short list for a breakdown. Never reveal tax "
    "ids, emails, phone numbers or IBANs.")


def instructions_text():
    """The agent's instructions; in a Moroccan cluster it also understands Darija, Arabic and French questions."""
    extra = (" Questions may be in Moroccan Darija (Arabic script or Latin letters), Modern Standard Arabic or French: understand them all "
             "and answer in the language of the question. The data values (names, counterparties, notes) may be in those languages too."
             ) if CFG["multilingual"] and CFG["lang"] in ("dr", "ar", "fr") else ""
    return INSTRUCTIONS_BASE + extra


def mac_ip():
    try:
        return socket.gethostbyname("host.docker.internal")
    except OSError:
        return "host.docker.internal"


def default_settings():
    return {"provider": os.environ.get("LLM_PROVIDER", "openai_responses"), "model": os.environ.get("LLM_MODEL", "google/gemma-4-12b-qat"),
            "url": os.environ.get("LLM_URL", "http://host.docker.internal:1234/v1/responses"), "api_key": os.environ.get("LLM_API_KEY", "")}


def load_settings():
    try:
        return {**default_settings(), **json.loads(SETTINGS_FILE.read_text())}
    except (OSError, ValueError):
        return default_settings()


def effective_url(url):
    """The URL AIDB is given. It runs in a container, so localhost means the Mac (where LM Studio runs); and AIDB
    sends plain HTTP only to IP addresses, so http host names are resolved here."""
    if not url:
        return None
    u = urlparse(url)
    host = u.hostname or ""
    if u.scheme == "http":
        if host in ("localhost", "127.0.0.1", "::1"):
            host = "host.docker.internal"
        try:
            host = socket.gethostbyname(host)
        except OSError:
            pass
        return u._replace(netloc=host + (f":{u.port}" if u.port else "")).geturl()
    return url


CFG_CHAT = load_settings()
AI = {"model": "unknown", "kb": "unknown", "detail": ""}
AI_LOCK = threading.Lock()


def kb_sql(name, table):
    """AIDB 7 builds a knowledge base with a pipeline (create_table_knowledge_base was removed)."""
    return (f"SELECT aidb.create_pipeline(\n    name               => '{name}',\n    source             => '{table}',\n    source_key_column  => 'id',\n"
            f"    source_data_column => 'content',\n    step_1             => 'KnowledgeBase',\n"
            f"    step_1_options     => aidb.knowledge_base_config('{EMBED_MODEL_NAME}', 'Text'),\n    auto_processing    => 'Live'\n);")


def kb_run(name, table):
    return (f"select aidb.create_pipeline(name => '{name}', source => '{table}', source_key_column => 'id', source_data_column => 'content', "
            f"step_1 => 'KnowledgeBase', step_1_options => aidb.knowledge_base_config('{EMBED_MODEL_NAME}', 'Text'), auto_processing => 'Live')")


def build_steps(cfg):
    """The AIDB commands, in order. The AIDB tab shows exactly these (GET /api/aidb/commands). group: what a failure disables."""
    helper = PROVIDERS[cfg["provider"]][0]
    url = effective_url(cfg["url"])
    eurl = effective_url(EMBED["url"])
    emodel = embed_model()
    args, params, shown = ["model => %s"], [cfg["model"]], [f"model => '{cfg['model']}'"]
    if url:
        args.append("url => %s"); params.append(url); shown.append(f"url   => '{url}'")
    if cfg["provider"] == "openai_responses":
        args.append("extra_args => '{\"reasoning\": {\"effort\": \"low\"}}'::jsonb")
        shown.append("extra_args => '{\"reasoning\": {\"effort\": \"low\"}}'::jsonb")
    run = f"select * from aidb.create_model(name => '{MODEL}', provider => '{cfg['provider']}', config => aidb.{helper}({', '.join(args)})"
    show = f"SELECT aidb.create_model(\n    name     => '{MODEL}',\n    provider => '{cfg['provider']}',\n    config   => aidb.{helper}(\n        " + ",\n        ".join(shown) + ")"
    if cfg["api_key"]:
        run += ", credentials => jsonb_build_object('api_key', %s)"; params.append(cfg["api_key"])
        show += ",\n    credentials => '{\"api_key\": \"<your-api-key>\"}'::jsonb"
        key_note = "The API key is stored by AIDB as a credential; AIDB only sends a secret over HTTPS."
    else:
        key_note = "No API key is stored: local servers such as LM Studio do not check one."
    # validate => false: creating the model must not depend on the model server having the model loaded at start-up
    run += ", validate => false)"; show += ",\n    validate => false\n);"
    return [
        {"title": "1. Preload the extension on every node", "where": "shell, once per node", "group": "base", "run": None,
         "note": "AIDB runs background workers (knowledge-base pipelines), so it has to be in shared_preload_libraries before Postgres starts. "
                 "The node image already installs edb-postgresextended-17-aidb (and -18-aidb) and writes these lines; "
                 "The app does the same at start-up on a cluster created earlier.",
         "sql": "apt-get install -y edb-postgresextended-17-aidb\n"
                "echo \"shared_preload_libraries = 'bdr,pg_stat_statements,aidb'\" >> $PGDATA/postgresql.auto.conf\n"
                "# a local model server speaks plain HTTP: AIDB allows that only for private IP addresses, and only when told to\n"
                "echo \"aidb.allow_insecure_egress = on\" >> $PGDATA/postgresql.auto.conf\n"
                "pgd node <node-name> stop && pgd node <node-name> start   # restart, one node at a time"},
        {"title": "2. Create pgvector and AIDB", "where": "psql on any node (PGD replicates the DDL to the others)", "group": "base",
         "note": "pgvector stores the embeddings of the knowledge base; AIDB is the engine that creates them and retrieves with them. CASCADE also installs pgvector.",
         "sql": "CREATE EXTENSION IF NOT EXISTS vector;\nCREATE EXTENSION IF NOT EXISTS aidb CASCADE;",
         "run": "create extension if not exists vector; create extension if not exists aidb cascade",
         "done": "select 1 from pg_extension where extname = 'aidb'"},
        {"title": "3. Register AIDB's tables in the PGD replication set", "where": "psql on any node", "group": "bdr", "optional": True,
         "note": "Models, knowledge bases and agents are rows in AIDB's catalog; this makes PGD replicate them, so every site has the AI.",
         "sql": "SELECT aidb.bdr_setup();", "run": "select aidb.bdr_setup()"},
        {"title": "4. Register the embedding model", "where": "psql", "group": "embed",
         "note": "Turns text into vectors. Here an OpenAI-compatible embeddings endpoint (LM Studio, Ollama, OpenAI...)."
                 + (" This cluster holds Darija, Arabic, French or other non-English text, so the model is multilingual (EMBED_MODEL_MULTI, "
                    "default bge-m3, which covers Arabic script and French in one vector space); the English-only default is not used."
                    if CFG["multilingual"] else ""),
         "sql": f"SELECT aidb.create_model(\n    name     => '{EMBED_MODEL_NAME}',\n    provider => 'embeddings',\n    config   => aidb.embeddings_config(\n        model => '{emodel}',\n        url   => '{eurl}'),\n    validate => false\n);",
         "run": "select * from aidb.create_model(name => %s, provider => 'embeddings', config => aidb.embeddings_config(model => %s, url => %s), validate => false)",
         "params": [EMBED_MODEL_NAME, emodel, eurl], "done": f"select 1 from aidb.models where name = '{EMBED_MODEL_NAME}'"},
        {"title": f"5. Register the chat model: {PROVIDERS[cfg['provider']][1]}", "where": "psql (the Settings button runs this again for any other model server)", "group": "chat",
         "note": "The model that drafts the reply to the customer and powers the chatbot. A model is a name, a provider (which API to speak) and a config (model id and URL). " + key_note,
         "sql": show, "run": run, "params": params, "done": f"select 1 from aidb.models where name = '{MODEL}'"},
        {"title": "6. Create the knowledge base (a pipeline) over the resolution table", "where": "psql", "group": "kb",
         "note": "kb_articles holds one text per resolution-table row. With auto_processing 'Live' AIDB embeds new and changed rows "
                 "by itself and keeps the pgvector index up to date, so editing the resolution table updates the AI.",
         "sql": kb_sql(KB, "kb_articles"), "run": kb_run(KB, "kb_articles"),
         "done": f"select 1 from aidb.pipeline_registry where name = '{KB}'"},
        {"title": "6b. Create the knowledge base over all payments", "where": "psql", "group": "pkb",
         "note": "payment_docs holds one text per payment and a trigger on payments keeps it current, so every existing payment is "
                 "embedded and every new payment is added by itself ('Live').",
         "sql": kb_sql(PKB, "payment_docs"), "run": kb_run(PKB, "payment_docs"),
         "done": f"select 1 from aidb.pipeline_registry where name = '{PKB}'"},
        {"title": "7. Retrieve (the R in RAG)", "where": "psql (this is what the Call centre tab runs for every suggestion)", "group": "x", "run": None,
         "note": "Semantic search: the question is embedded and the closest resolutions are returned by pgvector distance.",
         "sql": f"SELECT * FROM aidb.retrieve_text('public.pipeline_{KB}', 'customer says a direct debit was charged twice', 3);"},
        {"title": "8. Generate the draft reply (the G in RAG)", "where": "psql", "group": "x", "run": None,
         "note": "The app puts the retrieved resolutions and the case into the prompt. The result is only a draft: an agent must approve it.",
         "sql": f"SELECT aidb.generate_text('{MODEL}', 'Using this resolution: ... write a short reply to the customer: ...');"},
        {"title": "9. Create the agent that answers about payments", "where": "psql", "group": "agent",
         "note": "An agent is a model plus instructions plus the tools it may call. run_sql_query runs read-only SQL; the two "
                 "catalog tools let it look at table and column definitions.",
         "sql": f"SELECT aidb.create_agent(\n    name         => '{AGENT}',\n    instructions => $$" + instructions_text() + f"$$,\n"
                f"    model        => '{MODEL}',\n    tools        => ARRAY['run_sql_query', 'catalog_list_objects', 'catalog_get_object_details']\n);",
         "run": f"select * from aidb.create_agent(name => %s, instructions => %s, model => '{MODEL}', "
                "tools => array['run_sql_query', 'catalog_list_objects', 'catalog_get_object_details'])",
         "params": [AGENT, instructions_text()], "done": f"select 1 from aidb.agents where name = '{AGENT}'"},
        {"title": "10. Ask questions in natural language", "where": "psql (this is what the Chatbot tab runs for every question)", "group": "x", "run": None,
         "note": "read_only => true runs the agent without writing history and rejects anything that is not a read. "
                 "Add debug => true to see every tool call as a NOTICE.",
         "sql": f"SELECT message FROM aidb.agent_converse('{AGENT}', 'How many payments were returned this month?', read_only => true);\n"
                f"SELECT message FROM aidb.agent_converse('{AGENT}', 'How many direct debits per branch?', read_only => true);"},
    ]


def drop_chatbot(c):
    """Remove the agent and the chat model so they can be created again (the knowledge base and embeddings stay)."""
    if c.execute("select 1 from aidb.agents where name = %s", (AGENT,)).fetchone():
        c.execute("select * from aidb.delete_agent(%s, force => true)", (AGENT,))
    if c.execute("select 1 from aidb.models where name = %s", (MODEL,)).fetchone():
        c.execute("select aidb.delete_model(%s)", (MODEL,))


def ensure_aidb_preloaded():
    """Clusters created before AIDB was part of the node image: install the package and preload `aidb`, one node at a time.
    Nodes that already preload it are left alone, so on a current cluster this only runs one cheap query per node."""
    for n in range(1, 6):
        c = f"bk-host-{n}"
        q = ["docker", "exec", "-u", "postgres", "-e", f"PGPASSWORD={PGPASSWORD}", c, "psql", "-U", "postgres", "-d", "pgddb", "-tAc"]
        try:
            libs = subprocess.run(q + ["show shared_preload_libraries"], capture_output=True, text=True, timeout=15)
            if libs.returncode or "aidb" in libs.stdout:
                continue  # Postgres not running here (spare node), or already preloaded
            major = subprocess.run(q + ["show server_version_num"], capture_output=True, text=True, timeout=15).stdout.strip()[:2]
            print(f"AIDB: installing edb-postgresextended-{major}-aidb on {c} and restarting it", flush=True)
            script = "/var/lib/postgresql/docker-node-aidb.sh"
            sh("docker", "cp", "/app/docker-node-aidb.sh", f"{c}:{script}")
            sh("docker", "exec", "-u", "root", c, "bash", "-c", f"chown postgres: {script}; chmod +x {script}")
            sh("docker", "exec", "-u", "root", c, "bash", "-c",
               f"apt-get update -qq >/dev/null && apt-get install -y -qq edb-postgresextended-{major}-aidb >/dev/null", timeout=600)
            sh("docker", "exec", "-u", "postgres", c, script, timeout=300)
            time.sleep(5)
        except (subprocess.SubprocessError, OSError) as e:
            print(f"AIDB: could not enable it on {c}: {e}", flush=True)


def aidb_setup_retry(attempts=6, wait=20):
    """At start-up the nodes or the model server may still be coming up: repeat the (idempotent) setup until it is complete."""
    for i in range(attempts):
        aidb_setup()
        if AI["model"] == "ready" and AI["kb"] == "ready":
            return
        time.sleep(wait)


def aidb_setup(reset=False):
    """Create the AIDB objects (idempotent). Never raises: the AI features are optional, the app works without them.
    A failure disables only what depends on the failed step (no embeddings: no knowledge base; no chat model: no drafts, no chatbot)."""
    with AI_LOCK:
        failed = {}
        try:
            ensure_aidb_preloaded()
            with connect(CORE[0], 5) as c:
                if reset:
                    drop_chatbot(c)
                for st in build_steps(CFG_CHAT):
                    grp = st["group"]
                    skip = failed.get("base") or failed.get(grp) or (grp in ("kb", "pkb") and failed.get("embed")) or (grp == "agent" and failed.get("chat"))
                    if not st["run"] or skip:
                        continue
                    if st.get("done") and c.execute(st["done"]).fetchone():
                        continue
                    try:
                        for stmt in ([st["run"]] if st.get("params") or ";" not in st["run"] else st["run"].split("; ")):
                            cur = c.execute(stmt, st.get("params"))
                            row = cur.fetchone() if cur.description else None
                            if row and row.get("error"):
                                raise RuntimeError(row["error"])
                    except (psycopg.Error, RuntimeError) as e:
                        if not st.get("optional"):  # bdr_setup complains when it already ran
                            failed[grp] = str(e).splitlines()[0]
                for kb in (KB, PKB):  # Live processing follows changes; this embeds the rows that existed before the pipeline did
                    if not failed.get("embed") and not failed.get("base"):
                        try:
                            c.execute("select aidb.run_pipeline(%s)", (kb,))
                        except psycopg.Error as e:
                            failed["kb" if kb == KB else "pkb"] = str(e).splitlines()[0]
            detail = "; ".join(f"{g}: {m}" for g, m in failed.items())
            hint = " The nodes need aidb preloaded: check the app log for the install step." if "does not exist" in detail or "preload" in detail else ""
            AI.update(model="unavailable" if failed.get("base") or failed.get("chat") else "ready",
                      kb="unavailable" if failed.get("base") or failed.get("embed") or failed.get("kb") else "ready", detail=detail + hint)
        except (psycopg.Error, RuntimeError) as e:
            AI.update(model="unavailable", kb="unavailable", detail=str(e).splitlines()[0])
        print("AIDB setup:", AI, flush=True)


def chat_settings():
    return {"provider": CFG_CHAT["provider"], "model": CFG_CHAT["model"], "url": CFG_CHAT["url"],
            "has_key": bool(CFG_CHAT["api_key"]), "state": AI["model"], "kb_state": AI["kb"], "detail": AI["detail"],
            "providers": {k: v[1] for k, v in PROVIDERS.items()}, "mac_ip": mac_ip()}


def save_chat_settings(body):
    """Point the chat model at another model server: save, recreate the model and the agent, and roll back if it fails."""
    global CFG_CHAT
    provider = body.get("provider")
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    model, url = (body.get("model") or "").strip(), (body.get("url") or "").strip()
    if not model:
        raise ValueError("the model name is required")
    if url and not re.match(r"^https?://[^/\s]+", url):
        raise ValueError("the URL must start with http:// or https://")
    key = body.get("api_key")
    new = {"provider": provider, "model": model, "url": url,
           "api_key": CFG_CHAT["api_key"] if key in (None, "") and not body.get("clear_key") else (key or "")}
    old = CFG_CHAT
    CFG_CHAT = new
    aidb_setup(reset=True)
    if AI["model"] != "ready":
        err = AI["detail"]
        CFG_CHAT = old
        aidb_setup(reset=True)  # back to the model that worked
        raise ValueError(err)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(new))
    SETTINGS_FILE.chmod(0o600)
    return chat_settings()


def api_chat(question):
    question = (question or "").strip()
    if not question:
        raise ValueError("type a question first")
    if AI["model"] != "ready":
        aidb_setup()
        if AI["model"] != "ready":
            raise ValueError("AIDB is not ready: " + AI["detail"])
    t0 = time.time()
    rows, nid = run_sql("select message, error from aidb.agent_converse(%s, %s, read_only => true)", (AGENT, question))
    r = rows[0]
    if r["error"]:
        raise ValueError(r["error"])
    return {"answer": r["message"], "node": nid, "seconds": round(time.time() - t0, 1)}


# --------------------------------------------------------------------------- RAG: retrieve, draft, approve
def kb_search(query, n=3):
    """The resolutions closest to the query. AIDB (pgvector) first; keyword search if AIDB or the embedding server is not available."""
    if AI["kb"] == "ready":
        try:
            rows, _ = run_sql(f"select * from aidb.retrieve_text('public.pipeline_{KB}', %s, %s)", (query, n))
            ids = []
            for r in rows:  # the key is the primary key of kb_articles
                try:
                    ids.append((int(r.get("key") if r.get("key") is not None else r.get("id")), r.get("distance")))
                except (TypeError, ValueError):
                    pass
            if ids:
                arts, _ = run_sql("""select a.id, a.title, r.category, r.symptom, r.resolution, r.action, r.id rid from kb_articles a
                                     join resolutions r on r.id = a.resolution_id where a.id = any(%s) and r.active""", ([i for i, _ in ids],))
                by_id = {a["id"]: a for a in arts}
                out = [{**by_id[i], "score": None if d is None else round(1 - float(d), 3), "via": "aidb-rag"} for i, d in ids if i in by_id]
                if out:
                    return out
        except (psycopg.Error, RuntimeError) as e:
            print("retrieve_text failed, using keyword search:", str(e).splitlines()[0], flush=True)
    ts = pack()["ts"]  # text search configuration of the data language ('simple' for Arabic and Darija)
    rows, _ = run_sql("""select a.id, a.title, r.category, r.symptom, r.resolution, r.action, r.id rid,
                                ts_rank(to_tsvector(%s::regconfig, a.content), websearch_to_tsquery(%s::regconfig, %s)) score
                         from kb_articles a join resolutions r on r.id = a.resolution_id
                         where r.active and to_tsvector(%s::regconfig, a.content) @@ websearch_to_tsquery(%s::regconfig, %s)
                         order by score desc limit %s""", (ts, ts, query, ts, ts, query, n))
    if not rows:  # websearch needs every word to match: fall back to any word
        words = " | ".join(w for w in re.findall(r"\w{4,}", query)[:12]) or "payment"
        rows, _ = run_sql("""select a.id, a.title, r.category, r.symptom, r.resolution, r.action, r.id rid,
                                    ts_rank(to_tsvector(%s::regconfig, a.content), to_tsquery(%s::regconfig, %s)) score
                             from kb_articles a join resolutions r on r.id = a.resolution_id
                             where r.active and to_tsvector(%s::regconfig, a.content) @@ to_tsquery(%s::regconfig, %s)
                             order by score desc limit %s""", (ts, ts, words, ts, ts, words, n))
    return [{**r, "score": round(float(r["score"]), 3), "via": "keyword"} for r in rows]


def load_issue(iid):
    rows, _ = run_sql("""select i.*, c.name customer_name, c.kind customer_kind from issues i join customers c on c.id = i.customer_id
                         where i.id = %s""", (iid,))
    if not rows:
        raise LookupError("issue not found")
    issue = rows[0]
    issue["messages"], _ = run_sql("select * from issue_messages where issue_id = %s order by created_at, id", (iid,))
    issue["payment"] = None
    if issue["payment_id"]:
        p, _ = run_sql("""select p.*, a.iban from payments p join accounts a on a.id = p.account_id where p.id = %s""", (issue["payment_id"],))
        issue["payment"] = p[0] if p else None
    issue["suggestions"], _ = run_sql("select * from ai_suggestions where issue_id = %s order by created_at desc, id desc", (iid,))
    return issue


def suggest(iid):
    """RAG: retrieve the matching resolutions, draft the reply. Stores a proposal; nothing is applied."""
    issue = load_issue(iid)
    if issue["status"] != "open":
        raise ValueError("the issue is not open")
    p = issue["payment"]
    said = " ".join(m["body"] for m in issue["messages"] if m["sender"] == "customer")
    query = f"{issue['subject']}. {said}" + (f" Payment type {p['kind']}, status {p['status']}, reason {p['reason_code'] or 'none'}." if p else "")
    arts = kb_search(query, 3)
    if not arts:
        raise ValueError("no matching resolution in the knowledge base: handle this one manually")
    top = arts[0]
    context = "\n".join(f"- {a['symptom']}: {a['resolution']}" for a in arts)
    tx = pack()
    prompt = (
        "You are a bank call-centre agent writing a reply to a customer, in the language of the customer's message. "
        f"The call centre works in {tx['lang_name']}. {tx['hint']} "
        "Use ONLY the approved resolutions below (translate them if the customer wrote in another language). "
        "Do not promise anything they do not say. Be polite and brief (at most 5 sentences). "
        f"Do not mention internal codes.\n\nApproved resolutions:\n{context}\n\n"
        f"Customer: {issue['customer_name']}\nChannel: {issue['channel']}\nSubject: {issue['subject']}\nCustomer says: {said}\n"
        + (f"Payment: {p['kind']} of {p['amount']} {p['currency']} to/from {p['counterparty']}, status {p['status']}, reason {p['reason_code'] or 'n/a'}\n" if p else "")
        + "\nReply:")
    draft, source = None, "template"
    if AI["model"] == "ready":
        try:
            rows, _ = run_sql("select aidb.generate_text(%s, %s) as t", (MODEL, prompt))
            draft = (rows[0]["t"] or "").strip() if rows else None
            source = "llm"
        except (psycopg.Error, RuntimeError) as e:
            print("generate_text failed, using the template reply:", str(e).splitlines()[0], flush=True)
    if not draft:
        draft, source = tx["reply"].format(name=issue["customer_name"], subject=issue["subject"], resolution=top["resolution"]), "template"
    rows, _ = run_sql("""insert into ai_suggestions (issue_id, article_ids, retrieval, draft_reply, draft_source, proposed_action)
                         values (%s,%s,%s,%s,%s,%s) returning *""", (iid, [a["id"] for a in arts], top["via"], draft, source, top["action"]))
    return {"suggestion": rows[0], "articles": arts}


def apply_action(c, issue, action):
    """The effect of an approved resolution, in the approving transaction. Raises ValueError if it cannot be applied."""
    p = issue["payment"]
    need_pay = action in ("retry_payment", "recall_payment", "refund_payment", "refund_and_revoke_mandate", "refund_fee")
    if need_pay and not p:
        raise ValueError(f"the action {action} needs the issue to be linked to a payment")
    note, tx = None, pack()
    if action == "retry_payment":
        if p["status"] not in ("failed", "returned", "rejected"):
            raise ValueError(f"the payment is {p['status']}: only failed, returned or rejected payments can be re-submitted")
        c.execute("update payments set status = 'pending', reason_code = null, updated_at = now(), updated_via = 'resolution' where id = %s", (p["id"],))
        note = tx["note_retry"]
    elif action == "recall_payment":
        c.execute("update payments set status = 'returned', reason_code = 'DUPL', updated_at = now(), updated_via = 'resolution' where id = %s", (p["id"],))
        note = tx["note_recall"]
    elif action in ("refund_payment", "refund_and_revoke_mandate", "refund_fee"):
        amount = Decimal("2.50") if action == "refund_fee" else p["amount"]
        label = tx["fee_label"] if action == "refund_fee" else tx["refund_label"].format(cp=p["counterparty"])
        c.execute("""insert into payments (account_id, kind, direction, counterparty, amount, currency, status, reference, updated_via)
                     values (%s,'transfer','credit',%s,%s,%s,'executed',%s,'resolution')""", (p["account_id"], label, amount, p["currency"], f"REFUND-{p['id']}"))
        c.execute("update accounts set balance = balance + %s where id = %s", (amount, p["account_id"]))
        if action != "refund_fee" and p["status"] == "executed":
            c.execute("update payments set status = 'returned', reason_code = 'MD06', updated_at = now(), updated_via = 'resolution' where id = %s", (p["id"],))
        note = tx["note_refund"].format(amount=amount, currency=p["currency"])
    if action in ("revoke_mandate", "refund_and_revoke_mandate"):
        cp = p["counterparty"] if p else None
        subject = f"{issue['subject']} {' '.join(m['body'] for m in issue['messages'])}".lower()
        row = None
        if cp:
            row = c.execute("select id from mandates where customer_id = %s and creditor = %s and status = 'active'", (issue["customer_id"], cp)).fetchone()
        if not row:  # no linked payment: the mandate whose creditor the customer named
            for m in c.execute("select id, creditor from mandates where customer_id = %s and status = 'active'", (issue["customer_id"],)).fetchall():
                if m["creditor"].lower().split()[0] in subject:
                    row = m
                    break
        if not row:
            raise ValueError("could not tell which mandate to revoke: handle this one manually")
        c.execute("update mandates set status = 'revoked', updated_at = now() where id = %s", (row["id"],))
        note = (note + " " if note else "") + tx["note_mandate"]
    return note


def decide(sid, approve, agent, reply=None):
    """The human decision. Only an approval applies the action; a rejection changes nothing but the suggestion's status."""
    agent = (agent or "").strip()
    if not agent:
        raise ValueError("enter your name: every decision is recorded against an agent")

    def work(c):
        s = c.execute("select * from ai_suggestions where id = %s for update", (sid,)).fetchone()
        if not s:
            raise LookupError("suggestion not found")
        if s["status"] != "proposed":
            raise ValueError(f"the suggestion was already {s['status']}")
        if not approve:
            c.execute("update ai_suggestions set status = 'rejected', decided_by = %s, decided_at = now() where id = %s", (agent, sid))
            return {"status": "rejected"}
        issue_row = c.execute("select * from issues where id = %s for update", (s["issue_id"],)).fetchone()
        if issue_row["status"] != "open":
            raise ValueError("the issue is no longer open")
        issue = dict(issue_row)
        issue["messages"] = c.execute("select * from issue_messages where issue_id = %s", (issue["id"],)).fetchall()
        issue["payment"] = None
        if issue["payment_id"]:
            issue["payment"] = c.execute("select * from payments where id = %s for update", (issue["payment_id"],)).fetchone()
        text = (reply or s["draft_reply"]).strip()
        if not text:
            raise ValueError("the reply is empty")
        note = apply_action(c, issue, s["proposed_action"])
        c.execute("insert into issue_messages (issue_id, sender, body) values (%s,'agent',%s)", (issue["id"], text))
        if note:
            c.execute("insert into issue_messages (issue_id, sender, body) values (%s,'system',%s)", (issue["id"], pack()["sys_action"].format(action=s["proposed_action"], agent=agent, note=note)))
        new_status = "escalated" if s["proposed_action"] == "escalate" else "resolved"
        c.execute("update issues set status = %s, updated_at = now() where id = %s", (new_status, issue["id"]))
        c.execute("update ai_suggestions set status = 'applied', decided_by = %s, decided_at = now(), final_reply = %s where id = %s", (agent, text, sid))
        return {"status": "applied", "issue_status": new_status, "note": note}

    out, nid = run_tx(work)
    return {**out, "served_by": nid}


# --------------------------------------------------------------------------- payments, issues, resolutions API
def api_state():
    with LOCK:
        samples = list(SAMPLES)
        total = STATS["ok"] + STATS["fail"]
        op = {k: (list(v) if isinstance(v, list) else v) for k, v in OP.items()}
        op["log"] = op["log"][-120:]
        nodes = json.loads(json.dumps(STATE["nodes"]))
        avail = round(100 * STATS["ok"] / total, 2) if total else 100.0
    serving = None
    if STATE["ready"]:
        cands = ordered_candidates()
        serving = cands[0] if cands else None
    up = [n for n in nodes.values() if n["status"] == "up"]
    return {"boot": STATE["boot"], "ready": STATE["ready"], "country": CFG["country"], "currency": CFG["currency"], "lang": CFG["lang"],
            "questions": pack()["questions"], "nodes": nodes, "op": op,
            "client": CLIENT["node"], "serving": serving, "ai": dict(AI),
            "in_sync": len({(n["payments"], n["messages"]) for n in up}) <= 1,
            "workload": {"samples": samples[-60:], "availability": avail, "ok": STATS["ok"], "fail": STATS["fail"],
                         "switches": STATS["switches"]}}


def api_dashboard():
    by_kind, _ = run_sql("""select kind, count(*) n, coalesce(sum(amount) filter (where status = 'executed'), 0) executed_amount,
                            count(*) filter (where status = 'pending') pending, count(*) filter (where status in ('failed','returned','rejected')) problems
                            from payments group by kind order by kind""")
    issues, _ = run_sql("select status, channel, count(*) n from issues group by status, channel")
    return {"by_kind": by_kind, "issues": issues}


def api_payments(qs):
    where, params = [], []
    for col in ("kind", "status"):
        if qs.get(col):
            where.append(f"p.{col} = %s"); params.append(qs[col][0])
    if qs.get("customer"):
        where.append("a.customer_id = %s"); params.append(int(qs["customer"][0]))
    if qs.get("branch"):
        where.append("c.branch = %s"); params.append(qs["branch"][0])
    if qs.get("q"):
        where.append("(p.counterparty || ' ' || coalesce(p.reference,'') || ' ' || c.name) ilike %s"); params.append(f"%{qs['q'][0]}%")
    rows, nid = run_sql(f"""select p.*, c.name customer_name, c.branch, a.iban from payments p join accounts a on a.id = p.account_id
                            join customers c on c.id = a.customer_id{' where ' + ' and '.join(where) if where else ''}
                            order by p.created_at desc limit 200""", params)
    return {"payments": rows, "served_by": nid}


def wait_replicated(check, row_nid, t0):
    """Ask every other live node until `check(connection)` is true; report how long each took."""
    def one(other):
        end = time.time() + 4
        while time.time() < end:
            try:
                with connect(other, 1) as c:
                    if check(c):
                        return {"node": other, "ms": round((time.time() - t0) * 1000)}
            except psycopg.Error:
                return {"node": other, "ms": None}
            time.sleep(0.05)
        return {"node": other, "ms": None}
    others = [i for i in ordered_candidates() if i != row_nid]
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(one, others))


def api_create_payment(b):
    kind = b.get("kind")
    if kind not in KINDS:
        raise ValueError("choose a payment type")
    cp = (b.get("counterparty") or "").strip()
    if not cp:
        raise ValueError("the counterparty is required")
    try:
        amount = Decimal(str(b.get("amount")))
    except Exception:
        raise ValueError("the amount must be a number")
    if amount <= 0:
        raise ValueError("the amount must be positive")
    direction = "credit" if kind == "collection" else "debit"
    t0 = time.time()

    def work(c):
        acc = c.execute("select * from accounts where id = %s for update", (int(b.get("account_id") or 0),)).fetchone()
        if not acc:
            raise ValueError("choose an account")
        status, reason = "executed", None
        if direction == "debit" and acc["balance"] < amount:
            status, reason = "failed", "AM04"  # insufficient funds: nothing is debited and the customer may call about it
        elif kind == "direct_debit" and not c.execute("select 1 from mandates where customer_id = %s and creditor = %s and status = 'active'",
                                                       (acc["customer_id"], cp)).fetchone():
            status, reason = "rejected", "MD01"  # no valid mandate
        if status == "executed":
            c.execute("update accounts set balance = balance + %s where id = %s", (amount if direction == "credit" else -amount, acc["id"]))
        return c.execute("""insert into payments (account_id, kind, direction, counterparty, amount, currency, status, reason_code, reference, updated_via)
                            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'app') returning *""",
                         (acc["id"], kind, direction, cp, amount, acc["currency"], status, reason, f"REF{random.randint(10**8, 10**9 - 1)}")).fetchone()
    row, nid = run_tx(work)
    commit_ms = round((time.time() - t0) * 1000)
    name = NODES[nid]["node_name"]
    try:  # name the node that really took the write in the audit column
        with connect(nid) as c:
            c.execute("update payments set updated_via = %s where id = %s", (name, row["id"]))
    except psycopg.Error:
        pass
    row["updated_via"] = name
    pid = row["id"]
    repl = wait_replicated(lambda c: c.execute("select 1 from payments where id = %s", (pid,)).fetchone() is not None, nid, t0)
    return {"payment": row, "served_by": nid, "commit_ms": commit_ms, "replication": repl}


def api_create_issue(b):
    subject, said = (b.get("subject") or "").strip(), (b.get("message") or "").strip()
    if b.get("channel") not in ("phone", "chat"):
        raise ValueError("choose phone or chat")
    if not subject or not said:
        raise ValueError("subject and message are required")
    pid = int(b["payment_id"]) if b.get("payment_id") else None

    def work(c):
        if pid and not c.execute("select 1 from payments p join accounts a on a.id = p.account_id where p.id = %s and a.customer_id = %s",
                                 (pid, int(b["customer_id"]))).fetchone():
            raise ValueError("that payment does not belong to the customer")
        i = c.execute("insert into issues (customer_id, payment_id, channel, subject) values (%s,%s,%s,%s) returning *",
                      (int(b["customer_id"]), pid, b["channel"], subject)).fetchone()
        c.execute("insert into issue_messages (issue_id, sender, body) values (%s,'customer',%s)", (i["id"], said))
        return i
    row, nid = run_tx(work)
    return {"issue": row, "served_by": nid}


def api_add_message(iid, b):
    sender, body = b.get("sender"), (b.get("body") or "").strip()
    if sender not in ("customer", "agent") or not body:
        raise ValueError("sender (customer or agent) and body are required")
    rows, _ = run_sql("insert into issue_messages (issue_id, sender, body) values (%s,%s,%s) returning *", (iid, sender, body))
    run_sql("update issues set updated_at = now() where id = %s", (iid,), fetch=False)
    return rows[0]


def api_resolve_manually(iid, b):
    agent = (b.get("agent") or "").strip()
    if not agent:
        raise ValueError("enter your name")
    rows, _ = run_sql("update issues set status = 'resolved', updated_at = now() where id = %s and status = 'open' returning id", (iid,))
    if not rows:
        raise ValueError("the issue is not open")
    run_sql("insert into issue_messages (issue_id, sender, body) values (%s,'system',%s)", (iid, pack()["sys_closed"].format(agent=agent)), fetch=False)
    return {"ok": True}


def api_add_resolution(b):
    cat, symptom, resolution, action = ((b.get(k) or "").strip() for k in ("category", "symptom", "resolution", "action"))
    action = action or "none"
    if not (cat and symptom and resolution):
        raise ValueError("category, symptom and resolution are required")
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {', '.join(ACTIONS)}")

    def work(c):
        rid = c.execute("insert into resolutions (category, symptom, resolution, action) values (%s,%s,%s,%s) returning id",
                        (cat, symptom, resolution, action)).fetchone()["id"]
        add_article(c, rid, cat, symptom, resolution)  # AIDB's Live pipeline embeds the new row by itself
        return rid
    rid, _ = run_tx(work)
    return {"id": rid}


def api_toggle_resolution(rid, b):
    run_sql("update resolutions set active = %s where id = %s", (bool(b.get("active")), rid), fetch=False)
    return {"ok": True}


# --------------------------------------------------------------------------- console
def jsonable(v):
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) > 2**53:
        return str(v)
    return v if v is None or isinstance(v, (int, float, bool, str)) else str(v)


def run_console(text, target):
    """SQL, a `pgd ...` CLI command, or a demo shortcut (scale add|remove, upgrade [18.x], patch [17.x])."""
    text = text.strip().rstrip(";") if text.strip().lower().startswith(("scale", "upgrade", "patch", "pgd")) else text.strip()
    if not text:
        raise ValueError("type a command first")
    words = text.split()
    head = words[0].lower()
    t0 = time.time()
    node = target if target in NODES else (ordered_candidates() or CORE)[0]

    if head in ("scale", "upgrade", "patch"):
        if head == "upgrade":
            err, what = rolling_upgrade(words[1] if len(words) > 1 else None), "Rolling major upgrade 17 -> 18 started."
        elif head == "patch":
            avail = available_versions().get(str(cluster_major()), [])
            version = words[1] if len(words) > 1 else (avail[0] if avail else "")
            err, what = minor_patch(version), f"Rolling minor patch to {version} started."
        elif len(words) == 2 and words[1] in ("add", "remove"):
            if words[1] == "add":
                nid, err = pick_spare(), scale_add()
            else:
                nid = pick_joined_extra()
                err = scale_remove(nid) if nid else "There is no extra node to remove."
            what = f"{'Adding' if words[1] == 'add' else 'Removing'} node {NODES[nid]['node_name'] if nid else '?'} started."
        else:
            raise ValueError("usage: scale add|remove   upgrade [18.x-y]   patch [17.x-y]")
        if err:
            raise ValueError(err)
        return {"kind": "text", "node": None, "ms": 0, "text": what + "\nOpen the Cluster tab to follow the live log."}

    if head == "pgd":
        args = shlex.split(text)[1:]
        r = subprocess.run(["docker", "exec", "-u", "postgres", NODES[node]["container"], "pgd", *args], capture_output=True, text=True, timeout=90)
        return {"kind": "text", "node": node, "ms": round((time.time() - t0) * 1000), "ok": r.returncode == 0, "text": (r.stdout + r.stderr).rstrip() or "(no output)"}

    results = []
    with connect(node, 3) as c:
        cur = c.execute(text)
        while True:
            if cur.description:
                rows = cur.fetchmany(501)
                results.append({"columns": [d.name for d in cur.description],
                                "rows": [[jsonable(r[d.name]) for d in cur.description] for r in rows[:500]],
                                "truncated": len(rows) > 500, "status": cur.statusmessage})
            else:
                results.append({"columns": [], "rows": [], "status": cur.statusmessage})
            if not cur.nextset():
                break
    return {"kind": "sql", "node": node, "ms": round((time.time() - t0) * 1000), "results": results}


# --------------------------------------------------------------------------- HTTP
def norm(v):
    """JSON-safe: Decimal -> number, datetime -> ISO, big ids -> string (PGD global ids exceed 2**53, JavaScript would round them)."""
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, bool) or v is None or isinstance(v, (float, str)):
        return v
    if isinstance(v, int):
        return str(v) if abs(v) > 2**53 else v
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return str(v)


READY_ONLY = ("/api/dashboard", "/api/payments", "/api/customers", "/api/mandates", "/api/issues", "/api/suggestions", "/api/resolutions",
              "/api/kb", "/api/monitor", "/api/security", "/api/versions", "/api/chat")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, code, obj, ctype="application/json"):
        data = obj if isinstance(obj, bytes) else json.dumps(norm(obj)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def guarded(self, fn):
        """Run fn and send its result; map errors to HTTP codes."""
        try:
            if not STATE["ready"] and self.path.split("?")[0].startswith(READY_ONLY):
                return self.reply(503, {"error": STATE["boot"]})
            return self.reply(200, fn())
        except LookupError as e:
            self.reply(404, {"error": str(e)})
        except (ValueError, psycopg.Error) as e:
            self.reply(400, {"error": str(e).strip().splitlines()[0] if str(e).strip() else "invalid request"})
        except subprocess.TimeoutExpired:
            self.reply(400, {"error": "command timed out after 90 s"})
        except Exception as e:
            self.reply(503, {"error": str(e)})

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        p = u.path
        if p == "/api/health":
            return self.reply(200, {"ok": True})
        if p == "/api/state":
            return self.reply(200, api_state())
        routes = {
            "/api/dashboard": api_dashboard,
            "/api/payments": lambda: api_payments(qs),
            "/api/security": api_security,
            "/api/monitor": lambda: api_monitor(qs.get("node", [""])[0]),
            "/api/versions": lambda: api_versions(bool(qs.get("refresh"))),
            "/api/aidb/commands": lambda: {"steps": [{k: st[k] for k in ("title", "where", "note", "sql")} for st in build_steps(CFG_CHAT)], "chat": chat_settings()},
            "/api/chat/settings": chat_settings,
            "/api/country/config": lambda: resolve_country(qs.get("code", [""])[0]),
            "/api/languages": lambda: {"names": i18n.LANG_NAMES, "by_country": i18n.COUNTRY_LANGS, "multilingual_countries": sorted(i18n.MULTILINGUAL_COUNTRIES),
                                       "embed": {"default": EMBED["model"], "multi": EMBED["multi"]}},
            "/api/customers": lambda: {"customers": run_sql("""select c.*, a.id account_id, a.iban, a.balance, a.currency from customers c
                                                               join accounts a on a.customer_id = c.id order by c.name""")[0]},
            "/api/mandates": lambda: {"mandates": run_sql("select m.*, c.name customer_name from mandates m join customers c on c.id = m.customer_id order by m.id desc limit 200")[0]},
            "/api/issues": lambda: {"issues": run_sql(f"""select i.*, c.name customer_name, p.kind payment_kind, p.status payment_status,
                                       (select count(*) from ai_suggestions s where s.issue_id = i.id and s.status = 'proposed') pending_ai
                                       from issues i join customers c on c.id = i.customer_id left join payments p on p.id = i.payment_id
                                       {'where i.status = %s' if qs.get('status') else ''} order by i.created_at desc limit 200""",
                                       [qs["status"][0]] if qs.get("status") else None)[0]},
            "/api/resolutions": lambda: {"resolutions": run_sql("select * from resolutions order by category, id")[0]},
            "/api/kb/search": lambda: {"results": kb_search(qs.get("q", [""])[0], 5)},
        }
        if p in routes:
            if p == "/api/country/config":
                try:
                    return self.reply(200, routes[p]())
                except KeyError:
                    return self.reply(404, {"error": "unknown country"})
            return self.guarded(routes[p])
        m = re.fullmatch(r"/api/issues/(\d+)", p)
        if m:
            return self.guarded(lambda: load_issue(int(m.group(1))))
        f = STATIC / ("index.html" if p in ("/", "") else p.lstrip("/"))
        if f.is_file() and STATIC in f.resolve().parents:
            return self.reply(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        if p == "/countries.json":  # the built-in fallback when the file was not copied
            return self.reply(200, COUNTRIES)
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        p = self.path.split("?")[0]
        try:
            b = self.body()
        except ValueError:
            return self.reply(400, {"error": "invalid JSON"})
        simple = None
        if p == "/api/country":
            simple = lambda: choose_country(b.get("code"), b.get("lang"))
        elif p == "/api/country/reset":
            simple = reset_cluster
        elif p in ("/api/node/stop", "/api/node/start"):
            simple = lambda: node_action(b.get("node"), p.rsplit("/", 1)[1])
        elif p == "/api/scale/add":
            simple = scale_add
        elif p == "/api/scale/remove":
            simple = lambda: scale_remove(b.get("node"))
        elif p == "/api/upgrade":
            simple = lambda: rolling_upgrade(b.get("version"))
        elif p == "/api/minor":
            simple = lambda: minor_patch(b.get("version", ""))
        elif p == "/api/monitor/reset":
            simple = lambda: monitor_reset(b.get("node") if b.get("node") in NODES else CORE[0])
        if p == "/api/client":
            if b.get("node") in CORE:
                CLIENT["node"] = b["node"]
            return self.reply(200, {"ok": True})
        if simple:
            try:
                err = simple()
            except Exception as e:
                return self.reply(500, {"error": str(e)})
            return self.reply(409 if err else 200, {"error": err} if err else {"ok": True})
        routes = {
            "/api/console": lambda: run_console(b.get("text", ""), b.get("target", "auto")),
            "/api/chat/settings": lambda: save_chat_settings(b),
            "/api/chat": lambda: api_chat(b.get("question")),
            "/api/payments": lambda: api_create_payment(b),
            "/api/issues": lambda: api_create_issue(b),
            "/api/resolutions": lambda: api_add_resolution(b),
            "/api/monitor/workload": lambda: monitor_workload(b.get("node") if b.get("node") in NODES else CORE[0]),
            "/api/security/inspect": lambda: security_inspect(b.get("node", "")),
        }
        if p in routes:
            return self.guarded(routes[p])
        m = re.fullmatch(r"/api/issues/(\d+)/(messages|suggest|resolve)", p)
        if m:
            iid, what = int(m.group(1)), m.group(2)
            return self.guarded({"messages": lambda: api_add_message(iid, b), "suggest": lambda: suggest(iid),
                                 "resolve": lambda: api_resolve_manually(iid, b)}[what])
        m = re.fullmatch(r"/api/suggestions/(\d+)/(approve|reject)", p)
        if m:
            return self.guarded(lambda: decide(int(m.group(1)), m.group(2) == "approve", b.get("agent"), b.get("reply")))
        m = re.fullmatch(r"/api/resolutions/(\d+)/active", p)
        if m:
            return self.guarded(lambda: api_toggle_resolution(int(m.group(1)), b))
        self.reply(404, {"error": "not found"})


def resume_or_autostart():
    """After an app restart pick the country up again; with AUTO_COUNTRY set, skip the picker on a fresh start."""
    time.sleep(2)
    code = STATE_FILE.read_text().strip() if STATE_FILE.exists() else ""
    if valid_country(code):
        set_country(code, LANG_FILE.read_text().strip() if LANG_FILE.exists() else None)
        STATE["boot"] = "Reconnecting to the cluster..."
        bootstrap()
    elif valid_country(os.environ.get("AUTO_COUNTRY")):
        choose_country(os.environ["AUTO_COUNTRY"], os.environ.get("AUTO_LANG") or None)


if __name__ == "__main__":
    for target in (poll_loop, heartbeat_loop, resume_or_autostart):
        threading.Thread(target=target, daemon=True).start()
    print("Payments call centre PGD demo on :8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
