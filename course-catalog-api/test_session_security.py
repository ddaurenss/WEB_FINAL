"""Regression tests for access-token lifetime, rate limiting and log redaction."""
import logging
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event, Lock
from types import SimpleNamespace
from unittest.mock import patch

import auth
import jwt
from config import settings
from fastapi import HTTPException
from main import RedactServerLog
from security import ALGORITHM, ISSUER, create_access_token, read_access_token


class SessionSecurityTests(unittest.TestCase):
    def test_access_token_expires_and_has_no_refresh_claim(self):
        token = create_access_token(123)
        claims = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM], issuer=ISSUER)
        self.assertEqual(read_access_token(token), 123)
        self.assertNotIn("sid", claims)
        legacy = jwt.encode({**claims, "sid": "old-session"}, settings.secret_key, algorithm=ALGORITHM)
        with self.assertRaises(jwt.InvalidTokenError):
            read_access_token(legacy)
        self.assertEqual(claims["exp"] - claims["iat"], settings.access_token_minutes * 60)
        claims["exp"] = datetime.now(UTC) - timedelta(seconds=1)
        expired = jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)
        with self.assertRaises(jwt.ExpiredSignatureError):
            read_access_token(expired)

    def test_concurrent_login_attempts_are_limited(self):
        entered, release, lock = Event(), Event(), Lock()
        count = 0
        def verify(*args):
            nonlocal count
            with lock:
                count += 1
                if count == 5:
                    entered.set()
            release.wait(5)
        def attempt():
            try:
                auth.login(SimpleNamespace(username="concurrent@example.test", password="wrong"),
                           SimpleNamespace(client=None), None)
            except HTTPException as exc:
                return exc.status_code
        with (
            patch.dict(auth._login_attempts, {}, clear=True),
            patch.object(auth, "authenticate", side_effect=verify),
            ThreadPoolExecutor(max_workers=6) as executor,
        ):
            futures = [executor.submit(attempt) for _ in range(6)]
            try:
                self.assertTrue(entered.wait(4))
            finally:
                release.set()
            self.assertEqual(sorted(f.result() for f in futures), [401, 401, 401, 401, 401, 429])

    def test_server_log_redacts_query(self):
        record = logging.LogRecord("uvicorn.error", logging.INFO, "", 0,
                                   'WebSocket /ws?ticket=%s accepted', ("secret-ticket",), None)
        self.assertTrue(RedactServerLog().filter(record))
        self.assertNotIn("secret-ticket", record.getMessage())
        self.assertIn("/ws?[redacted]", record.getMessage())

    def test_server_log_omits_exception_details(self):
        try:
            raise ValueError("private SQL parameter")
        except ValueError:
            record = logging.LogRecord("uvicorn.error", logging.ERROR, "", 0,
                                       "Exception in ASGI application", (), sys.exc_info())
        RedactServerLog().filter(record)
        self.assertIsNone(record.exc_info)
        self.assertNotIn("private SQL parameter", record.getMessage())


if __name__ == "__main__":
    unittest.main()
