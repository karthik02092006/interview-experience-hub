import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app


def extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    if not match:
        raise AssertionError("CSRF token not found in form HTML")
    return match.group(1)


class InterviewHubTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(self.db_path),
                "SEED_DB": True,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_index_loads_with_seeded_data(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("InterviewHub", body)
        self.assertIn("Showing <strong>6</strong> of <strong>12</strong>", body)

    def test_pagination_second_page(self):
        resp = self.client.get("/?page=2")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Showing <strong>6</strong> of <strong>12</strong>", resp.get_data(as_text=True))

    def test_filtering_by_company_role_difficulty_and_query(self):
        resp = self.client.get("/?company=Google&difficulty=Hard")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Google", body)
        self.assertIn("Showing <strong>1</strong> of <strong>1</strong>", body)

        api_resp = self.client.get("/api/experiences?role=Data+Analyst")
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.get_json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["items"][0]["company"], "Infosys")

        search_resp = self.client.get("/api/experiences?q=Kubernetes")
        self.assertEqual(search_resp.status_code, 200)
        self.assertEqual(search_resp.get_json()["items"][0]["company"], "Swiggy")

    def test_companies_overview_page(self):
        resp = self.client.get("/companies")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Companies (12)", body)
        self.assertIn("Zoho", body)
        self.assertIn("Frontend Developer", body)

    def test_create_edit_and_delete_experience(self):
        # Load form and get CSRF token
        get_resp = self.client.get("/share")
        self.assertEqual(get_resp.status_code, 200)
        token = extract_csrf(get_resp.get_data(as_text=True))

        # Validation error (summary too short)
        bad_resp = self.client.post(
            "/share",
            data={
                "csrf_token": token,
                "company": "Stripe",
                "role": "Backend Engineer",
                "difficulty": "Hard",
                "outcome": "Pending",
                "rounds": "4",
                "rating": "5",
                "summary": "Too short",
            },
        )
        self.assertEqual(bad_resp.status_code, 400)
        self.assertIn("at least 20 characters", bad_resp.get_data(as_text=True))

        # Missing CSRF should fail
        no_csrf_resp = self.client.post(
            "/share",
            data={
                "company": "Stripe",
                "role": "Backend Engineer",
                "difficulty": "Hard",
                "summary": "A detailed interview process with coding and API design rounds.",
            },
        )
        self.assertEqual(no_csrf_resp.status_code, 400)

        # Valid creation
        create_resp = self.client.post(
            "/share",
            data={
                "csrf_token": token,
                "company": "Stripe",
                "role": "Backend Engineer",
                "difficulty": "Hard",
                "outcome": "Selected",
                "rounds": "4",
                "interview_date": "2026-12-10",
                "location": "Remote",
                "rating": "5",
                "summary": "Practical integration and debugging rounds rather than pure puzzle questions.",
                "questions": "1. Parse and validate webhook events.\n2. Design idempotent retries.",
                "tips": "Read the problem statement carefully and test edge cases early.",
                "author": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        created_body = create_resp.get_data(as_text=True)
        self.assertIn("Stripe", created_body)
        self.assertIn("Anonymous", created_body)
        self.assertIn("Parse and validate webhook events.", created_body)

        # Fetch ID from API
        stripe_id = self.client.get("/api/experiences?company=Stripe").get_json()["items"][0]["id"]

        # Edit
        edit_get = self.client.get(f"/experiences/{stripe_id}/edit")
        edit_token = extract_csrf(edit_get.get_data(as_text=True))
        edit_resp = self.client.post(
            f"/experiences/{stripe_id}/edit",
            data={
                "csrf_token": edit_token,
                "company": "Stripe",
                "role": "Senior Backend Engineer",
                "difficulty": "Medium",
                "outcome": "Selected",
                "rounds": "5",
                "interview_date": "2026-12-10",
                "location": "Bengaluru",
                "rating": "4",
                "summary": "Updated summary: very friendly interviewers and realistic API design problem.",
                "questions": "1. Replay webhook logs safely.",
                "tips": "Practice writing clean HTTP clients and unit tests.",
                "author": "Karthik",
            },
            follow_redirects=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        edit_body = edit_resp.get_data(as_text=True)
        self.assertIn("Senior Backend Engineer", edit_body)
        self.assertIn("Karthik", edit_body)

        # Delete
        del_token = extract_csrf(edit_body)
        del_resp = self.client.post(
            f"/experiences/{stripe_id}/delete",
            data={"csrf_token": del_token},
            follow_redirects=True,
        )
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(self.client.get(f"/experiences/{stripe_id}").status_code, 404)

    def test_unknown_experience_returns_404(self):
        resp = self.client.get("/experiences/9999")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("Page not found", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
