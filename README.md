# Hey Neo Cloud Brain (prototype)

Phone app = ears and hands (microphone, wake word, accessibility taps).
Cloud = brain (understands the command text, returns what to do).
The phone app is NOT changed yet. Nothing is published.

## How it works

```
Phone hears "Hey Neo ... next"
  -> sends text  POST /command  {"text": "next"}   Authorization: Bearer <token>
  <- cloud replies {"ok": true, "action": "next", "args": {},
                    "needs_confirm": false, "say": "next"}
  -> phone does the swipe itself
```

Destructive actions (shutdown, restart, uninstall, airplane, power) come
back with `"needs_confirm": true`. The phone must ask and hear "confirm"
before doing them. The cloud never touches the phone directly.

## Run it (local test)

```sh
cd ~/workspace/hey-neo-cloud
HEYNEO_CLOUD_TOKEN=choose-a-long-random-secret python3 server.py
# health:  curl http://127.0.0.1:8765/health
# command: curl -X POST http://127.0.0.1:8765/command \
#   -H "Authorization: Bearer choose-a-long-random-secret" \
#   -H "Content-Type: application/json" -d '{"text":"open brave"}'
python3 test_cloud.py
```

No token set = `/command` disabled (503). Secure by default.
Python 3 standard library only. No third parties, nothing to install.

## Security

- Token only from environment variable `HEYNEO_CLOUD_TOKEN`. Never put it
  in code, git, or chat. Phone stores it in app-private storage.
- Constant-time compare, 4 KB body limit, 60 requests/minute/IP limit.
- Logs do not record command text.

## Deploy on Vercel (free Hobby)

Serverless version: `api/index.py` (Python function, class `handler`),
`vercel.json` rewrites `/health` and `/command` to it. No build step,
nothing to install (stdlib only). Steps:

1. Import this repo/folder as a Vercel project (Hobby plan, free).
   Framework preset: Other. No build/output settings needed.
2. Project -> Settings -> Environment Variables: add
   `HEYNEO_CLOUD_TOKEN` = a long random secret (Production).
   Never put the real value in git or chat.
3. Deploy. Vercel gives an `https://<project>.vercel.app` address.
   Test: `curl https://<project>.vercel.app/health`, then POST
   `/command` with the Bearer token as above.
4. Phone must use the `https://` address.

Notes: serverless instances are ephemeral — the in-memory rate limit
resets on cold start (best-effort brake only). First request after
idle may be slower (cold start), but there is no 15-minute sleep like
Render free. `api/intents.py` is a byte-for-byte copy of `intents.py`
so the function bundle is self-contained; `python3 test_vercel.py`
checks the copies match and simulates the handler locally.

## Deploy on Render (free)

Prepared for Render free web service: `render.yaml` is in this folder,
server binds `0.0.0.0:$PORT`, start command is `python3 server.py`,
build command is `true` (nothing to install), health check `/health`.
Render provides the public HTTPS address. Free plan sleeps after about
15 minutes idle; the first request after that waits about a minute
while it wakes. Set `HEYNEO_CLOUD_TOKEN` in the Render dashboard only
(`sync: false` in render.yaml — never in git).

## Limits — read before going further

1. **Token only over HTTPS.** Locally this is plain HTTP; on Render,
   Render's HTTPS address is what the phone must use. Never send the
   token over plain HTTP on the internet.
2. **Offline:** if internet is down, cloud brain is down. Keep the
   phone's local commands as fallback; cloud adds understanding, it
   should not replace local next/scroll/stop.
3. **This brain is rules, not AI yet.** It mirrors the app's current
   command list (v49) plus arguments (search X, go to X, open <app>,
   tab N, volume steps). Smarter understanding can be added behind the
   same `/command` shape later without changing the phone again.
4. **Data cost:** each command is a tiny JSON request, but it still
   needs data on every use. Local commands cost nothing.
5. Not connected to Muse/Neo chat. That would be a separate step.

## Files

- `intents.py` — text -> intent/action JSON (the brain)
- `server.py` — HTTP server, token auth, `/health`, `/command`
- `api/index.py` — Vercel serverless handler (same endpoints/auth)
- `api/intents.py` — bundled copy of `intents.py` (keep identical)
- `vercel.json` — Vercel rewrites `/health`, `/command` -> function
- `test_cloud.py` — local server checks, run before any change ships
- `test_vercel.py` — Vercel handler simulation checks
- `render.yaml` — Render free deploy blueprint
- `.env.example` — variable names only, no real secrets
