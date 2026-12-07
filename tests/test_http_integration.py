"""HTTP integration tests for the backend's public and authentication routes.

The server module creates its SQLite database relative to the working directory.
Use a temporary working directory so these tests never touch a developer's data/.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aiohttp.test_utils import TestClient, TestServer
from aiohttp import web

_REPO_ROOT = str(Path(__file__).resolve().parents[1])
_TEST_ROOT = tempfile.mkdtemp(prefix="figura-backend-tests-")
os.environ.update({
    "PORT": "55000",
    "IP": "127.0.0.1",
    "DEBUG": "false",
    "AVATAR_DIR": str(Path(_TEST_ROOT) / "avatars"),
    "REQUIRE_AUTH": "true",
    "TOKEN_LIFETIME_DAYS": "30",
    "MAX_PING_BPS": "1000000",
    "MAX_PING_SIZE": "8000",
    "MAX_AVATAR_SIZE": "256000",
    "MAX_AVATAR_UNPACKED_SIZE": "16777216",
    "RATE_LIMIT_REQUESTS": "1000",
    "RATE_LIMIT_WINDOW": "60",
    "RATE_LIMIT_CLEANUP_INTERVAL": "3600",
    "LOGIN_RATE_LIMIT_REQUESTS": "100",
    "LOGIN_RATE_LIMIT_WINDOW": "60",
    "WS_MAX_CONNECTIONS_PER_IP": "5",
    "WS_MAX_MESSAGES_PER_SEC": "50",
    "WS_MAX_SUBS_PER_CLIENT": "256",
    "TRUSTED_PROXIES": "127.0.0.1,::1",
    "CUSTOM_REAL_IP_HEADER": "X-Forwarded-For",
    "MIN_ADDON_VERSION": "1.9.3",
    "ASSETS_UPDATE_INTERVAL_HOURS": "0",
    "ASSETS_RATE_LIMIT_REQUESTS": "1000",
    "ASSETS_RATE_LIMIT_WINDOW": "60",
    "ASSETS_CIRCUIT_FAIL_THRESHOLD": "5",
    "ASSETS_CIRCUIT_RESET_SECONDS": "300",
    "ASSETS_REPO": "FiguraMC/Assets",
    "ASSETS_REF": "main",
    "MAX_PRIDE_BADGE_ID": "63",
    "REPORT_REASON_MAX": "200",
    "REPORT_MAX_PER_DAY": "5",
})
sys.path.insert(0, _REPO_ROOT)
if "server" not in sys.modules:
    os.chdir(_TEST_ROOT)

import server  # noqa: E402


class HttpIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Exercise the real handlers and middleware without starting background
        # jobs (notably the periodic GitHub asset synchronizer).
        app = web.Application(middlewares=[server.security_middleware])
        app.router.add_get("/health", server.handle_health)
        app.router.add_get("/api/health", server.handle_health)
        app.router.add_get("/api/version", server.handle_version)
        app.router.add_post("/api/auth/register", server.handle_register)
        app.router.add_post("/api/auth/login", server.handle_login)
        app.router.add_get("/ws", server.websocket_handler)
        self.client = TestClient(TestServer(app), headers={"addon-version": "1.9.5"})
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def register(self, username, password="correct-horse-battery"):
        client_uuid = server.canonical_uuid_for(username)
        response = await self.client.post(
            "/api/auth/register",
            json={"uuid": client_uuid, "username": username, "hash": password},
        )
        return client_uuid, response

    async def test_addon_version_check_is_disabled_for_missing_version(self):
        self.assertEqual(server.addon_version_status(None), "ok")

    async def test_addon_version_check_is_disabled_for_older_version(self):
        self.assertEqual(server.addon_version_status("1.0.0"), "ok")

    async def test_addon_version_check_is_disabled_for_malformed_version(self):
        self.assertEqual(server.addon_version_status("not-a-version"), "ok")

    async def test_health_endpoint_returns_service_status_and_security_headers(self):
        response = await self.client.get("/health")
        self.assertEqual(response.status, 200)
        body = await response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["service"], "figura-unchained-backend")
        self.assertIn("X-Content-Type-Options", response.headers)
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")

    async def test_api_health_alias_returns_ok(self):
        response = await self.client.get("/api/health")
        self.assertEqual(response.status, 200)
        self.assertEqual((await response.json())["status"], "ok")

    async def test_register_then_login_returns_valid_jwt(self):
        username = "HttpFlowUser"
        client_uuid, response = await self.register(username)
        self.assertEqual(response.status, 200)
        registered = await response.json()
        self.assertEqual(registered["status"], "success")
        self.assertTrue(registered.get("token"))

        login = await self.client.post(
            "/api/auth/login",
            json={"uuid": client_uuid, "username": username, "hash": "correct-horse-battery"},
        )
        self.assertEqual(login.status, 200)
        logged_in = await login.json()
        self.assertEqual(logged_in["status"], "success")
        payload = server.jwt.decode(logged_in["token"], server.JWT_SECRET, algorithms=["HS256"])
        self.assertEqual(payload["uuid"], client_uuid)

    async def test_duplicate_registration_is_rejected(self):
        username = "DuplicateUser"
        _, first = await self.register(username)
        self.assertEqual(first.status, 200)
        _, second = await self.register(username)
        self.assertEqual(second.status, 409)
        self.assertEqual((await second.json())["type"], "error")

    async def test_wrong_password_is_rejected(self):
        username = "WrongPassUser"
        client_uuid, registered = await self.register(username)
        self.assertEqual(registered.status, 200)
        response = await self.client.post(
            "/api/auth/login",
            json={"uuid": client_uuid, "username": username, "hash": "incorrect-password"},
        )
        self.assertEqual(response.status, 401)
        self.assertEqual((await response.json())["type"], "error")

    async def test_invalid_username_is_rejected(self):
        response = await self.client.post(
            "/api/auth/register",
            json={
                "uuid": server.canonical_uuid_for("not valid!"),
                "username": "not valid!",
                "hash": "password",
            },
        )
        self.assertEqual(response.status, 400)

    async def test_forwarded_ip_is_ignored_for_untrusted_remote(self):
        request = SimpleNamespace(
            remote="203.0.113.10",
            headers={"X-Forwarded-For": "198.51.100.20"},
        )
        self.assertEqual(server.get_real_ip(request), "203.0.113.10")

    async def test_forwarded_ip_is_validated_for_trusted_proxy(self):
        request = SimpleNamespace(
            remote="127.0.0.1",
            headers={"X-Forwarded-For": "not-an-ip, 198.51.100.20"},
        )
        # Invalid first value is not accepted; the configured trusted proxy's
        # address is used instead of trusting arbitrary header text.
        self.assertEqual(server.get_real_ip(request), "127.0.0.1")

    async def test_cloudflare_ip_header_is_used_from_trusted_proxy(self):
        request = SimpleNamespace(
            remote="127.0.0.1",
            headers={"CF-Connecting-IP": "198.51.100.20"},
        )
        self.assertEqual(server.get_real_ip(request), "198.51.100.20")

    async def test_authenticated_websocket_handshake(self):
        username = "WsFlowUser"
        client_uuid, registered = await self.register(username)
        self.assertEqual(registered.status, 200)

        login = await self.client.post(
            "/api/auth/login",
            json={"uuid": client_uuid, "username": username, "hash": "correct-horse-battery"},
        )
        self.assertEqual(login.status, 200)
        token = (await login.json())["token"]

        ws = await self.client.ws_connect(
            "/ws",
            headers={
                "token": f"{client_uuid}:{token}",
                "addon-version": "1.9.5",
                "client-username": username,
            },
        )
        try:
            hello = await ws.receive(timeout=2)
            self.assertEqual(hello.type.name, "BINARY")
            self.assertEqual(hello.data, b"\x00")

            auth = await ws.receive(timeout=2)
            self.assertEqual(auth.type.name, "BINARY")
            self.assertTrue(auth.data.startswith(b"\x03\x00"))
        finally:
            await ws.close()

    async def test_profile_is_marked_stale_after_avatar_file_changes(self):
        requester_uuid = server.canonical_uuid_for("ProfileRequester")
        target_uuid = server.canonical_uuid_for("ProfileTarget")
        avatar_path = Path(server.AVATAR_DIR) / f"{target_uuid}.nbt"
        avatar_path.write_bytes(b"avatar-before")

        server.served_profiles.clear()
        server.hash_cache.pop(target_uuid, None)
        first_state = await server.current_profile_state(target_uuid)
        request = SimpleNamespace(headers={"token": f"{requester_uuid}:test-token"})
        server.remember_served_profile(request, target_uuid, first_state)

        avatar_path.write_bytes(b"avatar-after")
        server.hash_cache.pop(target_uuid, None)
        self.assertTrue(
            await server.served_profile_is_stale(requester_uuid, target_uuid)
        )


if __name__ == "__main__":
    unittest.main()
