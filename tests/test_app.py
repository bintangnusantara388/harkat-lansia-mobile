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

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        body = home.get_data(as_text=True)
        self.assertIn("HARKAT", body)
        self.assertIn("manifest.json", body)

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
