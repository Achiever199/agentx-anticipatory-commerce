"""Incremental request parser for Anticipatory Commerce.

Re-parses the words seen so far (cheap: requests are ~15 words) and returns the shopper's
current reading plus *state flags* that tell the commit policy how stable that reading is:

    pending      the last word could still change the reading ("extra" -> XL/XS, "two" -> 2000)
    cue_open     a correction cue ("oops", "sorry", "I mean"...) was seen and the new value
                 has not arrived yet
    since        words since the last word that carried slot information

Vocabularies are built from catalogue.csv (brands, categories, colours, sizes) plus a hand
written synonym layer (English, Hindi-English).  Nothing here reads dev.jsonl.
"""
import re
from search import load_catalogue

# ----------------------------------------------------------------------------- lexicon
CATEGORY_PHRASES = {
    "running shoes": ["running shoes", "running shoe", "jogging shoes", "jogging shoe", "runners",
                      "runner", "running sneakers", "sports shoes", "sport shoes"],
    "sneakers": ["sneakers", "sneaker", "casual shoes", "casual shoe", "casual sneakers",
                 "trainers", "trainer"],
    "sandals": ["sandals", "sandal", "slides", "slide", "floaters", "floater", "flip flops",
                "flipflops", "chappals", "chappal"],
    "jeans": ["jeans", "jean", "denims", "denim"],
    "track pants": ["track pants", "track pant", "trackpants", "trackpant", "track-pants",
                    "joggers", "jogger", "lowers", "trackpant"],
    "hoodies": ["hoodies", "hoodie", "hooded sweatshirt", "hooded sweatshirts", "sweatshirt",
                "sweatshirts", "hooded jacket"],
    "t-shirts": ["t-shirts", "t-shirt", "tshirt", "tshirts", "tee", "tees", "t shirt",
                 "t shirts", "tee shirt", "tee shirts"],
    "shirts": ["shirts", "shirt", "casual shirt", "casual shirts", "formal shirt", "formal shirts"],
    "kurtas": ["kurtas", "kurta", "kurti", "kurtis"],
    "dresses": ["dresses", "dress", "frock", "frocks"],
    "jackets": ["jackets", "jacket"],
    "backpacks": ["backpacks", "backpack", "bag pack", "bag packs", "bagpack", "rucksack",
                  "rucksacks", "bag", "bags"],
    "caps": ["caps", "cap"],
    "headphones": ["headphones", "headphone", "headset", "headsets"],
    "watches": ["watches", "watch", "wristwatch", "wristwatches", "wrist watch", "wrist watches"],
    "wallets": ["wallets", "wallet"],
}
COLOUR_WORDS = {
    "black": "black", "kaala": "black", "kala": "black", "navy": "navy", "blue": "blue",
    "neela": "blue", "nila": "blue", "white": "white", "safed": "white", "grey": "grey",
    "gray": "grey", "olive": "olive", "red": "red", "laal": "red", "lal": "red",
    "maroon": "maroon", "green": "green", "hara": "green", "beige": "beige", "brown": "brown",
    "bhura": "brown", "yellow": "yellow", "peela": "yellow", "pila": "yellow", "pink": "pink",
    "gulabi": "pink", "tan": "tan", "gold": "gold", "golden": "gold", "sunehri": "gold",
    "silver": "silver",
}
LETTER_SIZES = {"xs": "XS", "s": "S", "m": "M", "l": "L", "xl": "XL", "xxl": "XXL", "2xl": "XXL"}
SIZE_WORDS = {"small": "S", "medium": "M", "large": "L"}

NUM_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
             "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
             "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
             "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
HI_NUM = {"ek": 1, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
          "chheh": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
          "terah": 13, "chaudah": 14, "pandrah": 15, "pandra": 15, "solah": 16, "satrah": 17,
          "atharah": 18, "unnis": 19, "bees": 20, "dhai": 2.5, "dedh": 1.5}
MAGNITUDE = {"hundred": 100, "sau": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000}

SIZE_CUES = {"size", "uk", "waist", "number", "no"}  # words that attach to a size value
UNIT_TAIL = {"uk", "size", "brand", "rupees", "rupee", "rs", "only", "ka", "ki", "ke", "tak",
             "andar", "se", "kam", "number", "inr", "wala", "wali", "waist"}
CUE_WORDS = {"oops", "sorry", "actually", "wait", "mean", "meant", "rather", "nahi", "nope",
             "matlab", "instead", "scratch", "correction", "no", "ruko", "galti", "oh"}
