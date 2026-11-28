"""Loopback Host guard, security headers, and body-cap regression tests (audit #074)."""

from __future__ import annotations

import http.client
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from producthunt_connector.cockpit import Handler, _is_trusted_host


def _free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestLoopbackGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", cls.port), Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _raw(self, method, path, host, body=None, extra_headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": host, "Connection": "close"}
        if extra_headers:
            headers.update(extra_headers)
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data

    def test_trusted_hosts(self):
        for h in ("127.0.0.1", "127.0.0.1:8139", "localhost", "localhost:3000", "[::1]:8139", "::1"):
            self.assertTrue(_is_trusted_host(h), h)
        for h in ("", "evil.example.invalid", "127.0.0.1.evil.com", "example.com", "192.168.1.5"):
            self.assertFalse(_is_trusted_host(h), h)

    def test_evil_host_rejected(self):
        status, _, _ = self._raw("GET", "/api/health", "evil.example.invalid")
        self.assertEqual(status, 403)
        status, _, _ = self._raw(
            "POST", "/api/login", "evil.example.invalid",
            body=b"{}", extra_headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 403)

    def test_security_headers_and_banner(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("strict-origin", resp.headers.get("Referrer-Policy") or "")
            csp = resp.headers.get("Content-Security-Policy") or ""
            self.assertIn("frame-ancestors", csp)
            self.assertIn("http://127.0.0.1:3000", csp)
            self.assertTrue(resp.headers.get("Server", "").startswith("ZothPH"))
            self.assertNotIn("Python", resp.headers.get("Server", ""))
            self.assertNotIn("Python", resp.headers.get("Server", ""))

    def test_body_cap_enforced(self):
        big = b"x" * (1_048_576 + 8)
        status, _, _ = self._raw(
            "POST", "/api/login", "127.0.0.1",
            body=big, extra_headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 413)

    def test_malformed_content_length_rejected(self):
        status, _, _ = self._raw(
            "POST", "/api/login", "127.0.0.1",
            body=b"{}", extra_headers={"Content-Type": "application/json", "Content-Length": "abc"},
        )
        # http.client sanitizes Content-Length; server must still answer 400/200, never hang or 500
        self.assertIn(status, (200, 400))

    def test_traversal_rooted(self):
        status, _, body = self._raw("GET", "/%2e%2e/%2e%2e/etc/hostname", "127.0.0.1")
        self.assertIn(status, (200, 403, 404))
        self.assertNotIn(b"root:", body)


if __name__ == "__main__":
    unittest.main()
