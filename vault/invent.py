"""Invented people. Every number here is made up by code; nobody's records are used."""
import os, random, secrets, sys, tempfile
from statistics import NormalDist
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault import Vault

HABITS = {"walk": .45, "coffee after 3 PM": .35, "saw friends": .3, "cooked dinner": .4}
OUTCOMES = {"pages read": (18, 9), "hours slept": (7, 1.1), "cups of tea": (5, 2)}

def year(r, bet=None, strength=0):
    """364 days. If a bet is given, its habit really moves its outcome, by `strength` standard deviations."""
    keys = [*HABITS, *OUTCOMES]; mood = dict.fromkeys(keys, 0); wk = {k: r.gauss(0, .4) for k in keys}; z = []
    for d in range(364):
        for k in keys: mood[k] = .4 * mood[k] + r.gauss(0, .92)
        z.append({k: mood[k] + wk[k] * (d % 7 >= 5) for k in keys})
    hab = [{h: int(x[h] < NormalDist().inv_cdf(p)) for h, p in HABITS.items()} for x in z]
    if bet and strength:
        lag = bet["timing"] == "next day"; s = strength if bet["direction"] == "more" else -strength
        for d in range(lag, 364): z[d][bet["outcome"]] += s * hab[d - lag][bet["habit"]]
    return [{**h, **{o: round(max(0, m + sd * x[o]), 1) for o, (m, sd) in OUTCOMES.items()}} for h, x in zip(hab, z)]

# What a visitor may ask about an invented person: the button's words, the sentence about them, the bet.
def _c(text, belief, *b): return dict(text=text, belief=belief, bet=dict(zip(("habit", "outcome", "direction", "timing"), b)))
CHOICES = {
    "walk-pages": _c("More pages read on a day with a walk", "On a day with a walk, {} reads more pages.", "walk", "pages read", "more", "same day"),
    "walk-sleep": _c("More sleep on a day with a walk", "On a day with a walk, {} sleeps more.", "walk", "hours slept", "more", "same day"),
    "coffee-sleep": _c("Less sleep on a day with coffee after 3 PM", "On a day with coffee after 3 PM, {} sleeps less.", "coffee after 3 PM", "hours slept", "less", "same day"),
    "friends-tea": _c("More tea the day after seeing friends", "The day after seeing friends, {} drinks more tea.", "saw friends", "cups of tea", "more", "next day"),
    "friends-pages": _c("Fewer pages read on a day with friends", "On a day with friends, {} reads fewer pages.", "saw friends", "pages read", "less", "same day"),
    "dinner-tea": _c("Less tea the day after cooking dinner", "The day after cooking dinner, {} drinks less tea.", "cooked dinner", "cups of tea", "less", "next day"),
}
NAMES = "Tovi Bramble Nell Osk Wren Juno Fenn Marlo Tansy Ode Birdie Koll Linnet Quill Sorrel Dov Hazel Ember Rook Posy Tam Ivo Clover Bix Maren Alder Lumi Otto Fig Senna".split()

def now(choice):
    """A fresh person and year, judged once by the vault's own rule, then gone. A coin toss decides
    whether the habit is really there, and how strongly. Returns the count, never the year."""
    c = CHOICES[choice]; r = random.Random(secrets.randbits(256)); name = r.choice(NAMES)
    planted = r.random() < .5; strength = r.uniform(.4, 1.3) if planted else 0
    with tempfile.TemporaryDirectory() as t:
        v = Vault.seal(t + "/v", year(r, c["bet"], strength), list(HABITS), list(OUTCOMES), secrets.token_hex(32))
        x = v.bet(c["bet"])
    d = x["doors"]
    return dict(person=name, belief=c["belief"].format(name), bet=x["bet"], doors=d, yes=x["yes"], no=d.count("NO"),
                blank=d.count("BLANK"), needed=x["needed"], survived=x["survived"], planted=planted)

PIP = dict(habit="walk", outcome="pages read", direction="more", timing="same day")
if __name__ == "__main__":     # Pip, the invented person on the front page. The habit is planted.
    # Both seeds are drawn here, on the vault, and never shown. The code alone cannot rebuild Pip's sealed weeks.
    Vault.seal(sys.argv[1], year(random.Random(secrets.randbits(256)), PIP, .8), list(HABITS), list(OUTCOMES), secrets.token_hex(32))
