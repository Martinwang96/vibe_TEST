import unittest

from datetime import datetime

from app import app, db, Timeline, WeChat, _parse_timeline_time_key


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_route_switch(self):
        resp1 = self.client.get("/")
        self.assertEqual(resp1.status_code, 200)
        resp2 = self.client.get("/admin")
        self.assertEqual(resp2.status_code, 200)
        resp3 = self.client.get("/")
        self.assertEqual(resp3.status_code, 200)

    def test_index_page_renders(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8", errors="ignore")
        self.assertIn('id="timeline"', html)
        self.assertIn('id="gallery"', html)
        self.assertIn('id="wechat"', html)

    def test_api_data_shape(self):
        resp = self.client.get("/api/data")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIsInstance(data, dict)
        self.assertIn("timeline", data)
        self.assertIn("gallery", data)
        self.assertIn("wechat", data)
        self.assertIsInstance(data["timeline"], list)
        self.assertIsInstance(data["gallery"], list)
        self.assertIsInstance(data["wechat"], list)

    def test_gallery_urls_are_renderable(self):
        resp = self.client.get("/api/data")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        for item in data.get("gallery", []):
            url = (item or {}).get("url", "")
            self.assertTrue(
                url.startswith("http://") or url.startswith("https://") or url.startswith("/"),
                msg=f"Unexpected gallery url: {url}",
            )

    def test_timeline_crud_via_api(self):
        marker = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
        payload = {
            "year": "2025.12-2026.1",
            "type": "work",
            "title": f"TEST-{marker}",
            "description": "this is for test",
            "side": "left",
        }

        created = self.client.post("/api/timeline", json=payload)
        self.assertEqual(created.status_code, 200)
        created_json = created.get_json()
        self.assertIn("id", created_json)
        item_id = created_json["id"]

        updated = self.client.put(f"/api/timeline/{item_id}", json={"title": f"TEST-UPDATED-{marker}"})
        self.assertEqual(updated.status_code, 200)
        updated_json = updated.get_json()
        self.assertEqual(updated_json["title"], f"TEST-UPDATED-{marker}")

        deleted = self.client.delete(f"/api/timeline/{item_id}")
        self.assertEqual(deleted.status_code, 204)

    def test_wechat_crud_via_api(self):
        marker = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
        payload = {
            "title": f"TEST-{marker}",
            "summary": "summary for test",
            "date": "2024-02-04",
            "url": "https://example.com",
            "cover_image": "https://example.com/cover.jpg",
        }

        created = self.client.post("/api/wechat", json=payload)
        self.assertEqual(created.status_code, 200)
        created_json = created.get_json()
        self.assertIn("id", created_json)
        item_id = created_json["id"]

        updated = self.client.put(f"/api/wechat/{item_id}", json={"title": f"TEST-UPDATED-{marker}"})
        self.assertEqual(updated.status_code, 200)
        updated_json = updated.get_json()
        self.assertEqual(updated_json["title"], f"TEST-UPDATED-{marker}")

        deleted = self.client.delete(f"/api/wechat/{item_id}")
        self.assertEqual(deleted.status_code, 204)

    def test_no_card_opacity_lock_in_template(self):
        with open(r"d:\桌面文件\vibe_TEST\templates\index.html", "r", encoding="utf-8") as f:
            html = f.read()

        def section_slice(start_marker: str, end_marker: str) -> str:
            start = html.find(start_marker)
            self.assertNotEqual(start, -1, msg=f"Missing marker: {start_marker}")
            end = html.find(end_marker, start + len(start_marker))
            self.assertNotEqual(end, -1, msg=f"Missing marker: {end_marker}")
            return html[start:end]

        timeline_anim = section_slice("Timeline Items Fade In", "5. Gallery Reveal")
        gallery_anim = section_slice("5. Gallery Reveal", "6. WeChat Cards")

        self.assertNotIn("opacity: 0", timeline_anim)
        self.assertNotIn("opacity: 0", gallery_anim)

    def test_admin_click_to_edit_wiring(self):
        with open(r"d:\桌面文件\vibe_TEST\templates\admin.html", "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("@click=\"editItem('timeline', item)\"", html)
        self.assertIn("@click=\"editItem('wechat', item)\"", html)
        self.assertIn("this.activeTab = type;", html)

    def test_timeline_time_key_parsing(self):
        self.assertEqual(_parse_timeline_time_key("2024"), 20240101)
        self.assertEqual(_parse_timeline_time_key("2024.2"), 20240201)
        self.assertEqual(_parse_timeline_time_key("2024-02-03"), 20240203)
        self.assertEqual(_parse_timeline_time_key("2025.12-2026.1"), 20251201)
        self.assertIsNone(_parse_timeline_time_key(""))
        self.assertIsNone(_parse_timeline_time_key(None))
        self.assertIsNone(_parse_timeline_time_key("bad-format"))
        self.assertIsNone(_parse_timeline_time_key("2024.13"))

    def test_timeline_sorted_in_api_desc_and_asc(self):
        marker = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
        items = [
            {"year": "2023", "type": "work", "title": f"SORT-{marker}-A", "description": "d", "side": "left"},
            {"year": "2025.12-2026.1", "type": "work", "title": f"SORT-{marker}-B", "description": "d", "side": "left"},
            {"year": "bad-format", "type": "work", "title": f"SORT-{marker}-C", "description": "d", "side": "left"},
            {"year": "2024.02", "type": "work", "title": f"SORT-{marker}-D", "description": "d", "side": "left"},
        ]

        created_ids = []
        for payload in items:
            created = self.client.post("/api/timeline", json=payload)
            self.assertEqual(created.status_code, 200)
            created_ids.append(created.get_json()["id"])

        try:
            data_desc = self.client.get("/api/data").get_json()
            subset_desc = [x for x in data_desc["timeline"] if (x.get("title") or "").startswith(f"SORT-{marker}-")]
            self.assertEqual([x["title"] for x in subset_desc], [f"SORT-{marker}-B", f"SORT-{marker}-D", f"SORT-{marker}-A", f"SORT-{marker}-C"])

            data_asc = self.client.get("/api/data?timeline_order=asc").get_json()
            subset_asc = [x for x in data_asc["timeline"] if (x.get("title") or "").startswith(f"SORT-{marker}-")]
            self.assertEqual([x["title"] for x in subset_asc], [f"SORT-{marker}-A", f"SORT-{marker}-D", f"SORT-{marker}-B", f"SORT-{marker}-C"])
        finally:
            for item_id in created_ids:
                self.client.delete(f"/api/timeline/{item_id}")


if __name__ == "__main__":
    unittest.main()
