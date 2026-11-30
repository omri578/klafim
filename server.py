#!/usr/bin/env python3
"""
גביע האלופות של יהלי — local home server (Python 3 standard library only, runs on a Raspberry Pi).

  python3 server.py            -> http://<pi-address>:8080        (the game)
                                 http://<pi-address>:8080/parent.html (parent panel)

Data is kept in ./data/ :
  state.json   – the child's progress (coins, cards, answer log ...)
  parent.json  – parent PIN (hashed), gifts and real-life prize goals
"""
import hashlib, json, os, secrets, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
PORT = int(os.environ.get("PORT", sys.argv[1] if len(sys.argv) > 1 else 8080))
os.makedirs(DATA, exist_ok=True)
LOCK = threading.Lock()

def path(n): return os.path.join(DATA, n)
def load(n, default):
    try:
        with open(path(n), encoding="utf8") as f: return json.load(f)
    except (FileNotFoundError, ValueError): return default
def store(n, obj):
    tmp = path(n) + ".tmp"
    with open(tmp, "w", encoding="utf8") as f: json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path(n))   # atomic write: a power cut never leaves a half-written file
def hpin(pin, salt): return hashlib.sha256((salt + str(pin)).encode()).hexdigest()

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def end_headers(self):
        if self.path.startswith("/api/") or self.path.endswith((".html", "/")):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000: raise ValueError("too large")
        return json.loads(self.rfile.read(n) or b"{}")
    def parent_ok(self, P):
        pin = self.headers.get("X-Parent-Pin", "")
        return bool(P.get("pin")) and hpin(pin, P["salt"]) == P["pin"]

    def do_GET(self):
        if self.path == "/api/state":
            return self.json(load("state.json", {"rev": 0, "state": None}))
        if self.path == "/api/child":   # what the child's screen needs from the parent side
            P = load("parent.json", {})
            return self.json({"gifts": [g for g in P.get("gifts", []) if not g.get("claimed")],
                              "goals": [g for g in P.get("goals", []) if not g.get("done")]})
        if self.path == "/api/parent":
            P = load("parent.json", {})
            if not P.get("pin"): return self.json({"needPin": True})
            if not self.parent_ok(P): return self.json({"error": "pin"}, 403)
            return self.json({"gifts": P.get("gifts", []), "goals": P.get("goals", [])})
        if self.path == "/api/ping": return self.json({"ok": True})
        return super().do_GET()

    def do_PUT(self):
        if self.path != "/api/state": return self.json({"error": "not found"}, 404)
        b = self.body()
        with LOCK:
            cur = load("state.json", {"rev": 0, "state": None})
            new = {"rev": cur.get("rev", 0) + 1, "state": b.get("state"), "saved": time.time()}
            store("state.json", new)
        return self.json({"rev": new["rev"]})

    def do_POST(self):
        b = self.body()
        with LOCK:
            P = load("parent.json", {})
            if self.path == "/api/parent/pin":   # first-time setup, or change with the old PIN
                if P.get("pin") and not self.parent_ok(P): return self.json({"error": "pin"}, 403)
                pin = str(b.get("pin", ""))
                if not (pin.isdigit() and 4 <= len(pin) <= 8): return self.json({"error": "bad pin"}, 400)
                P["salt"] = secrets.token_hex(8); P["pin"] = hpin(pin, P["salt"]); store("parent.json", P)
                return self.json({"ok": True})
            if self.path.startswith("/api/parent/"):
                if not self.parent_ok(P): return self.json({"error": "pin"}, 403)
                act = self.path.rsplit("/", 1)[1]
                if act == "gift":
                    g = {k: b.get(k) for k in ("type", "amount", "card", "pack", "msg")}
                    g.update(id=secrets.token_hex(6), created=time.time(), claimed=False)
                    P.setdefault("gifts", []).append(g)
                elif act == "goal":
                    g = {k: b.get(k) for k in ("title", "metric", "target", "base", "emoji")}
                    g.update(id=secrets.token_hex(6), created=time.time(), done=False)
                    P.setdefault("goals", []).append(g)
                elif act == "goal-delete":
                    P["goals"] = [g for g in P.get("goals", []) if g["id"] != b.get("id")]
                elif act == "gift-delete":
                    P["gifts"] = [g for g in P.get("gifts", []) if g["id"] != b.get("id")]
                elif act == "reset":
                    store("state.json", {"rev": load("state.json", {}).get("rev", 0) + 1, "state": None, "reset": True})
                else: return self.json({"error": "unknown"}, 404)
                store("parent.json", P); return self.json({"ok": True})
            if self.path == "/api/gift/claim":
                for g in P.get("gifts", []):
                    if g["id"] == b.get("id") and not g["claimed"]: g["claimed"] = time.time()
                store("parent.json", P); return self.json({"ok": True})
            if self.path == "/api/goal/done":
                for g in P.get("goals", []):
                    if g["id"] == b.get("id") and not g["done"]: g["done"] = time.time()
                store("parent.json", P); return self.json({"ok": True})
        return self.json({"error": "not found"}, 404)

if __name__ == "__main__":
    print(f"גביע האלופות של יהלי — http://0.0.0.0:{PORT}  (parent panel: /parent.html)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
