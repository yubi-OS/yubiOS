#!/usr/bin/env bash
# Run in papers/data/lean after the common, checksum-verified Lean installation.
# OccupancyBounds imports Mathlib, unlike the eight prelude-only modules.
set -euo pipefail

python3 - <<'PYTHON'
import json
import re
from pathlib import Path

paper = Path("../../conserved-occupancy-2026-11-25.tex").read_text()
paper = re.sub(r"(?<!\\)%[^\n]*", "", paper)
paper = paper.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
scope = json.loads(Path("occupancy-scope.json").read_text())
names = {item["name"] for item in scope["theorems"]}
counts = re.findall(r"\\code\{OccupancyBounds\.lean\}\s+contains\s+(\d+)\s+named theorems", paper)
if counts != [str(len(names))]:
    raise SystemExit(f"Manuscript theorem count {counts} differs from {len(names)} pins")
for label in re.findall(r"\\code\s*\{([^{}]*)\}", paper):
    label = label.strip()
    if label != "OccupancyBounds.lean" and re.fullmatch(r"[^\W\d]\w*(?:\.\w+)*['?!]*", label):
        raise SystemExit(f"Use the checked theorem macro for identifier {label!r}")
claims = [name.strip() for name in re.findall(r"\\proved\s*\{([^{}]*)\}", paper)]
if not claims or any(f"Occupancy.{claim}" not in names for claim in claims):
    raise SystemExit(f"Manuscript theorem references missing from scope: {claims}")
PYTHON

python3 check_forbidden_tokens.py --allow-mathlib-imports OccupancyBounds.lean
python3 pin_statements.py check --repo-root ../../.. occupancy-scope.json
test "$(cat lean-toolchain)" = 'leanprover/lean4:v4.35.0'

# Fetch the exact revisions in the Lake lockfile, then only the required cache.
jq -er '.packages[] | [.name,.url,.rev] | @tsv' lake-manifest.json > "$RUNNER_TEMP/occupancy-deps.tsv"
while IFS=$'\t' read -r name url rev; do
  dir=".lake/packages/$name"
  git init -q "$dir"
  git -C "$dir" remote add origin "$url"
  git -C "$dir" fetch -q --depth=1 origin "$rev"
  git -C "$dir" checkout -q --detach FETCH_HEAD
  test "$(git -C "$dir" rev-parse HEAD)" = "$rev"
done < "$RUNNER_TEMP/occupancy-deps.tsv"
mapfile -t imports < <(awk '/^import Mathlib\./ {print $2}' OccupancyBounds.lean)
lake exe cache get "${imports[@]}"

mkdir -p .lake/build/lib/lean
lake env lean -DwarningAsError=true -o .lake/build/lib/lean/OccupancyBounds.olean OccupancyBounds.lean
lake env leanchecker --fresh OccupancyBounds
python3 check_lean_axioms.py --gen --source OccupancyBounds.lean --out "$RUNNER_TEMP/OccupancyProbe.lean"
lake env lean "$RUNNER_TEMP/OccupancyProbe.lean" > "$RUNNER_TEMP/occupancy-axioms.txt"
python3 check_lean_axioms.py --mode enumerate --source OccupancyBounds.lean \
  --axioms "$RUNNER_TEMP/occupancy-axioms.txt" --manifest occupancy-scope.json --require-coverage occupancy-scope.json
