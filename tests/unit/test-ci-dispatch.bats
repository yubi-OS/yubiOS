#!/usr/bin/env bats
# Exercise the dispatch contract offline, with no GitHub token or device access.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  [ -d "$ROOT/.github/workflows" ] || skip "requires a checkout"
}

@test "workflow events, dispatcher membership and shared Lean jobs stay consistent" {
  python3 -c 'import yaml' || skip "requires PyYAML"
  python3 - "$ROOT/.github/workflows" <<'PY'
import re
import sys
from pathlib import Path

import yaml

workflows = {f.name: yaml.safe_load(f.read_text()) for f in Path(sys.argv[1]).iterdir()
             if f.suffix in (".yaml", ".yml")}
for name, workflow in workflows.items():
    events = workflow.get("on") or workflow[True]
    assert "workflow_dispatch" in events, name
    assert set(events) <= {"workflow_dispatch", "schedule", "workflow_call"}, name

router = workflows["ci.yml"]
commands = router["jobs"]["dispatch"]["steps"][0]["run"]
groups = {k: children.split()
          for opts, children in re.findall(r"^ +([\w|-]+)\)\s+WORKFLOWS=\(([^)]+)\)", commands, re.M)
          for k in opts.split("|")}
stages = ("docker", "fetches", "tests", "forks", "builds", "vms", "misc", "flash")
assert sorted(groups["all"]) == sorted(set(workflows) - {"ci.yml"})
assert groups["all"] == [name for stage in stages for name in groups[stage]]
assert {"composefs-diag.yml", "composefs-matrix.yml"} <= set(groups["tests"])
assert groups["research"] == ["lean-check.yml", "lean-run.yml"]
assert not {"lean-occupancy.yml", "ontology-field.yml", "atomicity-stability.yml",
            "gapd-followups.yml", "gapd-rerun.yml", "lox-nav.yml",
            "rbf-field-replay.yml"} & set(workflows)
lean = workflows["lean-check.yml"]["jobs"]
assert lean == workflows["lean-run.yml"]["jobs"]
for job, command in (("check", "check_occupancy.sh"),
                     ("verify-measurements", "tools/occupancy/replay.py"),
                     ("verify-measurements", "tools/multimodal-occupancy/run.py"),
                     ("verify-measurements", "tools/ontology-field/run.py")):
    assert sum(command in step.get("run", "") for step in lean[job]["steps"]) == 1, command

# The newer tests and their manifest live at the dispatched revision.
steps = lean["rbf-research"]["steps"]
checkout, = [s for s in steps if s.get("uses", "").startswith("actions/checkout@")]
assert "ref" not in checkout["with"] and checkout["with"]["persist-credentials"] is False
commands = [line.strip() for s in steps for line in s.get("run", "").splitlines()]
restore = "python3 tools/rbf-field/replay_assets.py"
assert commands.index(restore) < commands.index(restore + " --check") < commands.index(
    "bash .github/lean/rbf-research.sh")

def runs(job):
    return [line.strip() for step in lean[job]["steps"] for line in step.get("run", "").splitlines()]

assert "python3 tools/rbf-field/check-reciprocal.py --index-only" in commands
later = lean["ssm-replay"]["steps"]
checkout, = [s for s in later if s.get("uses", "").startswith("actions/checkout@")]
assert "ref" not in checkout["with"] and checkout["with"]["persist-credentials"] is False
assert runs("ssm-replay").index(restore + " --check") < runs("ssm-replay").index(
    "bash .github/lean/rbf-later.sh")
measurements = runs("verify-measurements")
assert "python3 papers/scripts/phonon_followups.py" in measurements
assert not any("--only-5b" in line or "/usr/bin/python3" in line for line in measurements)
assert any("requirements-measurements.txt" in line for line in measurements)
assert "python3 tools/tautology-discerner/check_lean_corpus.py" in runs("run-real-statements")
PY
}

@test "Lean classifier rejects missing theorem coverage and changed statement text" {
  python3 - "$ROOT" "$BATS_TEST_TMPDIR" <<'PY'
from pathlib import Path
import json
import sys

root, tmp = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / "tools/tautology-discerner"))
from check_lean_corpus import pins, read_corpus

