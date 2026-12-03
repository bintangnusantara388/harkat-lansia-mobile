import ast
import json
import os
import re
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import datetime
from flask import Flask, jsonify, render_template, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)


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

CATALOG = [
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
    },
]

PILLARS = [
    ("Health", "Kesehatan", "💚", "Pantau kesehatan, obat, dan jadwal kontrol."),
    ("Care", "Perawatan", "🏡", "Pendampingan harian dan bantuan perawatan."),
    ("Wellbeing", "Kebugaran & Sosial", "🌼", "Aktivitas ringan, senam, dan interaksi sosial."),
    ("Finance", "Keuangan & Perlindungan", "🛡️", "Panduan jaminan, bantuan, dan perlindungan."),
    ("Daily Life", "Kehidupan Sehari-hari", "🛒", "Belanja kebutuhan pokok, antar, dan harian."),
    ("Family", "Keluarga & Komunitas", "👨‍👩‍👧", "Keterlibatan aktif keluarga dan komunitas."),
]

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


def init_db():
    with closing(get_db()) as conn:
        ensure_tables(conn)

        # Graceful migrations for existing SQLite databases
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


def parse_items(raw):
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


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


init_db()


@app.get("/")
def home():
    return render_template("index.html", catalog=CATALOG, pillars=PILLARS)


@app.get("/api/catalog")
def catalog():
    return jsonify(CATALOG)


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

    catalog_by_id = {item["id"]: item for item in CATALOG}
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

    return jsonify(
        [
            {
                "code": r["code"],
                "name": r["name"],
                "phone": r["phone"],
                "address": r["address"],
                "items": parse_items(r["items"]),
                "total": r["total"],
                "status": r["status"],
                "created": r["created"],
                "notes": r["notes"] or "",
                "role": r["role"] or "Keluarga",
                "area": r["area"] or "",
            }
            for r in rows
        ]
    )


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


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
