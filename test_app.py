import os
import tempfile
import unittest

# Use an isolated SQLite file and no MongoDB for tests.
os.environ.pop("MONGODB_URI", None)
os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(), "urls-test.db")

from app import app  # noqa: E402


class UrlShortenerTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["storage"], "sqlite-ephemeral")

    def test_shorten_redirect_and_stats(self):
        res = self.client.post("/shorten", json={"url": "https://example.com/page"})
        self.assertEqual(res.status_code, 201)
        code = res.get_json()["short_code"]
        redirect_res = self.client.get(f"/{code}")
        self.assertEqual(redirect_res.status_code, 302)
        self.assertEqual(redirect_res.headers["Location"], "https://example.com/page")
        stats = self.client.get(f"/stats/{code}").get_json()
        self.assertEqual(stats["click_count"], 1)

    def test_rejects_invalid_url(self):
        res = self.client.post("/shorten", json={"url": "javascript:alert(1)"})
        self.assertEqual(res.status_code, 400)

    def test_unknown_code_is_json_404(self):
        res = self.client.get("/stats/doesnotexist")
        self.assertEqual(res.status_code, 404)
        self.assertIn("error", res.get_json())

    def test_seed_links_point_at_live_sites(self):
        links = {x["short_code"]: x["original_url"] for x in self.client.get("/api/recent").get_json()["links"]}
        # Seeds may fall outside the recent-10 window once other links exist;
        # check redirects directly instead.
        self.assertEqual(self.client.get("/instastay").headers["Location"], "https://stayinsta.vercel.app")
        self.assertEqual(self.client.get("/jharkhand").headers["Location"], "https://jharkhandgo.vercel.app")
        self.assertIsInstance(links, dict)


if __name__ == "__main__":
    unittest.main()
