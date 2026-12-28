"""The vault's two jobs. `read`: Box to a sealed set. `file`: the result page, to Box.
  VAULT_ROOT/set-1, set-2, ...   one folder per 24 doors, never changed by this file once sealed
  VAULT_ROOT/current             a link to the set in use; the vault service runs on this path
A draw that was fixed in advance: put its seed in a file on the vault and its path in VAULT_SEED_FILE.
It is used for the first set only. Without it the seed comes from `secrets`."""
import csv, fcntl, glob, io, json, os, random, re, secrets, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import box, invent, result_page
from serve import SafeVault as Vault
from vault import DOORS, WEEK

MIN_OPEN = 4          # the elf needs a few open weeks to look at
class Bad(Exception): pass

def root(): return os.environ.get("VAULT_ROOT", "/home/sprite/vault")

def parse(raw):
    """Strict. Errors name a line and a column number, never a value."""
    try: table = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error): raise Bad("the file is not a plain UTF-8 CSV") from None
    if not table: raise Bad("the CSV is empty")
    cols, *lines = table; names = {"habit": [], "outcome": []}; kinds = []; usable = set()
    if cols[0] != "day": raise Bad("column 1 must be day")
    for i, c in enumerate(cols[1:], 2):
        if c == "usable" and (c, c) not in kinds: kinds.append((c, c)); continue
        m = re.fullmatch(r"(habit|outcome):([A-Za-z0-9][A-Za-z0-9 ,.'()-]{0,39})", c)
        if not m or m[2] in names["habit"] + names["outcome"]: raise Bad(f"column {i} needs a new name like habit:walk or outcome:pages read")
        names[m[1]].append(m[2]); kinds.append((m[1], m[2]))
    if not names["habit"] or not names["outcome"]: raise Bad("the CSV needs at least one habit and one outcome")
    rows, last = [], None
    for n, line in enumerate(lines, 2):
        if len(line) != len(cols): raise Bad(f"line {n} has the wrong number of columns")
        if not re.fullmatch(r"[0-9]{1,9}", line[0]) or (last is not None and int(line[0]) != last + 1):
            raise Bad(f"line {n}: day must be a running number with no gaps")
        last = int(line[0]); row, use_day = {}, True          # the day itself is never kept
        for i, ((kind, name), x) in enumerate(zip(kinds, line[1:]), 2):
            if not re.fullmatch("[01]" if kind != "outcome" else r"-?[0-9]{1,9}(\.[0-9]{1,9})?", x):
                raise Bad(f"line {n}, column {i} is not a valid {kind}")
            if kind == "usable": use_day = x == "1"
            else: row[name] = int(x) if kind == "habit" else float(x)
        if use_day: usable.add(len(rows))
        rows.append(row)
    return rows, names["habit"], names["outcome"], usable

def cut(n, start, usable):
    """Whole weeks from day n back to day `start`, without the weeks that hold an unusable day."""
    s = [list(range(d - WEEK, d)) for d in range(n, start + WEEK - 1, -WEEK)]
    return [x for x in s if usable.issuperset(x)]

def fixed_seed():
    p = os.environ.get("VAULT_SEED_FILE")
    if not p: return None
    try:
        with open(p) as f: seed = f.read().strip()
    except (OSError, ValueError): seed = ""
    if not seed: raise Bad("VAULT_SEED_FILE is set but holds no seed, so nothing was sealed")
    return seed

