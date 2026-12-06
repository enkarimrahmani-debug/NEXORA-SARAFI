import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase


class SessionAuthenticationAPITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="auth-user",
            password="Strong-test-password-2026",
            first_name="Test",
        )
        self.client = Client(enforce_csrf_checks=True)

    def csrf_headers(self):
        response = self.client.get("/api/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": response.json()["csrfToken"]}

    def test_login_requires_csrf_token(self):
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username": "auth-user",
                "password": "Strong-test-password-2026",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_user_can_login_and_read_own_profile(self):
        headers = self.csrf_headers()
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username": "auth-user",
                "password": "Strong-test-password-2026",
            }),
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["username"], "auth-user")

        profile = self.client.get("/api/auth/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["user"]["first_name"], "Test")

    def test_invalid_credentials_are_rejected(self):
        headers = self.csrf_headers()
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({"username": "auth-user", "password": "wrong"}),
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_logout_ends_session(self):
        self.client.force_login(self.user)
        headers = self.csrf_headers()
        response = self.client.post("/api/auth/logout/", **headers)
        self.assertEqual(response.status_code, 200)
        profile = self.client.get("/api/auth/me/")
        self.assertEqual(profile.status_code, 401)
