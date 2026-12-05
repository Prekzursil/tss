# AmbieGen course project: team briefing

*Project 101: what we present, what we built, what happened and what is left to do*

TSS (Testarea Sistemelor Software) · Course topic 4 · FMI, Master IS, 2026–2027  
Team: Andrei Mihai VISALON, Antonio LIPAN · Status on 5 December 2026

The same text is available as `TSS_Course_Documentation.pdf` and `TSS_Course_Documentation.docx`.

> **The short version**
>
> - We present **AmbieGen**, a tool that searches for difficult test scenarios for autonomous systems. The talk lasts 20 minutes, has two parts and runs the tool live twice.
> - Everything is in the `course/` folder of the repository `Prekzursil/tss`: the presentation, the demo instructions, the saved output of our runs and the research notes.
> - Our own contribution is a new road scenario, **“Mountain Pass”**, for the tool's lane-keeping car.
> - Neither of our two runs produced a failing test, and the slides say so. With our small search budget that is the expected and honest result.
> - Still to do before the talk: open the presentation once in PowerPoint on the demo laptop, agree who presents which part, and run the pre-talk checklist.

## 1. What the course asks for

Course topic 4 is *Automatic Search-based Test Case Generation for Autonomous Systems cu AmbieGen*. Our notes record four requirements: a talk by two students, ten minutes each; a case study of our own, not only the examples that ship with the tool; a bibliography; and a log of every use of AI tools, in the format *tool, purpose, prompt, result, edits, validation*.

The repository's other folder, `lab/`, is Andrei's individual lab work. It is not part of this talk.

## 2. AmbieGen in two minutes

An autonomous system, such as a robot or a car that keeps its lane, is tested in a simulator, one scenario at a time. A scenario is an environment: a layout of obstacles, or the shape of a road. There are far too many scenarios to simulate them all, and the ones that make the system fail are rare. AmbieGen lets a search algorithm look for them.

- **A test case is a short list of numbers.** For the robot it is a list of walls, each `[type, size, position]`. For the car it is a list of road segments, each `[type, length, angle]`.
- **A cheap model stands in for the simulator.** The robot's route is planned by a shortest-path algorithm (A\*); the car is a simple model that follows the road. One evaluation takes a fraction of a second.
- **Each test gets two scores.** *Fitness* says how close the test comes to a failure: the length of the route the robot is forced to take, or the car's largest distance from the centre of its lane. *Novelty* says how different the test is from the best ones found so far.
- **A genetic algorithm, NSGA-II, improves both scores at once.** It keeps the best tests, combines them and changes them slightly, generation after generation.
- **A test reveals a fault when its fitness crosses a bar:** a route longer than 150 for the robot, a deviation above 5 for the car.

In the authors' experiments the search found more failures than random generation: on average 9 against 2 for the robot and 14 against 9 for the car, over 30 runs of two hours each. AmbieGen also won the tool competition of the SBST 2022 workshop.

## 3. What we ran

|   | Demo A: built-in robot study | Demo B: “Mountain Pass” (ours) |
|---|---|---|
| What it is | The tool's own robot problem, unmodified | A new scenario for the tool's lane-keeping car |
| Search | NSGA-II, 20 tests per generation, 15 generations, 300 evaluations, seed 42 | The same |
| Duration | 85.5 s | 5.9 s |
| Best result | Route length 132.1; the bar is 150 | Lane deviation 4.649; our bar is 6 |
| Distance to the bar (`cv_min`) | Falls from 52.99 to 17.92 | Falls from 2.36 to 1.35 |
| Variety of the five final tests (novelty) | 0.437 | 0.583 |

**What Mountain Pass changes.** Straight segments are at most 12 units long instead of 30, every turn is at least 25 degrees instead of 10, and a test counts as failing only above a deviation of 6 instead of 5. The result is a winding road that never lets the car settle. No file of the tool is modified: our runner changes the settings while the program runs and adds one small class with the stricter bar.

**What we claim, and what we do not.** Mountain Pass is a new scenario for a system the tool already supports. It is not a new system under test; that would need four new classes, which `research.md` describes in section 6. Slide 15 says this in plain words.

