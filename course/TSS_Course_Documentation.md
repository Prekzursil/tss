# AmbieGen course project: presenter's documentation

*The complete end-to-end documentation: what we present, what we built, what happened and what is left to do — written to be read alongside the slide deck*

TSS (Testarea Sistemelor Software) · Course topic 4 · FMI, Master IS, 2026–2027  
Team: Andrei Mihai VISALON, Antonio LIPAN · Status on 16 December 2026

The same text is available as `TSS_Course_Documentation.pdf` and `TSS_Course_Documentation.docx`.

> **The short version**
>
> - We present **AmbieGen**, a tool that searches for difficult test scenarios for autonomous systems. The talk lasts 20 minutes, has two parts and runs the tool live twice.
> - Everything is in the `course/` folder of the repository `Prekzursil/tss`: the presentation, the demo instructions, the saved output of our runs and the research notes.
> - Our own contribution is a new road scenario, **“Mountain Pass”**, for the tool's lane-keeping car.
> - Neither of our two runs produced a failing test, and the slides say so. With our small search budget that is the expected and honest result.
> - Decided on 16 December 2026: Andrei presents Part 1, Antonio presents Part 2, and the contribution is 50 % each.
> - Still to do before the talk: open the presentation once in PowerPoint on the demo laptop, and rehearse both parts with a timer against the minute marks in the speaker notes.

## How to read this document

This document and the slide deck (`presentation.pptx`) are one package built to serve both audiences at once: the deck is what the audience sees, this document is what the two presenters study from. It assumes no background in search-based testing; every term the slides use is spelled out in the plain-language guide below.

- Read it in this order: this document (once, fully), then the deck with its speaker notes open, then `demo-run.md` (the verified setup runbook) and `demo-script.md` (the minute-by-minute demo script for Part 2).
- Every figure in this document names its source: a file under `evidence/` (our own logged runs), a section of the paper, or a `file:line` citation into the AmbieGen-tool source. If any sentence here disagrees with `evidence/`, the evidence is right.
- The two presenters are named in section 7 (who presents what) and section 13 (the contribution declaration). The speaker notes of every slide carry the minute at which the slide should come up; PowerPoint shows them in Presenter View.
- The demo commands are collected in section 9, with the fallback plan for a failed live demo.

## Plain-language guide: every term the slides use, and why it is needed

This section is a reference you can read aloud. It assumes no background in software testing. Every abbreviation used in the deck is written out in full the first time it appears there, and each entry says why the term matters in this project.

Quick reference — one line per term; the full explanation of each follows below.

| Term | Full name | In one line |
|---|---|---|
| Scenario, test case, genome | — | One environment the system is tried on; the slides use the three names interchangeably |
| Simplified model | also cheap model, surrogate | A fast stand-in for the real simulator, used to score tests during the search |
| Fitness | — | How close a test comes to a failure; higher is harder for the system |
| Failure bar | — | The fitness above which a test counts as revealing a fault |
| `cv_min` | constraint violation, minimum | The smallest distance to the failure bar in the current generation |
| Novelty | — | How different a test is from the best ones; 0 means identical, 1 means nothing in common |
| GA | genetic algorithm | A search that improves a population of candidates by selection and variation |
| NSGA-II | Non-dominated Sorting Genetic Algorithm II | A GA that optimises several objectives at once; here fitness and novelty |
| Front of trade-offs | Pareto front | The set of candidates where improving one objective costs the other |
| Population, generation | — | The tests alive in one round of the search, and one round itself |
| Crossover, mutation | — | The two operators that produce new candidates from existing ones |
| Sampling | — | How the first population of random but valid tests is built |
| Pymoo | — | The Python optimisation library that AmbieGen is built on |
| LKAS | Lane Keeping Assist (System) | The car function under test in the vehicle case study |
| SBST | Search-Based Software Testing | The field and the workshop that runs the tool competition the tool won |
| A* | A-star planner | The shortest-path algorithm that plans the robot's route through a maze |
| Seed | — | The number that fixes the random choices, so that a run can be repeated exactly (42) |
| Evidence | — | The recorded output of a run: log, statistics, genomes, images |

### Term 1 — Scenario, test case, genome, solution: one candidate

- Spelled out: the slides say *test case*, *genome*, *scenario* and *solution* for the same thing — one environment the system is tried on.
- In everyday words: one exam question for the system. For the robot it is a list of walls; for the car it is the shape of a road. Written down, it is just a short list of small integer triples.
- Why it matters here: the whole method rests on a test being *writable as numbers*. Numbers can be sampled, crossed over, mutated and scored automatically.
- The result in this project: the robot genome is 39 triples `[type, size, x]`; the vehicle genome is 7–10 triples `[type, length, angle]` in our suite (`evidence/*/16-10-2026-*tcs_nsga2/16-10-2026-tcs.json`).