folder = tmp / "papers/data/lean"
folder.mkdir(parents=True)
source = folder / "Fixture.lean"
source.write_text("theorem example_one : 1 = 1 := by rfl\n")
entry = pins.extract_theorems(source.read_text())["example_one"]
manifest = {"lean_file": str(source.relative_to(tmp)), "theorems": [
    {"name": "example_one", "statement_sha256": entry["sha256"]}]}
(folder / "fixture-scope.json").write_text(json.dumps(manifest))
assert read_corpus(tmp) == ([("example_one", entry["statement"])], 1)
for change in ("theorem example_one : 2 = 2 := by rfl\n", "", source.read_text() +
               "theorem unindexed : True := by trivial\n"):
    source.write_text(change)
    try:
        read_corpus(tmp)
    except ValueError:
        continue
    raise AssertionError("Changed or unindexed Lean statements were accepted")
PY
}

@test "SSM coverage rejects skips and missing public test modules" {
  cd "$ROOT"
  python3 - "$BATS_TEST_TMPDIR/report.xml" <<'PY'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, ".github/lean")
from check_rbf_later import check_tests

report = Path(sys.argv[1])
suite = ET.Element("testsuite")
for path in Path("tools/rbf-field").glob("test_q*.py"):
    ET.SubElement(suite, "testcase", classname=path.stem + ".Example")
tree = ET.ElementTree(suite)
tree.write(report)
check_tests(report)
case = next(c for c in suite if c.get("classname").startswith("test_q65e_"))
ET.SubElement(case, "skipped")
for cause in ("skip", "missing module"):
    tree.write(report)
    try:
        check_tests(report)
    except ValueError:
        pass
    else:
        raise AssertionError(f"SSM coverage accepted a {cause}")
    if cause == "skip":
        suite.remove(case)
PY
}

@test "RBF research rejects changed study data before executing any readers" {
  cd "$BATS_TEST_TMPDIR"
  local data=papers/data/rbf-field study
  for study in conditioning grounded relations formation transport integration reconstruction symmetry; do
    mkdir -p "$data/$study"
    (cd "$data/$study" && echo verified > fixture && sha256sum fixture > SHA256SUMS)
  done
  echo changed > "$data/symmetry/fixture"
  run env LC_ALL=C bash "$ROOT/.github/lean/rbf-research.sh"
  [ "$status" -eq 1 ]
  [[ "$output" == *"fixture: FAILED"* ]]
  [ "$(grep -c 'fixture: OK' <<< "$output")" -eq 7 ]
}

@test "Lean matrices cover each study once and upload reports from the pinned RBF checkout" {
  python3 -c 'import yaml' || skip "requires PyYAML"
  python3 - "$ROOT" <<'PY'
import re
import sys
from pathlib import Path

import yaml

root = Path(sys.argv[1])
jobs = yaml.safe_load((root / ".github/workflows/lean-check.yml").read_text())["jobs"]
for key, script, studies in (
    ("research-measurements", "measurements.sh",
     "stability amplitude budget real-corpus gapd loxnav"),
    ("rbf-field", "rbf-field.sh",
     "replay adaptive fusion switch retention allocation contrast attainment "
     "memory reliability quaternary alphabet conditioning corroboration"),
):
    job = jobs[key]
    assert job["strategy"]["fail-fast"] is False
    entries = job["strategy"]["matrix"]["include"]
    expected = sorted(studies.split())
    assert sorted(entry["study"] for entry in entries) == expected
    source = (root / ".github/lean" / script).read_text()
    assert sorted(re.findall(r"^  ([\w-]+)\)", source, re.M)) == expected
    assert sum(script in s.get("run", "") for s in job["steps"]) == 1
    if key == "research-measurements":
        assert source.count("--admit-null --n-null 50") == 1
        real = source.split("  real-corpus)", 1)[1].split(";;", 1)[0]
        assert "python3 papers/scripts/gapD_selection_gate.py" in real
        assert "gapD_real_corpus_lens.py" not in real
        assert not any("--admit-null --n-null 50" in step.get("run", "")
                       for job in jobs.values() for step in job["steps"])

steps = jobs["rbf-field"]["steps"]
checkout, snapshot, run = steps[:3]
assert "ref" not in checkout["with"]
assert snapshot["with"]["path"] == run["working-directory"] == "replay"
pin = next(line for line in (root / "PINNED.md").read_text().splitlines()
           if "RBF replay snapshot" in line)
assert f'`{snapshot["with"]["ref"]}`' in pin
uploads = [s for s in steps if "actions/upload-artifact@" in s.get("uses", "")]
assert len(uploads) == 5
assert {s["with"]["name"]: s["if"] for s in uploads} == {
    "Q29-adaptive-stopping": "matrix.study == 'adaptive'",
    "Q30-fusion": "matrix.study == 'fusion'",
    "Q39-decoder-review": "matrix.study == 'conditioning'",
    "Q41-role-review": "matrix.study == 'conditioning'",
    "Q42-evidence-review": "matrix.study == 'corroboration'",
}
assert all(s["with"]["if-no-files-found"] == "error" for s in uploads)
PY
}

