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
assert {"atomicity-stability.yml", "gapd-followups.yml", "gapd-rerun.yml", "lox-nav.yml",
        "rbf-field-replay.yml", "lean-check.yml", "lean-run.yml"} <= set(groups["research"])
assert not {"lean-occupancy.yml", "ontology-field.yml"} & set(workflows)
lean = workflows["lean-check.yml"]["jobs"]
assert lean == workflows["lean-run.yml"]["jobs"]
for job, command in (("check", "check_occupancy.sh"),
                     ("verify-measurements", "tools/occupancy/replay.py"),
                     ("verify-measurements", "tools/multimodal-occupancy/run.py"),
                     ("verify-measurements", "tools/ontology-field/run.py")):
    assert sum(command in step.get("run", "") for step in lean[job]["steps"]) == 1, command
PY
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