### Term 2 — Simplified model, cheap model, surrogate

- Spelled out: three names for the fast stand-in that scores a test *during* the search, instead of the full simulator.
- In everyday words: a flight simulator next to a real aeroplane. It is not the real thing, but it is cheap enough to fly thousands of times, and failures on it point at where to look.
- Why it matters here: our 300 evaluations took 68.8 s of search time for the robot and 3.4 s for the vehicle (the `Execution time` lines of `evidence/builtin/run_log.txt` and `evidence/team/run_log.txt`); a full simulator needs minutes per scenario.
- The honest limit: all our own numbers are surrogate numbers; no run of ours was validated on a full simulator (the tool does not ship a working full-simulator pipeline — its BeamNG code is commented out).

### Term 3 — Fitness

- Spelled out: fitness is objective one of the search: how close this scenario brings the system to a failure, measured on the simplified model.
- In everyday words: a difficulty score for one exam question.
- Why it matters here: it is what the search maximises. Robot: the length of the route the A* planner is forced to take around the walls — a longer forced detour is a harder maze. Vehicle: the largest distance between the simulated car and the nearest road way-point.
- The result in this project: 132.1 cells for robot test case 0; a lane deviation of 4.649 map units for vehicle test case 0 (`evidence/*/16-10-2026_*stats_nsga2/16-10-2026-stats.json`, `run0.fitness[0]`).

### Term 4 — Failure bar (fault-revealing)

- Spelled out: the threshold above which a test counts as *fault-revealing*.
- In everyday words: the pass mark, seen from the other side — the point where the question becomes so hard the system fails it.
- Why it matters here: it turns a score into a verdict. Robot: a forced path above 150 cells (almost three times the ~52-cell corner-to-corner diagonal). Vehicle: a lane deviation above 5 map units; our “Mountain Pass” scenario raises that to 6.
- Sources: `ambiegen/problems/robot_problem.py:43` and `vehicle_problem.py:64`; the paper calls such scenarios *critical* (§2, §3).

### Term 5 — The constraint G and `cv_min`

- Spelled out: the search treats the failure bar as a constraint `G = bar − fitness` that becomes 0 or less when a failing test is found; `cv_min` is the smallest G in the current population — the column Pymoo prints per generation.
- In everyday words: “how far the best candidate still is from failing the system”.
- Why it matters here: during the live demos the audience watches this one number fall generation by generation; that is the search closing in on the bar.
- The result in this project: falls from 52.99 to 17.92 (robot) and from 2.36 to 1.35 (Mountain Pass) over 15 generations (`cv_min` column of both `run_log.txt` files).

### Term 6 — Novelty

- Spelled out: objective two of the search: how different a test is from the other candidates.
- In everyday words: a distance between two exam questions. Two elements match when they sit at the same position, have the same type and a near-equal value; novelty is 1 minus the share of matching elements (a Jaccard-style distance on the genomes).
- Why it matters here: with fitness alone the suite would collapse into ten copies of the same nasty scenario; novelty keeps the suite diverse, and diverse suites find more kinds of failure.
- The result in this project: suite novelty 0.437 (robot) and 0.583 (Mountain Pass) — the tool's “average diversity”, recomputed from the saved genomes and equal to `stats.json` (`ambiegen/solutions/vehicle_solution.py:64-101`).

### Term 7 — GA: genetic algorithm

- Spelled out: GA stands for genetic algorithm.
- In everyday words: a search that keeps a population of candidates, repeatedly selects the better ones, recombines and randomly changes them — like breeding exam questions instead of writing them.
- Why it matters here: it is one of the three algorithms the tool registers (the `ga` key), and the machinery NSGA-II builds on.

### Term 8 — NSGA-II: Non-dominated Sorting Genetic Algorithm II

- Spelled out: NSGA-II stands for Non-dominated Sorting Genetic Algorithm II (Deb et al., 2002 — reference [5] on slide 19).
- In everyday words: a genetic algorithm for *several* goals at once. It keeps a population of candidates, selects, crosses over and mutates, and retains those that are good on *either* objective instead of crowning one winner.
- Why it matters here: it is the tool's default algorithm and the one both our runs use — it optimises fitness and novelty together.
- On the slides: expanded in plain language on slide 5 (below the pipeline) and slide 8 (the amber card).

### Term 9 — Front of trade-offs (Pareto front)

