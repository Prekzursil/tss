#!/usr/bin/env bash
# ==============================================================================
# TSS Lab — Task 7 turnkey mutation reproduction (mutmut + cosmic-ray)
# Systematic Black-Box & Structural Testing of an E-Commerce Pricing Module
# Author: Andrei Mihai Visalon — FMI, Master IS, 2026-2027
#
# Reproduces, with one command, the eight tool × suite tallies documented in
# docs/mutation-analysis.md (killed/survived — mutmut 3.8.0: EP 133/43,
# BVA 137/39, CEG 117/59, MC/DC 108/68; cosmic-ray 8.7.0: EP 186/40,
# BVA 199/27, CEG 183/43, MC/DC 184/42). The protocol is the documented one:
# scratch-tree copies of pricing.py + one suite's tests, generated setup.cfg
# (mutmut) / cr.toml (cosmic-ray), md5 of pricing.py checked before/after.
#
# Usage:
#   ./run_mutation.sh [all|ep|bva|ceg|mcdc] [--plan]
#
#   --plan   prepare the scratch trees + configs and report tool availability,
#            but do NOT mutate anything (no tool is run).
#
# Requirements (exactly as documented in docs/mutation-analysis.md):
#   cosmic-ray 8.7.0 on the ambient Python:  python -m pip install cosmic-ray
#   mutmut 3.8.0 in WSL (it refuses native Windows):
#     wsl bash -lc 'python3 -m venv ~/venv-mutmut && ~/venv-mutmut/bin/pip install "mutmut==3.8.0" pytest'
#
# pricing.py itself is never mutated: every run happens on a scratch copy and
# the md5 recorded before the run is re-checked after it.
# ==============================================================================
set -euo pipefail

LAB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$LAB_ROOT"

# Git Bash mangles arguments that look like POSIX paths when calling wsl.exe;
# the exclusion is scoped to that call only (inside wsl_exec below), so the
# POSIX -> Windows conversion for other native programs (python receiving a
# /tmp/... scratch path) still works.

SUITES=(ep bva ceg mcdc)
PLAN_ONLY=0
ARGS=()
for a in "$@"; do
    case "$a" in
        --plan) PLAN_ONLY=1 ;;
        all)    ARGS+=(ep bva ceg mcdc) ;;
        ep|bva|ceg|mcdc) ARGS+=("$a") ;;
        *) echo "Usage: $0 [all|ep|bva|ceg|mcdc] [--plan]"; exit 1 ;;
    esac
done
if [ "${#ARGS[@]}" -gt 0 ]; then SUITES=("${ARGS[@]}"); fi

# Documented tallies from docs/mutation-analysis.md (killed/survived per suite).
declare -A EXPECT_MUTMUT=( [ep]="133/43" [bva]="137/39" [ceg]="117/59" [mcdc]="108/68" )
declare -A EXPECT_CR=(     [ep]="186/40" [bva]="199/27" [ceg]="183/43" [mcdc]="184/42" )

MD5_ORIG="$(md5sum pricing.py | awk '{print $1}')"

banner() {
    echo ""
    echo "=============================================================================="
    echo "  $1"
    echo "=============================================================================="
}

# --- where are we, and which tools are reachable --------------------------------
IN_WSL=0
if grep -qi microsoft /proc/version 2>/dev/null; then IN_WSL=1; fi

wsl_exec() {  # run a bash command line in the WSL side (directly when already in WSL)
    if [ "$IN_WSL" -eq 1 ]; then
        bash -lc "$1"
    else
        MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' wsl.exe -e bash -lc "$1"
    fi
}

COSMICRAY_BIN="${COSMICRAY_BIN:-cosmic-ray}"
HAVE_CR=0
if [ "${TSS_SKIP_CR:-0}" != "1" ] && command -v "$COSMICRAY_BIN" >/dev/null 2>&1; then HAVE_CR=1; fi

# Resolve the mutmut binary the way the doc used it: the WSL venv first, then PATH.
MUTMUT_CMD="$(wsl_exec 'if [ -x "$HOME/venv-mutmut/bin/mutmut" ]; then echo "$HOME/venv-mutmut/bin/mutmut"; elif command -v mutmut >/dev/null 2>&1; then command -v mutmut; fi' 2>/dev/null || true)"
HAVE_MUTMUT=0
if [ "${TSS_SKIP_MUTMUT:-0}" != "1" ] && [ -n "$MUTMUT_CMD" ]; then HAVE_MUTMUT=1; fi

