# AgentX Round 1: Anticipatory Commerce agent

A shopping agent that reads a request one word at a time, reports its current reading of the
shopper's filters with a confidence score, and commits to a product as early as it is safe to do so.

**Results (public dev set, 300 requests):** score **44.8** vs baseline 20.0, accuracy **1.000**
(baseline 0.527), 2 wrong commits, 1.25 searches per request, about 0.4 ms per word.
**Synthetic stress set (400 requests):** 48.3 vs 27.9, accuracy 1.000, 0 wrong commits.
**Hard set (1,500 requests: typos, negation, hyphenated and Hindi numbers, fillers):** accuracy 1.000,
0 wrong commits, 44.5 vs 19.2.
No LLM, no GPU, standard library only (Python 3.9+).

## Quick start

Python 3.9+, nothing to install.

```bash
python evaluate.py --agent agent.py     # expect: SCORE 44.8 (baseline 20.0)
python ui_server.py                     # interactive UI: open http://127.0.0.1:8000
python demo_run.py                      # the same idea in the terminal
```

## Interactive UI

```bash
python ui_server.py            # opens http://127.0.0.1:8000 in your browser (--port 8080, --no-browser also work)
```

Type a request (or press the microphone in Chrome or Edge) and watch the agent read it word by word: its reading of the
five filters, the confidence meter against the 0.95 threshold, the flags that hold it back, the searches it spends, and
the moment it commits, compared with an assistant that waits for the end. Toggles: correction check (switch it off to see
a wrong commit), safe mode, live-as-you-type, speed. The Results tab re-runs the organisers' `evaluate.py` on the dev set
and shows the score against the baseline. The UI is plain HTML and the Python standard library, so nothing to install.
It only displays what `agent.py` already does. The microphone uses the browser's speech recognition, which needs
Chrome or Edge and an internet connection.

## Run it

```bash
python evaluate.py                                  # baseline: score 20.0
python evaluate.py --agent agent.py --log results/dev_results.jsonl
python stress.py && python evaluate.py --agent agent.py --data stress.jsonl
python stress2.py 1500 11 && python analyze.py stress2.jsonl   # hard set + failure analysis by family
python ablate.py                                    # ablation table
python demo.py "black Pacevo running shoes size nine under four thousand please"   # word-by-word demo
python demo.py --no-cue-check "Zentrail running shoes size 7 navy oops black under six thousand please"   # shows the wrong commit
python -m unittest discover -s tests -v             # parser tests
```

`evaluate.py`, `search.py`, `catalogue.csv` and `dev.jsonl` are the organisers' starter kit
(see `KIT_README.md`). Everything else is ours.

## How it works

```
word -> incparse.parse(prefix) -> slots + {pending, cue_open, since}
     -> confidence = (1 - hazard[since])   if stable and the slots match one row, else 0
     -> confidence >= tau ?  one counted search (k=2), exactly one hit -> COMMIT
finish(): committed product fits the final reading?  yes -> done (no new search)
                                                      no  -> relaxation search ladder
```

| File | Role |
|---|---|
| `incparse.py` | Incremental parser. Re-reads the whole prefix each word: category, colour, size, brand, budget. English and Hindi-English synonyms, number words (`fifteen hundred`, `saadhe teen hazaar`, `1.5k`), `double XL`, `olive green`, `not black`, brand and colour typos, fillers. A cue that follows a value with no new value after it takes that value back (`red ... beige, sorry`). Reports stability flags. |
| `agent.py` | The agent: confidence, commit decision, confirming search, final check. Tunable `tau` (commit threshold), `max_searches` (wasted-search limit) and `safe` (never commit before the budget is stated). |
| `build_stats.py` | Offline. Builds `pin_stats.json`: for each combination of category, colour, size and brand, how many catalogue rows share it (capped at 3). No product ids, no prices. |
| `train_hazard.py` | Offline. Learns `hazard.json`: how often a unique, stable reading was still wrong, by words since the last slot word. |
| `stress.py`, `stress2.py` | Build `stress.jsonl` (400 requests) and `stress2.jsonl` (hard set: typos, negation, hyphenated and Hindi numbers, fillers, many correction phrases). |
| `analyze.py` | Failure analysis by request family. |
| `ablate.py` | Reproduces the ablation table. |
| `human_test.py`, `human_test/` | Held-out requests written by someone other than the parser's author. Fill a sheet, then `python human_test.py score human_test/*.tsv`. Say who wrote the requests (people or an LLM) when you quote results. |
| `ui_server.py`, `ui/index.html` | Interactive browser UI (see above). |
| `demo_run.py` | One-take demo for the video: five parts, press Enter between them (`--auto`, `--fast` also work). |
| `demo.py` | Word-by-word demo: reading, confidence and commit per word. `--no-cue-check` shows what goes wrong without the correction check. |
| `tests/` | Parser regression tests on phrasings that are not in dev. |
| `results/` | Reports and per-request logs for dev and stress. |
| `docs/` | Round 1 abstract, architecture note and demo-video script (PDF). |