- Spelled out: the *front* (the Pareto front) is the set of trade-off candidates where you cannot improve one objective without losing the other.
- In everyday words: with two goals there is no single best answer but a whole shelf of best compromises — very critical, very diverse, or in between.
- Why it matters here: it is why the search returns a *suite* of five scenarios rather than one winner (slides 8 and 10).

### Term 10 — Population, generation, evaluation

- Spelled out: the population is the set of candidates alive in one round of the search; one round is a generation; one scoring of one candidate is an evaluation.
- In everyday words: a class of questions, one teaching period, and one marked script.
- Why it matters here: the budget language of the talk — 20 tests per generation, 15 generations, 300 evaluations, seed 42 — is exactly this. The tool's shipped defaults are 100 × 100 = 10,000 evaluations (`config.py:2`).

### Term 11 — Crossover and mutation

- Spelled out: the two operators that make new candidates. Crossover cuts two parents at one point and swaps the tails; mutation either exchanges two elements of one genome or changes one.
- In everyday words: combining two questions into a new one, and typos that occasionally help.
- Why it matters here: these operators, not luck, drive the improvement visible in the convergence charts of slides 14 and 16. Applied with probabilities 0.9 and 0.4 (`vehicle_crossover.py:25-54`, `vehicle_mutation.py:17-72`).

### Term 12 — Sampling and duplicate removal

- Spelled out: sampling builds the first population of random but *valid* tests; near-duplicates (novelty below 0.2) are removed from the population in every generation.
- In everyday words: writing the first worksheet by dice, then throwing away photocopied questions.
- Why it matters here: validity matters because an invalid road scores 0 and wastes evaluations; duplicate removal is where the novelty objective bites (`duplicate_rem.py:12-20`).

### Term 13 — Pymoo

- Spelled out: Pymoo (lowercase package name `pymoo`) is the open-source Python multi-objective optimisation library AmbieGen is built on.
- In everyday words: the engine room. AmbieGen supplies the testing-specific parts; Pymoo supplies the algorithms (GA, NSGA-II, random search).
- Why it matters here: version 0.6.0 must be pinned — 0.6.1 and newer stop passing the `algorithm` kwarg into the evaluation and crash the tool (`KeyError`, `robot_problem.py:23`; `research.md` §7).

### Term 14 — LKAS: Lane Keeping Assist (System)

- Spelled out: LKAS stands for Lane Keeping Assist — the car function under test in the vehicle case study.
- In everyday words: the system that keeps the car inside its lane; in the paper's full simulator a failure means more than 85 % of the car leaves its lane.
- Why it matters here: it is the system our “Mountain Pass” scenario attacks (defined at first use on slide 9).

### Term 15 — SBST: Search-Based Software Testing

- Spelled out: SBST stands for Search-Based Software Testing — using search algorithms to generate or prioritise tests.
- In everyday words: the field, and the yearly workshop whose tool competition AmbieGen won in 2022.
- Why it matters here: the competition results (14 vs 14 vs 9 failures) that slide 13 quotes were measured in the SBST 2022 pipeline; the tool's win is part of the story (expanded at first use on slide 6).

### Term 16 — A* (A-star)

- Spelled out: A* is a classic shortest-path algorithm; here it plans the robot's route from the bottom-left to the top-right corner of the maze.
- In everyday words: a sat-nav for the robot.
- Why it matters here: the length of the A* route *is* the robot fitness — no A*, no robot score (`ambiegen/utils/a_star.py`, used by `robot_solution.py:34-58`).

### Term 17 — Seed

- Spelled out: the seed is the number that initialises the search's random choices; ours is 42.
- In everyday words: the serial number of a run. Same seed, same map, same result.
- Why it matters here: it is what makes our runs exactly reproducible — both logged runs print `Using random seed: 42` (first line of both `run_log.txt` files).

### Term 18 — Evidence

- Spelled out: the recorded output of one run: the text log, the statistics JSON, the convergence JSON, the test-case JSON and one PNG image per test.
- In everyday words: the receipts.
- Why it matters here: every number the slides quote about our own runs is read from `evidence/` by the generator at build time, so the deck cannot drift from the logs. Nothing under `evidence/` is ever edited.

## 1. What the course asks for, and where each item is

Course topic 4 is *Automatic Search-based Test Case Generation for Autonomous Systems cu AmbieGen*. The notes record these requirements:

| The course asks for | Where it is |
|---|---|
| A talk of two students, ten minutes each | Two 10-minute parts; Andrei presents Part 1, Antonio Part 2 (section 7) |
| Slides accompanied by demos | Two live runs in Part 2 (section 9); commands and fallback there |
| Each student describes their own main contribution | The parts follow the contribution split; section 13 declares it |
| Contribution percentages summing to 100 % | Section 13: 50 % + 50 % |
| The AmbieGen framework presented and illustrated with a team case study | Sections 2–4; the built-in robot study and our “Mountain Pass” scenario |
| Bibliography: arXiv:2301.01234 and the AmbieGen-tool GitHub repository | Slide 19, references [1] and [4] |
| An AI-use record with six items per significant use | `AI_USAGE.md` (section 13 points to it) |

The repository's other folder, `lab/`, is Andrei's individual lab work. It is not part of this talk.

## 2. AmbieGen in two minutes

An autonomous system, such as a robot or a car that keeps its lane, is tested in a simulator, one scenario at a time. A scenario is an environment: a layout of obstacles, or the shape of a road. There are far too many scenarios to simulate them all, and the ones that make the system fail are rare. AmbieGen lets a search algorithm look for them.

- **A test case is a short list of numbers.** For the robot it is a list of walls, each `[type, size, position]`. For the car it is a list of road segments, each `[type, length, angle]`.
- **A cheap model stands in for the simulator.** The robot's route is planned by a shortest-path algorithm (A\*); the car is a simple model that follows the road. One evaluation takes a fraction of a second.
- **Each test gets two scores.** *Fitness* says how close the test comes to a failure: the length of the route the robot is forced to take, or the car's largest distance from the centre of its lane. *Novelty* says how different the test is from the best ones found so far.
- **A genetic algorithm, NSGA-II, improves both scores at once.** It keeps the best tests, combines them and changes them slightly, generation after generation.
- **A test reveals a fault when its fitness crosses a bar:** a route longer than 150 for the robot, a deviation above 5 for the car.

In the authors' experiments the search found more failures than random generation: on average 9 against 2 for the robot and 14 against 9 for the car, over 30 runs of two hours each (paper §3). AmbieGen also won the tool competition of the SBST 2022 workshop.

## 3. The framework, a little more slowly

AmbieGen (tool paper: Science of Computer Programming 230 (2023), arXiv:2301.01234) is a thin, modular layer over the Pymoo optimisation library. The repository is open source under the MIT licence (`github.com/swat-lab-optimization/AmbieGen-tool`, commit `30b452f`, cloned and executed by us on 16 October 2026).

- **The optimiser.** `optimize.py` is the command line: it takes `--problem` (robot or vehicle), `--algorithm` (random, ga or nsga2), `--runs` and `--seed`, and wires the problem into Pymoo (`optimize.py:57-62`, `optimize.py:86-120`). The README's example shows a `--algo` flag that does not exist — the parser defines `--algorithm`; we checked with `--help`.
- **Four classes per system under test.** To support a new system you implement a *Problem* (the two objectives and the failure constraint), a *Sampling* (how to build the first population), *Crossover* and *Mutation* (the operators), and a *Solution* (fitness, novelty, image). The tool README documents this under “Adding a new problem”; the registry is `ambiegen/__init__.py:1-9`.
- **Two systems ship.** The robot obstacle maze (40 × 40 cells, `config.py:13-19`) and the lane-keeping vehicle (200 × 200 map, `config.py:5-11`).
- **Three algorithms.** Random search (the baseline), a single-objective genetic algorithm (fitness only) and NSGA-II (fitness + novelty, the default).
- **What a run writes.** A stats JSON (suite fitness and novelty), a convergence JSON (best per generation), a test-case JSON (the genomes) and one PNG image per test case — exactly the files in our `evidence/` folders.
- **Where the numbers come from.** Shipped defaults are `pop_size` 100, `n_gen` 100, `cross_rate` 0.9, `mut_rate` 0.4, `test_suite_size` 10 (`config.py:2`). The paper's example configuration is 150 × 200 with a suite of 30; its §3 experiments state a two-hour budget per run and 30 repetitions, not the population used.

## 4. What we ran: the two case studies

|   | Demo A: built-in robot study | Demo B: “Mountain Pass” (ours) |
|---|---|---|
| What it is | The tool's own robot problem, unmodified | A new scenario for the tool's lane-keeping car |
| Search | NSGA-II, 20 tests per generation, 15 generations, 300 evaluations, seed 42 | The same |
| Duration | 85.5 s | 5.9 s |
| Best result | Route length 132.1; the bar is 150 | Lane deviation 4.649; our bar is 6 |
| Distance to the bar (`cv_min`) | Falls from 52.99 to 17.92 | Falls from 2.36 to 1.35 |
| Variety of the five final tests (novelty) | 0.437 | 0.583 |

