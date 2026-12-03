import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.web_to_md import (
    convert_url_to_markdown,
    html_to_markdown,
    suggest_filename_from_url,
    validate_web_url,
)


CMS_HTML = """
<!DOCTYPE html>
<html>
<head><title>Scholarships & Fellowships | DA-IICT</title></head>
<body>
  <header class="site-header"><nav>Home | Admissions | Contact | Login</nav></header>
  <div class="breadcrumb"><a href="/">Home</a> &gt; Scholarships</div>
  <main>
    <article>
      <h1>Merit Scholarships 2026</h1>
      <p>Dhirubhai Ambani University offers <strong>merit-based tuition waivers</strong> for top-performing students.</p>
      <h2>Scholarship Tiers</h2>
      <table>
        <tr><th>Tier</th><th>Criteria</th><th>Benefit</th></tr>
        <tr><td>Institute Fellowship</td><td>SPI &gt;= 8.50</td><td>100% Tuition Waiver</td></tr>
        <tr><td>Merit Scholarship</td><td>Top 5% in Branch</td><td>50% Tuition Waiver</td></tr>
      </table>
      <ul>
        <li>Applicable to B.Tech and BS-MS students</li>
        <li>More details on <a href="/admissions/aid">Financial Aid Portal</a></li>
      </ul>
    </article>
  </main>
  <footer>Copyright 2026 DA-IICT Gandhinagar. All rights reserved.</footer>
</body>
</html>
"""

DIV_LAYOUT_HTML = """
<!DOCTYPE html>
<html>
<head>
  <meta property="og:title" content="Hostel & Dining Rules" />
  <title>Hostel Rules</title>
</head>
<body>
  <div id="sidebar" class="sidebar-nav">
    <a href="/a">Link 1</a> <a href="/b">Link 2</a> <a href="/c">Link 3</a> <a href="/d">Link 4</a>
  </div>
  <div id="page-wrapper">
    <div class="main-body-content">
      <h1>Hostel Rules and Regulations</h1>
      <p>All hostel residents must return to campus before 11:30 PM unless prior warden permission is obtained.</p>
      <ol>
        <li>Keep rooms clean and follow quiet hours after 11:00 PM.</li>
        <li>Guests require prior registration at the gate.</li>
      </ol>
    </div>
  </div>
</body>
</html>
"""


class TestWebToMarkdown(unittest.TestCase):
    def test_validate_web_url_rejects_bad_and_local_urls(self):
        self.assertEqual(
            validate_web_url("https://www.daiict.ac.in/dean-students"),
            "https://www.daiict.ac.in/dean-students",
        )
        with self.assertRaises(ValueError):
            validate_web_url("ftp://example.com/file")
        with self.assertRaises(ValueError):
            validate_web_url("http://127.0.0.1:8000/secret")
        with self.assertRaises(ValueError):
            validate_web_url("http://169.254.169.254/latest/meta-data/")

    def test_html_to_markdown_dynamic_across_layouts(self):
        # Layout 1: CMS page with nav/footer boilerplate and tables
        title1, md1, method1 = html_to_markdown(CMS_HTML, "https://www.daiict.ac.in/scholarships")
        self.assertEqual(title1, "Merit Scholarships 2026")
        self.assertIn("## Scholarship Tiers", md1)
        self.assertIn("| Institute Fellowship | SPI >= 8.50 | 100% Tuition Waiver |", md1)
        self.assertIn("[Financial Aid Portal](https://www.daiict.ac.in/admissions/aid)", md1)
        self.assertNotIn("Copyright 2026 DA-IICT", md1)
        self.assertTrue(len(method1) > 0)

        # Layout 2: Div-based layout without <main>/<article>
        title2, md2, _ = html_to_markdown(DIV_LAYOUT_HTML, "https://www.daiict.ac.in/hostel-rules")
        self.assertEqual(title2, "Hostel & Dining Rules")
        self.assertIn("All hostel residents must return to campus before 11:30 PM", md2)
        self.assertIn("1. Keep rooms clean", md2)
        self.assertNotIn("Link 1", md2)

    def test_suggest_filename_from_url(self):
        self.assertEqual(
            suggest_filename_from_url("https://www.daiict.ac.in/dean-students"),
            "daiict_ac_in_dean_students.md",
        )

    def test_convert_url_and_ingest_endpoints(self):
        client = TestClient(app)
        admin_token = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).json()["token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Ensure non-admin cannot use URL import
        client.post(
            "/api/users",
            json={"username": "url_test_student", "password": "password123", "role": "user"},
            headers=admin_headers,
        )
        student_token = client.post(
            "/api/auth/login",
            json={"username": "url_test_student", "password": "password123"},
        ).json()["token"]
        forbidden = client.post(
            "/api/documents/from-url/preview",
            json={"url": "https://www.daiict.ac.in/scholarships"},
            headers={"Authorization": f"Bearer {student_token}"},
        )
        self.assertEqual(forbidden.status_code, 403)

        # Mock httpx response for offline deterministic endpoint test
        fake_resp = MagicMock()
        fake_resp.url = "https://www.daiict.ac.in/unit-test-scholarships"
        fake_resp.headers = {"content-type": "text/html; charset=utf-8"}
        fake_resp.text = CMS_HTML
        fake_resp.raise_for_status = MagicMock()

        fake_httpx_client = MagicMock()
        fake_httpx_client.__enter__.return_value.get.return_value = fake_resp

        with patch("app.services.web_to_md.httpx.Client", return_value=fake_httpx_client):
            preview_res = client.post(
                "/api/documents/from-url/preview",
                json={"url": "https://www.daiict.ac.in/unit-test-scholarships", "category": "Academic"},
                headers=admin_headers,
            )
            self.assertEqual(preview_res.status_code, 200, preview_res.text)
            pdata = preview_res.json()
            self.assertEqual(pdata["suggested_filename"], "daiict_ac_in_unit_test_scholarships.md")
            self.assertIn('source_type: "webpage"', pdata["content_markdown"])
            self.assertIn("| Institute Fellowship |", pdata["content_markdown"])

            ingest_res = client.post(
                "/api/documents/from-url",
                json={
                    "url": "https://www.daiict.ac.in/unit-test-scholarships",
                    "category": "Academic",
                    "filename": "test_web_ingest_unit.md",
                },
                headers=admin_headers,
            )
            self.assertEqual(ingest_res.status_code, 200, ingest_res.text)
            idata = ingest_res.json()
            self.assertGreater(idata["chunk_count"], 0)
            source_path = idata["source_path"]

            # Clean up ChromaDB chunks and test file
            client.delete(f"/api/documents/{source_path}", headers=admin_headers)
            disk_file = Path("project/UniAsist/db/document/daiict_document") / source_path
            if disk_file.exists():
                disk_file.unlink()


if __name__ == "__main__":
    unittest.main()
