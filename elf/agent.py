"""The elf. One run makes at most one bet: look at the open weeks, choose, lock, ask the vault, write it down.
  agent.py                  the model chooses; if it is not connected, no bet is made
  agent.py --plain-code     plain code chooses, and the page says so
  agent.py --first-belief   posts the belief of Pip, the invented person
  agent.py --belief FILE    posts the owner's own belief, and never prints how it went: that is for the page.
                            FILE is JSON: {"person": "...", "belief": "...", "bet": {...}}"""
import fcntl, hashlib, json, os, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "vault"), os.path.join(HERE, "..", "tests")]
import invent, model, years
from vault import DOORS, MAX_BETS

WAIT = "waiting for new weeks"
USED, TRIED = "used up", "already had its one try"       # the vault's own words
WEB = urllib.request.build_opener(urllib.request.ProxyHandler({}), model.NoRedirect)
# The first test of the idea, as it came out: tests/RESULT.txt.
TEST = dict(planted=500, planted_survived=372, planted_mark=400, none=500, false_survived=5, false_mark=12, any_of_5=16, sure_with_nothing=393)
START = dict(real=False, person="Pip", invented_note="Pip is invented. So is Pip's year.", headline=1, bets=[], bets_left=MAX_BETS,
             slots=dict(model="not connected", voice="not connected", box="not connected"), test=TEST)

class Trouble(Exception): pass
class Refused(Exception): pass

def now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def key(b): return b["habit"], b["outcome"], b["timing"]

# Wording only. A name that is not here still gets a plain sentence.
SAME = {"walk": "with a walk", "coffee after 3 PM": "with coffee after 3 PM", "saw friends": "with friends", "cooked dinner": "with a home-cooked dinner"}
NEXT = {"walk": "a walk", "coffee after 3 PM": "coffee after 3 PM", "saw friends": "seeing friends", "cooked dinner": "cooking dinner"}
DOES = {"pages read": ("I read more pages", "I read fewer pages"), "hours slept": ("I sleep more", "I sleep less"), "cups of tea": ("I drink more tea", "I drink less tea")}
def belief(b):
    h, o, less = b["habit"], b["outcome"], b["direction"] == "less"
    when = f"The day after {NEXT.get(h, h)}" if b["timing"] == "next day" else f"On a day {SAME.get(h, 'with ' + h)}"
    return f"{when}, {DOES.get(o, (f'my number for {o} is higher', f'my number for {o} is lower'))[less]}."