Every figure in the table comes from the run logs and statistics JSONs under `evidence/builtin/` and `evidence/team/` (files named `16-10-2026_*stats_nsga2/16-10-2026-stats.json` and `run_log.txt` in each folder).

**What Mountain Pass changes.** Straight segments are at most 12 units long instead of 30, every turn is at least 25 degrees instead of 10, and a test counts as failing only above a deviation of 6 instead of 5. The result is a winding road that never lets the car settle. No file of the tool is modified: our runner changes the settings while the program runs and adds one small class with the stricter bar (`runners/run_team_vehicle.py`, settings recorded in `evidence/team/team_scenario_config.json`).

**Why these changes.** Short straights mean the lane-keeper never gets a long stable stretch; a minimum turn of 25 degrees gives sustained, hairpin-like curvature; the higher bar makes a failure harder to reveal — so the search has to work for it.

**What we claim, and what we do not.** Mountain Pass is a new scenario for a system the tool already supports. It is not a new system under test; that would need four new classes, which `research.md` describes in section 6. Slide 15 says this in plain words.

**Why no test failed.** Each demo runs 300 evaluations so that it fits in a live talk; the tool's default is 10,000. In both runs the distance to the bar fell step by step, and neither run reached it.

Both runs were made on 16 October 2026 on the demo laptop (Windows, Python 3.14.6). Their raw output is kept in `course/evidence/` and is never edited. On 5 December 2026 both demos were re-run on Python 3.15.2 on the owner's PC with the same results — identical fitness, novelty, genomes and `cv_min` series, only faster (`evidence/py315-check/comparison.txt`); the slides keep quoting the October laptop figures. On 16 December 2026 the robot demo was executed once more during the final check pass, from a fresh clone under a temporary folder: same seed, same highest fitness 132.083261, same average diversity 0.436659 (receipt in `AI_USAGE.md`, entry 10).

## 5. What happened, in order

| Date | What was done |
|---|---|
| 16 Oct 2026 | Research notes written and checked against the paper and the tool's code. Environment set up. Both runs recorded. First version of the presentation, the demo runbook and the demo script; a review round fixed five findings. Done with an AI coding agent (ZCode, GLM model). |
| 31 Oct 2026 | The repository was put under the owner's quality rules: every change goes through a pull request and must pass the tests with full coverage, style and type checks, security scans and CodeQL. |
| 5 Dec 2026 | Presentation rebuilt with Claude: new design, speaker notes with minute marks on every slide, every figure of our runs read from the evidence when the file is generated, two factual corrections (section 6), presenter labels removed and the two team members named on the cover. Tests added for the generator. The checks now also run on Python 3.15. The file called “deck” was renamed “presentation”. This document was added. Merged pull requests: #27, #28, #30, #31 and the dependency updates #25 and #26. Later, pull request #29 moved all checks to Python 3.15. |
| 16 Dec 2026 | Final pass (this revision): the deck renamed to `presentation.pptx` and its scripts to `build_deck.py` / `qa_deck.py`; both presenters put on the deck with a 50 % + 50 % contribution line; plain-language keys for NSGA-II and the synonym families added (slides 5, 8, 10); units stated next to every threshold; acronyms expanded at first use; the surrogate gap closed on slide 17; the single-run caveat put on slides 14 and 16; slide 20 retitled as an appendix; every review finding addressed; this document extended into the full presenter's documentation; the robot demo re-run from a fresh clone as a receipt (`AI_USAGE.md`, entry 10). |

## 6. Two corrections to remember when answering questions

> - **The smart-thermostat case study exists**, in the authors' earlier paper from 2022 [2]. It is not part of the tool we ran, which contains only the robot and the car. Our October notes said no such study existed.
> - **“150 × 200” is only the paper's example configuration** (150 tests per generation, 200 generations). The paper does not say which configuration its experiments used; it gives 30 runs and a two-hour budget.

## 7. The presentation — who presents what, and a walk through every slide

`course/presentation.pptx` has 20 slides and speaker notes on every slide. Each note starts with the minute at which the slide should come up; PowerPoint shows the notes in Presenter View.

**Decided 16 December 2026: Andrei Mihai VISALON presents Part 1 (minutes 0–10), Antonio LIPAN presents Part 2 (minutes 10–20).** The cover names both with their part and the 50 % + 50 % contribution, the agenda cards and the two section kickers repeat who speaks, and slide 20's note carries the declaration.

