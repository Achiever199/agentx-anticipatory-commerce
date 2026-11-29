"""Interactive UI for the agent (standard library only).

    python ui_server.py                 # then open http://127.0.0.1:8000
    python ui_server.py --port 8080 --no-browser

Type or speak a request and watch the agent read it word by word: its reading, its confidence, the
searches it spends and the moment it commits.  The UI only displays what Agent already does; the agent
code is exactly the one that evaluate.py scores.
"""
import json
import os
import random
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agent as A
import evaluate as E
from incparse import parse
from search import load_catalogue

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOGUE = {p["product_id"]: p for p in load_catalogue()}
LOCK = threading.Lock()
try:
    DEV = [json.loads(l) for l in open(os.path.join(HERE, "dev.jsonl"), encoding="utf-8")]
except OSError:
    DEV = []
_EVAL_CACHE = {}

# Numbers from our own runs (see README); the dev numbers are recomputed live on the Results tab.
OTHER_RESULTS = [
    {"set": "Stress set, 400 new-wording requests", "ours": "48.3", "baseline": "27.9", "wrong": "0"},
    {"set": "Hard set, 1,500 requests (typos, negation, Hindi numbers)", "ours": "44.5", "baseline": "19.2", "wrong": "0"},
    {"set": "Dev, correction check switched off", "ours": "38.0", "baseline": "20.0", "wrong": "21"},
    {"set": "Dev, safe mode (no commit before the budget is stated)", "ours": "42.5", "baseline": "20.0", "wrong": "0"},
]


def product(pid):
    p = CATALOGUE.get(pid)
    if not p:
        return None
    return {k: p[k] for k in ("product_id", "title", "brand", "category", "colour", "size", "price", "description") if k in p}


def explain(st, conf, tau, committed_now, already, cue_check):
    if already:
        return "Already committed. The remaining words are words we did not have to wait for."
    if committed_now:
        return "Stable and unique: one search confirmed exactly one product, so we commit."
    if st["pending"]:
        return "Waiting: the last word may be half a phrase."
    if st["cue_open"]:
        return ("Correction check is OFF: the cue is ignored." if not cue_check
                else "Waiting: a correction cue is open, a new value should follow.")
    if st["neg_open"]:
        return "Waiting: a negation is waiting for its positive value."
    if st["suspect"]:
        return "Waiting: a token looks like a mangled brand or number."
    if conf >= tau:
        return "Stable, but the confirming search did not return exactly one product."
    if conf > 0:
        return "Stable and unique, but only %d%% safe: waiting for one more word." % round(conf * 100)
    return "The filters so far still match several products."


def run_request(text, safe=False, cue_check=True, gold=None):
    words = text.split()[:60]
    tools = E.Tools()
    steps, commit_at, commit_id, final = [], None, None, None
    with LOCK:
        orig = A.parse
        if not cue_check:
            def patched(ws):
                st = orig(ws)
                st["cue_open"] = False
                return st
            A.parse = patched
        try:
            ag = A.Agent(tools, safe=bool(safe))
            ag.start("ui")
            for i, w in enumerate(words, 1):
                before = tools.searches
                out = ag.observe(w) or {}
                st = parse(words[:i])
                committed_now = bool(out.get("commit")) and commit_id is None
                if committed_now:
                    commit_at, commit_id = i, out["commit"]
                conf = float(out.get("confidence", 0.0))
                steps.append({
                    "i": i, "word": w, "filters": out.get("filters", {}), "confidence": conf,
                    "since": st["since"], "searches": tools.searches - before,
                    "flags": {"pending": st["pending"], "cue_open": st["cue_open"], "neg_open": st["neg_open"], "suspect": st["suspect"]},
                    "commit": out.get("commit") if committed_now else None,
                    "why": explain(st, conf, ag.p["tau"], committed_now, commit_id is not None and not committed_now, cue_check),
                })
            final = ag.finish() if words else None
        finally:
            A.parse = orig
    if commit_id and commit_id != final:
        verdict = {"kind": "wrong", "text": "WRONG COMMIT: committed %s after word %d, but the right product is %s" % (commit_id, commit_at, final)}
    elif commit_id:
        n = len(words) - commit_at
        verdict = {"kind": "early", "text": "Committed after word %d of %d, %d word%s before the end" % (commit_at, len(words), n, "" if n == 1 else "s"), "words_early": n}
    else:
        verdict = {"kind": "late", "text": "No early commit: the answer came after the last word."}
    return {"words": words, "steps": steps, "commit_at": commit_at, "commit": product(commit_id) if commit_id else None,
            "final": product(final) if final else None, "verdict": verdict, "searches": tools.searches,
            "tau": A.PARAMS["tau"], "safe": bool(safe), "cue_check": bool(cue_check),
            "gold": product(gold) if gold else None, "correct": (final == gold) if gold else None}


def dev_eval(safe=False):
    key = bool(safe)
    if key not in _EVAL_CACHE:
        with LOCK:
            res, _ = E.run(lambda t: A.Agent(t, safe=key), DEV)
            base, _ = E.run(E.BaselineAgent, DEV)
        s, b = E.summarise(res), E.summarise(base)
        _EVAL_CACHE[key] = {"requests": len(DEV), "score": round(s["score"], 1), "baseline": round(b["score"], 1),
                            "accuracy": round(s["accuracy"], 3), "baseline_accuracy": round(b["accuracy"], 3),
                            "wrong_commits": s["wrong_commits"], "searches": round(s["searches"], 2),
                            "early_share": round(s["early_share"] * 100, 1), "oracle_share": round((s["oracle_share"] or 0) * 100, 1),
                            "best_possible": 49.8, "safe": key, "other": OTHER_RESULTS}
    return _EVAL_CACHE[key]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(os.path.join(HERE, "ui", "index.html"), "rb") as fh:
                return self._send(200, fh.read(), "text/html")
        if path == "/api/random":
            if not DEV:
                return self._send(404, {"error": "dev.jsonl not found"})
            r = random.choice(DEV)
            return self._send(200, {"text": r["text"], "gold": r["target"], "tags": r.get("tags", [])})
        if path == "/api/dev_eval":
            safe = "safe=1" in self.path
            return self._send(200, dev_eval(safe))
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path.split("?")[0] != "/api/run":
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
            text = str(body.get("text", ""))[:600]
            return self._send(200, run_request(text, body.get("safe", False), body.get("cue_check", True), body.get("gold")))
        except Exception as e:
            return self._send(400, {"error": str(e)})


def main(argv):
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = "http://127.0.0.1:%d" % port
    print("Neuronexus UI running at", url, "(Ctrl+C to stop)")
    if "--no-browser" not in argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main(sys.argv[1:])
