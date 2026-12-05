# AI_USAGE.md — AI usage log for the AmbieGen course deliverable (Topic 4)

Required format per the course topic: **tool · purpose · prompt · result ·
edits · validation**. This file logs every use of AI tooling that contributed
to `TSS_Course_Presentation.pptx`, `TSS_Course_Documentation` (`.md`, `.docx`,
`.pdf`), `research.md`, `demo-run.md`, `demo-script.md`, `runners/`, and
`evidence/`.

**Names.** On 2026-12-05 the presentation and its tooling were renamed:
`deck.pptx` → `TSS_Course_Presentation.pptx`, `build_deck.py` →
`build_presentation.py`, `qa_deck.py` → `qa_presentation.py` (tests likewise).
Entries 1–6 describe the work as it was done and keep the names in use then.

**Honest scope statement.** This deliverable was produced *with* an AI coding
agent under team direction: the agent (ZCode CLI agent, powered by the GLM
model, driving a local Python 3.14 toolchain) did the source verification,
wrote and executed the runners, and generated the deck and documentation.
For entries 1–5 no other AI tools (ChatGPT, Copilot, Gemini, …) were used; the
later work of entries 6–9 (2026-12-05) was done with Claude (Anthropic) and is
logged the same way. No AI tool was
used to *run experiments autonomously beyond the commands logged below* —
every optimization run is the AmbieGen-tool's own NSGA-II implementation,
executed with a fixed seed, with its raw output preserved under `evidence/`
(for the Python 3.15 re-run of entry 9: its logs and JSON; its ten images are
byte-identical to the October ones and were not kept).
The team directed the work, chose the "Mountain Pass" scenario parameters,
reviewed every artifact, and is responsible for its content.

---

## Usage log

### 1. Source research and verification

| Field | Content |
|---|---|
| **Tool** | ZCode AI coding agent (GLM model) with web-fetch of the arXiv abstract + full HTML and a local shallow clone of the AmbieGen-tool repo (`git clone --depth 1`, 2026-10-16). |
| **Purpose** | Build a verified knowledge base for the talk: what AmbieGen is, its algorithms, fitness/novelty definitions, paper results, and repo rough edges — every claim tied to `paper §X` or `repo path:line`. |
| **Prompt** (paraphrased task given to the agent) | "Course topic: automatic search-based test case generation for autonomous systems with AmbieGen. Study the paper (arXiv 2301.01234) and the tool repo; verify claims against the actual code; produce a research knowledge base. The presentation must document AI usage (AI_USAGE.md: tool, purpose, prompt, result, edits, validation) and include a bibliography." |
| **Result** | `research.md` (8 sections, source index in §8). Notable verified findings: the README's `--algo` flag does not exist (real flag `--algorithm`, `optimize.py:58`); `requirements.txt` omits scipy/matplotlib/descartes; pymoo must be pinned to 0.6.0; no "smart home" case study exists in paper or repo (§1 warning). |
| **Edits** | Team reviewed the knowledge base; the §1 "smart home" warning and the §6 new-SUT recipe were kept explicitly because the course asks for a team case study. |
| **Validation** | Every code claim in `research.md` carries a `path:line` citation into the local clone (e.g. `vehicle_problem.py:64`, `optimize.py:58`); paper claims cite fetched arXiv HTML sections; the CLI claims were checked live via `python optimize.py --help` (§7). |

### 2. Environment setup and smoke runs

| Field | Content |
|---|---|
| **Tool** | ZCode agent driving the shell (Windows, Python 3.14.6, cmd/bash). |
| **Purpose** | Make the cloned tool actually run on this machine and learn its real failure modes. |
| **Prompt** | "Install and run AmbieGen-tool locally; record exactly what works and what breaks on this Python." |
| **Result** | Pinned `requirements.txt` fails on Python 3.14 (`Shapely 1.8.4` does not build); working set: `pymoo==0.6.0` + current shapely/pandas/numpy/scipy/matplotlib/descartes; pymoo ≥ 0.6.1 crashes the repo (`KeyError: 'algorithm'`); vehicle image rendering crashes under shapely ≥ 2 (`descartes/patch.py:63 IndexError`). All recorded in `research.md` §7 and `demo-run.md` §0. |
| **Edits** | None — raw observations. |
| **Validation** | The failing commands and their exact error text are quoted in `demo-run.md` §0; the working install line is the one the runbook uses. |