| Slides | Part | Presenter | Content | Minutes |
|---|---|---|---|---|
| 1–2 | Opening | Andrei | Cover and agenda | 0:00–1:20 |
| 3–11 | Part 1: how AmbieGen works | Andrei | The problem, the idea, the tool, how a test is written down, the three algorithms, fitness, novelty, operators and settings | 1:20–10:00 |
| 12–18 | Part 2: AmbieGen at work | Antonio | The paper's results, Demo A, our scenario, Demo B, strengths and limits, four takeaways | 10:00–17:30 |
| 19–20 | Close | Antonio | References and AI use, the appendix with the demo commands, questions | 17:30–20:00 |

The file is generated. To change a slide, edit `build_deck.py`, run it and commit the script and the `.pptx` together; a test fails when the two do not match. For a last-minute change on the day, edit a copy outside the repository.

### The walk, slide by slide

| # | What it shows | Figures, and where each comes from | What to say (one line) |
|---|---|---|---|
| 1 | Cover: title, the seven genome chips of a real test, the drawn road with the worst deviation marked, the team and the 50 % + 50 % contribution | Genome: `evidence/team/16-10-2026_team_tcs_nsga2/16-10-2026-tcs.json` run0 test 0; 4.65 = `16-10-2026_team_stats_nsga2/16-10-2026-stats.json` fitness[0]; road traced from the run images | “One test case is one short list of numbers — here is a real one, and the road it becomes.” |
| 2 | Agenda with the clock bar and the two demo slots | 86 s and 6 s from the `total wall time` lines of the two `run_log.txt` files | “Twenty minutes, two halves; the numbers all come from the paper, the code, or our own logs.” |
| 3 | Part 1 divider with the drawn maze | Walls and path derived from `evidence/builtin/…-tcs_nsga2` test 0; 132.1 = its stats JSON | “Part 1: why this is hard, and the idea.” |
| 4 | Three numbered facts and a dot-field illustration | 2 vs 9 average failures: paper §3; the dot field is an illustration, not data | “Failures are rare; writing them by hand does not scale.” |
| 5 | The five-step pipeline, the loop, the two fact cards, and the plain-language key for NSGA-II and the synonym families | 300 evaluations in 68.8 s / 3.4 s: the `Execution time` lines of the two run logs; pipeline from paper §2–§3 | “Sample, simulate on the cheap model, score, evolve, deliver — only the final suite reaches the real simulator.” |
| 6 | The tool's architecture card and its lineage timeline | `ambiegen/__init__.py:1-9`, the tool README, references [1]–[3]; GA and SBST expanded here at first use | “A thin layer over Pymoo; four classes to add a new system.” |
| 7 | Both test representations with real genomes and drawings | Robot and vehicle test 0 from the two tcs JSONs; `robot_map.py:44-102` for the wall semantics (one wall per row, centred on x, spanning ≈ size cells) | “A test is a list of triples; the second wall dimension comes from the row.” |
| 8 | The three algorithm cards, the real CLI, the negated-fitness explanation in two lines | Registry and flags from `ambiegen/__init__.py:1-9` and `optimize.py:57-62`; −132.1 example = the robot stats JSON | “NSGA-II keeps a front of trade-offs, not one winner.” |
| 9 | Fitness of both systems, the constraint callout | 132.1 and 4.65 from the two stats JSONs; bars from `robot_problem.py:43` / `vehicle_problem.py:64`; units: cells for the 40 × 40 robot map, map units for the 200 × 200 vehicle map; above 150 ≈ three times the ~52-cell diagonal → the mission becomes a failing one | “Fitness asks: how close did this scenario bring the system to a failure?” |
| 10 | The novelty formula, the worked example with two real tests, the two suite-novelty stats | 0.44 recomputed from tc0/tc3 of the team tcs JSON; 0.583 / 0.437 from the two stats JSONs; `vehicle_solution.py:64-101` | “Two objectives give a shelf of trade-offs, not one winner.” |
| 11 | The operators, the defaults table, the run outputs | Probabilities and defaults from `config.py:2` and the operator sources; our demo column from `team_scenario_config.json` | “Crossover swaps tails, mutation changes one element; every run writes its receipts.” |
| 12 | Part 2 divider with the second road | Test 1 of the team tcs JSON; 4.38 = fitness[1] of the stats JSON | “Part 2: what the authors measured, then two live runs.” |
| 13 | The paper's two results panels as column charts | 9 vs 2 and 14 / 14 / 9 averages, 30 runs, 2-hour budget: paper §3 and §1; Frenetic labelled as another search-based testing tool | “Guided search finds several times more failures than random.” |
| 14 | Demo A: four stat tiles, the convergence chart, two maze crops, the single-run caveat | All from `evidence/builtin/`: 85.5 s and the `cv_min` column of `run_log.txt`, 132.1 / 0.437 from the stats JSON, chart from conv.json, images from `…tc_images_nsga2/run0/0.png` and `4.png` | “Watch cv_min fall — the search closing in on the bar.” |
| 15 | The Mountain Pass configuration diff and the scope statement | `evidence/team/team_scenario_config.json` against the shipped defaults of `config.py:5-11` and `vehicle_problem.py:64` | “A new scenario, not a new system: tighter geometry, higher bar.” |
| 16 | Demo B: four stat tiles, the convergence chart, two road crops, the single-run caveat | All from `evidence/team/`: 5.9 s wall clock, 4.649 / 0.583 from the stats JSON, cv_min 2.36 → 1.35 from `run_log.txt`, chart from conv.json, images from `…team_tc_images_nsga2/run0/0.png` and `1.png` | “4.65 against a bar of 6 — honest: it did not cross in this budget.” |
| 17 | Strengths and limits, including the surrogate gap | 3–69 s search times from the two run logs; fragility from `research.md` §7; the BeamNG pipeline being commented out from the tool's source (`research.md` §5) | “Our runs stop at the simplified model — that is the stated gap.” |
| 18 | Four takeaway cards and the “more time” list | 9 vs 2 and 14 vs 9 from paper §3; 45–50 min full-budget estimate from `demo-run.md` §3 (an estimate, not a measurement) | “Search beats random; cheap model plus novelty; extensible in practice; read the code.” |
| 19 | The five references and the AI-usage box | [1] the tool paper (arXiv:2301.01234); [4] `github.com/swat-lab-optimization/AmbieGen-tool`; the rest of the bibliography checked against Crossref and DBLP | “Every claim has a source; our AI use is logged.” |
| 20 | Appendix, “Reproduce our runs”: the two demo commands, the thank-you | Commands from `demo-run.md`; timings from the two `run_log.txt` files | “Everything you saw can be reproduced with two commands.” |

