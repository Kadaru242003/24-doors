"""500 invented years with no pattern, 500 with one planted habit. See TEST.md."""
import itertools, os, random, statistics as S, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vault"))
from vault import Vault
HAB, OUT = ["h1", "h2", "h3", "h4"], ["o1", "o2", "o3"]

def year(r, planted):
    rate = {h: r.uniform(.25, .6) for h in HAB}; mood = {k: 0 for k in HAB + OUT}
    wk = {k: r.gauss(0, .4) for k in HAB + OUT}; rows = []; cut = {h: S.NormalDist().inv_cdf(rate[h]) for h in HAB}
    plant = (r.choice(HAB), r.choice(OUT), r.choice(["more", "less"]), r.choice(["same day", "next day"])) if planted else None
    for d in range(364):
        row = {}
        for k in HAB + OUT:
            mood[k] = .4 * mood[k] + r.gauss(0, (1 - .16) ** .5); z = mood[k] + wk[k] * (d % 7 >= 5)
            row[k] = int(z < cut[k]) if k in HAB else z
        rows.append(row)
    if plant:
        h, o, way, t = plant; lag = t == "next day"
        for d in range(lag, 364): rows[d][o] += (1 if way == "more" else -1) * rows[d - lag][h]
    return rows, plant

def picks(op):
    """Rank every possible bet by its strength in the open weeks, as a z score."""
    out = []
    for h, o, t in itertools.product(HAB, OUT, ["same day", "next day"]):
        lag = t == "next day"; a, b = [], []
        for s in op["slices"]:
            m = S.mean(x[o] for x in s)
            for d in range(lag, 7): (a if s[d - lag][h] else b).append(s[d][o] - m)
        if len(a) > 1 and len(b) > 1:
            z = (S.mean(a) - S.mean(b)) / (S.variance(a) / len(a) + S.variance(b) / len(b)) ** .5
            out.append((abs(z), dict(habit=h, outcome=o, direction="more" if z > 0 else "less", timing=t)))
    return sorted(out, key=lambda x: -x[0])

def one(job):
    seed, planted = job; r = random.Random(f"{seed}-{planted}"); rows, plant = year(r, planted)
    with tempfile.TemporaryDirectory() as t:
        v = Vault.seal(t + "/v", rows, HAB, OUT, f"doors-{seed}-{planted}"); p = picks(v.open_slices())
        res = [v.bet(b) for _, b in p[:1 if planted else 5]]
    first = p[0][1]; right = plant == (first["habit"], first["outcome"], first["direction"], first["timing"])
    return planted, p[0][0] > 1.96, res[0]["survived"], right, any(x["survived"] for x in res)

if __name__ == "__main__":
    n, base = int(sys.argv[1]), sys.argv[2]
    with ProcessPoolExecutor(6) as ex: R = list(ex.map(one, [(f"{base}{i}", p) for i in range(n) for p in (False, True)], chunksize=10))
    a, b = [x for x in R if not x[0]], [x for x in R if x[0]]
    fs, rs = sum(x[2] for x in a), sum(x[2] and x[3] for x in b)
    print(f"no pattern: sounded sure {sum(x[1] for x in a)}/{n} | false bet survived {fs}/{n} | any of 5 bets survived {sum(x[4] for x in a)}/{n}")
    print(f"planted:    sounded sure {sum(x[1] for x in b)}/{n} | picked the right one {sum(x[3] for x in b)}/{n} | right one survived {rs}/{n}")
    if n == 500: print("pass mark 1:", "PASS" if fs <= 12 else "FAIL", "| pass mark 2:", "PASS" if rs >= 400 else "FAIL")
