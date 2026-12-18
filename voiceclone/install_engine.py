"""Runs INSIDE the VoiceStudio container (loopback) to one-click install an engine."""
import json, os, sys, time, urllib.request, urllib.error

ENGINE = sys.argv[1] if len(sys.argv) > 1 else "voxcpm2"
KEY = os.environ["OMNIVOICE_API_KEY"]
BASE = "http://127.0.0.1:3900"
H = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}


def call(method, path):
    req = urllib.request.Request(BASE + path, data=b"{}" if method == "POST" else None, headers=H, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]


prefix = None
for p in ("/engines", "/api/engines", "/api/v1/engines"):
    code, body = call("POST", f"{p}/sidecar/{ENGINE}/install")
    print(p, code, body, flush=True)
    if code == 200:
        prefix = p
        break
if not prefix:
    sys.exit("install route not reachable")

t0 = time.time()
while time.time() - t0 < 3600:
    code, st = call("GET", f"{prefix}/sidecar/{ENGINE}/install/status")
    job = (st or {}).get("job") or st if isinstance(st, dict) else {}
    state = (job or {}).get("state") or (st.get("state") if isinstance(st, dict) else None)
    installed = isinstance(st, dict) and (st.get("installed") or st.get("state") == "installed")
    print(int(time.time() - t0), "s", state, "installed=", installed, flush=True)
    if installed or state == "succeeded":
        print("INSTALLED"); sys.exit(0)
    if state == "failed":
        print(json.dumps(st)[:3000]); sys.exit("install failed")
    time.sleep(20)
sys.exit("install timeout")
