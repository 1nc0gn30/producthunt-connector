"""Localhost cockpit for the Product Hunt connector. Stdlib only."""

from __future__ import annotations

import ipaddress
import json
import os
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional

from . import __version__, client, config

PUBLIC_DIR = Path(__file__).resolve().parent.parent.parent / "public"
START_TIME = time.time()
STATS = {"status_fetches": 0, "logins": 0}


def _default_bind_host() -> str:
    for var in ("ZOTH_BIND_HOST",):
        val = os.environ.get(var, "").strip()
        if val == "localhost":
            return "127.0.0.1"
        if val:
            try:
                ipaddress.ip_address(val)
                return val
            except ValueError:
                pass
    return "127.0.0.1"


def _is_local_origin(origin: Optional[str]) -> bool:
    if not origin:
        return True
    try:
        parsed = urllib.parse.urlparse(origin)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and parsed.hostname in ("localhost", "127.0.0.1", "::1")


_TRUSTED_HOSTS = ("127.0.0.1", "localhost", "::1")
_MAX_BODY_BYTES = 1_048_576  # 1 MiB cap on JSON request bodies.


class _BadRequest(Exception):
    """Malformed request (bad Content-Length or JSON body) → HTTP 400."""


class _BodyTooLarge(Exception):
    """Oversized request body → HTTP 413."""


def _is_trusted_host(value) -> bool:
    """True only for loopback Host headers (DNS-rebinding guard)."""
    if not value:
        return False
    host = str(value).split("@")[-1].split(",")[0].strip()
    if host.startswith("["):
        hostname = host[1:].split("]")[0]
    else:
        try:
            import ipaddress as _ip
            if _ip.ip_address(host).is_loopback:
                return True
        except ValueError:
            pass
        hostname = host.split(":")[0].strip().lower()
    return hostname in _TRUSTED_HOSTS


def _safe_rel(raw: str) -> str:
    rel = urllib.parse.unquote(str(raw or "")).replace("\\", "/").lstrip("/")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts) or ":" in (parts[0] if parts else ""):
        return ""
    return "/".join(parts)


def _status() -> dict:
    STATS["status_fetches"] += 1
    desired = config.load_desired()
    ph = client.ProductHuntClient()
    if not ph.is_configured():
        return {
            "ok": False,
            "configured": False,
            "desired": desired,
            "badges": client.badge_html(desired),
            "can_patch_via_api": False,
            "login": "zoth-ph login",
        }
    post = ph.fetch_post(str(desired.get("slug") or "zothos"))
    payload = client.build_status(post, desired)
    config.save_status(payload)
    return payload


class Handler(BaseHTTPRequestHandler):
    server_version = "ZothPH"
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        sys_stderr = __import__("sys").stderr
        sys_stderr.write("[zoth-ph] " + (fmt % args) + "\n")

    def _deny_non_loopback_host(self) -> bool:
        """Reject DNS-rebinding style Host headers with 403. True when denied."""
        if not _is_trusted_host(self.headers.get("Host", "")):
            body = b'{"error": "Forbidden: non-loopback Host header"}'
            self.send_response(HTTPStatus.FORBIDDEN)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return True
        return False

    def _cors(self) -> None:
        origin = self.headers.get("Origin")
        allow = origin if origin and _is_local_origin(origin) else "http://127.0.0.1"
        self.send_header("Access-Control-Allow-Origin", allow)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header(
            "Content-Security-Policy",
            "frame-ancestors 'self' http://127.0.0.1:3000 http://localhost:3000 http://127.0.0.1:* http://localhost:* https://zoth.nullai.tech; "
            "base-uri 'self'; object-src 'none'",
        )
        self.send_header("Cache-Control", "no-store")

    def _security_headers(self) -> None:
        """Loopback-hardened security headers on every response.

        No X-Frame-Options on purpose: it cannot express an allowlist and
        SAMEORIGIN would break the first-party Studio embed on :3000. The
        CSP frame-ancestors allowlist (in _cors) is the enforced policy.
        """
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")

    def end_headers(self) -> None:
        self._security_headers()
        super().end_headers()

    def _read_json_body(self, limit: int = 32_000):
        """Read and parse a bounded JSON body (raises _BadRequest on misuse)."""
        raw_len = (self.headers.get("Content-Length", "0") or "0").split(",")[0].strip()
        try:
            content_len = int(raw_len) if raw_len else 0
        except ValueError:
            raise _BadRequest("Invalid Content-Length")
        if content_len < 0:
            raise _BadRequest("Invalid Content-Length")
        if content_len > limit:
            raise _BodyTooLarge("Payload Too Large")
        raw = self.rfile.read(content_len) if content_len else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise _BadRequest(f"Invalid JSON payload: {e}")
        return data if isinstance(data, dict) else {}

    def _json(self, code: int, data: Any) -> None:
        body = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        if self._deny_non_loopback_host():
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:
        if self._deny_non_loopback_host():
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path in ("/health", "/api/health"):
            self._json(HTTPStatus.OK, {
                "status": "healthy",
                "service": "producthunt-connector",
                "port": getattr(self.server, "server_port", 8139),
                "version": __version__,
                "uptime_seconds": round(time.time() - START_TIME, 1),
                "configured": client.ProductHuntClient().is_configured(),
            })
            return
        if path == "/api/stats":
            self._json(HTTPStatus.OK, {
                **STATS,
                "uptime_seconds": round(time.time() - START_TIME, 1),
                "configured": client.ProductHuntClient().is_configured(),
                "website_ok": None,
                "votes": None,
            })
            return
        if path == "/api/status":
            try:
                self._json(HTTPStatus.OK, _status())
            except client.ProductHuntError as err:
                self._json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": str(err)})
            return
        if path == "/api/badges":
            self._json(HTTPStatus.OK, client.badge_html(config.load_desired()))
            return
        rel = _safe_rel(parsed.path)
        target = PUBLIC_DIR / ("index.html" if rel in ("", "index.html") else rel)
        root = PUBLIC_DIR.resolve()
        try:
            resolved = target.resolve()
            resolved.relative_to(root)
            data = resolved.read_bytes()
        except (OSError, ValueError):
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        ctype = "text/html; charset=utf-8"
        if resolved.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif resolved.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif resolved.suffix == ".svg":
            ctype = "image/svg+xml"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        if self._deny_non_loopback_host():
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        origin = self.headers.get("Origin")
        if origin and not _is_local_origin(origin):
            self._json(HTTPStatus.FORBIDDEN, {"error": "origin blocked"})
            return
        try:
            body = self._read_json_body()
        except _BodyTooLarge as err:
            self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": str(err)})
            return
        except _BadRequest as err:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(err)})
            return
        if path == "/api/login":
            token = str(body.get("developer_token") or "").strip()
            if not token:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "developer_token required"})
                return
            config.save_secret(token)
            STATS["logins"] += 1
            ph = client.ProductHuntClient(token)
            try:
                me = ph.whoami()
            except client.ProductHuntError as err:
                self._json(HTTPStatus.BAD_GATEWAY, {"ok": False, "saved": True, "error": str(err)})
                return
            self._json(HTTPStatus.OK, {"ok": True, "saved": True, "username": me.get("username")})
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})


def run_server(host: Optional[str] = None, port: int = 8139) -> None:
    bind = host or _default_bind_host()
    httpd = ThreadingHTTPServer((bind, port), Handler)
    print(f"zoth-ph cockpit http://{bind}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
