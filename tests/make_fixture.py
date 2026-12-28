"""Writes the example state file from invented Pip's year. Development only: the real one comes from the Sprites."""
import json, os, random, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path[:0] = [R + "/vault", R + "/tests"]
from vault import Vault; import invent as I, years as Y
H = {"walk": "a walk", "coffee after 3 PM": "coffee after 3 PM", "saw friends": "friends", "cooked dinner": "a home-cooked dinner"}
O = {"pages read": ("I read {} pages", "more", "fewer"), "hours slept": ("I sleep {}", "more", "less"), "cups of tea": ("I drink {} tea", "more", "less")}
def say(b):
    f, more, less = O[b["outcome"]]
    return ("The day after " if b["timing"] == "next day" else "On a day with ") + H[b["habit"]] + ", " + f.format(more if b["direction"] == "more" else less) + "."
v = Vault.seal(tempfile.mkdtemp() + "/pip", I.year(random.Random("example"), I.PIP, .8), list(I.HABITS), list(I.OUTCOMES), "example-doors")
Y.HAB, Y.OUT = list(I.HABITS), list(I.OUTCOMES); key = lambda b: (b["habit"], b["outcome"], b["timing"])
todo = [("person", "person", I.PIP)] + [("elf", "plain code", b) for _, b in Y.picks(v.open_slices()) if key(b) != key(I.PIP)][:4]
bets = []
for i, (by, how, b) in enumerate(todo):
    r = v.bet(b); d = r["doors"]
    bets.append(dict(id=i + 1, by=by, picker=how, belief=say(b), bet=b, locked_at=f"2026-12-28T0{5 + i}:00:00Z", doors=d, yes=r["yes"], no=d.count("NO"), blank=d.count("BLANK"), needed=r["needed"], survived=r["survived"], line=None, before=None))
json.dump(dict(real=False, person="Pip", invented_note="Pip is invented. So is Pip's year.", headline=1, bets=bets, bets_left=0,
    slots=dict(model="not connected", voice="not connected", box="not connected"),
    test=dict(planted=500, planted_survived=372, planted_mark=400, none=500, false_survived=5, false_mark=12, any_of_5=16, sure_with_nothing=393)), open(R + "/tests/fixtures/state.json", "w"), indent=1)
for b in bets: print(b["by"], "|", b["belief"], "|", b["yes"], b["no"], b["blank"], b["survived"])
