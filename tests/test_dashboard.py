import os
import secrets
import unittest
from unittest.mock import patch

with patch.dict(os.environ, {"SECRET_KEY": secrets.token_urlsafe(32)}):
    import app as web


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = web.app.test_client()

    def test_private_views(self):
        for route in ["/dashboard", "/logs"]:
            self.assertEqual(self.client.get(route).location, "/login")

    def test_launch_needs_token_and_session(self):
        with patch.object(web.subprocess, "Popen") as start:
            self.assertEqual(self.client.get("/launch").status_code, 405)
            self.assertEqual(self.client.post("/launch").status_code, 400)
            with patch.dict(web.app.config, {"WTF_CSRF_ENABLED": False}):
                self.assertEqual(self.client.post("/launch").location, "/login")
            start.assert_not_called()

    def test_single_launch_and_logout(self):
        with self.client.session_transaction() as state:
            state.update(user_id=42, username="demo")
        with (
            patch.dict(web.app.config, {"WTF_CSRF_ENABLED": False}),
            patch.object(web, "mouse_process", None),
            patch.object(web, "mouse_owner", None),
            patch.object(web.subprocess, "Popen") as start,
        ):
            start.return_value.poll.return_value = None
            for _ in range(2):
                self.assertEqual(self.client.post("/launch").location, "/dashboard")
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0][-1], "42")
            self.client.post("/logout")
            start.return_value.terminate.assert_called_once()
            self.assertEqual(self.client.get("/dashboard").location, "/login")

    def test_render_forms(self):
        for page in ["/login", "/register"]:
            self.assertIn('name="csrf_token"', self.client.get(page).text)

    def test_local_pages_only(self):
        self.assertEqual(
            self.client.get("/login", base_url="http://example.invalid").status_code, 400
        )
        response = self.client.get("/login")
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    def test_invalid_registration_does_not_contact_mysql(self):
        with (
            patch.dict(web.app.config, {"WTF_CSRF_ENABLED": False}),
            patch.object(web, "get_connection") as connect,
        ):
            for changes in ({"username": " "}, {"email": "bad@@"}, {"password": "é" * 37}):
                payload = {
                    "username": "demo",
                    "password": secrets.token_hex(),
                    "email": "user@example.test",
                    **changes,
                }
                page = self.client.post("/register", data=payload)
                self.assertIn("alert danger", page.text)
            connect.assert_not_called()

    def test_unavailable_database(self):
        with (
            patch.object(
                web, "get_connection", side_effect=web.Error("internal details", errno=2003)
            ),
            self.assertLogs(web.app.logger, "ERROR"),
        ):
            with self.client.session_transaction() as state:
                state.update(user_id=1, username="demo")
            page = self.client.get("/dashboard")
            self.assertEqual(page.status_code, 503)
            self.assertNotIn("internal details", page.text)

    def test_account_switch_requires_logout(self):
        with self.client.session_transaction() as state:
            state.update(user_id=1, username="demo")
        for route in ["/login", "/register"]:
            self.assertEqual(self.client.get(route).location, "/dashboard")

    def test_logout_still_clears_session_on_process_error(self):
        with self.client.session_transaction() as state:
            state.update(user_id=42, username="demo")
        with (
            patch.dict(web.app.config, {"WTF_CSRF_ENABLED": False}),
            patch.object(web, "mouse_owner", 42),
            patch.object(web, "mouse_process") as proc,
            self.assertLogs(web.app.logger, "WARNING"),
        ):
            proc.poll.return_value = None
            proc.terminate.side_effect = OSError()
            page = self.client.post("/logout", follow_redirects=True)
            self.assertIn("Press Q", page.text)
            self.assertEqual(self.client.get("/logs").location, "/login")