def save(path, data):
    with open(path + ".tmp", "w") as f: json.dump(data, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(path + ".tmp", path)

def load(path):
    try:
        with open(path) as f: return json.load(f)
    except FileNotFoundError: return None
    except ValueError: raise Trouble(f"{os.path.basename(path)} is damaged, so nothing was changed") from None

def vault(path, body=None):
    url = os.environ.get("VAULT_URL", "http://doors--vault.sprite.internal").rstrip("/") + path
    try:
        with WEB.open(urllib.request.Request(url, body and json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            with e: said = json.loads(e.read(2000))["refused"]
        except Exception: said = None
        if e.code == 403 and isinstance(said, str): raise Refused(said) from None
        raise Trouble(f"the vault answered {e.code}") from None
    except Exception as e: raise Trouble(f"no answer from the vault ({type(e).__name__})") from None

def ranked(op):
    """The frozen picker from tests/years.py, one habit and outcome at a time, so a flat column is skipped."""
    out = []
    for h in op["habits"]:
        for o in op["outcomes"]:
            years.HAB, years.OUT = [h], [o]
            try: out += years.picks(op)
            except (ZeroDivisionError, ValueError): pass
    return sorted(out, key=lambda x: -x[0])

def summary(op, ranks):
    rows = []
    for z, b in ranks:
        lag = b["timing"] == "next day"; a, c = [], []
        for s in op["slices"]:
            for d in range(lag, len(s)): (a if s[d - lag][b["habit"]] else c).append(s[d][b["outcome"]])
        rows.append(dict(habit=b["habit"], outcome=b["outcome"], timing=b["timing"], days_with=len(a), days_without=len(c),
                         diff=round(sum(a) / len(a) - sum(c) / len(c), 2), z=round(z if b["direction"] == "more" else -z, 2)))
    return rows

def check(r, bet):
    d = r.get("doors") if isinstance(r, dict) else None
    if not isinstance(d, list) or len(d) != DOORS or any(x not in ("YES", "NO", "BLANK") for x in d) or r.get("bet") != bet \
       or r.get("yes") != d.count("YES") or type(r.get("needed")) is not int or r.get("survived") is not (r["yes"] >= r["needed"]):
        raise Trouble("the vault's answer does not add up, so it was not written down")
    return r

class Run:
    def __init__(self):
        self.path = os.path.abspath(os.environ.get("STATE") or os.path.join(HERE, "state", "state.json")); self.dir = os.path.dirname(self.path)
        os.makedirs(self.dir, exist_ok=True); self.lock = open(self.path + ".lock", "w")
        try: fcntl.flock(self.lock, fcntl.LOCK_EX); self.start()
        except BaseException: self.lock.close(); raise
    def start(self):
        self.state = load(self.path) or json.loads(json.dumps(START)); self.op = vault("/open")
        if not all(isinstance(self.op.get(k), list) for k in ("habits", "outcomes", "slices")): raise Trouble("the vault's open weeks look wrong")
        # The open weeks come in a new order each time but stay the same weeks until new doors are sealed, so together they name the set.
        self.set = hashlib.sha256("".join(sorted(json.dumps(s, sort_keys=True) for s in self.op["slices"])).encode()).hexdigest()[:12]
        # tried.json lists every bet BEFORE it is sent, so a crash can neither hide one nor repeat one.
        self.tried = load(self.dir + "/tried.json")
        if self.tried is None: self.tried = [dict(set=self.set, bet=b["bet"], done=True) for b in self.state["bets"]]
        # Whose weeks these are is noted before the first bet is sent, so a crash cannot put Pip's name on a real person.
        own = next((t for t in self.tried if t.get("person")), None)
        if own: self.state.update(real=True, person=own["person"], invented_note=None, set=own["set"])
    def __enter__(self): return self
    def __exit__(self, *a): self.lock.close()
    def here(self): return [t for t in self.tried if t["set"] == self.set]
    def note(self): save(self.dir + "/tried.json", self.tried)
    def write(self, waiting=None):
        s = self.state; s["bets_left"] = 0 if waiting else max(0, MAX_BETS - len(self.here())); s.pop("waiting", None)
        if waiting: s["waiting"] = waiting
        if s["bets"]: save(self.path, s)      # with no bets there is nothing true to show yet

    def send(self, t):
        """Ask the vault, then write the bet down. `t` is already in tried.json."""
        try: r = check(vault("/bet", t["bet"]), t["bet"])
        except Refused as e:
            if TRIED in str(e): t["lost"] = True      # tested, but the answer never reached us: say so, invent nothing
            else: self.tried.remove(t)                # the vault did not take this bet
            self.note(); self.write(WAIT if USED in str(e) else None); raise
        bets = self.state["bets"]; n = max([b["id"] for b in bets], default=0) + 1
        entry = dict(id=n, by=t["by"], picker=t["picker"], belief=t.get("belief") or belief(t["bet"]), bet=t["bet"], locked_at=t["locked_at"], doors=r["doors"], yes=r["yes"],
                     no=r["doors"].count("NO"), blank=r["doors"].count("BLANK"), needed=r["needed"], survived=r["survived"], line=None, before=t.get("before"))
        if not bets or t["by"] == "person": self.state["headline"] = n
        bets.append(entry); self.write(); t["done"] = True; self.note(); return entry

    def finish(self):
        """A bet that was sent when the last run died. True if there was one."""
        for t in [t for t in self.tried if not t.get("done") and not t.get("lost")]:
            if any(b["bet"] == t["bet"] and b["locked_at"] == t["locked_at"] for b in self.state["bets"]): t["done"] = True; self.note(); continue
            if t["set"] != self.set: t["lost"] = True; self.note(); continue
            print("finishing the bet of an earlier run"); self.report(self.send(t)); return True
        return False

    def report(self, e):
        if self.state["real"]: return print(f"bet {e['id']} is locked and answered. Open the page to see it.")
        print(f"bet {e['id']}, {e['picker']}: {e['belief']} {e['yes']} of {DOORS}, {e['needed']} needed: {'PROVEN' if e['survived'] else 'NOT PROVEN'}")

    def go(self, how):
        slots = self.state["slots"]
        if not os.environ.get("HF_CONN"): slots["model"] = "not connected"
        if self.state["real"] and self.state.get("set") != self.set: return print("no bet: these weeks are not from the person on the page")
        if self.finish(): return
        if len(self.here()) >= MAX_BETS: self.write(WAIT); return print(WAIT)
        pips = self.op["habits"] == list(invent.HABITS) and self.op["outcomes"] == list(invent.OUTCOMES)
        if how == "model" and (self.state["real"] or not pips): return print("no bet: a real person's weeks are never shown to a model")
        taken = {key(t["bet"]) for t in self.here()}; by, use_model, before = "elf", how == "model", None
        if how.startswith("{"):
            if self.state["bets"] or self.here(): return print("this set already has its first bet, so nothing was sent")
            own = json.loads(how); by, picker, bet = "person", "person", own["bet"]; self.state.update(real=True, person=own["person"], invented_note=None, set=self.set)
        elif how == "person":
            by, picker, bet = "person", "person", dict(invent.PIP)
            if key(bet) in taken: return print("Pip's belief already had its one try")
        else:
            ranks = [x for x in ranked(self.op) if key(x[1]) not in taken]
            if not ranks: return print("no bet left that these weeks could answer")
            if how == "plain": picker, bet = "plain code", ranks[0][1]
            else:
                try: got = model.pick(self.dir, summary(self.op, ranks), self.op["habits"], self.op["outcomes"], taken); slots["model"] = "connected"
                except model.NotConnected as e: slots["model"] = "not connected"; self.write(); return print(f"no bet: model not connected ({e})")
                if not got: self.write(); return print("no bet: the model gave no valid bet, twice")
                bet, before = got; picker = "model: " + model.MODEL.split(":")[0]
                if before: print(f"the elf, before the doors: {before}")
        t = dict(set=self.set, bet=bet, by=by, picker=picker, locked_at=now(), before=before)
        if how.startswith("{"): t.update(belief=own["belief"], person=own["person"])
        self.tried.append(t); self.note()
        entry = self.send(t); self.report(entry)
        if use_model or (by == "person" and not self.state["real"] and os.environ.get("HF_CONN")):
            try: entry["line"] = model.verdict_line(self.dir, entry["belief"], entry)
            except model.NotConnected as e: print(f"no line: {e}")
            if entry["line"]: slots["model"] = "connected"; print(f"the elf, after: {entry['line']}"); self.write()

def main(args):
    if len(args) == 2 and args[0] == "--belief":
        with open(args[1]) as f: how = json.dumps(dict(json.load(f)))
    else: how = {(): "model", ("--plain-code",): "plain", ("--first-belief",): "person"}.get(tuple(args))
    if not how: sys.exit("usage: agent.py [--plain-code | --first-belief | --belief FILE]")
    try:
        with Run() as r: r.go(how)
    except Refused as e: print(WAIT if USED in str(e) else f"the vault refused: {e}")
    except Trouble as e: sys.exit(f"no bet written down: {e}")

if __name__ == "__main__": main(sys.argv[1:])
