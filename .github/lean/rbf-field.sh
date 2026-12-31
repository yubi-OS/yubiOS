#!/usr/bin/env bash
# Run from the pinned research checkout so git archive, checksums and
# result comparisons all use the same revision as the replay programs.
set -euo pipefail

case "${1:?missing study name}" in
  replay)
    # Install offline replay dependencies
    (
      sudo apt-get update -qq
      sudo apt-get install -y python3-numpy python3-scipy python3-openpyxl python3-torch
    )
    # Replay the frozen decoder and geometry
    (
      data=papers/data/rbf-field
      out="$RUNNER_TEMP/reciprocal"
      mkdir -p "$out"
      unzip -oq "$data/width/bge-m3-bank.zip" -d "$out/bank"
      (cd "$data/ratios-review/checkpoint" && sha256sum -c SHA256SUMS)
      cat "$data"/ratios-review/checkpoint/q14-profile-ambient.pt.gz.[0-9][0-9] | gzip -dc > "$out/model.pt"
      /usr/bin/python3 tools/rbf-field/reciprocal.py "$out/model.pt" "$out"
      /usr/bin/python3 tools/rbf-field/reciprocal-pairs.py "$out/model.pt" "$out/paired-assignment.json"
      /usr/bin/python3 tools/rbf-field/curve-audit.py "$out/bank" "$out"
      node tools/rbf-field/normalized-placement.mjs "$out/bank" "$out/placement.json"
      /usr/bin/python3 tools/rbf-field/oracle-input.py "$out/bank" "$out/oracle"
      node tools/rbf-field/local-oracle.mjs "$out/oracle" "$out/oracle/verdicts.json"
      mkdir -p "$out/signed"
      signed="$data/reciprocal/signed"
      (cd "$signed/checkpoint" && sha256sum -c SHA256SUMS)
      cat "$signed"/checkpoint/native.pt.gz.[0-9][0-9] | gzip -dc > "$out/native.pt"
      echo 'fd722e9779b7aaeb50c85299d45cf5c61454bb40b1799d0988aef6df464ea7ad  native.pt' | (cd "$out" && sha256sum -c -)
      cp "$signed/source.f32" "$signed/source-receipt.json" "$out/signed/"
      /usr/bin/python3 tools/rbf-field/signed-decode.py native "$out/native.pt" --folder "$out/signed"
      /usr/bin/python3 tools/rbf-field/signed-decode.py powered "$out/model.pt" --folder "$out/signed"
      for arm in native powered; do
        cmp "$signed/$arm-generations.json" "$out/signed/$arm-generations.json"
      done
      /usr/bin/python3 tools/rbf-field/signed-reciprocal.py "$out/model.pt" "$out/signed/scores.json"
      /usr/bin/python3 tools/rbf-field/signed-reciprocal.py "$out/model.pt" "$out/signed/historical-scores.json" --folder "$data/reciprocal" --historical
      /usr/bin/python3 tools/rbf-field/check-reciprocal.py "$out" --signed
    )
    # Replay Q17 source routing and both decoder returns offline
    /usr/bin/python3 tools/rbf-field/check-route.py
    # Refit Q18 and verify both transfer and field decisions offline
    /usr/bin/python3 tools/rbf-field/check-selection.py
    # Replay Q19 queues, responses and shuffled evidence offline
    /usr/bin/python3 tools/rbf-field/check-acquisition.py
    # Replay Q20 signed directions, blind questions and shuffled controls offline
    /usr/bin/python3 tools/rbf-field/check-direction.py
    # Verify Q21 all-ones geometry, exhaustive completion and question costs
    /usr/bin/python3 tools/rbf-field/check-pole.py
    # Replay Q22 independent transfer and Q23 reserve evidence offline
    /usr/bin/python3 tools/rbf-field/check-expansion.py
    # Verify Q24 locked queues, marginal gain and parent controls offline
    /usr/bin/python3 tools/rbf-field/check-recovery.py
    # Refit Q25 and verify blinded priorities, review and matched controls
    /usr/bin/python3 tools/rbf-field/check-calibration.py
    # Verify Q26 grouped repair and harm forecasts on the occupation bank
    /usr/bin/python3 tools/rbf-field/check-repair.py
    # Check Q27 destinations, conditional outcomes and single-answer ceilings
    /usr/bin/python3 tools/rbf-field/check-transition.py
    # Re-solve Q28 minimum evidence and verify signed Walsh rankings
    /usr/bin/python3 tools/rbf-field/check-reachability.py
    ;;
  adaptive)
    # Extract just the Q29 reader and its archived inputs
    (
      out="$RUNNER_TEMP/q29"
      mkdir -p "$out"
      git archive HEAD -- LICENSE tools/rbf-field/{adaptive*.mjs,ADAPTIVE.md} \
        papers/data/rbf-field/{adaptive,MATH.md,DATAFLOW.md,QUESTION-AUDIT.md} \
        papers/data/rbf-field/repair/{LICENSE.md,occupations.json,receipt.json,vectors.f32} \
        papers/data/rbf-field/transitions/{LICENSE.md,skills.json} \
        papers/data/rbf-field/reachability/{LICENSE.md,diagnostics.json} | tar -xf - -C "$out"
      cd "$out"
      cp papers/data/rbf-field/adaptive/review.html review.html
      node tools/rbf-field/adaptive-run.mjs example nannies.json
    )
    # Replay Q29 stopping rules and verify both grouped splits offline
    (
      cd "$RUNNER_TEMP/q29"
      node tools/rbf-field/adaptive-run.mjs check
      node tools/rbf-field/adaptive-run.mjs request nannies.json greedy
    )
    ;;
  fusion)
    # Extract the Q30 reader, frozen traces and reference inputs
    (
      out="$RUNNER_TEMP/q30"
      mkdir -p "$out"
      git archive HEAD -- LICENSE tools/rbf-field/{fusion*.mjs,FUSION.md,adaptive*.mjs} \
        papers/data/rbf-field/{fusion,MATH.md,DATAFLOW.md,SOURCES.md,QUESTION-AUDIT.md} \
        papers/data/rbf-field/repair/{LICENSE.md,occupations.json,receipt.json,vectors.f32} \
        papers/data/rbf-field/transitions/{LICENSE.md,skills.json,receipt.json} \
        papers/data/rbf-field/reachability/{LICENSE.md,PAIRED.md,paired.json} \
        papers/data/rbf-field/adaptive/{PLAN.md,REPORT.md,results.json,*-primary.json} | tar -xf - -C "$out"
    )
    # Verify fusion decisions, matched budgets and grouped intervals offline
    (
      cd "$RUNNER_TEMP/q30"
      node tools/rbf-field/fusion-tests.mjs
      node tools/rbf-field/fusion-run.mjs check original
      node tools/rbf-field/fusion-run.mjs check reverse
      node tools/rbf-field/fusion-score.mjs check
      node tools/rbf-field/fusion-diagnostic.mjs check
      node tools/rbf-field/fusion-view.mjs review.html
      if command -v google-chrome >/dev/null; then
        google-chrome --headless --disable-gpu --dump-dom "file://$PWD/review.html" > "$RUNNER_TEMP/q30-dom.html"
        grep -Fq 'Start 49 → Final 51' "$RUNNER_TEMP/q30-dom.html"
      fi
      node tools/rbf-field/adaptive-run.mjs example nannies.json
      node tools/rbf-field/fusion-run.mjs request nannies.json sphere
    )
    ;;
  switch)
    # Refit Q31 within families and replay both frozen panels offline
    node tools/rbf-field/switch-tests.mjs
    node tools/rbf-field/switch-run.mjs check original
    node tools/rbf-field/switch-run.mjs check reverse
    node tools/rbf-field/switch-score.mjs check
    node tools/rbf-field/adaptive-run.mjs example "$RUNNER_TEMP/q31.json"
    node tools/rbf-field/switch-run.mjs request original "$RUNNER_TEMP/q31.json"
    ;;
  retention)
    # Refit Q32 and check paid subsets, interventions and matched comparisons
    node tools/rbf-field/retain-tests.mjs
    node tools/rbf-field/retain-run.mjs check original
    node tools/rbf-field/retain-run.mjs check reverse
    node tools/rbf-field/retain-score.mjs check
    node tools/rbf-field/retain-gap.mjs check
    node tools/rbf-field/adaptive-run.mjs example "$RUNNER_TEMP/q32.json"
    node tools/rbf-field/retain-run.mjs request original "$RUNNER_TEMP/q32.json"
    ;;
  allocation)
    # Refit Q33, replay paid and full-information decisions, and verify the outcome join
    node tools/rbf-field/allocate-tests.mjs
    node tools/rbf-field/allocate-run.mjs check original
    node tools/rbf-field/allocate-run.mjs check reverse
    node tools/rbf-field/allocate-score.mjs check
    node tools/rbf-field/adaptive-run.mjs example "$RUNNER_TEMP/q33.json"
    node tools/rbf-field/allocate-run.mjs request original "$RUNNER_TEMP/q33.json"
    ;;
  contrast)
    # Refit Q34 and verify both locked shortlists before joining outcomes
    node tools/rbf-field/contrast-tests.mjs
    for split in original reverse; do
      node tools/rbf-field/contrast-run.mjs train "$split"
      node tools/rbf-field/contrast-run.mjs freeze "$split"
    done
    git diff --exit-code -- papers/data/rbf-field/contrast
    node tools/rbf-field/contrast-score.mjs check
    ;;
  attainment)
    # Refit Q35 and compare six 705-check schedules before the outcome audit
    node tools/rbf-field/attain-tests.mjs
    for split in original reverse; do
      node tools/rbf-field/attain-run.mjs train "$split"
      node tools/rbf-field/attain-run.mjs freeze "$split"
    done
    git diff --exit-code -- papers/data/rbf-field/attainment
    node tools/rbf-field/attain-score.mjs check
    node tools/rbf-field/adaptive-run.mjs example "$RUNNER_TEMP/q35.json"
    node tools/rbf-field/attain-run.mjs request original "$RUNNER_TEMP/q35.json"
    ;;
  memory)
    # Refit Q36 inside reference folds and audit fixed Q35 purchases
    node tools/rbf-field/allocate-tests.mjs
    node tools/rbf-field/memory-tests.mjs
    for split in original reverse; do
      for phase in nested train freeze; do
        node tools/rbf-field/memory-run.mjs "$phase" "$split"
      done
    done
    git diff --exit-code -- papers/data/rbf-field/memory
    node tools/rbf-field/memory-score.mjs check
    ;;
  reliability)
    # Refit Q36b gates and verify all switches before joining outcomes
    node tools/rbf-field/rely-tests.mjs
    for split in original reverse; do
      node tools/rbf-field/rely-run.mjs train "$split"
      node tools/rbf-field/rely-run.mjs freeze "$split"
    done
    git diff --exit-code -- papers/data/rbf-field/reliability
    node tools/rbf-field/rely-score.mjs check
    ;;
  quaternary)
    # Refit Q37 and verify release transfer, field costs and conditional shuffles
    node tools/rbf-field/four-tests.mjs
    for split in original reverse; do
      node tools/rbf-field/four-run.mjs train "$split"
      node tools/rbf-field/four-run.mjs freeze "$split"
    done
    git diff --exit-code -- papers/data/rbf-field/quaternary
    node tools/rbf-field/four-score.mjs check
    node tools/rbf-field/four-shuffle.mjs check
    ;;
  alphabet)
    # Refit Q38 on reference families and replay frozen rating comparisons
    node tools/rbf-field/alphabet-tests.mjs
    replay_panel() {
      node tools/rbf-field/alphabet-run.mjs train "$1"
      node tools/rbf-field/alphabet-run.mjs freeze "$1"
    }
    replay_panel original &
    first=$!
    replay_panel reverse
    wait "$first"
    git diff --exit-code -- papers/data/rbf-field/alphabet
    node tools/rbf-field/alphabet-sensitivity.mjs check
    node tools/rbf-field/alphabet-score.mjs check
    ;;
  conditioning)
    # Verify Q39 generation and score archived Cloudflare returns offline
    (
      sudo apt-get update -qq
      sudo apt-get install -y python3-numpy python3-scipy python3-openpyxl python3-torch
      (cd papers/data/rbf-field/conditioning && sha256sum -c SHA256SUMS)
      /usr/bin/python3 tools/rbf-field/test-condition.py
      /usr/bin/python3 tools/rbf-field/condition-score.py check
      /usr/bin/python3 tools/rbf-field/condition-review.py "$RUNNER_TEMP/Q39-review.html"
    )
    # Replay Q40 evidence, role and signed reversal checks offline
    (
      (cd papers/data/rbf-field/grounded && sha256sum -c SHA256SUMS)
      /usr/bin/python3 tools/rbf-field/test-grounded.py
      /usr/bin/python3 tools/rbf-field/grounded-score.py replay
      /usr/bin/python3 tools/rbf-field/grounded-reverse.py replay
      /usr/bin/python3 tools/rbf-field/grounded-roles.py check
    )
    # Verify the Q41 role predictions, reversals and source-request policy
    (
      (cd papers/data/rbf-field/relations && sha256sum -c SHA256SUMS)
      /usr/bin/python3 tools/rbf-field/test-relations.py
      /usr/bin/python3 tools/rbf-field/relation-score.py replay
      /usr/bin/python3 tools/rbf-field/relation-review.py "$RUNNER_TEMP/PR342-Q41-review.html"
    )
    ;;
  corroboration)
    # Reproduce Q42 decisions before joining occupation labels
    (
      (cd papers/data/rbf-field/corroboration && sha256sum -c SHA256SUMS)
      node tools/rbf-field/corroborate-tests.mjs
      for split in original reverse; do
        for mode in pair priced single marginal shift; do
          node tools/rbf-field/corroborate-run.mjs freeze "$split" "$mode"
        done
        node tools/rbf-field/corroborate-run.mjs verify "$split"
      done
      git diff --exit-code -- papers/data/rbf-field/corroboration
      node tools/rbf-field/corroborate-score.mjs check
      node tools/rbf-field/corroborate-verify-score.mjs check
      node tools/rbf-field/adaptive-run.mjs example "$RUNNER_TEMP/q42.json"
      node tools/rbf-field/corroborate-run.mjs request original "$RUNNER_TEMP/q42.json"
    )
    # Replay controlled records and generate the offline reviewer
    (
      sudo apt-get update
      sudo apt-get install -y python3-numpy
      for program in test-corroborate corroborate-links corroborate-link-score corroborate-discover corroborate-discovery-score; do
        /usr/bin/python3 "tools/rbf-field/$program.py"
      done
      /usr/bin/python3 tools/rbf-field/corroborate-review.py "$RUNNER_TEMP/PR342-Q42-review.html"
    )
    ;;
  *)
    echo "Unknown study: $1" >&2
    exit 2
    ;;
esac