## 8. Where things are

| File or folder in course/ | What it is |
|---|---|
| `presentation.pptx` | The 20 slides, with speaker notes |
| `TSS_Course_Documentation.pdf`, `TSS_Course_Documentation.docx`, `TSS_Course_Documentation.md` | This document, in three formats |
| `demo-script.md` | Pre-talk checklist and the minute-by-minute script of Part 2 |
| `demo-run.md` | Setup and the two demo commands, with the expected output |
| `research.md` | Our notes on the paper and the tool, each claim with its source |
| `evidence/` | Raw output of the two October runs: logs, statistics, test cases, images. Frozen. `evidence/py315-check/`: the Python 3.15 re-run of 5 December, not used by the slides |
| `runners/` | The two scripts that start the demos |
| `build_deck.py` | Generates the presentation from the evidence |
| `qa_deck.py`, `tests/` | Layout check and automated tests |
| `AI_USAGE.md` | Log of every use of AI tools |

**Three rules.** Every change goes through a pull request, and the branch `main` accepts it only when all checks are green (the tests on Ubuntu and Windows, the `quality` gate and CodeQL). Nothing under `evidence/` is ever edited. Every use of an AI tool is recorded in `AI_USAGE.md`.

## 9. The demo plan

1. **Once, before the talk** (`demo-run.md`, section 0, about two minutes): inside `course/`, clone AmbieGen-tool, create `.venv` and install `pymoo==0.6.0` with the listed packages. Newer pymoo releases crash the tool.
2. **Minute 11, slide 14, Demo A:** `.venv\Scripts\python.exe runners\run_builtin_robot.py`. It takes about 86 seconds. While it runs, point at the `cv_min` column falling from 52.99 to 17.92; then open the five maze images.
3. **Minute 15, slide 16, Demo B:** `.venv\Scripts\python.exe runners\run_team_vehicle.py`. It takes about 6 seconds. Open the road images and point at 4.65 against the bar of 6.
4. **If anything fails live**, use the fallback table below — the saved images in `evidence/` show the same result. The checklist for the ten minutes before the talk is in `demo-script.md`, section 0.

**If the live demo fails:**

| Failure | Fallback |
|---|---|
| Demo A crashes or hangs (> 2 min) | Kill it, name the pinned-dependency fragility from slide 17, open `evidence\builtin\run_log.txt` and the maze PNGs, continue with Demo B |
| Both live runs fail | Walk the two convergence tables in `evidence/*/run_log.txt` and the PNG suites; the numbers on slides 14 and 16 come from exactly those files |
| Running > 40 s over schedule | Skip live Demo A (the long one); keep Demo B (6 s); slide 14 already embeds two real maze images and the convergence chart |
| Terminal font too small | Zoom with `Ctrl` + mouse wheel in Windows Terminal before the talk |

