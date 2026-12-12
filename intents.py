"""Hey Neo cloud brain: text command -> intent/action JSON.

Phone stays ears/hands (mic + accessibility taps). Cloud only thinks:
it receives recognized text and returns what to do. No third parties,
Python standard library only. Command list mirrors the phone app's
WakeService.match() table (read 2026-12-11, v49).
"""
import re

NUMBERS = {"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,
           "seven":7,"eight":8,"nine":9,"ten":10}

# phrase -> (action, needs_confirm)
SIMPLE = [
    ("stop listening","stop",False),("list apps","apps",False),
    ("show apps","apps",False),("open apps","apps",False),("apps","apps",False),
    ("open tinder","open_app:tinder",False),("tinder","open_app:tinder",False),
    ("open brave","open_app:brave",False),("brave","open_app:brave",False),
    ("open youtube","open_app:youtube",False),("you tube","open_app:youtube",False),
    ("youtube","open_app:youtube",False),
    ("open duckduckgo","open_app:duckduckgo",False),
    ("open duck duck go","open_app:duckduckgo",False),
    ("duck duck go","open_app:duckduckgo",False),
    ("open duck go","open_app:duckduckgo",False),("duck go","open_app:duckduckgo",False),
    ("open duck browser","open_app:duckduckgo",False),
    ("duck browser","open_app:duckduckgo",False),("duckduckgo","open_app:duckduckgo",False),
    ("open yandex browser","open_app:yandex",False),
    ("yandex browser","open_app:yandex",False),
    ("open yandex","open_app:yandex",False),("yandex","open_app:yandex",False),
    ("open firefox","open_app:firefox",False),("firefox","open_app:firefox",False),
    ("open chrome","open_app:chrome",False),("chrome","open_app:chrome",False),
    ("open browser","open_app:browser",False),("browser","open_app:browser",False),
    ("next","next",False),("scroll","scroll",False),("back","back",False),
    ("up","back",False),("like","like",False),("pause","pause",False),
    ("play","play",False),("home","home",False),("stop","stop",False),
    ("message","message",False),("ask","message",False),("talk","message",False),
    ("flashlight on","torch_on",False),("torch on","torch_on",False),
    ("light on","torch_on",False),("flashlight off","torch_off",False),
    ("torch off","torch_off",False),("light off","torch_off",False),
    ("flashlight","torch_toggle",False),("torch","torch_toggle",False),
    ("airplane mode","airplane",True),("airplane","airplane",True),
    ("shut down","shutdown",True),("shutdown","shutdown",True),
    ("restart","restart",True),("reboot","restart",True),("power","power",True),
    ("test mode","test_mode",False),
    ("open new tab","new_tab",False),("new tab","new_tab",False),
    ("close tab","close_tab",False),
    ("open incognito","private_tab",False),("new incognito tab","private_tab",False),
    ("incognito","private_tab",False),("open private tab","private_tab",False),
    ("new private tab","private_tab",False),("private tab","private_tab",False),
    ("private mode","private_tab",False),("open private","private_tab",False),
    ("private","private_tab",False),
    ("louder","volume_up",False),("quieter","volume_down",False),
]

CONFIRM_WORDS = {"confirm":True,"yes":True,"cancel":False,"no":False}

def normalize(text):
    s = re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower())
    s = re.sub(r"\s+", " ", s).strip()
    for prefix in ("hey neo ","please "):
        if s.startswith(prefix):
            s = s[len(prefix):].strip()
    return s

def _result(action, confirm=False, args=None, say=None):
    return {"ok": True, "action": action, "args": args or {},
            "needs_confirm": confirm, "say": say or action.replace("_", " ")}

def parse(text):
    """Return intent dict. Unknown -> ok False, action 'unknown'."""
    s = normalize(text)
    if not s:
        return {"ok": False, "action": "unknown", "args": {},
                "needs_confirm": False, "say": "I heard nothing."}
    if s in CONFIRM_WORDS:
        return _result("confirm" if CONFIRM_WORDS[s] else "cancel",
                       say="Confirmed." if CONFIRM_WORDS[s] else "Cancelled.")
    # tab by number: "tab two", "open tab 3", "go to tab ten"
    m = re.fullmatch(r"(?:open |go to )?tab (\w+)", s)
    if m:
        n = NUMBERS.get(m.group(1))
        if n is None and m.group(1).isdigit():
            n = int(m.group(1))
        if n and 1 <= n <= 10:
            return _result("tab", args={"number": n}, say=f"Tab {n}.")
    # volume with steps: "volume up up up", "volume down two"
    m = re.fullmatch(r"volume (up|down)((?: (?:up|down|\w+))*)", s)
    if m:
        steps = 1
        rest = m.group(2).strip().split() if m.group(2).strip() else []
        for w in rest:
            if w == m.group(1):
                steps += 1
            elif w in NUMBERS:
                steps = NUMBERS[w]
        steps = min(steps, 10)
        return _result("volume_up" if m.group(1) == "up" else "volume_down",
                       args={"steps": steps},
                       say=f"Volume {m.group(1)} {steps}.")
    # with argument
    for phrase, action in (("search for","search"),("search","search"),
                           ("go to","goto"),("uninstall","uninstall"),
                           ("open","open_app")):
        if s == phrase:
            if action in ("search","goto"):
                return _result(action, args={"query": ""},
                               say="Say the " + ("site." if action=="goto" else "search."))
            if action == "open_app":
                return _result("open_app", args={"app": ""}, say="Which app?")
            if action == "uninstall":
                return _result("uninstall", confirm=True, args={"app": ""},
                               say="Which app?")
        if s.startswith(phrase + " "):
            arg = s[len(phrase)+1:].strip()
            # known apps already covered by SIMPLE below; check them first
            for p, a, c in SIMPLE:
                if s == p:
                    return _result(a, confirm=c)
            if action == "search":
                return _result("search", args={"query": arg}, say=f"Searching {arg}.")
            if action == "goto":
                return _result("goto", args={"site": arg}, say=f"Going to {arg}.")
            if action == "uninstall":
                return _result("uninstall", confirm=True, args={"app": arg},
                               say=f"Uninstall {arg}? Say confirm.")
            if action == "open_app":
                return _result("open_app", args={"app": arg}, say=f"Opening {arg}.")
    for phrase, action, confirm in SIMPLE:
        if s == phrase:
            say = (f"{action}? Say confirm." if confirm else None)
            return _result(action, confirm=confirm, say=say)
    return {"ok": False, "action": "unknown", "args": {},
            "needs_confirm": False, "say": "I do not know that command yet."}