FILLERS = {"hmm", "uh", "um", "umm", "er", "uhh", "hm"}
PENDING_STARTS = {"not", "anything", "my", "hold", "make", "change", "i", "or", "running", "jogging", "casual", "track", "hooded", "t", "wrist", "kesar",
                  "double", "extra", "xx", "sweat", "formal", "flip", "bag", "saadhe",
                  "shoes", "sports", "sport"}


def _norm(raw):
    w = raw.lower().replace("\u2019", "'").replace("\u20b9", "")
    w = w.strip(" \t\"'()[]!?:;,")
    w = w.rstrip(".")
    w = re.sub(r"/-$", "", w)                           # "1800/-" -> "1800"
    w = re.sub(r"'s$", "", w)                           # "Northweft's" -> "northweft"
    w = w.replace("'", "")
    w = re.sub(r"^(?:rs|inr)\.?(?=\d)", "", w)          # "Rs.2,000" -> "2,000"
    return w


def _osa1(a, b):
    """True if the optimal-string-alignment distance (insert, delete, substitute, adjacent swap) is <= 1."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if la > lb:
        a, b = b, a
    for i in range(len(b)):
        if a == b[:i] + b[i + 1:]:
            return True
    return False


DROP = {"hmm", "um", "umm", "uh", "uhh", "er", "erm", "hm", "like", "quickly", "please", "kindly"}


def _tokenise(words):
    """Normalised tokens, raw pieces and the index of the word each came from.

    Hyphenated compounds are split ("twenty-five-hundred", "extra-large", "size-10", "navy-blue")
    unless the whole word is a known category word ("t-shirt", "track-pants").  Pure fillers
    ("hmm", "um", "like", "you know", "please") are dropped so they cannot split a phrase."""
    toks, raws, orig = [], [], []
    norm = [_norm(w) for w in words]
    skip = set()
    for k in range(len(norm)):
        if norm[k] == "if" and norm[k + 1:k + 2] == ["possible"]:
            skip.update((k, k + 1))
        elif norm[k] == "if" and norm[k + 1:k + 4] == ["you", "have", "it"]:
            skip.update((k, k + 1, k + 2, k + 3))
    for k, w in enumerate(words):
        n = norm[k]
        if k in skip:
            continue
        if n in DROP or (n == "know" and k and norm[k - 1] == "you") or (n == "you" and k + 1 < len(words) and norm[k + 1] == "know"):
            continue
        if "-" in n and (n,) not in LEX.cat_phrases and not re.fullmatch(r"[\d,.]+", n):
            parts_n = [p for p in n.split("-") if p]
            parts_r = [p for p in w.replace("\u2019", "'").split("-") if p]
            if len(parts_r) != len(parts_n):
                parts_r = parts_n
            for pn, pr in zip(parts_n, parts_r):
                toks.append(pn)
                raws.append(pr)
                orig.append(k)
            if parts_n:
                raws[-1] = raws[-1] + (w[-1] if w[-1] in ".,;?!" else "")
            continue
        toks.append(n)
        raws.append(w)
        orig.append(k)
    return toks, raws, orig


class Lexicon:
    def __init__(self):
        cat = load_catalogue()
        self.brands = {}
        for b in sorted({p["brand"] for p in cat}):
            self.brands[b.lower().replace(" ", "")] = b
        self.brand_tokens = {t: b for b in {p["brand"] for p in cat}
                             for t in [b.lower()] if " " not in b}
        self.size_numbers = {p["size"] for p in cat if p["size"].isdigit()}
        self.categories = {p["category"] for p in cat}
        # phrase tries: tuple(tokens) -> category
        self.cat_phrases = {}
        for c, phrases in CATEGORY_PHRASES.items():
            if c in self.categories:
                for ph in phrases:
                    self.cat_phrases[tuple(ph.split())] = c
        self.max_phrase = max(len(k) for k in self.cat_phrases)
        self.fuzzy_brands = [(b.lower(), b) for b in {p["brand"] for p in cat} if " " not in b and len(b) >= 5]
        self.cat_words = {k[0] for k in self.cat_phrases if len(k) == 1}
        self.fuzzy_colours = [c for c in COLOUR_WORDS if len(c) >= 5]
        # ordinary English / Hinglish words that must never be "fixed" into a brand or colour
        self.common_words = set("""please kindly looking something budget cheaper cheapest around between should would could
            quickly anything everything colour color brand pairs available however another another together
            preferably possible maybe actually correction instead mujhe chahiye dikhao milega hazaar thousand hundred
            number rupees rupee about options option nothing finally exactly really
            while write whine alive crown drown block blank bleak greet greed green brows""".split())


LEX = Lexicon()


def _is_digit_num(t):
    return re.fullmatch(r"\d+(?:,\d{3})*(?:\.\d+)?k?", t) is not None


def _digit_value(t):
    k = t.endswith("k")
    v = float(t.rstrip("k").replace(",", ""))
    return v * 1000 if k else v


def _numeric_token(t):
    return (_is_digit_num(t) or t in NUM_WORDS or t in HI_NUM or t in MAGNITUDE or t == "saadhe")


def _run_value(tokens):
    """Value of a run of numeric tokens, e.g. [fifteen, hundred] -> 1500, [saadhe, teen, hazaar] -> 3500."""
    total, cur, half = 0.0, 0.0, False
    for t in tokens:
        if _is_digit_num(t):
            cur += _digit_value(t)
        elif t == "saadhe":
            half = True
        elif t in NUM_WORDS:
            cur += NUM_WORDS[t]
        elif t in HI_NUM:
            cur += HI_NUM[t]
        elif t == "do":
            cur += 2
        elif t in MAGNITUDE:
            m = MAGNITUDE[t]
            if half:
                cur += 0.5
                half = False
            if m == 100:
                cur = (cur or 1) * 100
            else:
                total += (cur or 1) * 1000
                cur = 0
    return total + cur


NEG_WORDS = {"not", "except", "without", "excluding", "avoid"}
NOT_NEG_NEXT = {"more", "less", "above", "below", "over", "exceeding", "greater", "than", "much", "too", "beyond"}


def _dist(a, b, cap=3):
    """Levenshtein distance, early-exit above cap."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def parse(words):
    """Parse the words so far.  Returns the slots plus stability flags (see module docstring)."""
    toks, raws, orig = _tokenise(words)
    n = len(toks)
    last_orig = len(words) - 1
    events = []          # (end_idx, slot, value, start_idx)
    pending = False
    suspect = False      # a token that looks like a mangled brand/colour we could not resolve
    unknown_num = False
    neg_idx = set()
    for i, t in enumerate(toks):
        nx = toks[i + 1] if i + 1 < n else ""
        if t in NEG_WORDS and nx not in NOT_NEG_NEXT:
            neg_idx.add(i)
        elif t == "but" and i and toks[i - 1] in ("anything", "everything", "anyone"):
            neg_idx.add(i)
        elif t == "than" and i and toks[i - 1] == "other":
            neg_idx.add(i)
    i = 0
    while i < n:
        t = toks[i]
        if not t:
            i += 1
            continue
        prev = toks[i - 1] if i else ""
        nxt = toks[i + 1] if i + 1 < n else ""

        # ---- category phrases (longest first)
        hit = None
        for L in range(min(LEX.max_phrase, n - i), 0, -1):
            key = tuple(toks[i:i + L])
            if key in LEX.cat_phrases:
                hit = (L, LEX.cat_phrases[key])
                break
        if hit:
            L, c = hit
            events.append((i + L - 1, "category", c, i))
            i += L
            continue
        if len(t) >= 7 and t.isalpha():          # mangled category word: "sneekers", "sandles"
            near = {c for (k, c) in LEX.cat_phrases.items() if len(k) == 1 and len(k[0]) >= 7 and _osa1(t, k[0])}
            if len(near) == 1 and t not in COLOUR_WORDS and t not in LEX.brand_tokens:
                events.append((i, "category", near.pop(), i))
                i += 1
                continue

        # ---- brand
        if t in LEX.brand_tokens:
            events.append((i, "brand", LEX.brand_tokens[t], i))
            i += 1
            continue
        if (_osa1(t, "kesar") or t == "kesar") and i + 1 < n and (_osa1(nxt, "loom") or nxt in ("looom", "lom")) and t not in LEX.common_words:
            events.append((i + 1, "brand", "Kesar Loom", i))     # also "Kesr Loom", "kesar looom"
            i += 2
            continue
        if _osa1(t, "kesarloom"):
            events.append((i, "brand", "Kesar Loom", i))
            i += 1
            continue
        if t == "kesarloom":
            events.append((i, "brand", "Kesar Loom", i))
            i += 1
            continue
        if len(t) >= 5 and t.isalpha() and t not in COLOUR_WORDS and t not in LEX.cat_words:
            near = [b for bl, b in LEX.fuzzy_brands if _osa1(t, bl)]
            if len(near) == 1 and t not in LEX.common_words:
                events.append((i, "brand", near[0], i))
                i += 1
                continue
            if any(_dist(t, bl, 2) <= 2 for bl, _b in LEX.fuzzy_brands) and t not in LEX.common_words:
                suspect = True       # probably a badly mangled brand: do not trust the reading yet

        # ---- colour
        if t in COLOUR_WORDS or (len(t) >= 5 and t.isalpha() and t not in LEX.common_words and
                                 sum(_osa1(t, c) for c in LEX.fuzzy_colours) == 1):
            c = COLOUR_WORDS.get(t) or next(COLOUR_WORDS[x] for x in LEX.fuzzy_colours if _osa1(t, x))
            glued = bool(i) and raws[i - 1].rstrip()[-1:] not in ".,;?!"
            if glued and ((t == "green" and prev == "olive") or (t == "blue" and prev == "navy")):
                i += 1          # "olive green" / "navy blue": the first word already decided it
                continue
            events.append((i, "colour", c, i))
            i += 1
            continue

        # ---- letter / word sizes
        if t == "double" or (t == "xx" and nxt == "large"):
            j = i + 1
            if j < n and toks[j] == "extra":
                j += 1
            if j < n and toks[j] in ("xl", "large"):
                events.append((j, "size", "XXL", i))
                i = j + 1
                continue
            if orig[min(j, n) - 1] == last_orig:
                pending = True
            i += 1
            continue
        if t == "extra":
            if nxt in ("large", "small"):
                events.append((i + 1, "size", "XL" if nxt == "large" else "XS", i))
                i += 2
                continue
            if orig[i] == last_orig:
                pending = True
            i += 1
            continue
        if t in ("xs", "xl", "xxl", "2xl"):
            events.append((i, "size", LETTER_SIZES[t], i))
            i += 1
            continue
        if t in ("s", "m", "l", "sz"):
            if t != "sz":
                upper = raws[i].strip(" ,.;:!?").isupper()
                after_entity = bool(events) and events[-1][0] == i - 1 and events[-1][1] in ("category", "colour", "brand")
                after_cue = prev in CUE_WORDS or prev in ("that", "it", "to", "bad", "on")
                before_cat = any(tuple(toks[i + 1:i + 1 + L]) in LEX.cat_phrases for L in (1, 2))
                if upper or prev in ("size", "sz") or nxt == "size" or after_entity or after_cue or before_cat:
                    events.append((i, "size", t.upper(), i))
            i += 1
            continue
        if t in SIZE_WORDS:
            events.append((i, "size", SIZE_WORDS[t], i))
            i += 1
            continue

        # ---- numbers: sizes (UK 9, 32 waist, nine, das number) and budgets (2k, fifteen hundred)
        if _numeric_token(t) or (t == "do" and nxt in MAGNITUDE):
            word_kind = not _is_digit_num(t)
            j = i
            while j < n and (_numeric_token(toks[j]) or (toks[j] == "do" and toks[j + 1:j + 2] and toks[j + 1] in MAGNITUDE)):
                if j > i:
                    is_digit = _is_digit_num(toks[j])
                    if word_kind and is_digit:
                        break          # "two thousand 7 number": a number word run never absorbs digits
                    if not word_kind and not (toks[j] in MAGNITUDE):
                        break          # digits join only a following magnitude word ("2 thousand")
                j += 1
                if raws[j - 1].rstrip()[-1:] in ".,;?!":
                    break
            run = toks[i:j]
            val = _run_value(run)
            has_mag = any(x in MAGNITUDE for x in run) or any(
                _is_digit_num(x) and (x.endswith("k") or _digit_value(x) >= 100) for x in run)
            ends_at_prefix = orig[j - 1] == last_orig
            before = toks[i - 1] if i else ""
            after = toks[j] if j < n else ""
            if has_mag:
                events.append((j - 1, "price", int(round(val)), i))
                if ends_at_prefix and not (_is_digit_num(run[-1]) and (run[-1].endswith("k") or _digit_value(run[-1]) >= 100)):
                    pending = True     # "two thousand" may continue with "five hundred"
            else:
                size_ctx = before in ("size", "sz", "uk", "waist") or after in ("uk", "number", "waist", "size", "inch")
                small_int = val == int(val) and str(int(val)) in LEX.size_numbers
                if small_int and size_ctx:
                    events.append((j - 1, "size", str(int(val)), i))
                elif small_int and not ends_at_prefix and _is_digit_num(run[-1]):
                    events.append((j - 1, "size", str(int(val)), i))
                elif ends_at_prefix:
                    pending = True      # "two" -> maybe "two thousand"
                elif all(x in NUM_WORDS or x in HI_NUM or x == "do" for x in run) and small_int and after not in MAGNITUDE:
                    events.append((j - 1, "size", str(int(val)), i))
                elif _is_digit_num(run[-1]) and val < 100:
                    unknown_num = True  # a small number that is not a size we know: do not trust yet
            i = j
            continue

        if t in PENDING_STARTS and orig[i] == (orig[-1] if orig else last_orig):
            pending = True
        i += 1

    # ---------------------------------------------------- negations: "not black", "anything but red"
    pos_events, neg_events = [], []
    for ev in events:
        end, slot, val, start = ev
        if slot in ("category", "colour", "brand", "size") and (
                (start - 1) in neg_idx or ((start - 2) in neg_idx and toks[start - 1] in ("the", "any", "a", "an", "in", "any"))):
            neg_events.append(ev)
        else:
            pos_events.append(ev)

    # ---------------------------------------------------- retraction: "...red shoes ... beige, sorry"
    # A cue that FOLLOWS a value and is not followed by a new value for the same slot takes that value
    # back, but only if the slot had an earlier, different value to fall back to.
    cue_positions = []
    for k, t in enumerate(toks):
        nx = toks[k + 1] if k + 1 < n else ""
        if (t in CUE_WORDS and not (t == "no" and nx == "number")) or (t in ("make", "change") and nx in ("that", "it")) \
                or (t == "bad" and k and toks[k - 1] == "my") or (t == "hold" and nx == "on"):
            cue_positions.append(k)
    retracted = set()
    for kpos in cue_positions:
        prevs = [e for e in pos_events if e[0] < kpos and kpos - e[0] <= 3 and id(e) not in retracted]
        if not prevs:
            continue
        prev = max(prevs, key=lambda e: e[0])
        nexts = [e for e in pos_events if e[3] > kpos]
        nxt = min(nexts, key=lambda e: e[3]) if nexts else None
        if nxt is not None and nxt[1] == prev[1]:
            continue                      # "black, no wait, white": an ordinary correction, last mention wins
        if any(e[1] == prev[1] and e[0] < prev[0] and e[2] != prev[2] and id(e) not in retracted for e in pos_events):
            retracted.add(id(prev))
    pos_events = [e for e in pos_events if id(e) not in retracted]

    slots = {"category": None, "colour": None, "size": None, "brand": None, "max_price": None}
    key = {"price": "max_price"}
    for _, sl, v, _s in sorted(pos_events, key=lambda e: e[0]):
        slots[key.get(sl, sl)] = v
    excluded = {}
    neg_open = False
    for end, sl, v, _s in neg_events:
        excluded.setdefault(sl, set()).add(v)
        if not any(e[1] == sl and e[0] > end for e in pos_events):
            neg_open = True
        if slots.get(sl) == v:
            slots[sl] = None           # the value was stated and then negated

    # ---------------------------------------------------- stability flags
    ev_idx = [e[0] for e in events]
    last_ev = max(ev_idx) if ev_idx else -1
    j = last_ev + 1
    while j < n and toks[j] in UNIT_TAIL:
        last_ev = j
        j += 1
    since = (len(words) - 1) - orig[last_ev] if ev_idx and last_ev < n else (len(words) - 1 - orig[min(last_ev, n - 1)] if ev_idx else len(words))

    cue_pos = -1
    for k, t in enumerate(toks):
        nx = toks[k + 1] if k + 1 < n else ""
        if t in CUE_WORDS and not (t == "no" and nx in ("number",)):
            cue_pos = k
        elif t in ("make", "change") and nx in ("that", "it"):
            cue_pos = k
        elif t == "bad" and k and toks[k - 1] == "my":
            cue_pos = k
        elif t == "hold" and nx == "on":
            cue_pos = k
    cue_open = cue_pos >= 0 and not any(e > cue_pos for e in ev_idx)
    mentions = {}
    for _, sl, _v, _s in pos_events:
        mentions[sl] = mentions.get(sl, 0) + 1
    return {
        "slots": slots, "pending": pending, "cue_open": cue_open, "cue_seen": cue_pos >= 0,
        "since": since, "n": n, "last_event": last_ev, "corrected": any(c > 1 for c in mentions.values()),
        "price_settled": not pending, "neg_open": neg_open, "excluded": excluded,
        "suspect": suspect or unknown_num,
    }
