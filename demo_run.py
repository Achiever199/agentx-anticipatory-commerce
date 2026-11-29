"""One-take demo for the video.  Press Enter to move to the next part while you talk.

    python demo_run.py            # you control the pace with Enter
    python demo_run.py --auto     # moves on by itself after 4 seconds
    python demo_run.py --fast     # no pauses at all (to check that everything runs)
"""
import subprocess, sys, time

PY = sys.executable
ARGV = sys.argv[1:]
FAST, AUTO = "--fast" in ARGV, "--auto" in ARGV
PAUSE = "0" if FAST else "0.4"

PARTS = [
    ("1/5  A normal request: the agent commits a few words before the end",
     [PY, "demo.py", "--pause", PAUSE, "black Pacevo running shoes size nine under four thousand please"]),
    ("2/5  A correction: confidence drops to zero at 'oops', then it commits on 'black'",
     [PY, "demo.py", "--pause", PAUSE, "Zentrail running shoes size 7 navy oops black under six thousand please"]),
    ("3/5  The same request with the correction check switched off: a wrong commit",
     [PY, "demo.py", "--pause", PAUSE, "--no-cue-check", "Zentrail running shoes size 7 navy oops black under six thousand please"]),
    ("4/5  Hindi-English: number words and Hindi colours",
     [PY, "demo.py", "--pause", PAUSE, "mujhe laal Loomsy t shirt large saadhe teen hazaar tak"]),
    ("5/5  The public dev set, scored by the organisers' evaluate.py",
     [PY, "evaluate.py", "--agent", "agent.py"]),
]


def banner(text):
    line = "=" * len(text)
    print(f"\n{line}\n{text}\n{line}\n", flush=True)


for i, (title, cmd) in enumerate(PARTS):
    banner(title)
    time.sleep(0 if FAST else 1)
    subprocess.run(cmd)
    if i < len(PARTS) - 1:
        if FAST:
            continue
        if AUTO:
            time.sleep(4)
        else:
            input("\n[press Enter for the next part] ")
print()