### 3. Case-study runner scripts and evidence capture

| Field | Content |
|---|---|
| **Tool** | ZCode agent writing and executing `runners/run_builtin_robot.py` and `runners/run_team_vehicle.py` (the team supplied the "Mountain Pass" parameter choices: `max_len` 30→12, `min_angle` 10→25, failure threshold 5→6). |
| **Purpose** | Run (a) the built-in robot case study and (b) the team "Mountain Pass" scenario, both NSGA-II, seed 42, bounded budget pop 20 × 15 gens, suite of 5; capture logs, stats, test cases and images as graded evidence. |
| **Prompt** | "Run both case studies without modifying any repo file; save outputs under evidence/ and write the scenario diff." |
| **Result** | Builtin run: 85.5 s wall clock, best A* path 132.1, novelty 0.437. Team run: 5.9 s, best lane deviation 4.649 (bar 6), cv_min 2.357→1.351, novelty 0.583. Artifacts: `evidence/builtin/`, `evidence/team/` (run logs, stats/conv JSON, test-case JSON, 5 PNGs each, `team_scenario_config.json`, `evidence/team/README.md`). |
| **Edits** | Team chose the scenario parameters and failure threshold; agent implemented them via runtime config patch + `MountainVehicleProblem2Obj` subclass (zero repo files modified) and a matplotlib road renderer replacing the crashing descartes path. |
| **Validation** | Both runs executed to completion on 2026-10-16 with `random_seed=42`; raw stdout preserved in `evidence/*/run_log.txt`; numbers on the slides were copied from those logs. A later accidental re-import (critic round 1, see §5) regenerated the date-prefixed working folders inside `AmbieGen-tool/` — verified **byte-identical** to the graded `evidence/` copies (deterministic seed), so graded artifacts are unaffected. |

### 4. Deck generation and QA