**Why no test failed.** Each demo runs 300 evaluations so that it fits in a live talk; the tool's default is 10,000. In both runs the distance to the bar fell step by step, and neither run reached it.

Both runs were made on 16 October 2026 on the demo laptop (Windows, Python 3.14.6). Their raw output is kept in `course/evidence/` and is never edited.

## 4. What happened, in order

| Date | What was done |
|---|---|
| 16 Oct 2026 | Research notes written and checked against the paper and the tool's code. Environment set up. Both runs recorded. First version of the presentation, the demo runbook and the demo script; a review round fixed five findings. Done with an AI coding agent (ZCode, GLM model). |
| 31 Oct 2026 | The repository was put under the owner's quality rules: every change goes through a pull request and must pass the tests with full coverage, style and type checks, security scans and CodeQL. |
| 5 Dec 2026 | Presentation rebuilt with Claude: new design, speaker notes with minute marks on every slide, every figure of our runs read from the evidence when the file is generated, two factual corrections (section 5), presenter labels removed and the two team members named on the cover. Tests added for the generator. The checks now also run on Python 3.15. The file called “deck” was renamed “presentation”. This document was added. Merged pull requests: #27, #28, #30, #31 and the dependency updates #25 and #26. Later, pull request #29 moved all checks to Python 3.15. |

## 5. Two corrections to remember when answering questions

> - **The smart-thermostat case study exists**, in the authors' earlier paper from 2022 [2]. It is not part of the tool we ran, which contains only the robot and the car. Our October notes said no such study existed.
> - **“150 × 200” is only the paper's example configuration** (150 tests per generation, 200 generations). The paper does not say which configuration its experiments used; it gives 30 runs and a two-hour budget.

## 6. The presentation

`course/TSS_Course_Presentation.pptx` has 20 slides and speaker notes on every slide. Each note starts with the minute at which the slide should come up; PowerPoint shows the notes in Presenter View.

| Slides | Part | Content | Minutes |
|---|---|---|---|
| 1–2 | Opening | Cover and agenda | 0:00–1:20 |
| 3–11 | Part 1: how AmbieGen works | The problem, the idea, the tool, how a test is written down, the three algorithms, fitness, novelty, operators and settings | 1:20–10:00 |
| 12–18 | Part 2: AmbieGen at work | The paper's results, Demo A, our scenario, Demo B, strengths and limits, four takeaways | 10:00–17:30 |
| 19–20 | Close | References and AI use, the demo commands, questions | 17:30–20:00 |

- The slides do not say who presents what. Split the two parts between you.
- The file is generated. To change a slide, edit `build_presentation.py`, run it and commit the script and the `.pptx` together; a test fails when the two do not match.
- For a last-minute change on the day, edit a copy outside the repository.

## 7. The live demos

1. **Once, before the talk** (`demo-run.md`, section 0, about two minutes): inside `course/`, clone AmbieGen-tool, create `.venv` and install `pymoo==0.6.0` with the listed packages. Newer pymoo releases crash the tool.
2. **Minute 11, slide 14, Demo A:** `.venv\Scripts\python.exe runners\run_builtin_robot.py`. It takes about 86 seconds. While it runs, point at the `cv_min` column falling from 52.99 to 17.92; then open the five maze images.
3. **Minute 15, slide 16, Demo B:** `.venv\Scripts\python.exe runners\run_team_vehicle.py`. It takes about 6 seconds. Open the road images and point at 4.65 against the bar of 6.
4. **If anything fails live**, show the saved images in `evidence/`; they show the same result. The checklist for the ten minutes before the talk is in `demo-script.md`, section 0.

## 8. Where things are

| File or folder in course/ | What it is |
|---|---|
| `TSS_Course_Presentation.pptx` | The 20 slides, with speaker notes |
| `TSS_Course_Documentation.pdf`, `TSS_Course_Documentation.docx`, `TSS_Course_Documentation.md` | This document, in three formats |
| `demo-script.md` | Pre-talk checklist and the minute-by-minute script of Part 2 |
| `demo-run.md` | Setup and the two demo commands, with the expected output |
| `research.md` | Our notes on the paper and the tool, each claim with its source |
| `evidence/` | Raw output of the two October runs: logs, statistics, test cases, images. Frozen. `evidence/py315-check/`: the Python 3.15 re-run of 5 December, not used by the slides |
| `runners/` | The two scripts that start the demos |
| `build_presentation.py` | Generates the presentation from the evidence |
| `qa_presentation.py`, `tests/` | Layout check and automated tests |
| `AI_USAGE.md` | Log of every use of AI tools |

