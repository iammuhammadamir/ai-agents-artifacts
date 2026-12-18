"""Serve SITE with comments, stored in SITE/comments.json.

  python3 comments.py SITE                   serve on the first free port from 8765
  python3 comments.py SITE list [--all]      show open (or all) comments
  python3 comments.py SITE reply ID TEXT     reply as the agent
"""
import fcntl, json, os, sys, tempfile
from contextlib import contextmanager
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if len(sys.argv) < 2 or not Path(sys.argv[1]).is_dir(): sys.exit(__doc__)
ROOT = Path(sys.argv[1]).resolve()
FILE = ROOT / "comments.json"

def load():
    return json.loads(FILE.read_text()) if FILE.exists() else []

@contextmanager
def edit():
    """Lock, load, let the caller change the list, then replace the file in one step."""
    with open(FILE.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        items = load()
        yield items
        fd, tmp = tempfile.mkstemp(dir=FILE.parent)
        with os.fdopen(fd, "w") as f:
            json.dump(items, f, indent=2, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, FILE)

def message(by, text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty comment")
    return {"by": by, "at": datetime.now().isoformat(" ", "minutes"), "text": text.strip()}

def find(items, cid):
    return next(c for c in items if c["id"] == cid)

def apply(d):
    with edit() as items:
        act = d["action"]
        if act == "add":
            n = 1 + max((int(c["id"][1:]) for c in items), default=0)
            items.append({"id": f"c{n}", "status": "open", **{k: str(d[k]) for k in ("page", "section", "quote", "before")},
                          "thread": [message("user", d["text"])]})
        elif act == "reply":
            c = find(items, d["id"]); c["thread"].append(message("user", d["text"])); c["status"] = "open"
        elif act == "status" and d["status"] in ("open", "resolved"):
            find(items, d["id"])["status"] = d["status"]
        elif act == "delete":
            items.remove(find(items, d["id"]))
        else:
            raise ValueError("unknown action")
        return items

class Handler(SimpleHTTPRequestHandler):
    def local(self):  # only this machine (or a forwarded port), never another website's name
        ok = self.headers.get("Host", "").rsplit(":", 1)[0] in ("localhost", "127.0.0.1")
        if not ok: self.send_error(403)
        return ok
    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def do_GET(self):
        if not self.local(): return
        if self.path == "/api/comments": return self.reply(200, load())
        super().do_GET()
    def do_POST(self):
        if not self.local(): return
        # a JSON content type makes browsers block posts from other sites
        if self.path != "/api/comments" or self.headers.get("Content-Type") != "application/json":
            return self.reply(400, {"error": "bad request"})
        try:
            self.reply(200, apply(json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        except (KeyError, ValueError, TypeError, StopIteration) as e:
            self.reply(400, {"error": str(e) or "not found"})
    def log_message(self, *a): pass

if __name__ == "__main__":
    args = sys.argv[2:] or ["serve"]
    if args[0] == "list":
        for c in load():
            if c["status"] == "open" or "--all" in args:
                print(f'\n[{c["id"]}] {c["status"]} | {c["page"]} > {c["section"]}\n  "{c["quote"]}"')
                for m in c["thread"]: print(f'  {m["by"]} ({m["at"]}): {m["text"]}')
    elif args[0] == "reply" and len(args) == 3:
        with edit() as items: find(items, args[1])["thread"].append(message("agent", args[2]))
    elif args[0] == "serve":
        for port in range(8765, 8800):
            try: server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT))); break
            except OSError: continue
        else: sys.exit("no free port from 8765 to 8799")
        print(f"http://localhost:{port}", flush=True)
        server.serve_forever()
    else:
        sys.exit(__doc__)
