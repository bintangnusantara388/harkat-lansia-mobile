# HARKAT LANSIA 2.0 — Mobile-first MVP

Aplikasi prototipe mobile-first untuk ekosistem dukungan lansia & keluarga (**Orang Tua Terawat, Keluarga Tenang**) berbasis Flask + SQLite.

## Fitur Utama
- **Antarmuka Ramah Lansia, Responsif & PWA:** Navigasi bawah (dengan scroll-spy), navigasi atas desktop, tombol **A+ (Mode Huruf Besar)**, serta dukungan **Progressive Web App (PWA)** agar dapat dipasang ke layar utama HP.
- **Beranda Kontekstual & 4 Mode Peran Demo:** *Lansia*, *Keluarga*, *Caregiver*, dan *Provider/Mitra* dengan panduan kontekstual dan simulasi pengelolaan status pesanan.
- **6 Pilar Layanan Interaktif:** *Health*, *Care*, *Wellbeing*, *Finance*, *Daily Life*, dan *Family* — klik pilar untuk langsung menyaring katalog.
- **Marketplace Produk & Jasa (12 Layanan):** Pencarian cepat, pengurutan (*Rekomendasi*, *Harga terendah*, *Gratis dulu*), filter kategori (*Semua*, *Belanja*, *Jasa*, *Gratis*), **Detail Layanan** lengkap dengan estimasi waktu & keunggulan, kontrol jumlah langsung di kartu, floating cart bar, auto-isi profil pemesan, dan checkout dengan catatan.
- **Riwayat, Status & Pesan Lagi (SQLite / Browser):** Pelacakan pesanan dengan pembaruan status (`Pesanan diterima` → `Diproses` → `Dalam perjalanan` → `Selesai` / `Dibatalkan`) serta tombol **Pesan Lagi** sekali ketuk.
- **Care Assistant — Rutinitas Harian:** Checklist dengan progres harian, pengelompokan waktu (*Pagi*, *Siang*, *Sore*, *Malam*, *Fleksibel*), tombol **Tambah Cepat** rutinitas umum, tambah kustom, dan hapus aktivitas.
- **Modal Wilayah Layanan & Bantuan Darurat (Demo):** Pengaturan wilayah layanan serta lembar informasi darurat (`112`, `119`, kontak keluarga tersimpan lokal, dan tombol salin ringkasan darurat) dengan peringatan keselamatan yang jelas.
- **Panel Admin (`/admin`):** Dashboard terpisah dengan login berbasis session (`ADMIN_PASSWORD`, default demo `admin123`), ringkasan KPI, kelola & filter pesanan, ekspor CSV, CRUD katalog produk/jasa tersimpan di SQLite, dan pemantauan rutinitas harian.

## Cara Menjalankan

### Opsi 1 — Demo Live di GitHub Pages
Versi statis (dengan penyimpanan lokal browser) tersedia melalui folder `docs/` dan workflow `.github/workflows/pages.yml`:
- URL GitHub Pages: `https://bintangnusantara388.github.io/harkat-lansia-mobile/`
- Regenerasi build statis: `python build_pages.py`

### Opsi 2 — Docker Compose
```bash
docker compose up --build -d
```
Buka `http://localhost:5000`. Data SQLite tersimpan pada volume Docker `harkat_data`.

### Opsi 3 — Python Lokal (Windows / macOS / Linux)
```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```
Secara default berjalan di port `5000` (dapat diubah via `PORT`, mis. `flask --app app run --host 0.0.0.0 --port 5002`). Database SQLite otomatis dibuat di `data/harkat.db` (atau sesuai `DATABASE_PATH`).

## Ringkasan API
- `GET /health` — cek kesehatan layanan.
- `GET /api/catalog` — daftar katalog produk & jasa.
- `GET /api/orders` — daftar 50 pesanan terakhir.
- `POST /api/orders` — buat pesanan baru.
- `PATCH /api/orders/<code>` — perbarui status pesanan.
- `GET /api/checklist` — daftar rutinitas hari ini.
- `POST /api/checklist` — tambah rutinitas baru.
- `POST /api/checklist/<id>` — ubah status selesai rutinitas.
- `DELETE /api/checklist/<id>` — hapus rutinitas.

## Batasan & Keselamatan
Ini adalah prototipe/MVP, bukan sistem layanan kesehatan klinis atau tanggap darurat. Mode peran hanya simulasi antarmuka tanpa autentikasi/otorisasi. Harga, produk, dan jasa adalah data contoh. Belum ada integrasi pembayaran, WhatsApp otomatis, GPS, chat, notifikasi, verifikasi mitra, atau tenaga kesehatan. Tombol darurat tidak menelepon siapa pun. Sebelum dipakai nyata, tambahkan autentikasi aman, persetujuan & perlindungan data, verifikasi kompetensi mitra, SOP safeguarding lansia, eskalasi klinis, audit log, backup, serta uji keamanan.
