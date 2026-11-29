"""Offline step: learn how risky a commit is as a function of `since` (words since the last slot word).

For every prefix of every request in a labelled file (default dev.jsonl) where the reading is
stable and the categorical slots already match exactly one catalogue row, we ask whether that row is
the final target.  hazard[b] = P(wrong | since bucket b), Laplace-smoothed.  Writes hazard.json.
This runs offline; the agent never reads dev.jsonl at run time.

    python train_hazard.py [labelled.jsonl ...]
"""
import json, sys
from incparse import parse
from search import search
import agent as A

def main(paths):
    wrong, total = [0] * 4, [0] * 4
    for path in paths:
        for line in open(path):
            r = json.loads(line)
            for t in range(1, len(r["words"]) + 1):
                st = parse(r["words"][:t])
                if st["pending"] or st["cue_open"] or A.pin_count(st["slots"]) != 1:
                    continue
                f = {k: v for k, v in st["slots"].items() if v is not None and k != "max_price"}
                hits = search("", f, k=2)
                if len(hits) != 1:
                    continue
                b = min(st["since"], 3)
                total[b] += 1
                wrong[b] += hits[0]["product_id"] != r["target"]
    h = {str(b): round((wrong[b] + 1) / (total[b] + 2), 4) for b in range(4)}
    json.dump(h, open("hazard.json", "w"))
    print("n per bucket", total, "wrong", wrong, "->", h)

if __name__ == "__main__":
    main(sys.argv[1:] or ["dev.jsonl"])