def new_folder(seed=None):
    n = max([int(p.rsplit("-", 1)[1]) for p in glob.glob(root() + "/set-*") if p.rsplit("-", 1)[1].isdigit()], default=0) + 1
    p = f"{root()}/set-{n}"; os.mkdir(p, 0o700)
    seed = seed or secrets.token_hex(32)
    with open(os.open(p + "/seed", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: f.write(seed)
    return p, seed

def use(folder):
    t = root() + "/current.tmp"
    if os.path.lexists(t): os.remove(t)
    os.symlink(os.path.basename(folder), t); os.replace(t, root() + "/current")

def read():
    rows, habits, outcomes, usable = parse(box.download(box.ident("BOX_CSV"))); cur = root() + "/current"
    if not os.path.lexists(cur):
        weeks = len(cut(len(rows), 0, usable))
        if weeks < DOORS + MIN_OPEN: raise Bad(f"{weeks} whole weeks, {DOORS + MIN_OPEN} needed")
        p, seed = new_folder(fixed_seed()); Vault.seal(p, rows, habits, outcomes, seed, usable=usable); use(p)
        return f"sealed {DOORS} weeks of {weeks}"
    old = Vault(cur)._read("vault.json"); had = len(old["rows"])
    if habits != old["habits"] or outcomes != old["outcomes"] or rows[:had] != old["rows"]:
        raise Bad("the CSV no longer begins with the sealed records, so nothing was changed")
    new = cut(len(rows), had, usable)
    if len(new) < DOORS: return f"already sealed; {len(new)} new weeks, {DOORS} needed for new doors"
    past = {json.dumps(rows[d:d + 7], sort_keys=True) for d in range(had - 6)}
    if any(json.dumps([rows[d] for d in x], sort_keys=True) in past for x in new): raise Bad("the new weeks repeat old ones, so nothing was changed")
    # The new doors are drawn from new weeks only. The old open weeks stay open. The old sealed weeks
    # are in no set again, neither open nor sealed.
    shut = set(old["sealed"]); s = new + [x for i, x in enumerate(old["slices"]) if i not in shut]
    p, seed = new_folder(); v = Vault(p); v._write("ledger.json", [])
    v._write("vault.json", dict(rows=rows, habits=habits, outcomes=outcomes, slices=s,
                                sealed=sorted(random.Random(seed).sample(range(len(new)), DOORS))))
    use(p); return f"{len(new)} new weeks: sealed a new set of {DOORS}"

def is_pip(v): return v["habits"] == list(invent.HABITS) and v["outcomes"] == list(invent.OUTCOMES)

def history():
    """Every bet in every set, oldest first. The ledger has no clock, so the time comes from the file's
    own date, noted here once per run. A bet that was not the latest one in its run gets no time."""
    cur = os.path.realpath(root() + "/current")
    sets = sorted((p for p in glob.glob(root() + "/set-*") if os.path.exists(p + "/ledger.json")), key=lambda p: int(p.rsplit("-", 1)[1]))
    sets = [p for p in map(os.path.realpath, sets) if p != cur] + [cur]; out = []
    for p in sets:
        v = Vault(p); led = v._read("ledger.json")
        try: times = v._read("times.json")
        except FileNotFoundError: times = []
        if len(times) < len(led):
            times += [None] * (len(led) - len(times)); times[-1] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(os.path.getmtime(p + "/ledger.json")))
            v._write("times.json", times)
        out += [dict(e, locked=t) for e, t in zip(led, times)]
    return out

def file():
    if not os.path.exists(root() + "/current/ledger.json"): raise Bad("no sealed set yet")
    bets = history()
    if not any("doors" in b for b in bets): return "no finished bet yet, nothing to file"
    page = result_page.render(bets, is_pip(Vault(root() + "/current")._read("vault.json"))).encode()
    t = root() + "/result.html.tmp"
    with open(t, "wb") as f: f.write(page)
    os.replace(t, root() + "/result.html")     # kept here too, so a failed upload loses nothing
    box.upload(page); return f"filed the result page, {len(bets)} bets"

def pip_csv():
    """Pip's invented year as a CSV, for the owner to put in Box: the sealed one if there is one, else a new one.
    Records that are not Pip's never leave this way."""
    if os.path.lexists(root() + "/current"):
        v = Vault(root() + "/current")._read("vault.json")
        if not is_pip(v): sys.exit("pip-csv: the sealed records are not Pip's, so nothing was written")
        rows = v["rows"]
    else: rows = invent.year(random.Random(secrets.randbits(256)), invent.PIP, .8)
    w = csv.writer(sys.stdout, lineterminator="\n"); h, o = list(invent.HABITS), list(invent.OUTCOMES)
    w.writerow(["day", *("habit:" + x for x in h), *("outcome:" + x for x in o)])
    for d, r in enumerate(rows, 1): w.writerow([d, *(r[k] for k in h + o)])

def main(job):
    os.umask(0o077)
    if job == "pip-csv": return pip_csv()
    if job not in ("read", "file"): sys.exit("usage: nightly.py read | file | pip-csv")
    try:
        os.makedirs(root(), 0o700, exist_ok=True)
        with open(root() + "/nightly.lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX); print(f"{job}: {read() if job == 'read' else file()}")
    except (Bad, box.BoxError) as e: sys.exit(f"{job}: {e}")
    except Exception as e: sys.exit(f"{job}: stopped by {type(e).__name__}")     # never a value from the records

if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else "")
