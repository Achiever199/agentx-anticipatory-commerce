"""Anticipatory Commerce agent: incremental parser + confidence-gated commit.

Per word:
  1. incparse.parse(prefix)  -> slots + stability flags (pending, cue_open, since)
  2. confidence = P(a commit now would be right):
        0                                   if the reading is unstable
        (1 / rows that match the slots)     otherwise, from pin_stats.json (aggregate counts)
        x (1 - hazard[since])               hazard learned offline (train_hazard.py)
  3. if confidence >= TAU, spend ONE counted search (k=2) to confirm exactly one product, commit it
  4. finish(): re-check the committed product against the full request; search again only if a
     late correction changed the reading.

Run time uses no dev data and no catalogue rows: pin_stats.json holds aggregate counts only, and
every product shown to the shopper comes from a counted tools.search.
"""
import json
import os

from incparse import parse

HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS = {"tau": 0.95, "max_searches": 4, "safe": False}
# safe=True: never commit before the budget has been stated (zero wrong commits on every test set we have, about 2 points lower on dev)


def _load(name, default):
    try:
        with open(os.path.join(HERE, name)) as fh:
            return json.load(fh)
    except OSError:
        return default


STATS = _load("pin_stats.json", {"cap": 3, "counts": {}})
HAZARD = {int(k): v for k, v in _load("hazard.json", {"0": 0.30, "1": 0.03, "2": 0.03, "3": 0.03}).items()}


def pin_count(slots):
    """Rows sharing the categorical slots (1, 2 or 3 = '3 or more'); None if unknown combination."""
    key = "|".join((str(slots[k]).lower() if slots[k] else "*") if k != "category" else (slots[k] or "*")
                   for k in ("category", "colour", "size", "brand"))
    return STATS["counts"].get(key)


def hazard(since):
    return HAZARD.get(min(since, max(HAZARD)), HAZARD[max(HAZARD)])


def satisfies(prod, s):
    return ((not s["category"] or prod["category"] == s["category"]) and
            (not s["colour"] or prod["colour"].lower() == s["colour"]) and
            (not s["size"] or prod["size"].lower() == str(s["size"]).lower()) and
            (not s["brand"] or prod["brand"].lower() == s["brand"].lower()) and
            (s["max_price"] is None or prod["price"] <= s["max_price"]))


def _filters(s, price=True):
    f = {k: v for k, v in s.items() if v is not None}
    if not price:
        f.pop("max_price", None)
    return f


class Agent:
    def __init__(self, tools, **params):
        self.tools = tools
        self.p = dict(PARAMS, **params)

    def start(self, request_id):
        self.words = []
        self.committed = None
        self.searches = 0
        self.probed = set()

    def _search(self, query, filters, k=2):
        self.searches += 1
        return self.tools.search(query, filters, k=k)

    def confidence(self, st):
        """(probability that committing now is right, how to verify it).

        0 when the reading is unstable.  When the categorical slots already match exactly one row the
        commit is verified by one search; when several rows share them but a budget is stated, a
        probe search with the budget may separate them.
        """
        if st["pending"] or st["cue_open"] or st["neg_open"] or st["suspect"]:
            return 0.0, None
        if self.p["safe"] and st["slots"]["max_price"] is None:
            return 0.0, None
        survive = 1.0 - hazard(st["since"])
        n = pin_count(st["slots"])
        if n == 1:
            return survive, "unique"
        if n is not None and n <= 3 and st["slots"]["max_price"] is not None:
            return survive, "probe"
        return 0.0, None

    def observe(self, word):
        try:
            return self._observe(word)
        except Exception:                      # never let one odd token crash a whole evaluation run
            return {"filters": {}, "confidence": 0.0}

    def _observe(self, word):
        self.words.append(word)
        st = parse(self.words)
        s = st["slots"]
        conf, mode = self.confidence(st)
        out = {"filters": dict(s), "confidence": round(conf, 3)}
        if self.committed is not None or conf < self.p["tau"]:
            return out
        if mode == "unique":
            # unique without the budget, so the budget cannot change which row is the target
            hits = self._search(" ".join(self.words), _filters(s, price=False))
            ok = len(hits) == 1 and satisfies(hits[0], s)
        else:
            key = tuple(sorted(_filters(s).items()))
            if key in self.probed or self.searches >= self.p["max_searches"]:
                return out
            self.probed.add(key)
            hits = self._search(" ".join(self.words), _filters(s))
            ok = len(hits) == 1
        if ok:
            self.committed = hits[0]
            out["commit"] = hits[0]["product_id"]
        return out

    def finish(self):
        try:
            return self._finish()
        except Exception:
            try:
                hits = self.tools.search(" ".join(self.words), {}, k=1)
                return hits[0]["product_id"] if hits else None
            except Exception:
                return None

    def _finish(self):
        st = parse(self.words)
        s = st["slots"]
        if self.committed is not None and satisfies(self.committed, s) and not self._excluded(self.committed, st):
            return self.committed["product_id"]
        text = " ".join(self.words)
        f = _filters(s)
        k = 6 if st["excluded"] else 2
        for drop in (None, "max_price", "size", "brand", "colour", "category"):
            if drop:
                f.pop(drop, None)
            hits = [h for h in self._search(text, f, k=k) if not self._excluded(h, st)]
            if hits:
                return hits[0]["product_id"]
        return None

    @staticmethod
    def _excluded(prod, st):
        ex = st["excluded"]
        return ((prod["colour"].lower() in {str(v).lower() for v in ex.get("colour", ())}) or
                (prod["brand"].lower() in {str(v).lower() for v in ex.get("brand", ())}) or
                (prod["category"] in ex.get("category", ())) or
                (prod["size"].lower() in {str(v).lower() for v in ex.get("size", ())}))