**Three rules.** Every change goes through a pull request, and the branch `main` accepts it only when all checks are green (the tests on Ubuntu and Windows, the `quality` gate and CodeQL). Nothing under `evidence/` is ever edited. Every use of an AI tool is recorded in `AI_USAGE.md`.

## 9. Still open

| Item | Status |
|---|---|
| Open the presentation in PowerPoint on the demo laptop | Not done on the demo laptop. On 5 December 2026 it was checked in PowerPoint 2021 with the real Segoe UI and Consolas (`AI_USAGE.md`, entry 8). |
| Decide who presents Part 1 and Part 2; rehearse with a timer | Not decided. The slides name no presenter. |
| Runs on Python 3.15 | Not done on the demo laptop. On 5 December 2026 both demos ran on Python 3.15.2 on the owner's PC with the same results as in October; only the timings differ (`evidence/py315-check/`). The slides still use the Python 3.14.6 runs. Keep the demo environment as it is unless you re-run and record again. |

## 10. Questions to expect

**Why did none of your tests fail?**

We ran 300 evaluations to fit the talk; the tool's default is 10,000. A longer run is the next step.

**Is Mountain Pass a new system under test?**

No. It is a new scenario, with a stricter bar, for the car that ships with the tool (slide 15).

**Why not the real simulator?**

The open-source tool scores tests only on its simplified models; the code that connects to the BeamNG simulator is commented out. The failure counts in the paper come from the full simulators.

**What is `cv_min` in the terminal?**

The smallest distance to the failure bar in the current generation: 150 minus the longest route for the robot, 6 minus the largest deviation in our car scenario. At zero, a failing test has been found.

**How much of this did AI do?**

AI coding agents wrote the scripts, the slides and the documents under our direction, and every use is logged in `AI_USAGE.md`. The results are runs of the unmodified tool with a fixed seed, and the scenario design is ours.

## 11. Words used

| Term | Meaning |
|---|---|
| Scenario, test case | One environment the system is tried on, written as a list of elements |
| Simplified model | A fast stand-in for the real simulator, used to score tests during the search |
| Fitness | How close a test comes to a failure; higher is harder for the system |
| Novelty | How different a test is from the best ones; 0 means identical, 1 means nothing in common |
| NSGA-II | A genetic algorithm that optimises several goals at once; here fitness and novelty |
| Generation, population | One round of the search, and the tests alive in it (20 in our demos) |
| Seed | The number that fixes the random choices, so that a run can be repeated exactly (42) |
| Failure bar | The fitness above which a test counts as revealing a fault |
| LKAS | Lane Keeping Assist System, the car's function under test |
| Pymoo | The Python optimisation library that AmbieGen is built on |

## 12. Names and versions that can confuse

- **Folder.** The work was done in a folder called *course-ambiegen*; in the repository it is `course/`. The notes inside `evidence/` still show the old name, because evidence is never edited.
- **Presentation.** Until 5 December the file was *deck.pptx* and its scripts *build_deck.py* and *qa_deck.py*. They are now `TSS_Course_Presentation.pptx`, `build_presentation.py` and `qa_presentation.py`. Older entries of the AI log keep the old names.
- **Python.** The recorded runs used Python 3.14.6 on the demo laptop; a re-run on Python 3.15.2 on the owner's PC gave the same results (`evidence/py315-check/`). The automatic checks run on Python 3.15, and the presentation file is built with it.

## 13. AI use and sources

**AI use.** This document was drafted with Claude (Anthropic) from the files of the repository on 5 December 2026 and is logged in `AI_USAGE.md`. If it disagrees with `evidence/`, the evidence is right.

**Sources.** [1] Humeniuk, Khomh, Antoniol: *AmbieGen: A search-based framework for autonomous systems testing*, Science of Computer Programming 230 (2023), arXiv:2301.01234. [2] Their earlier paper on the approach (2022), arXiv:2203.12138. Slide 19 has the full list.