### The three stability flags

- `cue_open`: a correction cue ("oops", "sorry", "I mean", "no wait") arrived and its new value has not. The agent waits.
- `pending`: the last word may extend a phrase ("extra" -> XL or XS, "two" -> 2000). The agent waits.
- `since`: words since the last slot word. A commit right after a slot word is riskier, because corrections usually follow immediately.

### What the run-time agent may and may not use

- It never reads `dev.jsonl` or any test data.
- It does not read catalogue rows. `pin_stats.json` holds aggregate counts only (an offline-built model artifact), and every product shown comes from a counted `tools.search`.
- Vocabularies for the parser are built from `catalogue.csv` at import time, which the kit README allows.

## Results and ablation

```
variant                                dev score  wrong  stress score  wrong
full system                                 44.8      2          48.3      0
no correction-cue check                     38.0     21          46.6      6
no unfinished-phrase check                  44.2      4          48.0      1
```

The correction-cue check removes 19 of 21 wrong commits on dev; the unfinished-phrase check removes 2 more.
Threshold sweep (dev / stress / hard set, score and wrong commits): `tau` 0.90 -> 41.6 (20), 49.8 (6), 43.9 (31);
`tau` 0.95 -> **44.8 (2), 48.3 (0), 44.5 (0)**; `tau` 0.975 -> 44.7 (2), 48.3 (0), 44.5 (0).
`tau` and the hazard table were chosen on dev, so the dev score is slightly optimistic.

Generalisation checks: the parser was developed against the hard set, so it is not an unbiased test.
Four fresh generator seeds (6,000 requests) gave accuracy 0.999 to 1.000 and 4 wrong commits in total. Twenty natural phrasings
written by an LLM assistant before looking at any failures were all read correctly, and 180 more requests written by an
LLM from sheet rows (90 plain, 90 with corrections) exposed one pattern we had missed (a cue after a value taking it back), now fixed.
None of these are human-written, so they test parser generalisation, not the hidden set.

## Zero wrong commits: the safe setting

`Agent(tools, safe=True)` refuses to commit until the budget has been stated. On every test set we have it makes no
wrong commits, at a cost in earliness:

```
policy                          dev score (wrong)   1,500 hard set   90 hard requests written by an LLM
default (tau 0.95)              44.8 (2)            44.5 (0)         50.6 (0)
safe (budget stated first)      42.5 (0)            42.3 (0)         42.0 (0)
never early (tau 0.98)          40.0 (0)            40.0 (0)         40.0 (0)
```

By the scorer's formula (-1.0 per wrong commit) the default has the higher expected score, because 2 wrong commits
in 300 cost under 1 point and `safe` costs 2.3. Use `safe` if zero wrong commits matters more to you than those points.
To try it: `python demo.py --safe "..."`, or construct `Agent(tools, safe=True)` in `agent.py`'s `PARAMS`.

## Known limits

- The remaining wrong commits are late corrections that arrive after the product was already unique
  ("up to 1,500, actually, make it Urbanyx"). Nothing said earlier can reveal them.
- The parser was developed against dev and then checked on the stress set and hand-written phrasings.
  Hidden-set wording may differ; unseen synonyms are the main risk.
- The stress sets are synthetic and written by us, so they measure parser generalisation, not the hidden set.
- Not built: voice demo.
