"""Reproduce the ablation table:  python ablate.py"""
import json
import agent as A
import evaluate as E

dev = [json.loads(l) for l in open("dev.jsonl")]
stress = [json.loads(l) for l in open("stress.jsonl")]
orig = A.parse

def patched(**off):
    def p(words):
        st = orig(words)
        for k in off:
            st[k] = False
        return st
    return p

rows = [("full system", {}),
        ("no correction-cue check", {"cue_open": 1}), ("no unfinished-phrase check", {"pending": 1})]
print(f"{'variant':38s} {'dev score':>9s} {'wrong':>6s} {'stress score':>13s} {'wrong':>6s}")
for name, off in rows:
    cells = []
    for data in (dev, stress):
        A.parse = patched(**off) if off else orig
        res, _ = E.run(lambda t: A.Agent(t), data)
        s = E.summarise(res)
        cells.append((f"{s['score']:.1f}", s["wrong_commits"]))
    A.parse = orig
    print(f"{name:38s} {cells[0][0]:>9s} {str(cells[0][1]):>6s} {cells[1][0]:>13s} {str(cells[1][1]):>6s}")
