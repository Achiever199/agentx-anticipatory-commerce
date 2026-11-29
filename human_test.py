"""Held-out test.  Someone other than the parser's author writes requests for the sheet rows; we score them.

    python human_test.py make --n 30 --seed 1 > sheet_akash.tsv    # a different seed for each person
    python human_test.py make --n 30 --seed 11 --hard > hard_akash.tsv   # round 2: corrections and late changes in most rows
    (fill the last column of the sheet, one request per line, then save)
    python human_test.py score sheet_akash.tsv sheet_divit.tsv sheet_adhrav.tsv

Do not look at incparse.py or the dev file while writing.  The point is wording the parser has never seen.
"""
import csv, json, random, sys

from evaluate import run, summarise, BaselineAgent
from search import load_catalogue, search
from agent import Agent

HEADER = """# Write ONE natural request per row in the last column, as you would say it to a shop assistant.
# Mention every value in the row (category, colour, size if given, brand, budget). Use your own words, Hindi-English is welcome.
# You may add a correction ("no wait...") or a late extra ("oh and also...") but the FINAL meaning must match the row.
# Do not copy phrasing from the README or dev file. Do not edit the first six columns.
"""
HEADER_HARD = """# Write ONE natural request per row in the last column, as you would say it to a shop assistant.
# HARD ROUND: in at least 20 of the 30 rows, change your mind or add something while speaking. Mix the styles:
#   a wrong value first, then a fix ("black, no wait, grey"); a size or budget changed at the end; something added late ("oh and also...");
#   "not X, Y"; a typo or two; numbers as words, "2k" or "1,500/-"; Hindi-English. The FINAL meaning must match the row.
# Mention every value in the row. Do not edit the first six columns. Do not look at incparse.py or the dev file.
"""
COLS = ["id", "category", "colour", "size", "brand", "max_price", "your_request"]


def make(n, seed, hard=False):
    rnd = random.Random(seed)
    cat = load_catalogue()
    rows, seen = [], set()
    while len(rows) < n:
        p = rnd.choice(cat)
        caps = [x for x in (700, 800, 900, 1000, 1200, 1500, 1800, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 8000, 9000) if x >= p["price"]]
        if not caps or p["product_id"] in seen:
            continue
        f = {"category": p["category"], "colour": p["colour"], "brand": p["brand"], "max_price": rnd.choice(caps[:3])}
        if p["size"]:
            f["size"] = p["size"]
        if len(search("", f, k=2)) != 1:
            continue
        seen.add(p["product_id"])
        rows.append([f"h{seed}-{len(rows):03d}", f["category"], f["colour"], f.get("size", ""), f["brand"], f["max_price"], ""])
    sys.stdout.write(HEADER_HARD if hard else HEADER)
    w = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    w.writerow(COLS)
    w.writerows(rows)


def load(paths):
    reqs = []
    for path in paths:
        raw = [l for l in open(path, encoding="utf-8-sig")]
        start = next((i for i, l in enumerate(raw) if l.lstrip('"').startswith("id\t")), None)   # skip comment lines, even if a spreadsheet quoted them
        if start is None:
            print(f"warning: no header row found in {path}, skipped")
            continue
        for r in csv.DictReader(raw[start:], delimiter="\t"):
            text = (r.get("your_request") or "").strip()
            if not text:
                continue
            f = {"category": r["category"], "colour": r["colour"], "brand": r["brand"], "max_price": int(r["max_price"])}
            if r["size"]:
                f["size"] = r["size"]
            hits = search("", f, k=2)
            assert len(hits) == 1, f"row {r['id']} no longer matches exactly one product"
            reqs.append({"id": r["id"], "text": text, "words": text.split(), "filters": f, "target": hits[0]["product_id"],
                         "tags": ["human"], "earliest": len(text.split())})
    return reqs


def score(paths):
    reqs = load(paths)
    if not reqs:
        print("no filled rows found")
        return
    res, _ = run(Agent, reqs)
    base, _ = run(BaselineAgent, reqs)
    s, b = summarise(res), summarise(base)
    print(f"{len(reqs)} held-out requests (written by whoever filled the sheets)")
    print(f"agent:    score {s['score']:.1f}  accuracy {s.get('accuracy', 0):.3f}  wrong commits {s['wrong_commits']}")
    print(f"baseline: score {b['score']:.1f}  accuracy {b.get('accuracy', 0):.3f}")
    bad = 0
    for r, q in zip(res, reqs):
        mism = {k: (r["filters_reported"].get(k), q["filters"].get(k)) for k in ("category", "colour", "size", "brand", "max_price")
                if str(r["filters_reported"].get(k)).lower() != str(q["filters"].get(k) or None).lower()}
        if (not r["correct"]) or r["wrong_commits"] or mism:
            bad += 1
            print(" -", q["text"], "|", "wrong commit" if r["wrong_commits"] else "", "| final wrong" if not r["correct"] else "", "|", mism)
    print(f"{bad} requests need a look" if bad else "all requests read correctly, no wrong commits")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "make":
        n = int(a[a.index("--n") + 1]) if "--n" in a else 30
        seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
        make(n, seed, hard="--hard" in a)
    elif a and a[0] == "score":
        score(a[1:])
    else:
        print(__doc__)
