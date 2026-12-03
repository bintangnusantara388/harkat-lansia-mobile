import os
import tempfile
import unittest

import app as harkat_app
import build_pages


class HarkatLansiaTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        harkat_app.DB = os.path.join(self.tmpdir.name, "test.db")
        harkat_app.init_db()
        self.client = harkat_app.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_health_and_home(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json(), {"status": "ok"})

        # Security headers present
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "SAMEORIGIN")

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        body = home.get_data(as_text=True)
        self.assertIn("HARKAT", body)
        self.assertIn("manifest.json", body)
        self.assertIn("SAYA KHAWATIR AYAH/IBU", body)
        self.assertIn("6 PILAR LAYANAN", body)
        self.assertIn("4 JENIS PENGGUNA", body)
        self.assertIn("7 TOMBOL UTAMA MUDAH DIGUNAKAN", body)
        self.assertIn("MENJAGA MEREKA YANG DAHULU MENJAGA KITA", body)

        poster = self.client.get("/poster")
        self.assertEqual(poster.status_code, 200)
        self.assertIn("6 PILAR LAYANAN", poster.get_data(as_text=True))

    def test_catalog_covers_all_six_pillars(self):
        res = self.client.get("/api/catalog")
        self.assertEqual(res.status_code, 200)
        catalog = res.get_json()
        self.assertEqual(len(catalog), 12)
        pillars_in_catalog = {item["pillar"] for item in catalog}
        expected_pillars = {p[0] for p in harkat_app.PILLARS}
        self.assertEqual(pillars_in_catalog, expected_pillars)

    def test_checklist_crud(self):
        res = self.client.get("/api/checklist")
        self.assertEqual(res.status_code, 200)
        items = res.get_json()
        self.assertEqual(len(items), 5)

        created = self.client.post(
            "/api/checklist",
            json={"task": "Cek tekanan darah", "time_slot": "Sore", "user": "Keluarga"},
        )
        self.assertEqual(created.status_code, 201)
        new_item = created.get_json()
        self.assertEqual(new_item["task"], "Cek tekanan darah")
        self.assertEqual(new_item["time_slot"], "Sore")

        toggled = self.client.post(
            f"/api/checklist/{new_item['id']}",
            json={"done": True},
        )
        self.assertEqual(toggled.status_code, 200)
        self.assertEqual(toggled.get_json()["done"], 1)

        deleted = self.client.delete(f"/api/checklist/{new_item['id']}")
        self.assertEqual(deleted.status_code, 200)

        missing = self.client.delete(f"/api/checklist/{new_item['id']}")
        self.assertEqual(missing.status_code, 404)

    def test_order_validation_and_lifecycle(self):
        bad_phone = self.client.post(
            "/api/orders",
            json={
                "items": [{"id": 1, "qty": 1}],
                "name": "Budi",
                "phone": "123",
                "address": "Jl. Merapi 1",
            },
        )
        self.assertEqual(bad_phone.status_code, 400)

        empty_cart = self.client.post(
            "/api/orders",
            json={"items": [], "name": "Budi", "phone": "081234567890", "address": "Jl. Merapi 1"},
        )
        self.assertEqual(empty_cart.status_code, 400)

        created = self.client.post(
            "/api/orders",
            json={
                "items": [{"id": 1, "qty": 2}, {"id": 11, "qty": 1}],
                "name": "Ibu Sari",
                "phone": "081234567890",
                "address": "Jl. Kaliurang KM 7",
                "notes": "Antar pagi jam 9",
                "role": "Keluarga",
                "area": "Sleman, DIY",
            },
        )
        self.assertEqual(created.status_code, 201)
        payload = created.get_json()
        self.assertEqual(payload["total"], 170000)
        code = payload["code"]

        bad_status = self.client.patch(f"/api/orders/{code}", json={"status": "TidakValid"})
        self.assertEqual(bad_status.status_code, 400)

        for next_status in ("Diproses", "Dalam perjalanan", "Selesai"):
            upd = self.client.patch(f"/api/orders/{code}", json={"status": next_status})
            self.assertEqual(upd.status_code, 200)
            self.assertEqual(upd.get_json()["status"], next_status)

        orders = self.client.get("/api/orders").get_json()
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["status"], "Selesai")
        self.assertEqual(orders[0]["notes"], "Antar pagi jam 9")
        self.assertEqual(orders[0]["area"], "Sleman, DIY")

    def test_vercel_env_uses_temp_dir(self):
        prev_vercel = os.environ.get("VERCEL")
        prev_db = os.environ.pop("DATABASE_PATH", None)
        try:
            os.environ["VERCEL"] = "1"
            resolved = harkat_app.resolve_db_path()
            self.assertTrue(resolved.startswith(tempfile.gettempdir()))
        finally:
            if prev_vercel is None:
                os.environ.pop("VERCEL", None)
            else:
                os.environ["VERCEL"] = prev_vercel
            if prev_db is not None:
                os.environ["DATABASE_PATH"] = prev_db

    def test_admin_auth_and_management(self):
        # Unauthenticated admin API access must fail with 401
        self.assertEqual(self.client.get("/api/admin/summary").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/orders").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/catalog").status_code, 401)

        # Admin page renders login view
        login_page = self.client.get("/admin")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn("Masuk Admin", login_page.get_data(as_text=True))

        # Wrong password rejected
        bad = self.client.post("/api/admin/login", json={"password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        # Valid login succeeds
        ok = self.client.post("/api/admin/login", json={"password": harkat_app.get_admin_password()})
        self.assertEqual(ok.status_code, 200)

        # Summary & catalog CRUD
        summary = self.client.get("/api/admin/summary").get_json()
        self.assertEqual(summary["active_catalog"], 12)

        new_item = self.client.post(
            "/api/admin/catalog",
            json={
                "name": "Cek Gula Darah Rumah",
                "group": "Jasa",
                "pillar": "Health",
                "price": 45000,
                "unit": "kunjungan",
                "icon": "🩺",
                "badge": "Baru",
                "eta": "Sesuai janji",
                "desc": "Pemeriksaan gula darah praktis di rumah.",
                "highlights": "Alat steril\nHasil langsung",
                "active": True,
            },
        )
        self.assertEqual(new_item.status_code, 201)
        item_id = new_item.get_json()["id"]
        self.assertEqual(len(self.client.get("/api/catalog").get_json()), 13)

        # Deactivating hides item from public catalog
        deact = self.client.put(
            f"/api/admin/catalog/{item_id}",
            json={
                "name": "Cek Gula Darah Rumah",
                "group": "Jasa",
                "pillar": "Health",
                "price": 50000,
                "unit": "kunjungan",
                "icon": "🩺",
                "active": False,
            },
        )
        self.assertEqual(deact.status_code, 200)
        self.assertEqual(len(self.client.get("/api/catalog").get_json()), 12)
        self.assertEqual(len(self.client.get("/api/admin/catalog").get_json()), 13)

        # Toggle endpoint restores and hides catalog item
        tog = self.client.patch(f"/api/admin/catalog/{item_id}/toggle")
        self.assertEqual(tog.status_code, 200)
        self.assertTrue(tog.get_json()["active"])
        self.assertEqual(len(self.client.get("/api/catalog").get_json()), 13)
        tog2 = self.client.patch(f"/api/admin/catalog/{item_id}/toggle")
        self.assertFalse(tog2.get_json()["active"])

        # Seed demo orders & check audit logs + status_counts
        seed = self.client.post("/api/admin/seed-demo")
        self.assertEqual(seed.status_code, 200)
        self.assertEqual(seed.get_json()["inserted"], 3)
        sum2 = self.client.get("/api/admin/summary").get_json()
        self.assertEqual(sum2["total_orders"], 3)
        self.assertEqual(sum2["status_counts"]["Selesai"], 1)
        logs = self.client.get("/api/admin/logs").get_json()
        self.assertTrue(len(logs) >= 3)

        # Delete catalog item
        self.assertEqual(self.client.delete(f"/api/admin/catalog/{item_id}").status_code, 200)

        # Create order, export CSV, then delete order as admin
        order_res = self.client.post(
            "/api/orders",
            json={
                "items": [{"id": 1, "qty": 1}],
                "name": "Pak Ahmad",
                "phone": "081234567890",
                "address": "Jl. Malioboro 10",
            },
        )
        code = order_res.get_json()["code"]
        csv_res = self.client.get("/api/admin/orders/export.csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn(code, csv_res.get_data(as_text=True))

        self.assertEqual(self.client.delete(f"/api/admin/orders/{code}").status_code, 200)
        self.assertEqual(len(self.client.get("/api/admin/orders").get_json()), 3)

        # Logout revokes session
        self.assertEqual(self.client.post("/api/admin/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/summary").status_code, 401)

    def test_worry_check_triage_and_persistence(self):
        aman = self.client.post(
            "/api/worry-check",
            json={
                "eaten": True,
                "medicine": True,
                "complaint": False,
                "left_room": True,
                "communicated": True,
                "activity": True,
                "note": "Ibu ceria hari ini",
            },
        )
        self.assertEqual(aman.status_code, 201)
        self.assertEqual(aman.get_json()["level"], "AMAN")

        perhatian = self.client.post(
            "/api/worry-check",
            json={
                "eaten": True,
                "medicine": True,
                "complaint": False,
                "left_room": False,
                "communicated": True,
                "activity": True,
            },
        )
        self.assertEqual(perhatian.status_code, 201)
        self.assertEqual(perhatian.get_json()["level"], "PERLU PERHATIAN")

        tindakan = self.client.post(
            "/api/worry-check",
            json={
                "eaten": True,
                "medicine": False,
                "complaint": True,
                "left_room": False,
                "communicated": False,
                "activity": False,
            },
        )
        self.assertEqual(tindakan.status_code, 201)
        self.assertEqual(tindakan.get_json()["level"], "PERLU TINDAKAN")

        history = self.client.get("/api/worry-check").get_json()
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0]["level"], "PERLU TINDAKAN")

        # Admin can inspect and delete worry checks
        self.assertEqual(self.client.get("/api/admin/worry-checks").status_code, 401)
        self.assertEqual(
            self.client.post("/api/admin/login", json={"password": harkat_app.get_admin_password()}).status_code,
            200,
        )
        admin_worry = self.client.get("/api/admin/worry-checks").get_json()
        self.assertEqual(len(admin_worry), 3)
        urgent_only = self.client.get("/api/admin/worry-checks?level=PERLU+TINDAKAN").get_json()
        self.assertEqual(len(urgent_only), 1)
        worry_csv = self.client.get("/api/admin/worry-checks/export.csv")
        self.assertEqual(worry_csv.status_code, 200)
        self.assertIn("PERLU TINDAKAN", worry_csv.get_data(as_text=True))
        summary = self.client.get("/api/admin/summary").get_json()
        self.assertEqual(summary["worry_count"], 3)
        self.assertEqual(summary["worry_alerts"], 2)
        self.assertEqual(
            self.client.delete(f"/api/admin/worry-checks/{admin_worry[0]['id']}").status_code,
            200,
        )
        self.assertEqual(len(self.client.get("/api/admin/worry-checks").get_json()), 2)

    def test_static_pages_build(self):
        build_pages.build()
        index_file = os.path.join(build_pages.DOCS_DIR, "index.html")
        self.assertTrue(os.path.exists(index_file))
        self.assertTrue(os.path.exists(os.path.join(build_pages.DOCS_DIR, "sw.js")))
        with open(index_file, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("window.HARKAT_STATIC_MODE = true;", html)
        self.assertIn("./static/app.js", html)


if __name__ == "__main__":
    unittest.main()
