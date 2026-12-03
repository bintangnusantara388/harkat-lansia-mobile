import ast
import csv
import hmac
import io
import json
import os
import re
import sqlite3
import tempfile
import time
import uuid
from contextlib import closing
from datetime import datetime
from functools import wraps
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = os.environ.get("SECRET_KEY", "harkat-lansia-mvp-session-key-v2")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

DEFAULT_ADMIN_PASSWORD = "admin123"
_LOGIN_ATTEMPTS = {}  # ip -> list[timestamp]
LOGIN_WINDOW_SEC = 300
LOGIN_MAX_ATTEMPTS = 8


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def get_admin_password():
    return os.environ.get("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)


def is_using_default_password():
    return get_admin_password() == DEFAULT_ADMIN_PASSWORD


def resolve_db_path():
    env_path = os.environ.get("DATABASE_PATH")
    if env_path:
        return env_path
    if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        return os.path.join(tempfile.gettempdir(), "harkat.db")
    local_dir = os.path.join(BASE_DIR, "data")
    local_path = os.path.join(local_dir, "harkat.db")
    try:
        os.makedirs(local_dir, exist_ok=True)
        if os.access(local_dir, os.W_OK):
            return local_path
    except OSError:
        pass
    return os.path.join(tempfile.gettempdir(), "harkat.db")


DB = resolve_db_path()

DEFAULT_CATALOG = [
    {
        "id": 1,
        "name": "Paket Sembako Sehat",
        "group": "Belanja",
        "pillar": "Daily Life",
        "price": 85000,
        "unit": "paket",
        "icon": "🧺",
        "badge": "Populer",
        "eta": "Antar hari yang sama",
        "highlights": ["Beras rendah glikemik 2 kg", "Oatmeal & minyak rendah jenuh", "Dikemas rapi dan mudah dibuka"],
        "desc": "Beras rendah glikemik, oatmeal, minyak sehat, dan kebutuhan pokok pilihan untuk keluarga.",
        "active": 1,
    },
    {
        "id": 2,
        "name": "Menu Sehat Lansia",
        "group": "Belanja",
        "pillar": "Health",
        "price": 28000,
        "unit": "porsi",
        "icon": "🥣",
        "badge": "Rendah Garam",
        "eta": "Siap antar 45–60 menit",
        "highlights": ["Tekstur lembut & mudah dikunyah", "Rendah natrium & tanpa MSG berlebih", "Porsi seimbang protein dan sayur"],
        "desc": "Pilihan makanan harian bertekstur lembut, bergizi seimbang, dan praktis.",
        "active": 1,
    },
    {
        "id": 3,
        "name": "Popok Dewasa Nyaman",
        "group": "Belanja",
        "pillar": "Care",
        "price": 65000,
        "unit": "pak",
        "icon": "🩲",
        "badge": "Harian",
        "eta": "Antar hari yang sama",
        "highlights": ["Bahan lembut & sirkulasi udara baik", "Daya serap tinggi untuk malam hari", "Tersedia ukuran M, L, dan XL (tulis di catatan)"],
        "desc": "Daya serap tinggi dan lembut di kulit untuk kebutuhan perawatan sehari-hari.",
        "active": 1,
    },
    {
        "id": 4,
        "name": "Tongkat Jalan Ergonomis",
        "group": "Belanja",
        "pillar": "Care",
        "price": 120000,
        "unit": "buah",
        "icon": "🦯",
        "badge": "Anti Selip",
        "eta": "Antar 1–2 hari kerja",
        "highlights": ["Tinggi dapat disesuaikan", "Pegangan empuk tidak licin", "Ujung karet stabil untuk lantai rumah"],
        "desc": "Alat bantu mobilitas ringan dengan pegangan nyaman dan ujung karet stabil.",
        "active": 1,
    },
    {
        "id": 5,
        "name": "Pendamping Lansia",
        "group": "Jasa",
        "pillar": "Care",
        "price": 75000,
        "unit": "jam",
        "icon": "🤝",
        "badge": "Favorit",
        "eta": "Penjadwalan fleksibel",
        "highlights": ["Pendampingan makan, minum obat, dan mobilitas", "Laporan singkat ke keluarga setelah sesi", "Minimal pemesanan 1 jam"],
        "desc": "Pendampingan aktivitas harian di rumah dengan penuh empati dan kesabaran.",
        "active": 1,
    },
    {
        "id": 6,
        "name": "Antar Jemput Klinik",
        "group": "Jasa",
        "pillar": "Care",
        "price": 50000,
        "unit": "perjalanan",
        "icon": "🚗",
        "badge": "Terjadwal",
        "eta": "Pesan minimal H-1",
        "highlights": ["Bantuan naik-turun kendaraan", "Tersedia opsi tunggu selama kontrol", "Pengemudi ramah lansia"],
        "desc": "Transportasi ramah lansia untuk kunjungan kontrol rutin ke klinik atau rumah sakit.",
        "active": 1,
    },
    {
        "id": 7,
        "name": "Kunjungan Perawatan Rumah",
        "group": "Jasa",
        "pillar": "Health",
        "price": 100000,
        "unit": "kunjungan",
        "icon": "🏠",
        "badge": "Home Care",
        "eta": "Sesuai jadwal tersedia",
        "highlights": ["Pengecekan tanda vital dasar", "Bantuan perawatan ringan di rumah", "Catatan perkembangan untuk keluarga"],
        "desc": "Kunjungan mitra perawatan ke rumah untuk cek tanda vital dan dukungan pemulihan.",
        "active": 1,
    },
    {
        "id": 8,
        "name": "Teman Aktivitas & Bincang",
        "group": "Jasa",
        "pillar": "Wellbeing",
        "price": 40000,
        "unit": "jam",
        "icon": "☕",
        "badge": "Sosial",
        "eta": "Penjadwalan fleksibel",
        "highlights": ["Membaca bersama, permainan memori, atau bincang santai", "Mengurangi rasa kesepian di rumah", "Cocok untuk lansia yang tinggal sendiri"],
        "desc": "Teman berbincang, membaca, dan aktivitas ringan untuk menjaga kesehatan mental.",
        "active": 1,
    },
    {
        "id": 9,
        "name": "Senam Lansia Komunitas",
        "group": "Jasa",
        "pillar": "Wellbeing",
        "price": 0,
        "unit": "sesi",
        "icon": "🧘",
        "badge": "Gratis",
        "eta": "Jadwal rutin mingguan",
        "highlights": ["Gerakan peregangan lembut & aman", "Membangun pertemanan antar lansia", "Gratis melalui jejaring komunitas"],
        "desc": "Aktivitas kebugaran bersama komunitas sekitar; jadwal mengikuti wilayah layanan.",
        "active": 1,
    },
    {
        "id": 10,
        "name": "Konsultasi Keluarga",
        "group": "Jasa",
        "pillar": "Family",
        "price": 0,
        "unit": "sesi",
        "icon": "👨‍👩‍👧",
        "badge": "Gratis",
        "eta": "Sesi daring / tatap muka",
        "highlights": ["Panduan pembagian peran perawatan keluarga", "Tips komunikasi ramah lansia", "Gratis untuk keluarga terdaftar"],
        "desc": "Sesi informasi, berbagi pengalaman, dan panduan perencanaan perawatan keluarga.",
        "active": 1,
    },
    {
        "id": 11,
        "name": "Pendampingan Info Jaminan & Bantuan",
        "group": "Jasa",
        "pillar": "Finance",
        "price": 0,
        "unit": "sesi",
        "icon": "🛡️",
        "badge": "Gratis",
        "eta": "Respon 1–2 hari kerja",
        "highlights": ["Informasi alur administrasi BPJS & bansos", "Edukasi pencegahan penipuan keuangan lansia", "Layanan informasi gratis"],
        "desc": "Panduan administrasi BPJS, perlindungan finansial, dan akses program bantuan lansia.",
        "active": 1,
    },
    {
        "id": 12,
        "name": "Kotak Pengingat Obat 7 Hari",
        "group": "Belanja",
        "pillar": "Health",
        "price": 35000,
        "unit": "buah",
        "icon": "💊",
        "badge": "Praktis",
        "eta": "Antar hari yang sama",
        "highlights": ["Label huruf besar (Senin–Minggu, Pagi–Malam)", "Tutup mudah dibuka untuk tangan lansia", "Material food-grade bebas BPA"],
        "desc": "Wadah obat berlabel besar (Pagi–Malam) agar jadwal minum obat lebih mudah dipantau.",
        "active": 1,
    },
]

CATALOG = DEFAULT_CATALOG  # backward-compatible reference

PILLARS = [
    ("Health", "Kesehatan", "❤️", "Monitoring kesehatan, pengingat obat & kontrol, konsultasi dokter, home visit & ambulans, emergency button."),
    ("Care", "Perawatan Harian", "🏡", "Caregiver harian, perawat lansia, pendamping aktivitas, bantuan mandi/makan, pendamping kontrol RS."),
    ("Wellbeing", "Mental & Sosial", "🌼", "Komunitas & aktivitas, senam, pengajian, kelas, konseling & buddy system, video call keluarga."),
    ("Finance", "Keuangan & Perlindungan", "🛡️", "Pengelolaan uang saku, pembayaran tagihan & obat, asuransi & BPJS, dana darurat & donasi."),
    ("Daily Life", "Kehidupan Sehari-hari", "🛒", "Antar-jemput & transportasi, belanja, makanan, laundry, kebersihan rumah & pengantaran obat."),
    ("Family", "Family Command Center", "👨‍👩‍👧", "Dashboard kondisi orang tua, notifikasi & laporan harian, semua informasi dalam satu tampilan."),
]

VALID_PILLAR_KEYS = {p[0] for p in PILLARS}
VALID_GROUPS = {"Belanja", "Jasa"}

DEFAULT_TASKS = [
    ("Minum air putih minimal 6 gelas", "Pagi"),
    ("Minum obat sesuai resep dokter", "Pagi"),
    ("Aktivitas ringan / peregangan 15 menit", "Pagi"),
    ("Makan teratur dengan gizi seimbang", "Siang"),
    ("Berkomunikasi dengan keluarga atau kerabat", "Sore"),
]

VALID_STATUSES = [
    "Pesanan diterima",
    "Diproses",
    "Dalam perjalanan",
    "Selesai",
    "Dibatalkan",
]

VALID_TIME_SLOTS = {"Pagi", "Siang", "Sore", "Malam", "Fleksibel"}


def get_db():
    db_dir = os.path.dirname(os.path.abspath(DB))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.OperationalError:
        pass
    ensure_tables(conn)
    return conn


def ensure_tables(conn):
    conn.execute(
        """CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT,
            name TEXT,
            phone TEXT,
            address TEXT,
            items TEXT,
            total INTEGER,
            status TEXT,
            created TEXT,
            notes TEXT DEFAULT '',
            role TEXT DEFAULT 'Keluarga',
            area TEXT DEFAULT ''
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS checks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            task TEXT,
            done INTEGER DEFAULT 0,
            day TEXT,
            time_slot TEXT DEFAULT 'Pagi'
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS catalog_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            group_name TEXT NOT NULL,
            pillar TEXT NOT NULL,
            price INTEGER NOT NULL DEFAULT 0,
            unit TEXT NOT NULL DEFAULT 'paket',
            icon TEXT NOT NULL DEFAULT '🛍️',
            badge TEXT DEFAULT '',
            eta TEXT DEFAULT '',
            highlights TEXT DEFAULT '[]',
            description TEXT DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1
        )"""
    )

    conn.execute(
        """CREATE TABLE IF NOT EXISTS admin_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            detail TEXT DEFAULT '',
            created TEXT NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS worry_checks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            eaten INTEGER NOT NULL DEFAULT 1,
            medicine INTEGER NOT NULL DEFAULT 1,
            complaint INTEGER NOT NULL DEFAULT 0,
            left_room INTEGER NOT NULL DEFAULT 1,
            communicated INTEGER NOT NULL DEFAULT 1,
            activity INTEGER NOT NULL DEFAULT 1,
            level TEXT NOT NULL,
            recommendation TEXT NOT NULL,
            note TEXT DEFAULT '',
            checked_by TEXT DEFAULT 'Keluarga',
            created TEXT NOT NULL
        )"""
    )

    count = conn.execute("SELECT COUNT(*) FROM catalog_items").fetchone()[0]
    if count == 0:
        for item in DEFAULT_CATALOG:
            conn.execute(
                """INSERT INTO catalog_items(
                    id, name, group_name, pillar, price, unit, icon, badge, eta, highlights, description, active
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item["id"],
                    item["name"],
                    item["group"],
                    item["pillar"],
                    item["price"],
                    item["unit"],
                    item["icon"],
                    item.get("badge", ""),
                    item.get("eta", ""),
                    json.dumps(item.get("highlights", []), ensure_ascii=False),
                    item.get("desc", ""),
                    item.get("active", 1),
                ),
            )
        conn.commit()


def init_db():
    with closing(get_db()) as conn:
        order_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "notes" not in order_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN notes TEXT DEFAULT ''")
        if "role" not in order_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN role TEXT DEFAULT 'Keluarga'")
        if "area" not in order_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN area TEXT DEFAULT ''")

        check_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(checks)").fetchall()
        }
        if "time_slot" not in check_cols:
            conn.execute("ALTER TABLE checks ADD COLUMN time_slot TEXT DEFAULT 'Pagi'")

        conn.commit()


def parse_json_list(raw):
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return data
    except (ValueError, TypeError):
        pass
    try:
        data = ast.literal_eval(raw)
        if isinstance(data, list):
            return data
    except (ValueError, SyntaxError):
        pass
    return []


def row_to_catalog_item(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "group": row["group_name"],
        "pillar": row["pillar"],
        "price": row["price"],
        "unit": row["unit"],
        "icon": row["icon"],
        "badge": row["badge"] or "",
        "eta": row["eta"] or "",
        "highlights": parse_json_list(row["highlights"]),
        "desc": row["description"] or "",
        "active": bool(row["active"]),
    }


def row_to_order(row):
    return {
        "code": row["code"],
        "name": row["name"],
        "phone": row["phone"],
        "address": row["address"],
        "items": parse_json_list(row["items"]),
        "total": row["total"],
        "status": row["status"],
        "created": row["created"],
        "notes": row["notes"] or "",
        "role": row["role"] or "Keluarga",
        "area": row["area"] or "",
    }


def fetch_catalog(only_active=True):
    with closing(get_db()) as conn:
        if only_active:
            rows = conn.execute(
                "SELECT * FROM catalog_items WHERE active=1 ORDER BY id ASC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM catalog_items ORDER BY id ASC"
            ).fetchall()
    return [row_to_catalog_item(r) for r in rows]


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


def now_str():
    return datetime.now().strftime("%d-%m-%Y %H:%M")


def log_admin_action(action, detail=""):
    with closing(get_db()) as conn:
        conn.execute(
            "INSERT INTO admin_logs(action, detail, created) VALUES(?, ?, ?)",
            (str(action)[:80], str(detail)[:240], now_str()),
        )
        conn.commit()


def check_rate_limit(ip):
    now = time.time()
    recent = [t for t in _LOGIN_ATTEMPTS.get(ip, []) if now - t < LOGIN_WINDOW_SEC]
    _LOGIN_ATTEMPTS[ip] = recent
    return len(recent) < LOGIN_MAX_ATTEMPTS


def record_failed_login(ip):
    _LOGIN_ATTEMPTS.setdefault(ip, []).append(time.time())


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return jsonify(error="Akses ditolak. Silakan login sebagai admin."), 401
        return fn(*args, **kwargs)

    return wrapper


init_db()


# -----------------
# Public Web & API
# -----------------

@app.get("/")
def home():
    return render_template("index.html", catalog=fetch_catalog(only_active=True), pillars=PILLARS)


@app.get("/poster")
def poster_page():
    family_photo = os.path.join(BASE_DIR, "static", "poster-family.jpg")
    raw_mode = request.args.get("raw") == "1"
    return render_template(
        "poster.html",
        has_family_photo=os.path.exists(family_photo),
        raw_mode=raw_mode,
    )


@app.get("/api/catalog")
def catalog():
    return jsonify(fetch_catalog(only_active=True))


@app.post("/api/orders")
def create_order():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format data pesanan tidak valid."), 400

    items = data.get("items")
    if not isinstance(items, list) or not items:
        return jsonify(error="Keranjang masih kosong."), 400

    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    address = str(data.get("address", "")).strip()
    notes = str(data.get("notes", "")).strip()[:300]
    role = str(data.get("role", "Keluarga")).strip()[:40] or "Keluarga"
    area = str(data.get("area", "")).strip()[:100]

    if not name or not phone or not address:
        return jsonify(error="Nama, nomor WhatsApp, dan alamat wajib diisi."), 400

    digits = re.sub(r"\D", "", phone)
    if len(digits) < 9 or len(digits) > 15:
        return jsonify(error="Masukkan nomor WhatsApp yang valid (9–15 digit)."), 400

    catalog_by_id = {item["id"]: item for item in fetch_catalog(only_active=True)}
    lines = []
    total = 0

    for row in items:
        if not isinstance(row, dict):
            continue
        try:
            item_id = int(row.get("id", 0))
            qty = int(row.get("qty", 1))
        except (ValueError, TypeError):
            continue

        product = catalog_by_id.get(item_id)
        if not product:
            continue

        qty = max(1, min(50, qty))
        subtotal = product["price"] * qty
        total += subtotal
        lines.append(
            {
                "id": product["id"],
                "name": product["name"],
                "qty": qty,
                "unit": product["unit"],
                "price": product["price"],
                "subtotal": subtotal,
            }
        )

    if not lines:
        return jsonify(error="Item pada keranjang tidak ditemukan."), 400

    code = "HL-" + uuid.uuid4().hex[:7].upper()
    created = datetime.now().strftime("%d-%m-%Y %H:%M")

    with closing(get_db()) as conn:
        conn.execute(
            """INSERT INTO orders(code, name, phone, address, items, total, status, created, notes, role, area)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                code,
                name[:100],
                phone[:30],
                address[:300],
                json.dumps(lines, ensure_ascii=False),
                total,
                "Pesanan diterima",
                created,
                notes,
                role,
                area,
            ),
        )
        conn.commit()

    return jsonify(code=code, total=total, status="Pesanan diterima", created=created), 201


