"""Failure analysis on a labelled set:  python analyze.py stress2.jsonl [--show N]"""
import json, sys, collections
import evaluate as E
from agent import Agent

path = sys.argv[1] if len(sys.argv) > 1 else "stress2.jsonl"
show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 12
data = [json.loads(l) for l in open(path)]
res, _ = E.run(lambda t: Agent(t), data)
fam = collections.defaultdict(lambda: [0, 0, 0, 0])
fails = []
for r, q in zip(res, data):
    keys = q["tags"] or ["plain"]
    mism = {k: (r["filters_reported"].get(k), q["filters"].get(k)) for k in ("category", "colour", "size", "brand", "max_price")
            if str(r["filters_reported"].get(k)).lower() != str(q["filters"].get(k)).lower()}
    bad = (not r["correct"]) or r["wrong_commits"] or mism
    for k in keys + ["ALL"]:
        fam[k][0] += 1; fam[k][1] += (not r["correct"]); fam[k][2] += r["wrong_commits"] > 0; fam[k][3] += bool(mism)
    if bad:
        fails.append((q["text"], r["wrong_commits"], r["correct"], mism))
print(f"{'family':12s} {'n':>5s} {'wrongfinal':>10s} {'wrongcommit':>11s} {'filtermiss':>10s}")
for k, v in sorted(fam.items()):
    print(f"{k:12s} {v[0]:5d} {v[1]:10d} {v[2]:11d} {v[3]:10d}")
sc = E.summarise(res)
print("score %.1f  accuracy %.3f  wrong commits %d  searches/req %.2f" % (sc["score"], sc.get("accuracy", 0), sc["wrong_commits"], sc.get("searches_per_request", 0)))
for t, w, c, m in fails[:show]:
    print(" -", t, "| wrongcommits", w, "| final ok" if c else "| FINAL WRONG", "|", m)
