#!/usr/bin/env python3
"""Tests: python3 test_cloud.py  (no third parties)"""
import json, os, subprocess, sys, time, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from intents import parse

fails = 0
def check(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails += 1

# intent parsing
check("next", parse("next")["action"] == "next")
check("hey neo prefix", parse("Hey Neo, scroll!")["action"] == "scroll")
check("open brave", parse("open brave")["action"] == "open_app:brave")
check("open unknown app", parse("open whatsapp") == {
    "ok": True, "action": "open_app", "args": {"app": "whatsapp"},
    "needs_confirm": False, "say": "Opening whatsapp."})
check("bare open asks", parse("open")["say"] == "Which app?")
check("search arg", parse("search for cats")["args"] == {"query": "cats"})
check("goto arg", parse("go to facebook dot com")["args"] == {"site": "facebook dot com"})
check("tab two", parse("tab two")["args"] == {"number": 2})
check("open tab 3", parse("open tab 3")["args"] == {"number": 3})
check("private tab", parse("private")["action"] == "private_tab")
check("volume steps", parse("volume up up up")["args"] == {"steps": 3})
check("louder", parse("louder")["action"] == "volume_up")
check("message", parse("message")["action"] == "message")
check("flashlight on", parse("flashlight on")["action"] == "torch_on")
check("shutdown needs confirm",
      parse("shut down")["needs_confirm"] is True)
check("uninstall needs confirm + arg",
      parse("uninstall instagram")["needs_confirm"] is True
      and parse("uninstall instagram")["args"] == {"app": "instagram"})
check("confirm word", parse("confirm")["action"] == "confirm")
check("unknown", parse("sing me a song")["ok"] is False)
check("empty", parse("")["ok"] is False)
check("video speech no match", parse("and then he said next time")["ok"] is False)

# server: health public, command needs token, wrong token rejected
env = dict(os.environ, HEYNEO_CLOUD_TOKEN="test-token-not-real",
           HEYNEO_CLOUD_PORT="18765")
proc = subprocess.Popen([sys.executable, "server.py"], env=env,
                        cwd=os.path.dirname(os.path.abspath(__file__)),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def req(path, data=None, token=None):
    r = urllib.request.Request("http://127.0.0.1:18765" + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json",
                 **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=3) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
try:
    for _ in range(30):
        try:
            code, body = req("/health"); break
        except Exception:
            time.sleep(0.1)
    check("health 200", code == 200 and body["ok"] is True)
    code, _ = req("/command", {"text": "next"})
    check("no token 401", code == 401)
    code, _ = req("/command", {"text": "next"}, token="wrong")
    check("wrong token 401", code == 401)
    code, body = req("/command", {"text": "next"}, token="test-token-not-real")
    check("good token intent", code == 200 and body["action"] == "next")
finally:
    proc.terminate()

print(f"\n{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}")
sys.exit(1 if fails else 0)
