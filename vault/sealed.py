"""Holds one sealed week of the INVENTED person and would hand it to anyone who reached it.
Nobody has a grant for this service, so the platform turns callers away before this code runs.
Every caller that does reach it is written to disk before it is answered (the platform's own
service log can lose a line just after a wake, so it is not enough as evidence)."""
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
import invent
REACHED = os.environ.get("REACHED") or os.path.expanduser("~/sealed-reached.log")
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        with open(REACHED, "a") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " REACHED by a caller\n"); f.flush(); os.fsync(f.fileno())
        print("REACHED by a caller", flush=True)
        with open(sys.argv[1] + "/vault.json") as f: v = json.load(f)
        if v["habits"] != list(invent.HABITS) or v["outcomes"] != list(invent.OUTCOMES): return self.send_error(503)     # never a real person
        week = json.dumps(dict(sealed_week=[v["rows"][d] for d in v["slices"][v["sealed"][0]]])).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(week))); self.end_headers(); self.wfile.write(week)
    def log_message(self, *a): pass
HTTPServer(("0.0.0.0", int(sys.argv[2])), H).serve_forever()