# --- scratch-tree preparation ----------------------------------------------------
make_scratch() {  # $1 = destination dir, $2 = suite, $3 = tool (mutmut|cr)
    local dest="$1" suite="$2" tool="$3"
    rm -rf "$dest"
    mkdir -p "$dest/tests"
    cp pricing.py "$dest/pricing.py"
    cp "tests/test_${suite}.py" "$dest/tests/test_${suite}.py"
    # conftest: mutmut 3.x needs the lab root APPENDED (not inserted) so its
    # generated mutants/ tree stays first on sys.path — the documented
    # scratch-only deviation; cosmic-ray uses the original conftest.
    if [ "$tool" = mutmut ]; then
        sed 's/sys\.path\.insert(0, str(LAB_ROOT))/sys.path.append(str(LAB_ROOT))/' \
            tests/conftest.py > "$dest/tests/conftest.py"
        cat > "$dest/setup.cfg" <<EOF
[mutmut]
source_paths=pricing.py
pytest_add_cli_args_test_selection=tests/test_${suite}.py
EOF
    else
        cp tests/conftest.py "$dest/tests/conftest.py"
        cat > "$dest/cr.toml" <<EOF
[cosmic-ray]
module-path = "pricing.py"
timeout = 60.0
excluded-modules = []
test-command = "python -m pytest tests/test_${suite}.py -x -q"

[cosmic-ray.distributor]
name = "local"
EOF
    fi
}

SCRATCH_WIN="${TSS_MUTATION_SCRATCH:-$(mktemp -d)/tss-mutation-repro}"
mkdir -p "$SCRATCH_WIN"

banner "Task 7 mutation reproduction — pricing.py md5 $MD5_ORIG (re-checked after the run)"
echo "suites: ${SUITES[*]}"
echo "cosmic-ray: $([ $HAVE_CR -eq 1 ] && echo "found ($("$COSMICRAY_BIN" --version 2>/dev/null || echo present))" || echo "NOT FOUND — python -m pip install cosmic-ray")"
echo "mutmut:     $([ $HAVE_MUTMUT -eq 1 ] && echo "found ($MUTMUT_CMD)" || echo "NOT FOUND in WSL — see the header of this script")"
echo "scratch:    $SCRATCH_WIN (+ \$HOME/mutmut-lab-repro/<suite> inside WSL)"

if [ "$PLAN_ONLY" -eq 1 ]; then
    for s in "${SUITES[@]}"; do
        make_scratch "$SCRATCH_WIN/cr-$s" "$s" cr
        make_scratch "$SCRATCH_WIN/mutmut-$s" "$s" mutmut
        echo "[plan] prepared $SCRATCH_WIN/{cr,mutmut}-$s (pricing.py + tests/test_$s.py + conftest + setup.cfg/cr.toml)"
        echo "[plan] expected tallies — mutmut ${EXPECT_MUTMUT[$s]}, cosmic-ray ${EXPECT_CR[$s]} (killed/survived)"
    done
    echo "[plan] no tool was run; pricing.py untouched (md5 $(md5sum pricing.py | awk '{print $1}'))."
    exit 0
fi

if [ $HAVE_CR -eq 0 ] && [ $HAVE_MUTMUT -eq 0 ]; then
    echo "ERROR: neither mutmut nor cosmic-ray is installed; nothing to run."
    echo "Install per the header of this script (or docs/mutation-analysis.md), then re-run."
    exit 1
fi

FAILED=0