@app.get("/api/orders")
def list_orders():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT 50"
        ).fetchall()

    return jsonify([row_to_order(r) for r in rows])


@app.patch("/api/orders/<code>")
def update_order_status(code):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format permintaan tidak valid."), 400

    status = str(data.get("status", "")).strip()
    if status not in VALID_STATUSES:
        return jsonify(error="Status pesanan tidak dikenali."), 400

    with closing(get_db()) as conn:
        cur = conn.execute(
            "UPDATE orders SET status=? WHERE code=?",
            (status, code),
        )
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Pesanan tidak ditemukan."), 404

    return jsonify(ok=True, code=code, status=status)


@app.get("/api/checklist")
def get_checklist():
    day = today_str()
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM checks WHERE day=? ORDER BY id", (day,)
        ).fetchall()
        if not rows:
            for task, slot in DEFAULT_TASKS:
                conn.execute(
                    "INSERT INTO checks(user, task, day, time_slot) VALUES(?, ?, ?, ?)",
                    ("Demo Lansia", task, day, slot),
                )
            conn.commit()
            rows = conn.execute(
                "SELECT * FROM checks WHERE day=? ORDER BY id", (day,)
            ).fetchall()

    return jsonify([dict(r) for r in rows])


@app.post("/api/checklist")
def add_checklist_item():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format data tidak valid."), 400

    task = str(data.get("task", "")).strip()
    if not task:
        return jsonify(error="Nama aktivitas tidak boleh kosong."), 400
    if len(task) > 120:
        return jsonify(error="Nama aktivitas maksimal 120 karakter."), 400

    slot = str(data.get("time_slot", "Fleksibel")).strip()
    if slot not in VALID_TIME_SLOTS:
        slot = "Fleksibel"

    user = str(data.get("user", "Keluarga")).strip()[:40] or "Keluarga"
    day = today_str()

    with closing(get_db()) as conn:
        cur = conn.execute(
            "INSERT INTO checks(user, task, done, day, time_slot) VALUES(?, ?, 0, ?, ?)",
            (user, task, day, slot),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM checks WHERE id=?", (cur.lastrowid,)
        ).fetchone()

    return jsonify(dict(row)), 201


