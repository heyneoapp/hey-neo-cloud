#!/usr/bin/env python3
"""Hey Neo cloud brain — Vercel serverless entry point.

Vercel Hobby (free) Python function. Standard library only.

Routing (see vercel.json rewrites):
  GET  /health   -> /api/index.py?route=health
  POST /command  -> /api/index.py?route=command
The handler also accepts the plain paths (/health, /command) and the
bare function path, so it works the same locally and on Vercel even if
a rewrite passes the original path through.

Security design (same as server.py):
  - Token comes only from env HEYNEO_CLOUD_TOKEN, read per request.
    Set it in the Vercel dashboard (Project -> Settings ->
    Environment Variables). Never in code, git, or chat.
  - If the token is not set, /command is DISABLED (503).
  - Constant-time token compare. 4 KB body limit.
  - Rate limit is best-effort in-memory per function instance;
    serverless instances are ephemeral, so it resets on cold start.
    It is a brake, not a guarantee.
  - Destructive actions are only flagged needs_confirm=true; the
    phone must ask and hear "confirm". Cloud never touches phone.
  - Vercel terminates HTTPS in front of this function. The phone
    must use the https:// address; never send the token over HTTP.

api/intents.py is a byte-for-byte copy of ../intents.py so the
serverless bundle is self-contained. test_vercel.py checks the two
copies stay identical; edit intents.py, then copy it over.
"""
import hmac, json, os, sys, time
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from intents import parse  # api/intents.py (bundled copy)

MAX_BODY = 4096
_hits = {}  # ip -> [timestamps], best-effort 60/min per instance


def _rate_ok(ip):
    now = time.time()
    hits = [t for t in _hits.get(ip, []) if now - t < 60]
    hits.append(now)
    _hits[ip] = hits
    return len(hits) <= 60


def _route(path):
    """Return 'health', 'command', or None from a request path."""
    parsed = urlparse(path or "/")
    route = parse_qs(parsed.query).get("route", [""])[0]
    if route in ("health", "command"):
        return route
    p = parsed.path.rstrip("/") or "/"
    if p.endswith("/health"):
        return "health"
    if p.endswith("/command"):
        return "command"
    return None


class handler(BaseHTTPRequestHandler):
    """Vercel Python functions require a class named `handler`."""

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        route = _route(self.path)
        if route == "health":
            self._json(200, {"ok": True, "service": "hey-neo-cloud",
                             "version": 1, "host": "vercel"})
        elif route == "command":
            self._json(405, {"ok": False, "error": "use POST"})
        else:
            self._json(404, {"ok": False, "error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        route = _route(self.path)
        if route == "health":
            return self._json(405, {"ok": False, "error": "use GET"})
        if route != "command":
            return self._json(404, {"ok": False, "error": "not found"})
        token = os.environ.get("HEYNEO_CLOUD_TOKEN", "")
        if not token:
            return self._json(503, {"ok": False,
                "error": "command disabled: HEYNEO_CLOUD_TOKEN not set"})
        ip = self.client_address[0] if self.client_address else "?"
        if not _rate_ok(ip):
            return self._json(429, {"ok": False, "error": "too many requests"})
        auth = self.headers.get("Authorization", "")
        given = auth[7:] if auth.startswith("Bearer ") else ""
        if not hmac.compare_digest(given, token):
            return self._json(401, {"ok": False, "error": "unauthorized"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            return self._json(400, {"ok": False, "error": "bad body size"})
        try:
            data = json.loads(self.rfile.read(length))
            text = str(data.get("text", ""))[:500]
        except Exception:
            return self._json(400, {"ok": False, "error": "bad json"})
        self._json(200, parse(text))

    def _method_not_allowed(self):
        self._json(405, {"ok": False, "error": "method not allowed"})

    do_PUT = _method_not_allowed
    do_PATCH = _method_not_allowed
    do_DELETE = _method_not_allowed

    def log_message(self, fmt, *args):  # keep logs quiet, no command text
        pass