@test "Lean studies reject unknown names and propagate failed commands" {
  cd "$BATS_TEST_TMPDIR"
  export RUNNER_TEMP="$PWD"
  local study_path="$PWD:$PATH"
  cat > python3 <<'STUB'
#!/usr/bin/env bash
echo "$1" >> calls
exit 37
STUB
  chmod +x python3
  ln -s python3 node
  for driver in measurements rbf-field; do
    run env PATH="$study_path" bash "$ROOT/.github/lean/$driver.sh" unknown
    [ "$status" -eq 2 ]
  done
  [ ! -e calls ]
  run env PATH="$study_path" bash "$ROOT/.github/lean/measurements.sh" amplitude
  [ "$status" -eq 37 ]
  run env PATH="$study_path" bash "$ROOT/.github/lean/rbf-field.sh" switch
  [ "$status" -eq 37 ]
  [ "$(cat calls)" = $'papers/scripts/gapD_lens_power.py\ntools/rbf-field/switch-tests.mjs' ]
}

@test "composefs matrix isolates variants and stops on a failed known-answer control" {
  command -v jq >/dev/null || skip "requires jq"
  cd "$BATS_TEST_TMPDIR"
  mkdir bin
  export PATH="$PWD/bin:$PATH"
  export CONTROL TEST_DIGEST
  script="$ROOT/tools/composefs-matrix/matrix.sh"
  CONTROL="$(sed -n 's/^CTRL_EXPECTED=//p' "$script")"
  TEST_DIGEST="$(sed -n 's/^INSTALL_EXPECTED=//p' "$script")"
  cat > bin/sudo <<'STUB'
#!/usr/bin/env bash
set -eu
[[ $1 == podman && $* != *--privileged* ]]
case "$2" in
  create) echo new >> creates; echo disposable ;;
  mount) echo /unused ;;
  run)
    [[ "$*" == *--network=none* ]]
    if [[ "$*" == *:/target:rw* ]]; then
      echo 1792321520
    elif [[ "$*" == *:/target:ro* && "$*" == *compute-composefs-digest* ]]; then
      if [[ "$*" == *@sha256:fa02* ]]; then echo "v1-sha512-12:$CONTROL"; else echo "$TEST_DIGEST"; fi
    else exit 1; fi ;;
  rm) echo removed >> removals ;;
  pull|unmount) ;;
  *) exit 1 ;;
esac
STUB
  chmod +x bin/sudo
  run env IMAGE=docker.io/0mniteck/yubios:latest bash "$script"
  [ "$status" -eq 2 ]
  [ ! -f creates ]
  run env IMAGE='' bash "$script"
  [ "$status" -eq 0 ]
  [ "$(wc -l < creates)" -eq 16 ]
  [ "$(wc -l < removals)" -eq 16 ]
  jq -se 'length == 16 and .[0].id == "C01" and .[1].id == "V00" and .[-1].id == "V14"' matrix-out/results.jsonl
  custom="docker.io/0mniteck/yubios@sha256:$(printf '%064d' 1)"
  run env IMAGE="$custom" bash "$script"
  [ "$status" -eq 2 ]
  run env IMAGE='' CONTROL="$TEST_DIGEST" bash "$script"
  [ "$status" -eq 3 ]
  [ "$(wc -l < creates)" -eq 17 ]
  [ "$(wc -l < removals)" -eq 17 ]
  run env IMAGE="$custom" CUSTOM_EPOCH=1700000000 CUSTOM_UKI="$CONTROL" CUSTOM_INSTALL="$TEST_DIGEST" bash "$script"
  [ "$status" -eq 0 ]
  jq -e '.source_date_epoch == 1700000000' matrix-out/baseline.json
}
