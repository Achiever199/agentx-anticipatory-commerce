"""Word-by-word demo.  Shows what the agent reads, how confident it is, and when it commits.

    python demo.py "black Pacevo running shoes size nine under four thousand please"
    python demo.py --pause 0.4 "Zentrail running shoes size 7 navy oops black under six thousand please"
    python demo.py --no-cue-check "Zentrail running shoes size 7 navy oops black under six thousand please"

Uses the same Agent and the same counted local search as evaluate.py.
"""
import sys, time
from evaluate import Tools
from agent import Agent


def main(argv):
    pause = 0.0
    if "--no-cue-check" in argv:          # ablation: ignore correction cues, to show why the check matters
        import agent as A
        orig = A.parse
        def no_cue(words):
            st = orig(words)
            st["cue_open"] = False
            return st
        A.parse = no_cue
        argv = [a for a in argv if a != "--no-cue-check"]
    safe = "--safe" in argv
    argv = [a for a in argv if a != "--safe"]
    if "--pause" in argv:
        i = argv.index("--pause")
        pause = float(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    text = " ".join(argv) or "black Pacevo running shoes size nine under four thousand please"
    words = text.split()
    tools = Tools()
    agent = Agent(tools, safe=safe)
    agent.start("demo")
    committed_at = None
    committed_id = None
    print(f"request: {text}\n")
    print(f"{'#':>2s}  {'word':16s} {'conf':>5s}  reading")
    for i, w in enumerate(words, 1):
        out = agent.observe(w) or {}
        f = {k: v for k, v in out.get("filters", {}).items() if v is not None}
        line = f"{i:>2d}  {w:16s} {out.get('confidence', 0):5.2f}  {f}"
        if out.get("commit") and committed_at is None:
            committed_at = i
            committed_id = out['commit']
            line += f"   <== COMMIT {out['commit']}"
        print(line)
        sys.stdout.flush()
        time.sleep(pause)
    final = agent.finish()
    print()
    if committed_at and committed_id != final:
        print(f"WRONG COMMIT: committed {committed_id} after word {committed_at}, but the right product is {final}")
    elif committed_at:
        print(f"committed {final} after word {committed_at} of {len(words)} ({len(words) - committed_at} words early)")
    else:
        print(f"no early commit; final answer {final} after the last word")
    print(f"final product: {final}   searches used: {tools.searches}")


if __name__ == "__main__":
    main(sys.argv[1:])
