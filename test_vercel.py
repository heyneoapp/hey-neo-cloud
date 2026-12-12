#!/usr/bin/env python3
"""Tests for the Vercel handler: python3 test_vercel.py (stdlib only)

Simulates Vercel locally by serving api/index.py's `handler` class
with a real HTTP server on an ephemeral port, then hitting the same
paths vercel.json rewrites to (/api/index.py?route=...) plus the
plain /health and /command paths.
"""
import importlib.util, json, os, threading, urllib.request, urllib.error
from http.server import HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
fails = 0
def check(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails += 1

# bundled intents copy must stay identical to the source of truth
with open(os.path.join(HERE, "intents.py"), "rb") as f: root = f.read()
with open(os.path.join(HERE, "api", "intents.py"), "rb") as f: bundled = f.read()
check("api/intents.py identical to intents.py", root == bundled)

# vercel.json routes both paths to the function
with open(os.path.join(HERE, "vercel.json")) as f: cfg = json.load(f)
rewrites = {r["source"]: r["destination"] for r in cfg.get("rewrites", [])}
check("vercel.json /health rewrite",
      rewrites.get("/health") == "/api/index.py?route=health")
check("vercel.json /command rewrite",
      rewrites.get("/command") == "/api/index.py?route=command")

# load the handler the way Vercel does: api/index.py, class `handler`
spec = importlib.util.spec_from_file_location(
    "vercel_index", os.path.join(HERE, "api", "index.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check("handler class exists", hasattr(mod, "handler"))
check("route from query", mod._route("/api/index.py?route=health") == "health")
check("route from path", mod._route("/command") == "command")
check("route unknown", mod._route("/nope") is None)

os.environ["HEYNEO_CLOUD_TOKEN"] = "test-token-not-real"
srv = HTTPServer(("127.0.0.1", 0), mod.handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

def req(path, data=None, token=None, raw=None, method=None):
    body = raw if raw is not None else (
        json.dumps(data).encode() if data is not None else None)
    r = urllib.request.Request(
        f"http://127.0.0.1:{port}" + path, data=body, method=method,
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=3) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

try:
    code, body = req("/health")
    check("GET /health 200", code == 200 and body["ok"] is True)
    code, body = req("/api/index.py?route=health")
    check("GET rewrite health 200", code == 200 and body.get("host") == "vercel")
    code, _ = req("/command", {"text": "next"})
    check("POST /command no token 401", code == 401)
    code, _ = req("/api/index.py?route=command", {"text": "next"}, token="wrong")
    check("POST rewrite wrong token 401", code == 401)
    code, body = req("/command", {"text": "next"}, token="test-token-not-real")
    check("good token intent", code == 200 and body["action"] == "next")
    code, body = req("/api/index.py?route=command",
                     {"text": "open brave"}, token="test-token-not-real")
    check("rewrite good token intent",
          code == 200 and body["action"] == "open_app:brave")
    code, body = req("/command", {"text": "shut down"},
                     token="test-token-not-real")
    check("destructive needs confirm",
          code == 200 and body["needs_confirm"] is True)
    code, _ = req("/command", raw=b"not json", token="test-token-not-real")
    check("bad json 400", code == 400)
    code, _ = req("/command", raw=b"x" * 5000, token="test-token-not-real")
    check("oversize body 400", code == 400)
    code, _ = req("/nope")
    check("unknown path 404", code == 404)
    code, _ = req("/command")  # GET on command
    check("GET /command 405", code == 405)
    code, _ = req("/health", {"text": "next"}, token="test-token-not-real")
    check("POST /health 405", code == 405)
    # no token configured -> command disabled, secure by default
    del os.environ["HEYNEO_CLOUD_TOKEN"]
    code, _ = req("/command", {"text": "next"}, token="test-token-not-real")
    check("no env token 503", code == 503)
    code, body = req("/health")
    check("health still up without token", code == 200 and body["ok"] is True)
finally:
    srv.shutdown()
    os.environ.pop("HEYNEO_CLOUD_TOKEN", None)

print(f"\n{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}")
raise SystemExit(1 if fails else 0)
