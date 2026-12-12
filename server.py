#!/usr/bin/env python3
"""Hey Neo cloud brain server. Standard library only, no third parties.

Endpoints:
  GET  /health   -> {"ok": true, "service": "hey-neo-cloud", "version": 1}
  POST /command  -> {"text": "next"}  with header  Authorization: Bearer <token>
                    returns intent JSON from intents.parse()

Security design:
  - Token comes only from env HEYNEO_CLOUD_TOKEN. Never in code or git.
  - If the token is not set, /command is DISABLED (503). Secure by default.
  - Constant-time token compare. Body size limit. Simple rate limit.
  - Binds 0.0.0.0:$PORT (Render sets PORT; falls back to
    HEYNEO_CLOUD_PORT or 8765). Render terminates HTTPS in front of it.
    Never send the token over plain HTTP on the internet.
  - Destructive actions (shutdown/restart/uninstall/airplane/power) are
    only flagged needs_confirm=true; the phone must ask and hear "confirm".
    The cloud never executes anything on the phone itself.
"""
import hmac, json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from intents import parse

TOKEN = os.environ.get("HEYNEO_CLOUD_TOKEN", "")
HOST = os.environ.get("HEYNEO_CLOUD_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT") or os.environ.get("HEYNEO_CLOUD_PORT", "8765"))
MAX_BODY = 4096
_hits = {}  # ip -> [timestamps], simple rate limit 60/min

def rate_ok(ip):
    now = time.time()
    hits = [t for t in _hits.get(ip, []) if now - t < 60]
    hits.append(now)
    _hits[ip] = hits
    return len(hits) <= 60

class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "service": "hey-neo-cloud", "version": 1})
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path != "/command":
            return self._json(404, {"ok": False, "error": "not found"})
        if not TOKEN:
            return self._json(503, {"ok": False,
                "error": "command disabled: HEYNEO_CLOUD_TOKEN not set"})
        if not rate_ok(self.client_address[0]):
            return self._json(429, {"ok": False, "error": "too many requests"})
        auth = self.headers.get("Authorization", "")
        given = auth[7:] if auth.startswith("Bearer ") else ""
        if not hmac.compare_digest(given, TOKEN):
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

    def log_message(self, fmt, *args):  # keep logs quiet, no command text
        pass

if __name__ == "__main__":
    print(f"hey-neo-cloud on http://{HOST}:{PORT} "
          f"(command {'enabled' if TOKEN else 'DISABLED, no token'})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
