"""The vault. Holds every record. Answers two questions only: GET /open and POST /bet."""
import fcntl, json, os, random, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import comb

DOORS, MAX_BETS, LUCK, WEEK = 24, 5, 0.0125, 7
FORM = {"habit", "outcome", "direction", "timing"}

def need(n=DOORS):
    """Fewest YES doors that luck gives at most 1.25% of the time. BLANK is not YES."""
    return next(k for k in range(n + 1) if sum(comb(n, i) for i in range(k, n + 1)) / 2**n <= LUCK)

def door(rows, days, bet):
    """One slice. Each day's outcome is judged by the habit that day, or the day before."""
    lag, a, b = bet["timing"] == "next day", [], []
    for d in days:
        if d - lag < 0: continue
        (a if rows[d - lag][bet["habit"]] else b).append(rows[d][bet["outcome"]])
    if not a or not b: return "BLANK"
    x, y = sum(a) * len(b), sum(b) * len(a)
    if x == y: return "BLANK"
    return "YES" if (x > y) == (bet["direction"] == "more") else "NO"

class Refused(Exception): pass

class Vault:
    def __init__(self, folder): self.dir = folder
    def _p(self, n): return os.path.join(self.dir, n)

    @classmethod
    def seal(cls, folder, rows, habits, outcomes, seed, length=WEEK, usable=None):
        """Cut records into equal slices from the latest day back, and seal 24 at random."""
        os.makedirs(folder, mode=0o700, exist_ok=True); v = cls(folder)
        if os.path.exists(v._p("vault.json")): raise Refused("already sealed")
        n = len(rows) // length
        s = [list(range(len(rows) - (i + 1) * length, len(rows) - i * length)) for i in range(n)]
        if usable is not None: s = [x for x in s if all(d in usable for d in x)]
        sealed = sorted(random.Random(seed).sample(range(len(s)), DOORS))
        v._write("vault.json", dict(rows=rows, habits=habits, outcomes=outcomes, slices=s, sealed=sealed))
        v._write("ledger.json", []); return v

    def _write(self, name, data):
        t = self._p(name + ".tmp")
        with open(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(data, f); f.flush(); os.fsync(f.fileno())
        os.replace(t, self._p(name))
    def _read(self, name):
        with open(self._p(name)) as f: return json.load(f)

    def open_slices(self):
        """The open slices only. Shuffled, and with no dates."""
        v = self._read("vault.json"); hide = set(v["sealed"])
        s = [[v["rows"][d] for d in x] for i, x in enumerate(v["slices"]) if i not in hide]
        random.Random(0).shuffle(s)
        return dict(habits=v["habits"], outcomes=v["outcomes"], slices=s)

    def bet(self, b):
        v = self._read("vault.json")
        if not isinstance(b, dict) or set(b) != FORM or not all(isinstance(x, str) for x in b.values()):
            raise Refused("a bet has exactly four parts: habit, outcome, direction, timing")
        if b["habit"] not in v["habits"] or b["outcome"] not in v["outcomes"]: raise Refused("unknown habit or outcome")
        if b["direction"] not in ("more", "less") or b["timing"] not in ("same day", "next day"):
            raise Refused("direction is more or less, timing is same day or next day")
        with open(self._p("lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX); led = self._read("ledger.json")
            # Turning the direction round is still a second look at the same doors.
            if any(all(e["bet"][k] == b[k] for k in ("habit", "outcome", "timing")) for e in led):
                raise Refused("this bet already had its one try")
            if len(led) >= MAX_BETS: raise Refused("these doors are used up: 5 bets were made")
            led.append(dict(bet=b)); self._write("ledger.json", led)      # locked before any door opens
            doors = [door(v["rows"], v["slices"][i], b) for i in v["sealed"]]
            random.shuffle(doors)                                         # a door never says which slice it is
            r = dict(bet=b, doors=doors, yes=doors.count("YES"), needed=need())
            r["survived"] = r["yes"] >= r["needed"]
            led[-1] = r; self._write("ledger.json", led); return r

def handler(vault):
    class H(BaseHTTPRequestHandler):
        server_version, sys_version = "vault", ""
        def say(self, code, obj):
            b = json.dumps(obj).encode(); self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
        def refuse(self): self.close_connection = True; self.say(403, dict(refused="the vault answers GET /open and POST /bet only"))
        def do_GET(self): self.say(200, vault.open_slices()) if self.path == "/open" else self.refuse()
        def do_POST(self):
            if self.path != "/bet": return self.refuse()
            try:
                n = int(self.headers.get("Content-Length", ""))
                if not 0 < n <= 1000: raise ValueError
                b = json.loads(self.rfile.read(n))
            except (ValueError, RecursionError): self.close_connection = True; return self.say(400, dict(refused="not a bet"))
            try: self.say(200, vault.bet(b))
            except Refused as e: self.say(403, dict(refused=str(e)))
        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = refuse
        def log_message(self, *a): pass
    H.timeout = 10
    return H

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(sys.argv[2])), handler(Vault(sys.argv[1]))).serve_forever()