## 10. Still open

| Item | Status |
|---|---|
| Open the presentation in PowerPoint on the demo laptop | Not done on the demo laptop. On 5 December 2026 it was checked in PowerPoint 2021 with the real Segoe UI and Consolas (`AI_USAGE.md`, entry 8). The team must do this once on the demo laptop before the talk. |
| Rehearse Part 1 and Part 2 with a timer | Not done. Decided on 16 December 2026: Andrei Mihai VISALON presents Part 1 (minutes 0–10), Antonio LIPAN presents Part 2 (minutes 10–20). Rehearse against the minute marks in the speaker notes; the fallbacks for overrun are in section 9. |
| Runs on Python 3.15 | Not done on the demo laptop. On 5 December 2026 both demos ran on Python 3.15.2 on the owner's PC with the same results as in October; only the timings differ (`evidence/py315-check/`). The slides still use the Python 3.14.6 runs. Keep the demo environment as it is unless you re-run and record again. |

## 11. Questions to expect

**Why did none of your tests fail?**

We ran 300 evaluations to fit the talk; the tool's default is 10,000. A longer run is the next step.

**Is Mountain Pass a new system under test?**

No. It is a new scenario, with a stricter bar, for the car that ships with the tool (slide 15).

**Why not the real simulator?**

The open-source tool scores tests only on its simplified models; the code that connects to the BeamNG simulator is commented out. The failure counts in the paper come from the full simulators. That gap is stated on slide 17.

**What is `cv_min` in the terminal?**

The smallest distance to the failure bar in the current generation: 150 minus the longest route for the robot, 6 minus the largest deviation in our car scenario. At zero, a failing test has been found.

**Your numbers are one run — how reliable are they?**

One run at seed 42 each, chosen for a bounded live demo; the paper's reference numbers are 30-run averages. The runs are exactly reproducible (fixed seed, logged evidence), and re-running with other seeds is on the “if we had more time” list (slides 14, 16 and 18).

**What units are your numbers in?**

The robot's path lengths are in cells of the 40 × 40 map; the vehicle's lane deviations are in map units of the 200 × 200 map. Both bars (150 cells; 5 units, ours 6) are in the same units.

**How much of this did AI do?**

AI coding agents wrote the scripts, the slides and the documents under our direction, and every use is logged in `AI_USAGE.md`. The results are runs of the unmodified tool with a fixed seed, and the scenario design is ours.

## 12. Names and versions that can confuse

- **Folder.** The work was done in a folder called *course-ambiegen*; in the repository it is `course/`. The notes inside `evidence/` still show the old name, because evidence is never edited.
- **Presentation.** Until 5 December the file was *deck.pptx* and its scripts *build_deck.py* and *qa_deck.py*; the December pass renamed them *TSS_Course_Presentation.pptx*, *build_presentation.py* and *qa_presentation.py*; the final pass of 16 December renamed them back to the short, stable names `presentation.pptx`, `build_deck.py` and `qa_deck.py`. Older entries of the AI log keep the names in use at the time.
- **Python.** The recorded runs used Python 3.14.6 on the demo laptop; a re-run on Python 3.15.2 on the owner's PC gave the same results (`evidence/py315-check/`). The automatic checks run on Python 3.15, and the presentation file is built with it.

## 13. Contribution declaration and AI use

**Contribution.** Decided on 16 December 2026:

| Member | Parts presented and own work | Own percentage |
|---|---|---|
| Andrei Mihai Visalon | Part 1 (minutes 0–10): the problem, the framework, the method | 50 % |
| Antonio Lipan | Part 2 (minutes 10–20): the case studies, the results, the live demo | 50 % |

Declared total: 100 %. The same declaration is on the cover of the presentation and in the speaker note of slide 20.

**AI use.** The course requires a record with six items for every significant use: tool, purpose, prompt or description, result, changes made by team members, and how it was verified. That record is `AI_USAGE.md` in this folder — nine entries for the work to 5 December 2026 plus the final-pass entry of 16 December 2026, each with exactly those six fields. This document was drafted with AI assistance from the files of the repository and is logged there too. If any sentence here disagrees with `evidence/`, the evidence is right.

**Sources.** [1] Humeniuk, Khomh, Antoniol: *AmbieGen: A search-based framework for autonomous systems testing*, Science of Computer Programming 230 (2023), arXiv:2301.01234. [2] Their earlier paper on the approach (2022), arXiv:2203.12138. Slide 19 has the full list.