| Field | Content |
|---|---|
| **Tool** | ZCode agent generating `build_deck.py` (python-pptx 1.0.2; method follows the pptx skill: palette, sandwich structure, one motif, source line per slide) and `qa_deck.py` (overflow/placeholder/bounds checker). |
| **Purpose** | Produce the 20-slide, two-presenter deck `deck.pptx` plus the demo runbook `demo-run.md` and minute-by-minute `demo-script.md`. |
| **Prompt** | "Build the presentation: two presenters × 10 min, every key figure backed by paper/repo/evidence, live-demo pointers included." |
| **Result** | `deck.pptx` (native charts for the paper's 9-vs-2 and 14-vs-9 results and our convergence curves, embedded evidence images), `demo-run.md`, `demo-script.md`. |
| **Edits** | Team reviewed slide content against the rubric. Round-1 critic fixes applied (see §5): full 7-segment tc0 genome on slide 7, explicit scope note on slide 15, new References slide 19. |
| **Validation** | `python build_deck.py` regenerates the deck deterministically; `python qa_deck.py` reports no overflow/placeholder/bounds issues; the deck is re-opened with python-pptx after every rebuild (slide count and spot-checked text asserted). |

### 5. Round-1 critic fixes (2026-10-16, this pass)

| Field | Content |
|---|---|
| **Tool** | ZCode agent (GLM model). |
| **Purpose** | Repair the five findings from the round-1 presentation critic. |
| **Prompt** | "Fix the course deliverable: (1) AI_USAGE.md missing — create it; (2) team case study reuses the built-in SUT — make the scope explicit; (3) slide 7 shows a 5-element prefix of a 7-element genome — show it verbatim; (4) run_builtin_robot.py runs at import — add a `__main__` guard; (5) no references slide — add one. Re-verify the deck opens via python-pptx." |
| **Result** | This file; scope note added to slide 15 and `research.md` §6; slide 7 now shows tc0's full 7 segments; `runners/run_builtin_robot.py` guarded; References slide added (deck now 20 slides); `demo-script.md` slide references updated. |
| **Edits** | All edits listed above are AI-made and team-visible in this pass. |
| **Validation** | Receipts: import test `.venv/Scripts/python.exe -c "import run_builtin_robot"` completes in ~1.3 s without running the optimization; deck rebuilt and re-opened via python-pptx (20 slides; slide 7 genome text matches `evidence/team/16-10-2026_team_tcs_nsga2/16-10-2026-tcs.json` tc0 exactly); `qa_deck.py` clean; working folders byte-compared against `evidence/`. |

### 6. Deck redesign and evidence re-check (2026-12-05)

| Field | Content |
|---|---|
| **Tool** | Claude (Anthropic; model "Claude Fable 5.2") in an agent session with a Linux sandbox: a clone of this repository, a read-only clone of `swat-lab-optimization/AmbieGen-tool` (HEAD `30b452f`, 2023-07-20 — unchanged since the 2026-10-16 clone), web fetch for the paper and the bibliography, Python 3.15.2 with python-pptx 1.0.2, lxml 6.2.1 and Pillow 13.0.0 from PyPI (the committed `deck.pptx` is built with exactly these), LibreOffice for rendering. **AmbieGen itself was not executed in this pass** — no new experiment was run and nothing under `evidence/` was touched. |
| **Purpose** | Replace the first, machine-laid-out `deck.pptx` with a presentation-quality deck (same 20-slide map, so `demo-script.md` stays valid), add speaker notes on every slide, and re-check every figure the slides quote against `evidence/`, the paper and the tool's code. |
| **Prompt** (verbatim) | "for tss https://github.com/Prekzursil/tss course add proper presentation pptx" — then, after seeing the first build: "remove presenters only write somewhere the 2 members Andrei Mihai  VISALON and Antonio LIPAN" — and finally: "make sure everything is on latest pyhon 3.15 everything green PR then merge to main" — and, for the follow-ups: "handle the still open items as well" |
| **Result** | `build_deck.py` rewritten and `deck.pptx` regenerated: an "asphalt + amber" theme written into the file, four layouts with real title placeholders, PowerPoint sections for the two parts, native vector drawings of test case 0 of both runs (maze + A* path, road + car path), native charts and tables, large crops of the evidence images with alt text, speaker notes carrying the minute marks of `demo-script.md` on all 20 slides, a five-entry bibliography and an AI-usage box on slide 19. Every figure of our own runs - in titles, slide text and notes - is read from `evidence/` at build time; figures from the paper and the tool's code are constants with their source on the slide. New `tests/test_build_deck.py` (8 tests; one of them fails when the committed `deck.pptx` no longer matches a fresh build). Addenda in `research.md` §1, §4 and §8. |
| **Edits** | Content changes relative to the previous deck, all AI-made in this pass and listed here for team review before presenting: (a) the paper's "150 × 200" configuration is presented as its *example* configuration (§2.3) — the paper does not state the population used in the §3 experiments; (b) the smart-thermostat case study is credited to the 2022 approach paper (reference [2]), not to the tool; (c) the robot mutation repeats 2–5 times (`robot_mutation.py:26`), the vehicle one 1–3; (d) "pymoo 0.6.1+" is worded as "a newer pymoo (0.6.2 in our test)", which is what `research.md` §7 actually observed; (e) part titles shortened ("How AmbieGen works" / "AmbieGen at work"); (f) the closing slide no longer prints `cd tss\course-ambiegen` — it says "from the course folder" and points to `demo-run.md` §0; (g) at the team's request (second prompt) the deck no longer assigns parts to "Presenter 1 / Presenter 2": the cover names the two team members (`TEAM` at the top of `build_deck.py`), the parts are labelled by number and minutes only, and the speaker notes keep their minute marks without a presenter label — `demo-script.md` followed (fourth prompt): its two headings no longer name a presenter; (h) Python 3.15 (third prompt): `tss-ci` first gained 3.15 legs next to 3.10 and 3.12 and then, once the `main` ruleset required the 3.15 legs instead, dropped the two older ones; the `quality` gate runs on 3.15, the platform-rendered `ci.yml` and `ci-fragments/` carry 3.15 too, and the generator now names the notes master in `presentation.xml` itself — stock python-pptx leaves that list out; (i) `demo-run.md` §0 gained a dated note that its `pip install` line resolves on Python 3.15.2 (Linux) — an install check only, the tool was not executed; (j) reference [5] on slide 19 joins its two entries with a semicolon instead of a middle dot, which the Selawik render left alone at a line end. |
| **Validation** | (1) `python build_deck.py` → `built deck.pptx: 20 slides, qa_deck clean`; two consecutive builds are byte-identical. (2) Geometry checks that run inside every build (`verify_geometry`): the maze walls are derived from the tc0 genome; the drawn A* path has exactly the logged fitness (132.0832611207) and touches no wall; the suite novelty recomputed from the saved genomes equals `stats.json` (0.5829459429); the traced road reproduces the logged deviation of tc0 (4.66 traced vs 4.649 logged). (3) One-off cross-checks outside the build: an independent A* (written for this pass, not AmbieGen code) reproduces the logged path length of all five robot tests and lies on the red path of the evidence PNGs (354/354 sample points for tc0); the robot suite novelty recomputes to 0.4366591540 = `stats.json`. (4) Paper numbers re-read from the arXiv HTML (§3: 9 vs 2; 14 / 14 / 9; 30 runs; 2-hour budget); bibliography entries checked against Crossref, DBLP and the publishers' pages; upstream `file:line` citations re-read at HEAD `30b452f`. (5) `python -m pytest --cov --cov-branch` → 246 passed, 100% line + branch, on Python 3.10, 3.13 and 3.15.2 (Linux); `lab/run_lab.sh all` on 3.15.2 → `ALL TSS LAB CHECKS PASSED`; decks built on 3.10, 3.13 and 3.15.2 have identical parts; `ruff check` + `ruff format --check` (0.15.17) and `basedpyright --warnings` (1.39.8) clean; the pptx passes OOXML schema validation; all 20 slides were rendered with LibreOffice and inspected, first with the sandbox's substitute fonts and then with Selawik, Microsoft's open-source replacement for Segoe UI (Consolas still substituted). **Not verified in this entry:** rendering in Microsoft PowerPoint itself (no Office in the sandbox); entry 8 checked it in PowerPoint 2021 — still open the presentation once on the demo laptop before the talk. The AmbieGen runs under `evidence/` stay as logged on Python 3.14.6; the tool was not re-run on 3.15. |

### 7. Presentation renamed, team documentation, open pull requests (2026-12-05)

| Field | Content |
|---|---|
| **Tool** | Claude (Anthropic; model "Claude Fable 5.2"), the same agent session as entry 6. The Word file was written with a docx-js script, which is not kept in the repository. The PDF was first converted with LibreOffice (Calibri rendered with the metric-compatible Carlito); since entry 8 it is exported from Microsoft Word itself, with the real Calibri and Consolas embedded. |
| **Purpose** | Call the presentation a presentation (file, scripts, tests, slide wording); write a short briefing that brings the whole team up to speed, as Word and PDF; land the open pull requests. |
| **Prompt** (verbatim) | "also make sure the presentwtion is named presentation not deck, that theres also a docx and pdf for it along with a explination in detail of the project 101 for the rest of the team so they are up to speed so they understand everything that happened and nothing is confusing or misunderstood an entire explination as short but thorough as possible. handle all other open PRs make green and merge" |
| **Result** | The renames listed under **Names** above; inside the generator the class `Deck` is now `Talk`; the slide text says "presentation" instead of "deck" (slide 2 and its notes, slide 19). New `TSS_Course_Documentation.md` / `.docx` / `.pdf`, five pages: the assignment, AmbieGen in plain words, what we ran, the timeline, two corrections, the slide map, the demo steps, the file map, open items, expected questions and a glossary. `demo-run.md` and `demo-script.md` use the folder name `course`. New `tests/test_documentation.py` (4 tests). The README's test total is corrected to 250. Dependabot pull requests #25 and #26 were brought up to date and merged once green. With the Python 3.10 and 3.12 checks retired (entry 6, point h), the briefing's timeline, open items and version note say that the checks run on Python 3.15. |
| **Edits** | All AI-made, for team review: the briefing's wording and its choice of what matters; the folder name in the two demo documents (`course-ambiegen` → `course`, the repository's name for it). |
| **Validation** | `tests/test_documentation.py` compares the briefing's run figures with `evidence/` and its file map with the folder, and checks that the Word copy has the same words as the Markdown copy. The Word file passes OOXML schema validation; all five pages of the PDF were rendered and read. After the rename the presentation differs from the previous build only in the reworded parts (`slide2.xml`, `notesSlide2.xml`, `slide19.xml`) and the document properties. `python -m pytest --cov --cov-branch` → 250 passed, 100% line + branch, on Python 3.15.2, 3.13 and 3.10; `ruff` and `basedpyright` clean. **Not verified in this entry:** the Word file in Microsoft Word itself; entry 8 checked it in Word 2021, which kept the five pages only after a line-spacing fix. |