@app.post("/api/checklist/<int:item_id>")
def toggle_checklist_item(item_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format data tidak valid."), 400

    done = 1 if data.get("done") else 0
    with closing(get_db()) as conn:
        cur = conn.execute("UPDATE checks SET done=? WHERE id=?", (done, item_id))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Aktivitas tidak ditemukan."), 404

    return jsonify(ok=True, id=item_id, done=done)


@app.delete("/api/checklist/<int:item_id>")
def delete_checklist_item(item_id):
    with closing(get_db()) as conn:
        cur = conn.execute("DELETE FROM checks WHERE id=?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Aktivitas tidak ditemukan."), 404

    return jsonify(ok=True, id=item_id)


def evaluate_worry_status(answers):
    eaten = bool(answers.get("eaten", True))
    medicine = bool(answers.get("medicine", True))
    complaint = bool(answers.get("complaint", False))
    left_room = bool(answers.get("left_room", True))
    communicated = bool(answers.get("communicated", True))
    activity = bool(answers.get("activity", True))

    missing_count = sum(
        0 if ok else 1 for ok in (eaten, medicine, left_room, communicated, activity)
    )

    if complaint or missing_count >= 3 or (not medicine and not eaten):
        return (
            "PERLU TINDAKAN",
            "Hubungi tenaga kesehatan / emergency service segera untuk pemeriksaan lebih lanjut.",
        )
    if missing_count >= 1:
        return (
            "PERLU PERHATIAN",
            "Hubungi orang tua atau caregiver untuk memastikan kondisi dan kebutuhan hari ini.",
        )
    return (
        "AMAN",
        "Tidak ada tindakan khusus. Kondisi harian orang tua terpantau baik.",
    )


@app.get("/api/worry-check")
def list_worry_checks():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM worry_checks ORDER BY id DESC LIMIT 10"
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/worry-check")
def create_worry_check():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format data pengecekan tidak valid."), 400

    level, recommendation = evaluate_worry_status(data)
    note = str(data.get("note", "")).strip()[:240]
    checked_by = str(data.get("checked_by", "Keluarga")).strip()[:40] or "Keluarga"
    created = now_str()

    with closing(get_db()) as conn:
        cur = conn.execute(
            """INSERT INTO worry_checks(
                eaten, medicine, complaint, left_room, communicated, activity,
                level, recommendation, note, checked_by, created
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                1 if data.get("eaten", True) else 0,
                1 if data.get("medicine", True) else 0,
                1 if data.get("complaint", False) else 0,
                1 if data.get("left_room", True) else 0,
                1 if data.get("communicated", True) else 0,
                1 if data.get("activity", True) else 0,
                level,
                recommendation,
                note,
                checked_by,
                created,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM worry_checks WHERE id=?", (cur.lastrowid,)
        ).fetchone()

    return jsonify(dict(row)), 201


# -----------------
# Admin Web & API
# -----------------

@app.get("/admin")
def admin_page():
    return render_template(
        "admin.html",
        is_admin=bool(session.get("is_admin")),
        is_default_password=is_using_default_password(),
        pillars=PILLARS,
        statuses=VALID_STATUSES,
    )


@app.post("/api/admin/login")
def admin_login():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "local").split(",")[0].strip()
    if not check_rate_limit(ip):
        return jsonify(error="Terlalu banyak percobaan gagal. Coba lagi dalam 5 menit."), 429

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Format login tidak valid."), 400
    password = str(data.get("password", ""))
    if not hmac.compare_digest(password, get_admin_password()):
        record_failed_login(ip)
        return jsonify(error="Password admin salah."), 401
    _LOGIN_ATTEMPTS.pop(ip, None)
    session["is_admin"] = True
    log_admin_action("Login Admin", f"Masuk ke dashboard ({ip})")
    return jsonify(ok=True)


@app.post("/api/admin/logout")
def admin_logout():
    if session.get("is_admin"):
        log_admin_action("Logout Admin", "Keluar dari sesi dashboard")
    session.pop("is_admin", None)
    return jsonify(ok=True)


@app.get("/api/admin/summary")
@admin_required
def admin_summary():
    day = today_str()
    with closing(get_db()) as conn:
        order_rows = conn.execute("SELECT status, total FROM orders").fetchall()
        catalog_rows = conn.execute("SELECT active FROM catalog_items").fetchall()
        check_rows = conn.execute("SELECT done FROM checks WHERE day=?", (day,)).fetchall()
        worry_rows = conn.execute("SELECT level FROM worry_checks").fetchall()
        logs_count = conn.execute("SELECT COUNT(*) FROM admin_logs").fetchone()[0]

    total_orders = len(order_rows)
    active_orders = sum(
        1 for r in order_rows if r["status"] in ("Pesanan diterima", "Diproses", "Dalam perjalanan")
    )
    completed_orders = sum(1 for r in order_rows if r["status"] == "Selesai")
    total_revenue = sum(r["total"] for r in order_rows if r["status"] != "Dibatalkan")
    status_counts = {st: 0 for st in VALID_STATUSES}
    for r in order_rows:
        if r["status"] in status_counts:
            status_counts[r["status"]] += 1

    total_catalog = len(catalog_rows)
    active_catalog = sum(1 for r in catalog_rows if r["active"])

    today_checks_total = len(check_rows)
    today_checks_done = sum(1 for r in check_rows if r["done"])

    worry_count = len(worry_rows)
    worry_alerts = sum(1 for r in worry_rows if r["level"] != "AMAN")

    return jsonify(
        total_orders=total_orders,
        active_orders=active_orders,
        completed_orders=completed_orders,
        total_revenue=total_revenue,
        status_counts=status_counts,
        total_catalog=total_catalog,
        active_catalog=active_catalog,
        today_checks_total=today_checks_total,
        today_checks_done=today_checks_done,
        worry_count=worry_count,
        worry_alerts=worry_alerts,
        logs_count=logs_count,
        is_vercel=bool(os.environ.get("VERCEL")),
    )


@app.get("/api/admin/orders")
@admin_required
def admin_list_orders():
    status_filter = request.args.get("status", "").strip()
    query = request.args.get("q", "").strip().lower()

    with closing(get_db()) as conn:
        if status_filter and status_filter in VALID_STATUSES:
            rows = conn.execute(
                "SELECT * FROM orders WHERE status=? ORDER BY id DESC LIMIT 200",
                (status_filter,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM orders ORDER BY id DESC LIMIT 200"
            ).fetchall()

    orders = [row_to_order(r) for r in rows]
    if query:
        orders = [
            o
            for o in orders
            if query in f"{o['code']} {o['name']} {o['phone']} {o['address']} {o['area']} {o['notes']}".lower()
        ]
    return jsonify(orders)


@app.patch("/api/admin/orders/<code>")
@admin_required
def admin_update_order(code):
    data = request.get_json(silent=True) or {}
    resp = update_order_status(code)
    status_code = resp[1] if isinstance(resp, tuple) else resp.status_code
    if status_code == 200:
        log_admin_action("Ubah Status Pesanan", f"{code} → {data.get('status', '')}")
    return resp


@app.delete("/api/admin/orders/<code>")
@admin_required
def admin_delete_order(code):
    with closing(get_db()) as conn:
        cur = conn.execute("DELETE FROM orders WHERE code=?", (code,))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Pesanan tidak ditemukan."), 404
    log_admin_action("Hapus Pesanan", f"Kode {code}")
    return jsonify(ok=True, code=code)


@app.post("/api/admin/seed-demo")
@admin_required
def admin_seed_demo():
    samples = [
        (
            "HL-DEMO001",
            "Ibu Siti Aminah (via Anak)",
            "081227110001",
            "Jl. Kaliurang KM 6,5 No. 14",
            json.dumps(
                [
                    {"id": 1, "name": "Paket Sembako Sehat", "qty": 1, "unit": "paket", "price": 85000, "subtotal": 85000},
                    {"id": 2, "name": "Menu Sehat Lansia", "qty": 2, "unit": "porsi", "price": 28000, "subtotal": 56000},
                ],
                ensure_ascii=False,
            ),
            141000,
            "Pesanan diterima",
            now_str(),
            "Makanan rendah garam, antar pagi jam 09.00",
            "Keluarga",
            "Sleman, DIY",
        ),
        (
            "HL-DEMO002",
            "Bapak Hartono",
            "081328990002",
            "Jl. Kusumanegara No. 42",
            json.dumps(
                [
                    {"id": 5, "name": "Pendamping Lansia", "qty": 2, "unit": "jam", "price": 75000, "subtotal": 150000},
                    {"id": 12, "name": "Kotak Pengingat Obat 7 Hari", "qty": 1, "unit": "buah", "price": 35000, "subtotal": 35000},
                ],
                ensure_ascii=False,
            ),
            185000,
            "Diproses",
            now_str(),
            "Pendampingan kontrol rutin dan bantu atur obat",
            "Lansia",
            "Yogyakarta & Sekitarnya",
        ),
        (
            "HL-DEMO003",
            "Keluarga Ibu Rahayu",
            "085712340003",
            "Jl. Parangtritis KM 4, Bantul",
            json.dumps(
                [
                    {"id": 6, "name": "Antar Jemput Klinik", "qty": 1, "unit": "perjalanan", "price": 50000, "subtotal": 50000},
                    {"id": 10, "name": "Konsultasi Keluarga", "qty": 1, "unit": "sesi", "price": 0, "subtotal": 0},
                ],
                ensure_ascii=False,
            ),
            50000,
            "Selesai",
            now_str(),
            "Kontrol ke Poli Geriatri pukul 08.00",
            "Keluarga",
            "Bantul, DIY",
        ),
    ]
    inserted = 0
    with closing(get_db()) as conn:
        for row in samples:
            exists = conn.execute("SELECT 1 FROM orders WHERE code=?", (row[0],)).fetchone()
            if not exists:
                conn.execute(
                    """INSERT INTO orders(code, name, phone, address, items, total, status, created, notes, role, area)
                       VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    row,
                )
                inserted += 1
        conn.commit()
    log_admin_action("Muat Data Demo", f"{inserted} contoh pesanan ditambahkan")
    return jsonify(ok=True, inserted=inserted)


@app.get("/api/admin/orders/export.csv")
@admin_required
def admin_export_orders_csv():
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM for Microsoft Excel
    writer = csv.writer(buf)
    writer.writerow(
        ["Kode", "Tanggal", "Nama", "WhatsApp", "Wilayah", "Alamat", "Peran", "Item", "Total", "Status", "Catatan"]
    )
    for r in rows:
        order = row_to_order(r)
        items_str = "; ".join(f"{i.get('name')} x{i.get('qty')}" for i in order["items"])
        writer.writerow(
            [
                order["code"],
                order["created"],
                order["name"],
                order["phone"],
                order["area"],
                order["address"],
                order["role"],
                items_str,
                order["total"],
                order["status"],
                order["notes"],
            ]
        )

    filename = f"harkat-lansia-pesanan-{today_str()}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def validate_catalog_payload(data):
    if not isinstance(data, dict):
        return None, "Format data layanan tidak valid."

    name = str(data.get("name", "")).strip()[:100]
    group_name = str(data.get("group", "Belanja")).strip()
    pillar = str(data.get("pillar", "Care")).strip()
    unit = str(data.get("unit", "paket")).strip()[:30] or "paket"
    icon = str(data.get("icon", "🛍️")).strip()[:8] or "🛍️"
    badge = str(data.get("badge", "")).strip()[:30]
    eta = str(data.get("eta", "")).strip()[:60]
    desc = str(data.get("desc", "")).strip()[:300]
    active = 1 if data.get("active", True) else 0

    if not name:
        return None, "Nama produk/layanan wajib diisi."
    if group_name not in VALID_GROUPS:
        return None, "Kategori harus Belanja atau Jasa."
    if pillar not in VALID_PILLAR_KEYS:
        return None, "Pilar layanan tidak valid."

    try:
        price = int(data.get("price", 0))
    except (ValueError, TypeError):
        return None, "Harga harus berupa angka."
    if price < 0 or price > 100_000_000:
        return None, "Harga harus antara 0 hingga 100.000.000."

    raw_highlights = data.get("highlights", [])
    if isinstance(raw_highlights, str):
        highlights = [line.strip() for line in raw_highlights.splitlines() if line.strip()][:6]
    elif isinstance(raw_highlights, list):
        highlights = [str(x).strip() for x in raw_highlights if str(x).strip()][:6]
    else:
        highlights = []

    return {
        "name": name,
        "group_name": group_name,
        "pillar": pillar,
        "price": price,
        "unit": unit,
        "icon": icon,
        "badge": badge,
        "eta": eta,
        "highlights": json.dumps(highlights, ensure_ascii=False),
        "description": desc,
        "active": active,
    }, None


@app.get("/api/admin/catalog")
@admin_required
def admin_list_catalog():
    return jsonify(fetch_catalog(only_active=False))


@app.post("/api/admin/catalog")
@admin_required
def admin_create_catalog():
    parsed, err = validate_catalog_payload(request.get_json(silent=True))
    if err:
        return jsonify(error=err), 400

    with closing(get_db()) as conn:
        cur = conn.execute(
            """INSERT INTO catalog_items(
                name, group_name, pillar, price, unit, icon, badge, eta, highlights, description, active
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                parsed["name"],
                parsed["group_name"],
                parsed["pillar"],
                parsed["price"],
                parsed["unit"],
                parsed["icon"],
                parsed["badge"],
                parsed["eta"],
                parsed["highlights"],
                parsed["description"],
                parsed["active"],
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM catalog_items WHERE id=?", (cur.lastrowid,)
        ).fetchone()
    log_admin_action("Tambah Layanan", parsed["name"])
    return jsonify(row_to_catalog_item(row)), 201


@app.put("/api/admin/catalog/<int:item_id>")
@admin_required
def admin_update_catalog(item_id):
    parsed, err = validate_catalog_payload(request.get_json(silent=True))
    if err:
        return jsonify(error=err), 400

    with closing(get_db()) as conn:
        cur = conn.execute(
            """UPDATE catalog_items
               SET name=?, group_name=?, pillar=?, price=?, unit=?, icon=?, badge=?, eta=?, highlights=?, description=?, active=?
               WHERE id=?""",
            (
                parsed["name"],
                parsed["group_name"],
                parsed["pillar"],
                parsed["price"],
                parsed["unit"],
                parsed["icon"],
                parsed["badge"],
                parsed["eta"],
                parsed["highlights"],
                parsed["description"],
                parsed["active"],
                item_id,
            ),
        )
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Layanan tidak ditemukan."), 404
        row = conn.execute(
            "SELECT * FROM catalog_items WHERE id=?", (item_id,)
        ).fetchone()
    log_admin_action("Edit Layanan", f"#{item_id} {parsed['name']}")
    return jsonify(row_to_catalog_item(row))


@app.patch("/api/admin/catalog/<int:item_id>/toggle")
@admin_required
def admin_toggle_catalog(item_id):
    with closing(get_db()) as conn:
        row = conn.execute(
            "SELECT id, name, active FROM catalog_items WHERE id=?", (item_id,)
        ).fetchone()
        if not row:
            return jsonify(error="Layanan tidak ditemukan."), 404
        next_active = 0 if row["active"] else 1
        conn.execute(
            "UPDATE catalog_items SET active=? WHERE id=?", (next_active, item_id)
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM catalog_items WHERE id=?", (item_id,)
        ).fetchone()
    log_admin_action(
        "Ubah Status Layanan",
        f"{row['name']} → {'Aktif' if next_active else 'Nonaktif'}",
    )
    return jsonify(row_to_catalog_item(updated))


@app.delete("/api/admin/catalog/<int:item_id>")
@admin_required
def admin_delete_catalog(item_id):
    with closing(get_db()) as conn:
        row = conn.execute("SELECT name FROM catalog_items WHERE id=?", (item_id,)).fetchone()
        cur = conn.execute("DELETE FROM catalog_items WHERE id=?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Layanan tidak ditemukan."), 404
    log_admin_action("Hapus Layanan", row["name"] if row else f"#{item_id}")
    return jsonify(ok=True, id=item_id)


@app.get("/api/admin/checklist")
@admin_required
def admin_list_checklist():
    day = today_str()
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM checks WHERE day=? ORDER BY id ASC", (day,)
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/admin/logs")
@admin_required
def admin_list_logs():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM admin_logs ORDER BY id DESC LIMIT 50"
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/admin/worry-checks")
@admin_required
def admin_list_worry_checks():
    level_filter = request.args.get("level", "").strip()
    with closing(get_db()) as conn:
        if level_filter in ("AMAN", "PERLU PERHATIAN", "PERLU TINDAKAN"):
            rows = conn.execute(
                "SELECT * FROM worry_checks WHERE level=? ORDER BY id DESC LIMIT 100",
                (level_filter,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM worry_checks ORDER BY id DESC LIMIT 100"
            ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/admin/worry-checks/export.csv")
@admin_required
def admin_export_worry_checks_csv():
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT * FROM worry_checks ORDER BY id DESC").fetchall()

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "Waktu",
            "Diperiksa Oleh",
            "Status",
            "Makan",
            "Obat",
            "Keluhan",
            "Keluar Kamar",
            "Komunikasi",
            "Aktivitas",
            "Rekomendasi",
            "Catatan",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r["id"],
                r["created"],
                r["checked_by"],
                r["level"],
                "Sudah" if r["eaten"] else "Belum",
                "Sudah" if r["medicine"] else "Belum",
                "Ada" if r["complaint"] else "Tidak",
                "Sudah" if r["left_room"] else "Belum",
                "Sudah" if r["communicated"] else "Belum",
                "Ada" if r["activity"] else "Belum",
                r["recommendation"],
                r["note"] or "",
            ]
        )

    filename = f"harkat-lansia-kondisi-{today_str()}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.delete("/api/admin/worry-checks/<int:check_id>")
@admin_required
def admin_delete_worry_check(check_id):
    with closing(get_db()) as conn:
        cur = conn.execute("DELETE FROM worry_checks WHERE id=?", (check_id,))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify(error="Laporan kondisi tidak ditemukan."), 404
    log_admin_action("Hapus Laporan Kondisi", f"ID #{check_id}")
    return jsonify(ok=True, id=check_id)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
