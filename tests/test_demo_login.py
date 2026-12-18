import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.institutional import bundle_path
from app.main import app


@unittest.skipUnless(bundle_path(), "The database handover is not installed")
class TestDemoLogin(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {"PS7_OPERATOR_PASSWORD": ""}))
        self.client = self.enterContext(TestClient(app, headers={"X-PS7-Browser": "1"}))

    def login(self, username, password="p001"):
        return self.client.post("/api/v1/auth/login", json={"username": username, "password": password})

    def test_invalid_login_and_protected_browser_access(self):
        self.assertEqual(self.login("s001").status_code, 401)
        self.assertEqual(self.login("t011", "pt011").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/auth/session").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/ask", json={"question": "Hi"}).status_code, 401)
        self.assertEqual(self.client.get("/api/v1/health").status_code, 200)

    def test_staff_login_provides_public_data_and_logout_revokes_the_cookie(self):
        self.assertEqual(self.login("t001").status_code, 401)
        login = self.login("t001", "pt001")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json(), {"username": "t001", "role": "staff", "record_id": "t001"})
        self.assertIn("HttpOnly", login.headers["set-cookie"])
        office = self.client.post("/api/v1/ask", json={"question": "What is my office location?"})
        self.assertEqual(office.status_code, 200)
        self.assertEqual(office.json()["sources"], [])
        catalogue = self.client.get("/api/v1/placement/openings").json()
        self.assertEqual(catalogue["total"], 250)
        self.assertEqual(catalogue["openings"][0]["opening_id"], "ROL0001")
        self.assertEqual(self.client.get("/api/v1/placement/suggest-roles",
                                        params={"student_id": "2023CSE001"}).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/database/tables").status_code, 404)

        token = self.client.cookies.get("ps7_session")
        self.assertEqual(self.client.post("/api/v1/auth/logout").status_code, 200)
        self.client.cookies.set("ps7_session", token)
        self.assertEqual(self.client.get("/api/v1/auth/session").status_code, 401)

    def test_missing_bundle_fails_closed(self):
        for root in ("off", self.enterContext(TemporaryDirectory())):
            with self.subTest(bundle=root), patch.dict("os.environ", {"PS7_DATABASE_BUNDLE": root}):
                self.assertEqual(self.login("s001").status_code, 401)
                self.assertEqual(self.login("2023CSE001").status_code, 503)
                self.assertEqual(self.client.get("/api/v1/health").status_code, 503)
                self.assertEqual(self.login("t001", "pt001").status_code, 200)
                response = self.client.post("/api/v1/ask", json={"question": "What are the central library hours?"})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(self.client.get("/api/v1/placement/openings").status_code, 503)

    def test_demo_login_disabled_when_operator_auth_is_configured(self):
        with patch.dict("os.environ", {"PS7_OPERATOR_PASSWORD": "local-operator"}):
            response = self.client.post("/api/v1/auth/login", auth=("operator", "local-operator"),
                                        json={"username": "t001", "password": "pt001"})
        self.assertEqual(response.status_code, 403)

    def test_sqlite_search_works_with_only_the_three_database_files(self):
        from app.institutional import DATABASES

        source = bundle_path()
        path = Path(self.enterContext(TemporaryDirectory()))
        for filename in DATABASES.values():
            target = path / filename
            target.parent.mkdir()
            target.symlink_to(source / filename)
        with patch.dict("os.environ", {"PS7_DATABASE_BUNDLE": str(path)}):
            self.assertEqual(self.login("t001", "pt001").status_code, 200)
            self.assertEqual(self.client.get("/api/v1/health").json()["retriever"], "sqlite_fts")
            for endpoint in ("/api/v1/ask", "/api/v1/agent/ask"):
                response = self.client.post(endpoint, json={"question": "What are the central library hours?"})
                self.assertEqual(response.status_code, 200)
                self.assertIn("18:00", response.json()["answer"])
                self.assertEqual(response.json()["sources"][0]["record_id"], "policy:library_and_facilities_rules:sec2")
            response = self.client.post("/api/v1/ask", json={
                "question": "What is photosynthesis?", "online_search": True,
            })
            self.assertEqual(response.json()["sources"], [])
            self.assertFalse(response.json()["is_external_knowledge"])
