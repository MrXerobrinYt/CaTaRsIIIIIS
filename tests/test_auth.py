"""Tests for authentication and profile endpoints (unit, mocked DB)."""

import sys
import os
import hashlib
import uuid
import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

_TEST_ROOT = tempfile.mkdtemp(prefix="figura-auth-tests-")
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
os.chdir(_TEST_ROOT)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


class TestAuthStatus(unittest.TestCase):
    """auth_status must correctly evaluate registration, bans, and tokens."""

    def setUp(self):
        self.original_db_conn = server.db_conn
        self.original_db_lock = server.db_lock
        self.original_require_auth = server.REQUIRE_AUTH
        server.REQUIRE_AUTH = True
        server.db_conn = MagicMock()
        server.db_lock = MagicMock()

    def tearDown(self):
        server.db_conn = self.original_db_conn
        server.db_lock = self.original_db_lock
        server.REQUIRE_AUTH = self.original_require_auth

    def test_banned_user(self):
        server.db_conn.execute.return_value.fetchone.return_value = (1,)
        request = MagicMock()
        request.headers = {}
        authed, reason = server.auth_status(request, server.canonical_uuid_for("AuthTestUser"))
        self.assertFalse(authed)
        self.assertEqual(reason, "account-banned")

    def test_unregistered_user(self):
        # First query: bans -> None. Second query: users -> None.
        server.db_conn.execute.return_value.fetchone.side_effect = [None, None]
        request = MagicMock()
        client_uuid = server.canonical_uuid_for("AuthTestUser")
        token = server.jwt.encode({"uuid": client_uuid, "exp": 4102444800}, server.JWT_SECRET, algorithm="HS256")
        request = MagicMock()
        request.headers = {"token": f"{client_uuid}:{token}"}
        authed, reason = server.auth_status(request, client_uuid)
        self.assertFalse(authed)
        self.assertEqual(reason, "account-unregistered")

    def test_auth_disabled(self):
        server.REQUIRE_AUTH = False
        server.db_conn.execute.return_value.fetchone.side_effect = [None, None]
        request = MagicMock()
        request.headers = {}
        authed, reason = server.auth_status(request, server.canonical_uuid_for("AuthTestUser"))
        self.assertTrue(authed)
        self.assertEqual(reason, "auth-disabled")

    def test_no_token(self):
        server.db_conn.execute.return_value.fetchone.side_effect = [None, (1,)]
        request = MagicMock()
        request.headers = {}
        authed, reason = server.auth_status(request, server.canonical_uuid_for("AuthTestUser"))
        self.assertFalse(authed)
        self.assertEqual(reason, "no-token")

    def test_invalid_token(self):
        server.db_conn.execute.return_value.fetchone.side_effect = [None, (1,)]
        request = MagicMock()
        client_uuid = server.canonical_uuid_for("AuthTestUser")
        request.headers = {"token": f"{client_uuid}:invalid-token"}
        authed, reason = server.auth_status(request, client_uuid)
        self.assertFalse(authed)
        self.assertEqual(reason, "token-invalid")


class TestCanonicalMapping(unittest.TestCase):
    """Username <-> canonical UUID mapping must be consistent."""

    def test_register_and_resolve(self):
        name = "TestPlayer"
        canonical = server.canonical_uuid_for(name)
        server.register_known_user(name)
        self.assertEqual(server.username_for_canonical(canonical), name)
        self.assertEqual(server.resolve_canonical(canonical), canonical)


class TestProfileEndpoint(unittest.IsolatedAsyncioTestCase):
    """handle_user_profile should return equipped avatar and badges."""

    def setUp(self):
        server.hash_cache = {}
        server.users_with_avatars = set()
        server.user_badges = {}
        server.MAX_PRIDE_BADGE_ID = 63

    @patch("server.os.path.exists", return_value=True)
    @patch("server.asyncio.to_thread")
    async def test_profile_with_avatar(self, mock_to_thread, mock_exists):
        mock_to_thread.return_value = "abc123hash"
        target_uuid = server.canonical_uuid_for("AuthTestUser")
        server.uuid_to_username[target_uuid] = "TestPlayer"
        server.user_canonical_uuids["TestPlayer"] = target_uuid

        request = MagicMock()
        request.match_info = {"uuid": target_uuid}
        request.headers = {}

        resp = await server.handle_user_profile(request)
        body = resp.body if hasattr(resp, 'body') else None
        self.assertIsNotNone(body)


if __name__ == "__main__":
    unittest.main()
