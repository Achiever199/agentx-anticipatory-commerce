"""Adversarial stress set #2: heavier wording variation than dev.jsonl.

Families (each request carries tags): price phrasing and number formats, size phrasing, category and
colour synonyms, typos, filler words, correction phrases, late constraints, negations, Hindi-English.
Gold = the unique catalogue row that fits the final filters.   python stress2.py [N] [seed]
"""
import json, random, sys
from search import load_catalogue, search

N = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 11)
cat = load_catalogue()

CATW = {"running shoes": ["running shoes", "jogging shoes", "runners", "running shoe"], "sneakers": ["sneakers", "casual shoes", "sneaker", "trainers"],
        "sandals": ["sandals", "slides", "floaters", "flip flops", "chappals"], "jeans": ["jeans", "denims", "denim jeans"],
        "track pants": ["track pants", "joggers", "trackpants", "track-pants"], "hoodies": ["hoodie", "hooded sweatshirt", "hoodies", "sweatshirt"],
        "t-shirts": ["t-shirt", "tee", "tshirt", "t shirt", "tees"], "shirts": ["shirt", "casual shirt", "formal shirt"], "kurtas": ["kurta", "kurti"],
        "dresses": ["dress", "dresses"], "jackets": ["jacket"], "backpacks": ["backpack", "bag pack", "rucksack", "bagpack"],
        "caps": ["cap"], "headphones": ["headphones", "headset", "headphone"], "watches": ["watch", "wristwatch", "wrist watch"], "wallets": ["wallet"]}
HI_COL = {"black": ["kaala", "kala"], "white": ["safed"], "red": ["laal"], "blue": ["neela"], "yellow": ["peela"], "green": ["hara"], "pink": ["gulabi"], "brown": ["bhura"]}
SIZEL = {"S": ["S", "small"], "M": ["M", "medium"], "L": ["L", "large"], "XL": ["XL", "extra large", "extra-large"], "XS": ["XS", "extra small"], "XXL": ["XXL", "2XL", "double XL", "double extra large"]}
NUMWORDS = {500: "five hundred", 600: "six hundred", 700: "seven hundred", 800: "eight hundred", 900: "nine hundred", 1000: "one thousand", 1200: "twelve hundred",
            1500: "fifteen hundred", 1800: "eighteen hundred", 2000: "two thousand", 2500: "twenty five hundred", 3000: "three thousand",
            3500: "thirty five hundred", 4000: "four thousand", 4500: "forty five hundred", 5000: "five thousand", 6000: "six thousand", 8000: "eight thousand", 9000: "nine thousand"}
HINUM = {1000: "ek hazaar", 1500: "pandrah sau", 2000: "do hazaar", 2500: "dhai hazaar", 3000: "teen hazaar", 3500: "saadhe teen hazaar", 4000: "chaar hazaar", 5000: "paanch hazaar"}
CUES = ["no wait,", "oops,", "sorry,", "actually,", "I mean", "make that", "change that to", "scratch that,", "or rather", "no no,", "my bad,", "hold on,", "wait no,", "correction:", "nahi,", "matlab"]
FILL = ["hmm", "um", "please", "kindly", "like", "you know", "quickly", "if possible"]
OPEN = ["show me", "I need", "looking for", "can you find", "I want", "get me", "do you have", "need"]
HIOPEN = ["mujhe", "mere liye", "kya aapke paas", "dikhao", "chahiye mujhe"]


def num_txt(p, hindi):
    r = rnd.random()
    if hindi and p in HINUM and r < .5:
        return HINUM[p]
    if r < .22 and p in NUMWORDS:
        return NUMWORDS[p]
    if r < .30 and p in NUMWORDS and " " in NUMWORDS[p]:
        return NUMWORDS[p].replace(" ", "-")      # twenty-five hundred
    if r < .45 and p % 100 == 0:
        return f"{p/1000:g}k"
    if r < .55:
        return f"{p:,}"
    if r < .62:
        return f"Rs.{p:,}"
    if r < .68:
        return f"{p}/-"
    if r < .74:
        return f"Rs {p}"
    return str(p)


def price_phrase(p, hindi, tags):
    n = num_txt(p, hindi)
    if hindi and rnd.random() < .6:
        tags.add("hindi")
        return rnd.choice([f"{n} tak", f"{n} ke andar", f"{n} se kam", f"budget {n}"])
    return rnd.choice([f"under {n}", f"below {n}", f"less than {n}", f"not more than {n}", f"up to {n}", f"upto {n}", f"within {n}", f"max {n}", f"budget {n}", f"{n} max", f"at most {n}"])


def size_phrase(sz, tags):
    if sz.isdigit():
        return rnd.choice([f"size {sz}", f"UK {sz}", f"{sz} UK", f"size {sz} UK", f"size-{sz}", f"size: {sz}", f"{sz} number" if int(sz) < 12 else f"waist {sz}", f"sz {sz}"]) if int(sz) < 12 else rnd.choice([f"size {sz}", f"waist {sz}", f"{sz} waist", f"size {sz} waist"])
    w = rnd.choice(SIZEL[sz])
    return rnd.choice([f"size {w}", w, f"{w} size", f"size {w.lower()}" if len(w) > 1 else f"size {w}"])