### 8. Presentation and briefing checked in Microsoft Office (2026-12-05)

| Field | Content |
|---|---|
| **Tool** | Claude Opus 5.5 (Anthropic) through Claude Code, on the owner's Windows 11 PC, which has Microsoft Office ProPlus 2021 (PowerPoint and Word 16.0.14334) and the real Segoe UI, Calibri and Consolas; Python 3.15.2 with python-pptx 1.0.2, python-docx 1.2.0 and pypdf 7.2.0. PowerPoint and Word ran only through two helper scripts that open a file read-only: one measures every text frame against its box and exports the slides as 1920 × 1080 PNG images, the other prints Word's page count and exports a PDF/A. **AmbieGen was not executed** in this pass and nothing under `evidence/` changed. |
| **Purpose** | Make the presentation and the briefing presentable exactly as Microsoft Office shows them, acting on a check of both files in real PowerPoint and Word: on slide 13 two text boxes too short for their text and gridlines through the data labels; a chart axis title drawn in Arial (slides 14 and 16); a timing on slide 17 that seemed to contradict slides 14 and 16; no colour key for the road images (slide 16); one-word last lines and small misalignments; and a briefing that Word laid out on six pages (seven at commit `7289118`), not five. |
| **Prompt** (paraphrased) | "Make both course presentations and their Word and PDF documents fully presentable, with no gaps, verified in real Microsoft Office" — with the findings of the Office check as the list of fixes, and then the findings of the review in point 5 under **Validation**. |
| **Result** | `build_presentation.py` changed and `TSS_Course_Presentation.pptx` rebuilt: slide 13's column charts lose their gridlines and axis labels (every column shows its value) but share one scale, so equal values stand equally tall, and its heading boxes fit their three lines; the axis title on slides 14 and 16 is set in Segoe UI and no gridline crosses their end labels; slide 16's captions carry a colour key in the image's own colours and the tc1 crop keeps the road off the image edge; slide 14's maze crops stay inside the plot's axes, so no tick marks show along their edges; balanced line breaks for the two section subtitles and for long lines on slides 9, 13, 15, 17 and 18; no-break spaces keep references, dates and tolerances together (slides 6, 10, 19); the row labels of slide 7 share their chip's baseline; the timeline, the novelty chips and the "4.65" labels sit on the grid (slides 1, 2, 9, 10) and slide 12's road is centred; curly apostrophes; code tokens such as `cv_min`, `--help` and `requirements.txt` in Consolas. `qa_presentation.py` counts a soft line break as a new line (one new test; README and CONTRIBUTING give the new counts, 251 tests and 19 QA tests). Briefing: the default line spacing in `word/styles.xml` goes from 1.15 (`w:line="276"`) to 1.03 (`w:line="247"`), so Word lays it out on five pages, as the earlier PDF had; in `word/document.xml` only the status of the PowerPoint item under "Still open" changed (point j below, in the `.md` copy too), the document properties already carried the real title and authors, and `TSS_Course_Documentation.pdf` is now exported from Word as PDF/A. |
| **Edits** | Wording changes on the slides and in the briefing, all AI-made, for team review: (a) slide 17's "Cheap fitness" reads "300 evaluations in 3–69 s of search on a laptop" and slide 5 adds "of search time" — both are search times from the run logs, not the 86 s and 5.9 s wall clock of slides 14 and 16, and both are still read from the evidence; (b) slide 5: "The paper runs the generated scenarios there"; (c) slide 8: "The baseline for every comparison."; (d) slide 9: "A* plans the shortest route around walls."; (e) slide 10: "Near-duplicates (novelty < 0.2) are removed."; (f) slide 15's third row is labelled `failure_threshold`, the key in `team_scenario_config.json`, instead of "failure bar"; (g) slide 16's captions read "tc0 · deviation 4.65 · ● car ● road" instead of "tc0 · lane deviation 4.65 (zoomed)"; (h) slide 17: "our scenario needed one runtime patch, one subclass"; (i) slide 18's third "if we had more time" item starts its own line instead of following a "·"; (j) the briefing's section 9 gives the status of the PowerPoint item as "Not done on the demo laptop. On 5 December 2026 it was checked in PowerPoint 2021 with the real Segoe UI and Consolas (AI_USAGE.md, entry 8)." instead of saying that it was checked only with LibreOffice and substitute fonts. |
| **Validation** | (1) `python build_presentation.py` → `built TSS_Course_Presentation.pptx: 20 slides, qa_presentation clean`; a fresh build matches the committed file part for part. (2) PowerPoint 2021: 0 measured issues on the 20 slides (2 before, slide 13's heading boxes 6.96 pt too short); every slide exported at 1920 × 1080 and inspected; on slide 7 the label and chip baselines measured in the images are 0–1 px apart (5–6 px before); on slide 13, in a 3840 × 2160 export, both 9s are 268 px tall (357 and 268 px while the two charts had different scales). (3) Word 2021: 5 pages (6 before on this revision); the PDF has 5 pages, 13 heading bookmarks, title and author, and every font embedded (Calibri, Consolas, and ArialMT, which draws only the space after each list marker); all five pages were read. (4) The quality gate as CI runs it: ruff 0.15.17 `check` and `format --check` clean, basedpyright 1.39.8 `--warnings` 0 errors and 0 warnings, `python -m pytest --cov --cov-branch --cov-fail-under=100` with pytest 9.1.1 and coverage 7.16.2 → 251 passed, 100% line + branch; the `tss-ci` compile check and test step on Python 3.15.2 the same. (5) An independent review of the first two commits by a second Claude Code agent found four more points, fixed in a third commit: the two charts on slide 13 kept different scales (0–12 and 0–16) once their axis labels were gone; the briefing still said that the presentation had been checked only with LibreOffice; the maze crops on slide 14 still showed the plot's tick marks; and the generator typed its no-break space and non-breaking hyphens as invisible characters, now written as the escapes `\u00a0` and `\u2011`, which on their own leave the built file unchanged. **Not verified:** the demo laptop itself (its Office version and fonts) — open the presentation there once before the talk. |

### 9. Both demos run on Python 3.15 (2026-12-05)

| Field | Content |
|---|---|
| **Tool** | Claude Opus 5.5 (Anthropic) through Claude Code, on the owner's Windows PC (Windows 11 Pro, Intel Core i7-6700), 2026-12-05: CPython 3.15.2 (managed by uv), a fresh `python -m venv` with pip 26.3, a fresh clone of `swat-lab-optimization/AmbieGen-tool` at `30b452f` (unmodified, still the upstream HEAD), python-docx 1.2.0 for the Word file and Word 2021 only through the read-only export helper of entry 8. Unlike entries 6–8, this pass executed AmbieGen itself. |
| **Purpose** | Answer, with evidence, whether the live demo of the presentation (`demo-run.md` §1 and §2) runs on Python 3.15, and record the answer for the team, while the slides keep the October 3.14.6 figures. |
| **Prompt** (paraphrased task given to the agent) | "Does the AmbieGen live demo of the TSS course presentation run on Python 3.15? Install the `demo-run.md` §0 dependency line into a 3.15 venv, run §1 and §2 exactly as written, compare the results with the October evidence and record the answer; do not change `evidence/builtin`, `evidence/team` or any slide." |
| **Result** | **Yes.** The §0 line installed with exit code 0 in 92.3 s: `pymoo 0.6.0, shapely 2.2.0, pandas 3.1.2, numpy 2.5.5, scipy 1.18.1, matplotlib 3.11.2, descartes 1.1.0`, all of them wheels except pymoo 0.6.0, which has no wheel for 3.15 (cp37–cp310 only) and was built from `pymoo-0.6.0.tar.gz` as pure Python (`No module named 'Cython'` → `Plain Python installation succeeded.`), the same uncompiled pymoo the October logs show. Demo A and Demo B ran with exit code 0: `total wall time` 46.7 s and 2.6 s (October: 85.5 s and 5.9 s; search 44.108335 s and 1.823556 s against 68.831517 s and 3.371929 s), on a different PC, so the timings say nothing about 3.15 itself. With seed 42 every result equals the October runs: the 300 evaluations, the suite fitness (best 132.083261 and 4.648772), the novelty (0.436659 and 0.582946), the `cv_min` columns (52.99 → 17.92 and 2.357 → 1.351), the five test cases of each suite and zero failures; the stats, convergence and test-case JSON are byte-identical apart from line endings, the logs differ only in timestamps, dates and timings, and the ten PNG images are byte-identical (compared, not kept). |
| **Edits** | All AI-made, for team review: `demo-run.md` §0, whose dated Python 3.15 note ("checked, not run") now says what was run and what came out and still says that the figures are the 3.14.6 runs; new `evidence/py315-check/` (the two run logs, the stats/conv/tcs JSON and the scenario file the runs wrote, `versions.txt`, `comparison.txt` and a `README.md` saying that no slide figure comes from it); in the briefing, the status of "Runs on Python 3.15" under "Still open", in the `.md`, in the `.docx` (only that paragraph, edited with python-docx; the rest of the package is byte-identical) and in the `.pdf`, exported again from Word. No slide, runner, test or file under `evidence/builtin` and `evidence/team` changed. The runs used copies of the two runners whose only change is the output folder (a scratch `runs` folder instead of `AmbieGen-tool/` and `evidence/team/`); the copies are not committed. |
| **Validation** | (1) `evidence/py315-check/comparison.txt`: both runs read with `build_presentation.load_run`, as the presentation reads the evidence, and compared field by field with October; `verify_geometry`, the slide drawings' own check, passes on them as well. (2) Word 2021: 5 pages; the PDF has 5 pages, 13 bookmarks, title and author, and every font embedded; only page 4 changed (two more lines in the table). (3) As CI runs it, on CPython 3.15.2 with pytest 9.2.0, pytest-cov 7.1.0 and coverage 7.18.0: compile check of 19 files clean; `python -m pytest --cov --cov-branch` → 251 passed, 100% line + branch; ruff 0.15.17 `check` and `format --check` clean; basedpyright 1.39.8 `--warnings` 0 errors and 0 warnings. **Not verified:** the demo laptop itself; the runs recorded there are still the 3.14.6 ones of 2026-10-16. |

---

## What was NOT AI-generated

- The experimental *results* themselves: every number in the presentation comes from
  NSGA-II runs of the unmodified AmbieGen-tool code (seed 42), preserved in
  `evidence/`. The AI wrote the driver scripts, not the search algorithm.
- The "Mountain Pass" scenario design (which parameters to tighten and why)
  was the team's decision, implemented by the agent as directed.

## Reproducing the validation

```bat
cd tss\course
python build_presentation.py             :: rebuild TSS_Course_Presentation.pptx (audits it too)
python qa_presentation.py                :: overflow / placeholder / bounds check
python -m pytest tests                   :: QA-gate, fresh-build and documentation tests
.venv\Scripts\python.exe runners\run_builtin_robot.py   :: Demo A (~86 s)
.venv\Scripts\python.exe runners\run_team_vehicle.py    :: Demo B (~6 s)
```
