"""Offline step: build pin_stats.json from catalogue.csv.

pin_stats.json holds, for every combination of the four categorical slots (category, colour,
size, brand; '*' = unspecified), how many catalogue rows share it (capped at 3).  It contains no
product ids and no prices.  At run time the agent uses it ONLY to decide when a search is worth
spending; every product the agent shows comes from a counted search.

    python build_stats.py
"""
import itertools, json
from search import load_catalogue

CAP = 3

def key(cat, col, size, brand):
    return "|".join(x if x else "*" for x in (cat, col, size, brand))

def main():
    counts = {}
    for p in load_catalogue():
        vals = (p["category"], p["colour"].lower(), p["size"].lower(), p["brand"].lower())
        for mask in itertools.product((0, 1), repeat=4):
            k = key(*[v if m else None for v, m in zip(vals, mask)])
            counts[k] = min(CAP, counts.get(k, 0) + 1)
    json.dump({"cap": CAP, "counts": counts}, open("pin_stats.json", "w"), separators=(",", ":"))
    print(len(counts), "combinations written to pin_stats.json")

if __name__ == "__main__":
    main()