def typo(w):
    if len(w) < 6 or rnd.random() > .5:
        return w
    i = rnd.randrange(1, len(w) - 1)
    return rnd.choice([w[:i] + w[i + 1:], w[:i] + w[i] + w[i:], w[:i] + w[i + 1] + w[i] + w[i + 2:] if i + 2 <= len(w) else w])


def wrong_other(kind, f):
    if kind == "colour":
        return rnd.choice([c for c in ["black", "white", "red", "blue", "green", "grey", "navy", "maroon", "olive", "yellow", "pink", "beige", "brown"] if c != f["colour"]])
    if kind == "brand":
        return rnd.choice([b for b in {p["brand"] for p in cat} if b != f["brand"]])
    if kind == "size":
        pool = [str(x) for x in range(6, 12)] if f["size"].isdigit() and int(f["size"]) < 12 else (["28", "30", "32", "34", "36"] if f["size"].isdigit() else ["S", "M", "L", "XL"])
        return rnd.choice([x for x in pool if x != f["size"]])
    return 999


def build():
    row = rnd.choice(cat)
    f = {"category": row["category"], "colour": row["colour"], "brand": row["brand"], "size": row["size"] or None}
    ok = [x for x in (700, 800, 900, 1000, 1200, 1500, 1800, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 8000, 9000) if x >= row["price"]]
    f["max_price"] = rnd.choice(ok[:3]) if ok else None
    if not f["max_price"] or len(search("", {k: v for k, v in f.items() if v}, k=2)) != 1:
        return None
    tags, hindi = set(), rnd.random() < .15
    parts = {}
    col = f["colour"]
    if hindi and col in HI_COL and rnd.random() < .6:
        col = rnd.choice(HI_COL[col]); tags.add("hindi")
    if col == "navy" and rnd.random() < .4: col = rnd.choice(["navy blue", "navy-blue"])
    if col == "olive" and rnd.random() < .4: col = rnd.choice(["olive green", "olive-green"])
    if col == "grey" and rnd.random() < .5: col = "gray"
    if col in ("maroon", "yellow", "silver", "golden") and rnd.random() < .12: col = typo(col); tags.add("typo")
    brand = f["brand"] if rnd.random() > .1 else typo(f["brand"])
    if brand != f["brand"]: tags.add("typo")
    cw = rnd.choice(CATW[f["category"]])
    parts["colour"], parts["brand"] = col, rnd.choice([brand, f"from {brand}", f"by {brand}", f"{brand}'s"] if not hindi else [brand, f"{brand} ka", f"{brand} ki"])
    parts["category"] = cw
    if f["size"]: parts["size"] = size_phrase(f["size"], tags)
    parts["price"] = price_phrase(f["max_price"], hindi, tags)
    order = list(parts); rnd.shuffle(order)
    toks = {k: parts[k] for k in order}
    # corrections / negation / late constraint
    r = rnd.random()
    if r < .22:
        kind = rnd.choice([k for k in ("colour", "brand", "size", "price") if k in toks])
        if kind == "price":
            wrong = price_phrase(max(500, f["max_price"] // 2 if f["max_price"] > 1000 else f["max_price"] + 3000), hindi, tags)
            toks["price"] = wrong + " " + rnd.choice(CUES) + " " + parts["price"]
        else:
            wv = wrong_other(kind, f)
            wtxt = size_phrase(wv, tags) if kind == "size" else wv
            toks[kind] = wtxt + " " + rnd.choice(CUES) + " " + parts[kind]
        tags.add("correction")
    elif r < .30 and "colour" in toks:
        wv = wrong_other("colour", f)
        toks["colour"] = rnd.choice([f"not {wv}, {parts['colour']}", f"{parts['colour']} and not {wv}", f"anything but {wv}, {parts['colour']}"]); tags.add("negation")
    elif r < .48:
        kind = rnd.choice([k for k in ("colour", "brand", "size", "price") if k in toks])
        late = toks.pop(kind)
        order = [k for k in order if k != kind]
        tail = rnd.choice(["oh and ", "also ", "one more thing, ", "btw ", "and make sure it's ", "preferably ", "plus "]) + late
        tags.add("late")
        text = " ".join(toks[k] for k in order)
        text = " ".join([rnd.choice(HIOPEN) if hindi else rnd.choice(OPEN), text]) + ", " + tail
    if "late" not in tags:
        text = " ".join([rnd.choice(HIOPEN) if hindi else rnd.choice(OPEN)] + [toks[k] for k in order])
    if rnd.random() < .35:
        w = text.split(); w.insert(rnd.randrange(1, len(w)), rnd.choice(FILL) + ","); text = " ".join(w); tags.add("filler")
    if rnd.random() < .4: text += rnd.choice([" please", " thanks", " for my brother", " for the gym", " need it this week", " if you have it"])
    if rnd.random() < .25: text = text.lower() if not any(c.isdigit() for c in text) else text; tags.add("lower")
    words = text.split()
    return {"id": f"s2-{N:04d}", "text": text, "words": words, "filters": f, "target": search("", {k: v for k, v in f.items() if v}, k=1)[0]["product_id"],
            "tags": sorted(tags), "earliest": len(words)}


out = []
while len(out) < N:
    r = build()
    if r:
        r["id"] = f"s2-{len(out):04d}"; out.append(r)
with open("stress2.jsonl", "w") as fh:
    for r in out: fh.write(json.dumps(r) + "\n")
print(len(out), "requests written to stress2.jsonl")
