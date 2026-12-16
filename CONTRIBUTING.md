# Contributing to `tss`

Thank you for improving this repository. It is a graded course deliverable
(FMI Master IS, TSS 2026–2027), so a few extra discipline rules apply on top
of normal open-source hygiene.

## The gates (all must be green)

Every push to `main` and every PR runs, via
[quality-zero-platform](https://github.com/Prekzursil/quality-zero-platform)
and native CI:

| Gate | What it enforces | Where |
|---|---|---|
| `tss-ci` | tests + **100% line AND branch coverage** on the measured scope, on ubuntu + windows, py3.15 | `.github/workflows/ci.yml` |
| `quality` | on py3.15: ruff lint+format, basedpyright (standard), coverage re-asserted, opengrep SAST, gitleaks, osv-scanner — **zero tolerance** (`deps-severity-floor: any`) | `.github/workflows/quality.yml` |
| `CodeQL` | code scanning, on push/PR/weekly | `.github/workflows/codeql.yml` |
| `mutation` | **mutation score ≥ 90%**: mutmut 3.8.0 over `lab/pricing.py` against all five suites, on PR/push/weekly | `.github/workflows/mutation.yml` |

Run locally before pushing:

```bash
python -m pip install "python-pptx>=1.0" "pytest>=8" "pytest-cov>=5" ruff
python -m pytest --cov --cov-branch   # must end at 100.00% and 0 failures
python -m ruff check .
python -m ruff format --check .
```

## Mutation gate

`.github/workflows/mutation.yml` runs **mutmut 3.8.0** (the tool pinned by
`lab/docs/mutation-analysis.md`) over `lab/pricing.py` with **all five suites**
together — the lab doc measured EP/BVA/CEG/MC-DC one suite at a time; the gate
is their union plus `test_properties.py` and the mutation-hardening suite — and
fails below **90.00%**, using mutmut's own CI/CD score
`(killed + timeout) / (total − skipped)` from `mutmut export-cicd-stats`
(identical to the lab doc's `killed / (killed + survived)` convention, because
this run produces no timeout/skipped/suspicious outcomes).

Constraints the workflow encodes (do not "simplify" them away):

- mutmut 3.x needs `os.fork()` → Linux only (it refuses native Windows; use
  WSL or the CI job).
- pytest is pinned to **9.1.1** there: pytest 9.2 removed `item._nodeid`,
  which mutmut 3.8.0's stats hook reads.
- The run happens in a **scratch copy** of `lab/` (`pricing.py` + `tests/` +
  `pyproject.toml`): mutmut writes its generated tree into `./mutants/`,
  which would collide with the committed demo drivers in `lab/mutants/`.
- `lab/tests/conftest.py` **appends** `lab/` to `sys.path` (does not insert)
  so mutmut's mutants tree stays first — the same deviation the lab doc
  documents for its scratch runs.

Reproduce the gate locally (Linux/WSL, ~1–2 min). This is the **combined CI
gate** (all five suites + the hardening suite, one 90% threshold) — distinct
from `lab/run_mutation.sh` / `./run_lab.sh mutation`, which reproduce the
**per-suite lab tallies** of `lab/docs/mutation-analysis.md` (8 tool × suite
table rows, EP/BVA/CEG/MC-DC one suite at a time):

```bash
python -m pip install "mutmut==3.8.0" "pytest==9.1.1" "hypothesis>=6.100"
mkdir -p /tmp/mutlab && cd /tmp/mutlab
cp <repo>/lab/pricing.py <repo>/lab/pyproject.toml .
cp -r <repo>/lab/tests tests
mutmut run && mutmut results && mutmut export-cicd-stats
cat mutants/mutmut-cicd-stats.json   # killed/(killed+survived) must be >= 0.90
```

Current state (measured 2026-12-16, pricing.py md5 `53bdc5bb…4bf56`, the same
code the lab doc measured): **159 killed / 17 survived / 176 total = 90.34%**.
The 17 survivors are provably equivalent or unreachable, so the score is
raised only by adding tests — never by pruning mutants or config:

- 8× default-arg string mutants (`rounding="half_up"` → `"XXhalf_upXX"` /
  `"HALF_UP"` on all four functions): unobservable, because
  `_ROUNDING_MAP.get(str(x), ROUND_HALF_UP)` falls back to HALF_UP for
  unknown strings — the same rounding the default names.
- 4× rounding-forwarding mutants on the `taxable` / `total` re-quantize
  sites (`rounding=None` / dropped keyword): both values are always exact
  2-dp Decimals, so the quantize is a no-op in every mode.
- 2× guard-boundary mutants (`taxable < 0` → `<= 0`, `total < 0` → `<= 0`):
  at the only differing input (`Decimal("-0.00")` / `0.00`) both branches
  write the identical value.
- 3× mutants inside the unreachable `if total < 0:` clamp (`# pragma: no
  cover`): the branch cannot execute, `total` is non-negative by
  construction.

Known wart, documented not fixed (pricing.py is frozen): with a subtotal in
(−0.005, 0) the original reports `taxable_subtotal = Decimal("-0.00")`
(`str() == "-0.00"`); killing the `taxable < 0 → <= 0` survivor would mean
enshrining that leak as expected behavior, so the suite instead pins the
canonical-zero contract on every field the composition *writes*
(`test_mutation_hardening.py`, invariants M2a–M2f).

## Coverage scope, stated honestly

Measured at **100% line+branch** (enforced, not aspirational):

- `lab/pricing.py` — the systematic-testing analysis target (212 tests)
- `course/qa_deck.py` — the presentation QA gate (19 tests on synthetic files)

Deliberately **outside** the measured scope — one-shot experiment/artifact
generators whose *outputs* are the committed, QA'd deliverables
(see `pyproject.toml → [tool.coverage.run] omit`, with rationale):

- `course/build_deck.py` — generates the committed
  `presentation.pptx`; verified by running `qa_deck.py` on
  the produced artifact (the build itself fails on a QA finding) and exercised
  end to end by `course/tests/test_build_deck.py` (a fresh build audits
  clean, has notes on every slide, rebuilds byte-identically and matches the
  committed file part for part — rebuild and commit the presentation whenever
  the generator or the evidence changes)
- `course/runners/*.py` — AmbieGen experiment drivers; require the upstream
  `AmbieGen-tool` clone which is intentionally not vendored
- `lab/mutants/*.py` — mutation-testing demo drivers; the mutation scores
  themselves are the delivered evidence
- `lab/docs/gen_cfg.py` — regenerates + self-verifies the committed CFG
  (`cfg.drawio`, `cfg.svg`; run it: `python lab/docs/gen_cfg.py` → must print
  `ALL CHECKS PASSED`)

## Frozen files

`lab/pricing.py` is the **frozen analysis target**: `SPEC.md`,
`lab/docs/cfg-analysis.md` and the mutant maps reference its exact line
structure. Do not reformat or reorder it; its ruff-format/import-sort is
pinned off in `pyproject.toml` for exactly that reason. Behavior-changing
edits require re-baselining every lab document in the same PR.

Never edit measured results or evidence files (`course/evidence/**`, results
tables in the docs) without re-running the experiment that produced them.

## The course documents

`course/presentation.pptx` is generated: change
`course/build_deck.py`, run it and commit the script and the file
together.

`course/TSS_Course_Documentation.md` is the text of the team briefing; the
`.docx` and `.pdf` beside it are copies of it. When the text changes, make the
same change in the Word file, export the PDF from it again and commit all
three. `course/tests/test_documentation.py` compares the run figures with
`course/evidence/`, the file map with the folder and the Word copy with the
text.

## Commits & PRs

- Branch from `main`; open a PR; both `quality` and `CodeQL` must be green.
- Conventional-ish subjects (`lab: …`, `course: …`, `ci: …`, `docs: …`).
- Fill the PR template — every claim needs a command + its output.

## Reporting bugs

See `SECURITY.md` for vulnerabilities, `.github/ISSUE_TEMPLATE/` for bugs.

## AI-tooling disclosure

This deliverable was produced with AI assistance; per-deliverable usage is
documented in `lab/AI_USAGE.md` and `course/AI_USAGE.md`. Contributions are
accepted regardless of tooling as long as the gates above pass and the
authorship is disclosed in the PR description.
