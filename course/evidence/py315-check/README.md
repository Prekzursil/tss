# Python 3.15 check of the two AmbieGen demos (2026-12-05)

**Not the source of any slide figure.** The presentation, the briefing and
`demo-run.md` §1–§2 quote the October runs in `../builtin/` and `../team/`
(CPython 3.14.6, 2026-10-16, demo laptop), and they stay that way. This folder answers one
question: do the two live demos run on Python 3.15, with the same results? Both
ran, and the results are identical to October's; only the timings differ.

## What was run

- **Where:** the owner's PC (Windows 11 Pro, Intel Core i7-6700), not the demo laptop.
- **Python:** CPython 3.15.2, a fresh `python -m venv .venv`; AmbieGen-tool freshly
  cloned at commit `30b452f`, unmodified.
- **Install:** the `demo-run.md` §0 line (`pip install pymoo==0.6.0 shapely pandas
  numpy scipy matplotlib descartes`), exit code 0. pymoo 0.6.0 has no Python 3.15
  wheel, so pip built it from its source archive as pure Python (no Cython in the
  build environment, so no compiled extensions; the October logs show the same
  pure-Python pymoo). Every other package came as a wheel. See `versions.txt`.
- **Commands:** `demo-run.md` §1 and §2 as written (NSGA-II, seed 42, population 20
  × 15 generations, suite of 5), from copies of `course/runners/` that differ in one
  thing only: they write their output to a scratch folder instead of
  `AmbieGen-tool/` and `evidence/team/`, so the October evidence could not be
  overwritten. Matplotlib kept its font cache in that scratch folder too; it was
  built once before the timed runs (3.7 s on the first import).

## Files

- `builtin/run_log.txt`, `team/run_log.txt`: stdout and stderr of the two runs, in
  the format of the October `run_log.txt`.
- `builtin/05-12-2026_*` and `team/05-12-2026_*`: the stats, convergence and
  test-case JSON the runs wrote; `team/team_scenario_config.json`: the scenario
  file the team runner wrote.
- `versions.txt`: interpreter, install notes, wheel tags and `pip freeze`.
- `comparison.txt`: the field-by-field comparison with October, read with
  `build_presentation.load_run`, as the presentation reads the evidence.

The ten PNG images of this run were compared too (all byte-identical to the
October ones) but are not kept here.

## How it compares with October

| | Demo A, Oct (3.14.6) | Demo A, Dec (3.15.2) | Demo B, Oct (3.14.6) | Demo B, Dec (3.15.2) |
|---|---|---|---|---|
| Seed, evaluations | 42, 300 | 42, 300 | 42, 300 | 42, 300 |
| Best fitness | 132.083261 | 132.083261 | 4.648772 | 4.648772 |
| Novelty | 0.436659 | 0.436659 | 0.582946 | 0.582946 |
| `cv_min` first → last | 52.98781 → 17.91674 | 52.98781 → 17.91674 | 2.3572556687 → 1.3512278910 | 2.3572556687 → 1.3512278910 |
| Failures revealed | 0 (bar 150) | 0 (bar 150) | 0 (bar 6) | 0 (bar 6) |
| Search time (`Execution time`) | 68.831517 s | 44.108335 s | 3.371929 s | 1.823556 s |
| Runner wall time (`total wall time`) | 85.5 s | 46.7 s | 5.9 s | 2.6 s |

Identical means identical to the last digit: the stats, convergence and test-case
JSON files are byte-identical to the October ones apart from line endings (all
five test cases of each suite included), and the two logs match line for line once
timestamps, dates and the two timing lines are masked. The whole process, Python
start-up included, took 49.8 s (Demo A) and 5.1 s (Demo B) by stopwatch. The
timings come from a different PC, so the difference cannot be credited to Python
3.15.
