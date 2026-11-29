"""Synthetic stress set: requests built from the catalogue with wording NOT copied from dev.jsonl.
Gold target = the unique catalogue row that fits the final filters (checked here)."""
import csv, json, random
from search import load_catalogue, search
random.seed(7)
cat = load_catalogue()
SYN = {"running shoes": ["running shoes", "jogging shoes", "runners"], "sneakers": ["sneakers", "casual shoes"],
       "sandals": ["sandals", "floaters", "slides"], "jeans": ["jeans", "denims"], "track pants": ["track pants", "joggers", "trackpants"],
       "hoodies": ["hoodie", "hooded sweatshirt"], "t-shirts": ["t-shirt", "tee", "tshirt"], "shirts": ["shirt"],
       "kurtas": ["kurta"], "dresses": ["dress"], "jackets": ["jacket"], "backpacks": ["backpack", "rucksack"],
       "caps": ["cap"], "headphones": ["headphones", "headset"], "watches": ["watch", "wristwatch"], "wallets": ["wallet"]}
SIZEW = {"S": ["small", "S"], "M": ["medium", "M"], "L": ["large", "L"], "XL": ["extra large", "XL"], "XS": ["XS", "extra small"], "XXL": ["XXL", "double XL"]}
NUMW = {1000: "one thousand", 1500: "fifteen hundred", 2000: "two thousand", 2500: "twenty five hundred", 3000: "three thousand", 800: "eight hundred", 1200: "twelve hundred"}
def price_txt(p):
    r = random.random()
    return NUMW.get(p) if r < .4 and p in NUMW else (f"{p/1000:g}k" if r < .6 and p % 100 == 0 else f"{p:,}")
def unique(f):
    return len(search("", f, k=2)) == 1
out = []
while len(out) < 400:
    row = random.choice(cat)
    f = {"category": row["category"], "colour": row["colour"], "brand": row["brand"], "size": row["size"] or None,
         "max_price": random.choice([x for x in (800, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 8000, 9000) if x >= row["price"]] or [None])}
    if f["max_price"] is None or not unique({k: v for k, v in f.items() if v}):
        continue
    cw = random.choice(SYN[f["category"]])
    sz = f["size"]
    szt = None
    if sz:
        szt = random.choice(SIZEW[sz]) if sz in SIZEW else sz
        szt = f"size {szt}" if sz.isdigit() or random.random() < .5 else szt
    parts = {"colour": f["colour"], "brand": f["brand"], "cat": cw, "size": szt, "price": f"{random.choice(['under','below','up to','within','max'])} {price_txt(f['max_price'])}"}
    order = random.choice([["colour", "brand", "cat", "size", "price"], ["brand", "cat", "colour", "price", "size"], ["cat", "price", "size", "colour", "brand"], ["size", "colour", "cat", "brand", "price"]])
    tail = random.choice(["", " please", " for my brother", " thanks", " if you have it"])
    tags = []
    words_by = {k: parts[k] for k in order if parts[k]}
    mode = random.random()
    text = " ".join(words_by[k] for k in order if k in words_by)
    if mode < .2 and f["colour"] != "black":      # correction: wrong colour first
        wrong = "black"
        text = text.replace(f["colour"], f"{wrong} {random.choice(['no wait,', 'sorry,', 'I mean', 'oops,'])} {f['colour']}", 1); tags.append("correction")
    elif mode < .35 and sz:                      # late size at the end
        text = text.replace(szt, "", 1).replace("  ", " ") + random.choice([", oh and ", ", also "]) + szt; tags.append("late_constraint")
    text = "show me " + text.strip() + tail
    out.append({"id": f"stress-{len(out):04d}", "text": text, "words": text.split(), "filters": f,
                "target": search("", {k: v for k, v in f.items() if v}, k=1)[0]["product_id"], "tags": tags, "earliest": len(text.split())})
with open("stress.jsonl", "w") as fh:
    for r in out: fh.write(json.dumps(r) + "\n")
print(len(out), "stress requests")
