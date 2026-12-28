#!/usr/bin/env bats
# Unit tests for scripts/verify-beta-gates.py (OMN-215).
# The positive case runs against the repository as committed. Every negative case
# copies the exact files the verifier reads (--list-inputs) and changes one fact, so
# a FAIL line means the verifier computed the drift from the file contents.
# shellcheck disable=SC2016

setup() {
  REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
  SCRIPT="$REPO_ROOT/scripts/verify-beta-gates.py"
  [ -f "$SCRIPT" ] || skip "repo checkout not available"
  python3 -c 'import yaml' 2>/dev/null || skip "python3-yaml not installed"
  FAKE="$BATS_TEST_TMPDIR/repo"
  mkdir -p "$FAKE"
  (cd "$REPO_ROOT" && python3 "$SCRIPT" --repo . --list-inputs) > "$BATS_TEST_TMPDIR/inputs"
  (cd "$REPO_ROOT" && xargs -a "$BATS_TEST_TMPDIR/inputs" cp -p --parents -t "$FAKE")
  if [ -d "$REPO_ROOT/refs" ]; then mkdir -p "$FAKE/refs" && cp -p "$REPO_ROOT"/refs/*.md "$FAKE/refs/" 2>/dev/null || true; fi
  if [ -d "$REPO_ROOT/tests/unit" ]; then mkdir -p "$FAKE/tests/unit" && cp -p "$REPO_ROOT"/tests/unit/*.bats "$FAKE/tests/unit/"; fi
}

verify() { run python3 "$SCRIPT" --repo "$FAKE" "$@"; }

zeros() { printf '0%.0s' $(seq 64); }

close_omn215_fixture() {
  # Replace the evidence as well as the status so neither case inherits a real run.
  local evidence='`scripts/verify-beta-gates.py`, `tests/unit/test-verify-beta-gates.bats`, `tests/unit/test_beta_release.py`'
  if [ -n "${1:-}" ]; then
    evidence="run $1, $evidence"
  fi
  sed -i -E "s#^(\| OMN-215 \| P1 \| )[^|]*\|[^|]*\|#\1Closed | $evidence |#" "$FAKE/docs/BETA.md"
}

@test "offline gates pass on the repository as committed" {
  run python3 "$SCRIPT" --repo "$REPO_ROOT" --offline
  echo "$output"
  [ "$status" -eq 0 ]
  [[ "$output" == *"SUMMARY 13/13 gates pass"* ]]
}

@test "--list-inputs names the files every gate reads" {
  grep -qx 'PINNED.md' "$BATS_TEST_TMPDIR/inputs"
  grep -qx 'docs/BETA.md' "$BATS_TEST_TMPDIR/inputs"
  grep -qx '.github/workflows/ci_firmware-rk.yml' "$BATS_TEST_TMPDIR/inputs"
  grep -qx 'usr/lib/bootc/kargs.d/50-yubiOS.toml' "$BATS_TEST_TMPDIR/inputs"
  grep -qx 'yubiOS.rego' "$BATS_TEST_TMPDIR/inputs"
}

@test "the copied input set reproduces the committed verdicts" {
  verify --offline
  [ "$status" -eq 0 ]
}

@test "G1 fails when the Containerfile FROM drifts from PINNED.md" {
  # The FROM may name quay.io or the digest-preserving build-cache mirror (fetch-fedora-bootc-manifest).
  sed -i -E '0,/^(FROM (quay\.io\/fedora\/fedora-bootc|docker\.io\/0mniteck\/build-cache))@sha256:[0-9a-f]{64}/s//\1@sha256:'"$(zeros)"'/' "$FAKE/Containerfile"
  grep -qE "^FROM [^ ]+@sha256:$(zeros) AS rootfs_prep" "$FAKE/Containerfile"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G1 base-image-lockstep"* ]]
}

@test "G1 accepts the build-cache mirror form of the pinned digest" {
  d="$(grep -oE '^FROM (quay\.io/fedora/fedora-bootc|docker\.io/0mniteck/build-cache)@sha256:[0-9a-f]{64}' "$FAKE/Containerfile" | head -n1 | sed 's/.*@//')"
  [ -n "$d" ]
  sed -i -E "s#^FROM quay\.io/fedora/fedora-bootc@${d}#FROM docker.io/0mniteck/build-cache@${d}#" "$FAKE/Containerfile"
  sed -i -E "s#FEDORA_BOOTC_IMAGE: quay\.io/fedora/fedora-bootc@${d}#FEDORA_BOOTC_IMAGE: docker.io/0mniteck/build-cache@${d}#" \
    "$FAKE/.github/workflows/ci_mkosi-installer.yml" "$FAKE/.github/workflows/ci_fork_gnome-control-center.yml" \
    "$FAKE/.github/workflows/ci_test_uki-composefs-matrix.yml"
  verify --offline
  [[ "$output" == *"PASS G1 base-image-lockstep"* ]]
}

@test "G1 fails when FEDORA_BOOTC_IMAGE in ci_mkosi-installer.yml drifts" {
  sed -i -E 's#(FEDORA_BOOTC_IMAGE: [^@]+@sha256:)[0-9a-f]{64}#\1'"$(zeros)"'#' "$FAKE/.github/workflows/ci_mkosi-installer.yml"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G1"*"ci_mkosi-installer.yml: FEDORA_BOOTC_IMAGE"* ]]
}

@test "G1 fails when FEDORA_BOOTC_IMAGE in ci_test_uki-composefs-matrix.yml drifts" {
  sed -i -E 's#(FEDORA_BOOTC_IMAGE: [^@]+@sha256:)[0-9a-f]{64}#\1'"$(zeros)"'#' "$FAKE/.github/workflows/ci_test_uki-composefs-matrix.yml"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G1"*"ci_test_uki-composefs-matrix.yml: FEDORA_BOOTC_IMAGE"* ]]
}

@test "G1 mirrored consumers match the fetch-fedora-bootc-manifest mirrored_consumers set" {
  python3 - "$REPO_ROOT" <<'PY'
import ast, re, sys
from pathlib import Path
root = Path(sys.argv[1])
src = (root / "scripts/verify-beta-gates.py").read_text()
gate = set(ast.literal_eval(re.search(r"^MIRRORED_CONSUMERS = (\(.*?\))$", src, re.M).group(1)))
wf = (root / ".github/workflows/fetch-fedora-bootc-manifest.yml").read_text()
fetch = set(ast.literal_eval(re.search(r"mirrored_consumers = (\{.*?\})", wf).group(1)))
assert gate == fetch, (sorted(gate), sorted(fetch))
PY
}

@test "G3 fails on an action SHA that PINNED.md does not list" {
  printf 'jobs:\n  x:\n    runs-on: ubuntu-26.04\n    steps:\n      - uses: actions/checkout@%s\n' "$(printf 'a%.0s' $(seq 40))" > "$FAKE/.github/workflows/zz-bad.yml"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G3"*"zz-bad.yml"* ]]
}

@test "G4 fails when the Antimony x86_64 sha256 differs from PINNED.md" {
  sed -i -E '/x86_64\) \\/,/;;/ s/ant_sha256="[0-9a-f]{64}"/ant_sha256="'"$(printf 'b%.0s' $(seq 64))"'"/' "$FAKE/Containerfile"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G4"*"x86_64"* ]]
}

@test "G5 reports a duplicate ADR and a missing ADR-037" {
  printf '\n## ADR-001: duplicate\n' >> "$FAKE/docs/ADR.md"
  sed -i -E 's/^## ADR-037:/## ADR-0037X:/' "$FAKE/docs/ADR.md"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"duplicate ADR numbers: [1]"* ]]
  [[ "$output" == *"docs/ADR.md lacks ADR-037"* ]]
}

@test "G7 fails without docs/INSTALL.md" {
  rm -f "$FAKE/docs/INSTALL.md"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G7 beta-docs: missing docs/INSTALL.md"* ]]
}

@test "G8 fails when a Ranked Roadmap issue loses its Gate Status row" {
  sed -i -E '/^\| OMN-214 \|/d' "$FAKE/docs/BETA.md"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"OMN-214: Ranked Roadmap issue has no Gate Status row"* ]]
}

@test "G8 rejects an unknown status, a wrong tier and a missing evidence path" {
  sed -i -E 's/^(\| OMN-213 \| P1 \| )Code Shipped \(Hardware Proof Pending\)/\1Done/' "$FAKE/docs/BETA.md"
  sed -i -E 's/^\| OMN-212 \| P1 \|/| OMN-212 | P2 |/' "$FAKE/docs/BETA.md"
  sed -i -E 's#^(\| OMN-215 \| P1 \| [^|]*\| )#\1`refs/does-not-exist-2026-12-14.md`; #' "$FAKE/docs/BETA.md"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"OMN-213: status 'Done' not in"* ]]
  [[ "$output" == *"OMN-212: Gate Status tier P2 != Ranked Roadmap tier P1"* ]]
  [[ "$output" == *"evidence path refs/does-not-exist-2026-12-14.md does not exist"* ]]
}

@test "G9 fails when mkosi.conf goes back to audit=0" {
  sed -i -E 's/^([[:space:]]+)audit=1$/\1audit=0/' "$FAKE/mkosi.conf"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G9"*"mkosi.conf: kernel command line still carries audit=0"* ]]
}

@test "G9 parses the kargs TOML arrays, so a commented audit=1 does not count" {
  sed -i -E 's/^([[:space:]]*)"audit=1",/\1# "audit=1",/' "$FAKE/usr/lib/bootc/kargs.d/50-yubiOS.toml"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"usr/lib/bootc/kargs.d/50-yubiOS.toml: kernel command line lacks audit=1"* ]]
}

@test "G10 fails when the Containerfile stops stripping Secure Boot private keys" {
  sed -i -E 's#/usr/lib/yubiOS/secureboot/(\*\.key|ci-sb-db\.key)#/usr/lib/yubiOS/secureboot/README#g' "$FAKE/Containerfile"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G10 image-key-strip"* ]]
}

@test "G10 fails when the exported rootfs is flattened from a stage before the key strip" {
  grep -q '^COPY --from=rootfs_sealed / /$' "$FAKE/Containerfile" || skip "Containerfile has no rootfs_sealed stage"
  sed -i 's#^COPY --from=rootfs_sealed / /$#COPY --from=rootfs_prep / /#' "$FAKE/Containerfile"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G10"*"precedes the key-stripping stage"* ]]
}

@test "G11 fails when yubiOS.rego admits the mutable syft-scanner tag" {
  printf '\nallow if input.image.ref == "docker.io/docker/buildkit-syft-scanner:stable-1"\n' >> "$FAKE/yubiOS.rego"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"yubiOS.rego admits the mutable tag docker.io/docker/buildkit-syft-scanner:stable-1"* ]]
}

@test "G11 fails when the PINNED.md syft digest no longer matches policy or bake" {
  sed -i -E 's#(`docker\.io/docker/buildkit-syft-scanner:stable-1` \(multi-arch INDEX\) \| `sha256:)[0-9a-f]{64}#\1'"$(zeros)"'#' "$FAKE/PINNED.md"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G11 syft-scanner-pin"* ]]
}

@test "G12 fails when the pinned 0003 U-Boot patch bytes change" {
  p="$(ls "$FAKE"/firmware/u-boot/0003-*.patch | head -n1)"
  [ -f "$p" ]
  printf '\n' >> "$p"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL G12"*"0003-"*"is not pinned in the ci_firmware-rk.yml step that applies it"* ]]
}

@test "G13 fails when an owner script loses its executable bit" {
  chmod 0644 "$FAKE/usr/lib/yubiOS/usr-txn.sh"
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"usr/lib/yubiOS/usr-txn.sh is not executable"* ]]
}

@test "release mode fails while any P0 or P1 row is not Closed" {
  verify --offline --release-tag v0.9.0-beta.1 --no-network
  [ "$status" -eq 1 ]
  [[ "$output" == *"FAIL R2 release-gate-status"*"OMN-46 (P0) is not Closed at release"* ]]
}

@test "release mode passes R2 once every P0 and P1 row is Closed with resolvable evidence" {
  sed -i -E 's/^(\| OMN-[0-9]+ \| P[01] \| )(Open|Code Shipped \(Hardware Proof Pending\))( \|)/\1Closed\3/' "$FAKE/docs/BETA.md"
  close_omn215_fixture 12345678901
  sed -i -E 's/^- \[ \] P([01]):/- [x] P\1:/' "$FAKE/docs/TODO.md"
  sed -i -E '/^\| B-BETA-P[01] \|/d' "$FAKE/docs/BLOCKERS.md"
  verify --offline --release-tag v0.9.0-beta.1 --no-network
  echo "$output"
  [ "$status" -eq 0 ]
  [[ "$output" == *"PASS R2 release-gate-status"* ]]
  [[ "$output" == *"PASS R3 release-registers"* ]]
  [[ "$output" == *"phase=preflight release_verified=False"* ]]
}

@test "usage errors exit 2" {
  mkdir -p "$BATS_TEST_TMPDIR/empty"
  run python3 "$SCRIPT" --repo "$BATS_TEST_TMPDIR/empty"
  [ "$status" -eq 2 ]
  verify --release-tag beta1
  [ "$status" -eq 2 ]
}

@test "--json writes a machine report whose verdicts match the text output" {
  verify --offline --json "$BATS_TEST_TMPDIR/report.json"
  run python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
assert [g["id"] for g in r["gates"]] == ["G%d" % i for i in range(1, 14)], r["gates"]
assert r["ok"] is all(g["ok"] for g in r["gates"])
print("REPORT_OK", r["ok"])
' "$BATS_TEST_TMPDIR/report.json"
  [ "$status" -eq 0 ]
  [[ "$output" == REPORT_OK* ]]
}

@test "OMN-215 release preflight and independent completion checks" {
  run python3 "$REPO_ROOT/tests/unit/test_beta_release.py"
  echo "$output"
  [ "$status" -eq 0 ]
}

@test "OMN-215 cannot be closed on source paths alone" {
  close_omn215_fixture
  verify --offline
  [ "$status" -eq 1 ]
  [[ "$output" == *"OMN-215: Closed needs a prior main rehearsal run"* ]]
}

@test "OMN-215 release verification rejects partial and offline finalization" {
  verify --release-tag v0.9.0-beta.1 --finalize-run 123
  [ "$status" -eq 2 ]
  verify --release-tag v0.9.0-beta.1 --finalize-run 123 --installer-run 456 --sha "$(printf 'a%.0s' {1..40})" --no-network
  [ "$status" -eq 2 ]
  verify --release-tag v0.9.0-beta.1 --skip R2
  [ "$status" -eq 2 ]
}