# ---------------- cosmic-ray (ambient Python; Windows or Linux) -----------------
run_cr_suite() {  # $1 = suite
    local s="$1" d="$SCRATCH_WIN/cr-$s"
    make_scratch "$d" "$s" cr
    ( cd "$d" \
      && "$COSMICRAY_BIN" init cr.toml session.sqlite \
      && "$COSMICRAY_BIN" exec cr.toml session.sqlite \
      && "$COSMICRAY_BIN" dump session.sqlite > dump.jsonl )
    python - "$d/dump.jsonl" "${EXPECT_CR[$s]}" "$s" <<'EOF'
import json, sys
path, expect, suite = sys.argv[1], sys.argv[2], sys.argv[3]
tally = {}
with open(path, encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        rec = item[1]
        # cosmic-ray 8.7 dump record: {worker_outcome, test_outcome, output, diff}
        outcome = rec.get("test_outcome") or rec.get("worker_outcome") or "unknown"
        tally[outcome] = tally.get(outcome, 0) + 1
got = f"{tally.get('killed', 0)}/{tally.get('survived', 0)}"
extra = {k: v for k, v in tally.items() if k not in ("killed", "survived")}
verdict = "REPRODUCED" if got == expect else "MISMATCH"
print(f"[cosmic-ray] {suite}: killed/survived = {got}  (documented {expect})  -> {verdict}"
      + (f"  [other outcomes: {extra}]" if extra else ""))
sys.exit(0 if verdict == "REPRODUCED" else 1)
EOF
}

# -------- mutmut (WSL; mutmut 3.x refuses native Windows) -----------------------
run_mutmut_suite() {  # $1 = suite
    local s="$1" tally_txt
    if [ "$IN_WSL" -eq 1 ]; then
        local dest="$HOME/mutmut-lab-repro/$s"
        make_scratch "$dest" "$s" mutmut
        tally_txt="$dest/tally.txt"
        ( cd "$dest" \
          && timeout 560 "$MUTMUT_CMD" run \
          && "$MUTMUT_CMD" results --all true | awk '{print $NF}' | sort | uniq -c ) > "$tally_txt"
    else
        local dest_win="$SCRATCH_WIN/mutmut-$s"
        make_scratch "$dest_win" "$s" mutmut
        tally_txt="$dest_win/tally.txt"
        local win_dir
        win_dir="$(cygpath -w "$dest_win")"
        wsl_exec "
            set -e
            rm -rf \"\$HOME/mutmut-lab-repro/$s\" && mkdir -p \"\$HOME/mutmut-lab-repro/$s\"
            cp -r \"\$(wslpath -u '$win_dir')/.\" \"\$HOME/mutmut-lab-repro/$s/\"
            cd \"\$HOME/mutmut-lab-repro/$s\"
            timeout 560 $MUTMUT_CMD run
            $MUTMUT_CMD results --all true | awk '{print \$NF}' | sort | uniq -c
        " > "$tally_txt"
    fi
    if [ ! -f "$tally_txt" ]; then
        echo "[mutmut] $s: run failed, no tally produced (see output above)"
        return 1
    fi
    cat "$tally_txt"
    python - "$tally_txt" "${EXPECT_MUTMUT[$s]}" "$s" <<'EOF'
import re, sys
path, expect, suite = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(path, encoding="utf-8", errors="replace").read()
# The documented tally pipeline is:  mutmut results --all true | awk '{print $NF}'
# | sort | uniq -c   -> lines like "  133 killed" / "   43 survived" (or with an
# emoji marker in front of the word). Map every status token that appears.
KILLED = {"killed", "\U0001f389"}
SURVIVED = {"survived", "\U0001f615"}
killed = survived = 0
other = {}
for line in text.splitlines():
    m = re.match(r"\s*(\d+)\s+(.+)$", line)
    if not m:
        continue
    n, rest = int(m.group(1)), m.group(2).split()
    status = rest[-1]
    if status in KILLED:
        killed += n
    elif status in SURVIVED:
        survived += n
    else:
        other[status] = other.get(status, 0) + n
got = f"{killed}/{survived}"
verdict = "REPRODUCED" if got == expect else "MISMATCH"
print(f"[mutmut] {suite}: killed/survived = {got}  (documented {expect})  -> {verdict}"
      + (f"  [other outcomes: {other}]" if other else ""))
sys.exit(0 if verdict == "REPRODUCED" else 1)
EOF
}

if [ $HAVE_CR -eq 1 ]; then
    banner "cosmic-ray — ${SUITES[*]} (documented protocol: init/exec/dump per scratch suite)"
    # The documented run launched the four execs in parallel; sequential runs
    # give the same tallies but take ~4x longer (17-23 min per suite).
    for s in "${SUITES[@]}"; do
        run_cr_suite "$s" || FAILED=1
    done
fi

if [ $HAVE_MUTMUT -eq 1 ]; then
    banner "mutmut (WSL) — ${SUITES[*]} (documented protocol: timeout 560 mutmut run + results tally)"
    for s in "${SUITES[@]}"; do
        run_mutmut_suite "$s" || FAILED=1
    done
fi

banner "md5 check — pricing.py must be untouched"
MD5_AFTER="$(md5sum pricing.py | awk '{print $1}')"
echo "before: $MD5_ORIG"
echo "after:  $MD5_AFTER"
if [ "$MD5_ORIG" != "$MD5_AFTER" ]; then
    echo "ERROR: pricing.py changed during the run!"
    FAILED=1
fi

if [ "$FAILED" -ne 0 ]; then
    echo "MUTATION REPRODUCTION INCOMPLETE (see MISMATCH/ERROR lines above)."
    exit 1
fi
echo "tools run: cosmic-ray=$([ $HAVE_CR -eq 1 ] && echo yes || echo no), mutmut=$([ $HAVE_MUTMUT -eq 1 ] && echo yes || echo no)"
echo "MUTATION REPRODUCTION COMPLETE: every run tallies with docs/mutation-analysis.md."
