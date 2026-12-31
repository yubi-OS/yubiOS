#!/usr/bin/env bats
# Lane 3 (OMN-211, OMN-218, OMN-194, OMN-205, OMN-219) unit tests, no hardware, no root:
#   - audit=1 + audit_backlog_limit=8192 parity across bootc kargs.d, bootc install, mkosi
#   - the exact Containerfile.dev kargs sed, run against the shipped kargs.d file
#   - yubios-dev-serial-getty-generator PORT_UNKNOWN (type 0) filter: RK3588, RK3399, QEMU
#   - ab-etc-merge.sh /usr upper manifest + read-only remount (ADR-035)
#   - usr-txn.sh (yubiOS-usr-txn) private-namespace transaction + manifest refresh
#   - yubiOS.rego digest-pinned build-cache / buildkit-syft-scanner rules (OPA when present)
#   - Containerfile Secure Boot key purge, sbkeys hand-off, /usr/bin links, unit enables
#   - PipeWire/WirePlumber no-root drop-ins and the HDMI sink priority demotion
# shellcheck disable=SC2016

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  CF="$(resolve Containerfile)"
  CFD="$(resolve Containerfile.dev)"
  CFA="$(resolve Containerfile.assured)"
  BAKE="$(resolve yubiOS-bake.hcl)"
  REGO="$(resolve yubiOS.rego)"
  KARGS="$(resolve usr/lib/bootc/kargs.d/50-yubiOS.toml)"
  INSTALL="$(resolve usr/lib/bootc/install/50-yubiOS.toml)"
  MKOSI="$(resolve mkosi.conf)"
  AB_SH="$(resolve usr/lib/yubiOS/ab-etc-merge.sh)"
  TXN_SH="$(resolve usr/lib/yubiOS/usr-txn.sh)"
  WP="$(resolve usr/share/wireplumber/wireplumber.conf.d/50-yubios-rk3588-hdmi-audio.conf)"
  W="$BATS_TEST_TMPDIR"
  export LOG="$W/calls.log"
  : > "$LOG"
  mkdir -p "$W/bin"
}

# `! cmd` never fails a bats test unless it is the last command (SC2314); refute does.
refute() {
  if "$@"; then
    echo "refuted command succeeded: $*" >&2
    return 1
  fi
}

stub() { # name body
  printf '#!/bin/bash\necho "%s $*" >> "$LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

# ── audit=1 parity (OMN-211 / ADR-035) ─────────────────────────────────────

@test "audit=1 audit_backlog_limit=8192 in kargs.d, bootc install and mkosi, never audit=0" {
  [ -f "$KARGS" ] || skip "repo checkout not available"
  grep -qx '  "audit=1",' "$KARGS"
  grep -qx '  "audit_backlog_limit=8192",' "$KARGS"
  [ "$(grep -cF '"audit=1",' "$KARGS")" -eq 1 ]
  grep -qF '"audit=1", "audit_backlog_limit=8192",' "$INSTALL"
  grep -qx '        audit=1' "$MKOSI"
  grep -qx '        audit_backlog_limit=8192' "$MKOSI"
  run grep -nE '"audit=0"|^[[:space:]]+audit=0$' "$KARGS" "$INSTALL" "$MKOSI"
  [ "$status" -ne 0 ]
  # all three cmdline sources still carry the same IMA / LUKS / SELinux set
  for k in selinux=0 ima_policy=tcb ima_hash=sha256 rd.luks=1; do
    grep -qF "\"$k\"" "$KARGS"
    grep -qF "\"$k\"" "$INSTALL"
    grep -qx "        $k" "$MKOSI"
  done
}

@test "Containerfile.dev kargs sed (run verbatim on the new 50-yubiOS.toml) injects earlycon once" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  cmd="$(grep -F "sed -i '/^[[:space:]]*\"\\(splash" "$CFD" | sed -E "s/^[[:space:]]*sed -i //; s/ \\\\$//")"
  [ -n "$cmd" ]
  cp "$KARGS" "$W/kargs.toml"
  eval "sed -i $cmd \"\$W/kargs.toml\""
  [ "$(grep -cF '"earlycon",' "$W/kargs.toml")" -eq 1 ]
  [ "$(grep -cF '"loglevel=7",' "$W/kargs.toml")" -eq 1 ]
  [ "$(grep -cF '"plymouth.enable=0",' "$W/kargs.toml")" -eq 1 ]
  [ "$(grep -cF '"rd.plymouth=0",' "$W/kargs.toml")" -eq 1 ]
  refute grep -Eq '"(quiet|splash)"' "$W/kargs.toml"
  grep -Fq '"audit=1",' "$W/kargs.toml"
  # earlycon lands right after the audit=1 anchor, inside the kargs array
  [ "$(grep -nF '"audit=1",' "$W/kargs.toml" | cut -d: -f1)" -eq $(( $(grep -nF '"earlycon",' "$W/kargs.toml" | cut -d: -f1) - 1 )) ]
  # the result is still a valid TOML array (Containerfile.dev guard + bootc parse)
  run python3 - "$W/kargs.toml" <<'PY'
import sys
try:
    import tomllib
except ImportError:
    sys.exit(0)
k = tomllib.load(open(sys.argv[1], "rb"))["kargs"]
assert k.count("earlycon") == 1 and "audit=1" in k and "audit_backlog_limit=8192" in k, k
assert "quiet" not in k and "splash" not in k, k
PY
  [ "$status" -eq 0 ]
  # the same RUN also guards the anchor and marks the dev image
  grep -qF "grep -Fq '\"audit=1\",' /usr/lib/bootc/kargs.d/50-yubiOS.toml" "$CFD"
  grep -qF 'install -m 0644 /dev/null /usr/lib/yubiOS/.dev-image' "$CFD"
  grep -qF 'install -m 0644 /dev/null /etc/yubiOS/.dev-image' "$CFD"
}

# ── yubios-dev-serial-getty-generator (OMN-218 dev-ttyS0.device) ────────────

gen_extract() {
  G="$W/yubios-dev-serial-getty-generator"
  awk '/<<'"'"'GENERATOR'"'"'$/ {f=1; next} /^GENERATOR$/ {f=0} f' "$CFD" > "$G"
  chmod +x "$G"
  [ -s "$G" ]
  FS="$W/fs"
  OUT="$W/out"
  rm -rf "$FS" "$OUT"
  mkdir -p "$FS/sys/class/tty/console" "$FS/dev" "$OUT"
}

tty_dev() { # name [driver] [type]
  touch "$FS/dev/$1"
  mkdir -p "$FS/sys/class/tty/$1/device"
  [ -z "${2:-}" ] || mkdir -p "$FS/sys/class/tty/$1/device/driver"
  [ -z "${3:-}" ] || echo "$3" > "$FS/sys/class/tty/$1/type"
}

run_gen() { YUBIOS_SYSFS="$FS/sys" YUBIOS_DEVFS="$FS/dev" run sh "$G" "$OUT" "$OUT.early" "$OUT.late"; }

@test "generator, fvf48 RK3588: bound serial8250 placeholder ttyS0 (type 0) gets no getty, ttyS2 (type 4) does" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  grep -qF 'serial_port_present' "$CFD"
  gen_extract
  run sh -n "$G"
  [ "$status" -eq 0 ]
  tty_dev ttyS0 driver 0
  tty_dev ttyS2 driver 4
  tty_dev ttyS6 driver 4
  echo "ttyS2" > "$FS/sys/class/tty/console/active"
  run_gen
  [ "$status" -eq 0 ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  [ "$(ls "$OUT/getty.target.wants")" = "serial-getty@ttyS2.service" ]
}

@test "generator, RK3588 with an empty type attribute treats the port as a placeholder" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver
  : > "$FS/sys/class/tty/ttyS0/type"
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ "$status" -eq 0 ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
}

@test "generator, fvf49 RK3399: BT serdev ttyS0 has no /dev node; ttyS2 (type 4) gets the getty" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  mkdir -p "$FS/sys/class/tty/ttyS0/device/driver"
  echo 4 > "$FS/sys/class/tty/ttyS0/type"
  tty_dev ttyS2 driver 4
  echo "ttyS2" > "$FS/sys/class/tty/console/active"
  run_gen
  [ "$status" -eq 0 ]
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  [ "$(ls "$OUT/getty.target.wants")" = "serial-getty@ttyS2.service" ]
}

@test "generator, QEMU: amd64 ttyS0 (16550A, type 4) and ARM64 ttyAMA0 (pl011) keep their getty" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver 4
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  gen_extract
  tty_dev ttyAMA0 "" 0
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyAMA0.service" ]
}

@test "generator falls back to the bound-driver check when the type attribute is missing" {
  [ -f "$CFD" ] || skip "repo checkout not available"
  gen_extract
  tty_dev ttyS0 driver
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
  gen_extract
  tty_dev ttyS0
  : > "$FS/sys/class/tty/console/active"
  run_gen
  [ ! -L "$OUT/getty.target.wants/serial-getty@ttyS0.service" ]
}

# ── ab-etc-merge.sh /usr upper manifest + ro flag (ADR-035) ───────────────────

ab_block() {
  R="$W/root"
  mkdir -p "$R/etc/yubiOS" "$R/dev" "$R/run/yubiOS/ab/usr-a/upper/bin" "$R/run/yubiOS/ab/usr-a/upper/lib"
  sed -n '/^# ADR-035 begin/,/^# ADR-035 end/p' "$AB_SH" \
    | sed 's#\([^A-Za-z0-9_.$}/-]\)/\(etc\|var\|dev\|usr\|run\)/#\1'"$R"'/\2/#g' > "$W/ab-adr035.sh"
  [ -s "$W/ab-adr035.sh" ]
  printf 'hello\n' > "$R/run/yubiOS/ab/usr-a/upper/bin/yubios-day2"
  chmod 0755 "$R/run/yubiOS/ab/usr-a/upper/bin/yubios-day2"
  printf 'lib\n' > "$R/run/yubiOS/ab/usr-a/upper/lib/a.so"
  ln -s ../bin/yubios-day2 "$R/run/yubiOS/ab/usr-a/upper/lib/link"
  stub findmnt 'echo "${FINDMNT_FSTYPE:-overlay}"'
  stub mount '[ "${MOUNT_BIND_FAIL:-0}" = 1 ] && [[ "$*" == *bind* ]] && exit 32; exit 0'
  export PATH="$W/bin:$PATH"
}

@test "ab-etc-merge.sh: ADR-035 block runs after the /usr overlay mount and before /var/home" {
  [ -f "$AB_SH" ] || skip "repo checkout not available"
  ov="$(grep -n 'mount -t overlay overlay' "$AB_SH" | cut -d: -f1)"
  b="$(grep -n '^# ADR-035 begin' "$AB_SH" | cut -d: -f1)"
  e="$(grep -n '^# ADR-035 end' "$AB_SH" | cut -d: -f1)"
  h="$(grep -n 'if \[ -b "\$YUBIOS_ROOT_LV" \]; then' "$AB_SH" | cut -d: -f1)"
  [ "$ov" -lt "$b" ] && [ "$b" -lt "$e" ] && [ "$e" -lt "$h" ]
  grep -qF 'mount -o remount,bind,ro /usr' "$AB_SH"
  grep -qF 'mount -o remount,ro /usr' "$AB_SH"
  grep -qF '/etc/yubiOS/usr-upper-writable' "$AB_SH"
  run bash -n "$AB_SH"
  [ "$status" -eq 0 ]
}

@test "ab-etc-merge.sh: writes a sorted upper manifest + its sha256 and flags /usr ro per mount" {
  [ -f "$AB_SH" ] || skip "repo checkout not available"
  ab_block
  run bash "$W/ab-adr035.sh"
  [ "$status" -eq 0 ]
  m="$R/run/yubiOS/usr-upper.manifest"
  [ -s "$m" ]
  [ "$(cut -f1 "$m" | tr '\n' ' ')" = "bin/yubios-day2 lib/a.so lib/link " ]
  [ "$(awk -F'\t' '$1=="bin/yubios-day2" {print $2, $3, $4}' "$m")" = "f $(printf 'hello\n' | sha256sum | cut -d' ' -f1) 755" ]
  [ "$(awk -F'\t' '$1=="lib/link" {print $2, $3}' "$m")" = "l $(printf '../bin/yubios-day2\n' | sha256sum | cut -d' ' -f1)" ]
  [ "$(cat "$R/run/yubiOS/usr-upper.sha256")" = "$(sha256sum "$m" | cut -d' ' -f1)" ]
  [[ "$output" == *"/usr upper entries=3 sha256="* ]]
  grep -qx 'mount -o remount,bind,ro /usr' "$LOG"
  refute grep -qx 'mount -o remount,ro /usr' "$LOG"
}

@test "ab-etc-merge.sh: manifest is deterministic and records overlay whiteouts" {
  [ -f "$AB_SH" ] || skip "repo checkout not available"
  ab_block
  if mknod "$R/run/yubiOS/ab/usr-a/upper/bin/removed" c 0 0 2>/dev/null; then wh=1; else wh=0; fi
  bash "$W/ab-adr035.sh" 2>/dev/null
  first="$(cat "$R/run/yubiOS/usr-upper.sha256")"
  touch -d @1 "$R/run/yubiOS/ab/usr-a/upper/lib/a.so"
  bash "$W/ab-adr035.sh" 2>/dev/null
  [ "$(cat "$R/run/yubiOS/usr-upper.sha256")" = "$first" ]
  if [ "$wh" = 1 ]; then
    [ "$(awk -F'\t' '$1=="bin/removed" {print $2, $3}' "$R/run/yubiOS/usr-upper.manifest")" = "c whiteout" ]
  fi
  printf 'tampered\n' > "$R/run/yubiOS/ab/usr-a/upper/lib/a.so"
  bash "$W/ab-adr035.sh" 2>/dev/null
  [ "$(cat "$R/run/yubiOS/usr-upper.sha256")" != "$first" ]
}

@test "ab-etc-merge.sh: /etc/yubiOS/usr-upper-writable or a non-overlay /usr skips the ro remount" {
  [ -f "$AB_SH" ] || skip "repo checkout not available"
  ab_block
  touch "$R/etc/yubiOS/usr-upper-writable"
  run bash "$W/ab-adr035.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"usr-upper-writable present"* ]]
  refute grep -q '^mount ' "$LOG"
  [ -s "$R/run/yubiOS/usr-upper.sha256" ]
  rm -f "$R/etc/yubiOS/usr-upper-writable"
  FINDMNT_FSTYPE=composefs run bash "$W/ab-adr035.sh"
  [ "$status" -eq 0 ]
  refute grep -q '^mount ' "$LOG"
}

@test "ab-etc-merge.sh: falls back to a superblock ro remount only when the bind remount fails" {
  [ -f "$AB_SH" ] || skip "repo checkout not available"
  ab_block
  MOUNT_BIND_FAIL=1 run bash "$W/ab-adr035.sh"
  [ "$status" -eq 0 ]
  [ "$(grep '^mount -o remount' "$LOG" | cut -d' ' -f3 | tr '\n' ' ')" = "remount,bind,ro remount,ro " ]
}

@test "ab-etc-merge.sh and usr-txn.sh produce byte-identical manifests" {
  [ -f "$TXN_SH" ] || skip "repo checkout not available"
  ab_block
  bash "$W/ab-adr035.sh" 2>/dev/null
  stub id 'echo 0'
  stub logger 'exit 0'
  YUBIOS_USR_UPPER_DIR="$R/run/yubiOS/ab/usr-a/upper" YUBIOS_USR_UPPER_MANIFEST="$W/txn.manifest" \
    YUBIOS_USR_UPPER_SHA256="$W/txn.sha256" run bash "$TXN_SH" --refresh-manifest
  [ "$status" -eq 0 ]
  cmp "$R/run/yubiOS/usr-upper.manifest" "$W/txn.manifest"
  cmp "$R/run/yubiOS/usr-upper.sha256" "$W/txn.sha256"
}

# ── usr-txn.sh (yubiOS-usr-txn) ─────────────────────────────────────────────

txn_env() {
  U="$W/upper"
  mkdir -p "$U/bin"
  export YUBIOS_USR_UPPER_DIR="$U" YUBIOS_USR_UPPER_MANIFEST="$W/run/usr-upper.manifest" \
    YUBIOS_USR_UPPER_SHA256="$W/run/usr-upper.sha256" YUBIOS_USR_DIR=/usr
  stub id 'echo "${FAKE_UID:-0}"'
  stub findmnt 'echo "${FINDMNT_FSTYPE:-overlay}"'
  stub logger 'exit 0'
  stub unshare 'while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do shift; done; shift; exec "$@"'
  stub mount 'if [ "${MOUNT_FAIL:-none}" = all ]; then exit 32; fi; if [ "${MOUNT_FAIL:-none}" = bind ] && [[ "$*" == *bind* ]]; then exit 32; fi; exit 0'
  export PATH="$W/bin:$PATH"
}

@test "usr-txn.sh: is executable-ready bash, shellcheck-clean and linked as /usr/bin/yubiOS-usr-txn" {
  [ -f "$TXN_SH" ] || skip "repo checkout not available"
  run bash -n "$TXN_SH"
  [ "$status" -eq 0 ]
  head -n1 "$TXN_SH" | grep -qx '#!/bin/bash'
  if command -v shellcheck >/dev/null 2>&1; then
    run shellcheck "$TXN_SH" "$AB_SH"
    echo "$output"
    [ "$status" -eq 0 ]
  fi
  grep -qF 'ln -sf /usr/lib/yubiOS/usr-txn.sh               /usr/bin/yubiOS-usr-txn' "$CF"
}

@test "usr-txn.sh: re-flags /usr rw only in a private namespace, propagates the exit code, refreshes the manifest" {
  [ -f "$TXN_SH" ] || skip "repo checkout not available"
  txn_env
  run bash "$TXN_SH" bash -c 'printf "new\n" > "$YUBIOS_USR_UPPER_DIR/bin/new-tool"; exit 3'
  [ "$status" -eq 3 ]
  grep -q '^unshare --mount --propagation private -- /bin/bash -c' "$LOG"
  grep -qx 'mount -o remount,bind,rw /usr' "$LOG"
  refute grep -q 'remount,bind,ro' "$LOG"
  grep -qF "$(printf 'bin/new-tool\tf\t%s\t' "$(printf 'new\n' | sha256sum | cut -d' ' -f1)")" "$W/run/usr-upper.manifest"
  [ "$(cat "$W/run/usr-upper.sha256")" = "$(sha256sum "$W/run/usr-upper.manifest" | cut -d' ' -f1)" ]
  run bash "$TXN_SH" true
  [ "$status" -eq 0 ]
}

@test "usr-txn.sh: bind remount refused -> superblock rw fallback; both refused -> exit 75" {
  [ -f "$TXN_SH" ] || skip "repo checkout not available"
  txn_env
  MOUNT_FAIL=bind run bash "$TXN_SH" true
  [ "$status" -eq 0 ]
  grep -qx 'mount -o remount,rw /usr' "$LOG"
  : > "$LOG"
  MOUNT_FAIL=all run bash "$TXN_SH" touch "$W/should-not-exist"
  [ "$status" -eq 75 ]
  [ ! -e "$W/should-not-exist" ]
}

@test "usr-txn.sh: rpm-ostree cannot run a private overlay transaction" {
  txn_env
  run bash "$TXN_SH" /usr/bin/rpm-ostree install tree
  [ "$status" -eq 64 ]
  [[ "$output" == *"yubiOS-usr-txn dnf install PACKAGE"* ]]
  refute grep -q '^unshare' "$LOG"
}

@test "usr-txn.sh: non-root 77, no command 64, non-overlay /usr 1" {
  [ -f "$TXN_SH" ] || skip "repo checkout not available"
  txn_env
  FAKE_UID=1000 run bash "$TXN_SH" true
  [ "$status" -eq 77 ]
  run bash "$TXN_SH"
  [ "$status" -eq 64 ]
  FINDMNT_FSTYPE=composefs run bash "$TXN_SH" true
  [ "$status" -eq 1 ]
  [[ "$output" == *"no A/B overlay"* ]]
  refute grep -q '^unshare' "$LOG"
}

# ── yubiOS.rego (OMN-219 / B-REPRO-MIRROR) ───────────────────────────────────

SYFT_DIGEST=sha256:a190379321cf51fba8c284a1834555b55e7bf58d577d574db23370461defc430

@test "yubiOS.rego: every deny reason is gated on not allow / not input.local; no mutable syft allow" {
  [ -f "$REGO" ] || skip "repo checkout not available"
  run python3 - "$REGO" <<'PY'
import re, sys
src = open(sys.argv[1]).read()
blocks = re.findall(r'reason\s*:=\s*msg\s*if\s*\{([^}]+)\}', src)
assert len(blocks) == 4, len(blocks)
for b in blocks:
    assert "not allow" in b and "not input.local" in b, b
assert 'buildkit-syft-scanner:stable-1"' not in src
assert set(re.findall(r'approved_registry\(ref\)\s+if\s+startswith\(ref,\s+"([^"]+)"\)', src)) == {
    "quay.io/fedora/", "dhi.io/", "ghcr.io/actions/", "ghcr.io/hadolint/"}
PY
  echo "$output"
  [ "$status" -eq 0 ]
  grep -qF "$SYFT_DIGEST" "$REGO"
  grep -qF "docker.io/docker/buildkit-syft-scanner@$SYFT_DIGEST" "$BAKE"
  grep -qF 'generator = SYFT_SCANNER_IMAGE' "$BAKE"
}

@test "yubiOS.rego: OPA decisions are total and conflict-free across the canonical/mutable/foreign matrix" {
  [ -f "$REGO" ] || skip "repo checkout not available"
  command -v opa >/dev/null 2>&1 || skip "opa not installed"
  d64="$(printf 'b%.0s' $(seq 64))"
  check() { # json expect_allow reason_substring
    run opa eval --format=json -d "$REGO" -I 'data.docker.decision' <<<"$1"
    echo "$1 -> $output"
    [ "$status" -eq 0 ]
    got="$(python3 -c 'import json,sys; v=json.load(sys.stdin)["result"][0]["expressions"][0]["value"]; print(str(v["allow"]).lower()); print(v["reason"])' <<<"$output")"
    [ "$(sed -n 1p <<<"$got")" = "$2" ]
    [[ "$(sed -n 2p <<<"$got")" == *"$3"* ]]
  }
  check '{"local":true}' true 'Build allowed.'
  check '{}' false 'Build evaluated.'
  check "{\"image\":{\"ref\":\"quay.io/fedora/fedora-bootc@sha256:$d64\",\"isCanonical\":true}}" true 'Build allowed.'
  check '{"image":{"ref":"quay.io/fedora/fedora-bootc:45","isCanonical":false}}' false 'uses a mutable tag'
  check "{\"image\":{\"ref\":\"docker.io/0mniteck/build-cache@sha256:$d64\",\"isCanonical\":true}}" true 'Build allowed.'
  check '{"image":{"ref":"docker.io/0mniteck/build-cache:45","isCanonical":false}}' false 'must be digest-pinned'
  check "{\"image\":{\"ref\":\"docker.io/0mniteck/build-cache-evil@sha256:$d64\",\"isCanonical\":true}}" false 'not from an approved registry'
  check "{\"image\":{\"ref\":\"docker.io/0mniteck/yubios@sha256:$d64\",\"isCanonical\":true}}" false 'not from an approved registry'
  check "{\"image\":{\"ref\":\"docker.io/docker/buildkit-syft-scanner@$SYFT_DIGEST\",\"isCanonical\":true}}" true 'Build allowed.'
  check "{\"image\":{\"ref\":\"docker.io/docker/buildkit-syft-scanner:stable-1@$SYFT_DIGEST\",\"isCanonical\":true}}" true 'Build allowed.'
  check '{"image":{"ref":"docker.io/docker/buildkit-syft-scanner:stable-1","isCanonical":false}}' false 'must be digest-pinned'
  check "{\"image\":{\"ref\":\"docker.io/docker/buildkit-syft-scanner@sha256:$d64\",\"isCanonical\":true}}" false 'is not the pinned digest'
  check "{\"image\":{\"ref\":\"docker.io/library/ubuntu@sha256:$d64\",\"isCanonical\":true}}" false 'not from an approved registry'
  check '{"image":{"ref":"docker.io/docker/dockerfile:1","isCanonical":false}}' false 'not from an approved registry'
}

# ── Containerfile key purge, sbkeys hand-off, links, enables ──────────────────

@test "Containerfile: ci-sb-db.key is purged after EFI signing, before the mtime clamp and the flatten" {
  [ -f "$CF" ] || skip "repo checkout not available"
  sign="$(grep -n 'sbverify --cert /usr/lib/yubiOS/secureboot/db.crt "$drv"' "$CF" | head -n1 | cut -d: -f1)"
  sbk="$(grep -nx 'COPY --from=rootfs_prep /usr/lib/yubiOS/secureboot/ /' "$CF" | cut -d: -f1)"
  purge="$(grep -n "rm -f /usr/lib/yubiOS/secureboot/\*.key /boot/EFI/yubiOS/secureboot/\*.key /boot/EFI/yubiOS/keys/\*.key" "$CF" | cut -d: -f1)"
  assert="$(grep -nF "test -z \"\$(find /usr/lib/yubiOS/secureboot -name '*.key' -print -quit)\"" "$CF" | cut -d: -f1)"
  clamp="$(grep -n 'add-det /usr/lib /usr/share' "$CF" | cut -d: -f1)"
  flat="$(grep -nx 'COPY --from=rootfs_sealed / /' "$CF" | cut -d: -f1)"
  [ -n "$sign" ] && [ -n "$sbk" ] && [ -n "$purge" ] && [ -n "$assert" ]
  [ "$sign" -lt "$sbk" ] && [ "$sbk" -lt "$purge" ] && [ "$purge" -lt "$assert" ] && [ "$assert" -lt "$clamp" ] && [ "$clamp" -lt "$flat" ]
  refute grep -qx 'COPY --from=rootfs_prep / /' "$CF"
  # no shipped stage reads the key from the rootfs any more
  for f in "$CF" "$CFD" "$CFA"; do
    refute grep -qF -- '--key /target/usr/lib/yubiOS/secureboot/ci-sb-db.key' "$f"
    grep -qF -- '--key /run/yubiOS-sbkeys/ci-sb-db.key' "$f"
  done
  grep -qF -- '--mount=type=bind,from=sbkeys,target=/run/yubiOS-sbkeys' "$CF"
  grep -qF -- '--mount=type=bind,from=yubios-sbkeys,target=/run/yubiOS-sbkeys' "$CFD"
  grep -qF -- '--mount=type=bind,from=yubios-sbkeys,target=/run/yubiOS-sbkeys' "$CFA"
  grep -qF 'YUBIOS_IMA_SB_DIR=/run/yubiOS-sbkeys' "$CFD"
  grep -qF 'yubios-sbkeys = "target:_yubios-sbkeys"' "$BAKE"
  [ "$(grep -cF 'yubios-sbkeys = "target:_yubios-sbkeys"' "$BAKE")" -eq 2 ]
  grep -qF 'target   = "sbkeys"' "$BAKE"
}

@test "Containerfile: the purge RUN, re-rooted, removes every *.key and keeps the public Secure Boot files" {
  [ -f "$CF" ] || skip "repo checkout not available"
  R="$W/sbroot"
  mkdir -p "$R/usr/lib/yubiOS/secureboot" "$R/boot/EFI/yubiOS/secureboot" "$R/boot/EFI/yubiOS/keys"
  for d in usr/lib/yubiOS/secureboot boot/EFI/yubiOS/secureboot boot/EFI/yubiOS/keys; do
    for f in ci-sb-db.key other.key db.crt PK.auth PK_null.auth; do echo "$f" > "$R/$d/$f"; done
  done
  awk '/^FROM rootfs_prep AS rootfs_sealed$/ {f=1} f && /^RUN rm -f/ {r=1} r {print} r && !/\\$/ {exit}' "$CF" \
    | sed 's/^RUN //; s#\([ ]\)/\(usr\|boot\)/#\1'"$R"'/\2/#g' > "$W/purge.sh"
  grep -q "$R/usr/lib/yubiOS/secureboot/\*.key" "$W/purge.sh"
  run sh "$W/purge.sh"
  [ "$status" -eq 0 ]
  run find "$R" -name '*.key'
  [ -z "$output" ]
  [ -s "$R/usr/lib/yubiOS/secureboot/db.crt" ] && [ -s "$R/boot/EFI/yubiOS/keys/PK_null.auth" ]
  # and the assertion half fails closed if a key reappears
  echo k > "$R/usr/lib/yubiOS/secureboot/late.key"
  run sh -c "test -z \"\$(find '$R/usr/lib/yubiOS/secureboot' -name '*.key' -print -quit)\""
  [ "$status" -ne 0 ]
}

@test "Containerfile*: *.key leak assertions use no pipe (hadolint DL4006, run 49479473443)" {
  [ -f "$CF" ] || skip "repo checkout not available"
  for f in "$CF" "$CFD" "$CFA"; do
    refute grep -qE "find [^|]*-name '\*\.key'[^|]*\| *grep" "$f"
    grep -qF -- "-name '*.key' -print -quit)\"" "$f"
  done
  grep -qF "test -z \"\$(find /usr/lib/yubiOS/secureboot -name '*.key' -print -quit)\" && \\" "$CF"
  grep -qF "test -z \"\$(find /boot/EFI/yubiOS -name '*.key' -print -quit)\" && \\" "$CF"
  grep -qF "test -z \"\$(find /target/usr/lib/yubiOS/secureboot /target/boot/EFI/yubiOS -name '*.key' -print -quit)\" && \\" "$CF"
}

@test "Containerfile: Beta CLI links, audit + mmc-utils, enabled units, F45 base digest" {
  [ -f "$CF" ] || skip "repo checkout not available"
  for pair in rotpk-preflight.sh:yubiOS-rotpk-preflight enroll-rpmb.sh:yubiOS-enroll-rpmb \
              enroll-backup.sh:yubiOS-enroll-backup verify-backup.sh:yubiOS-verify-backup \
              verify-sb-lockdown.sh:yubiOS-verify-sb-lockdown yubios-upgrade.sh:yubiOS-upgrade \
              usr-txn.sh:yubiOS-usr-txn; do
    grep -qE "ln -sf /usr/lib/yubiOS/${pair%%:*} +/usr/bin/${pair##*:} && \\\\$" "$CF"
  done
  grep -qE '^\s+audit \\$' "$CF"
  grep -qE '^\s+mmc-utils \\$' "$CF"
  grep -qF 'systemctl enable auditd.service && \' "$CF"
  grep -qF 'ln -sf ../yubiOS-verify-sb-lockdown.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-verify-sb-lockdown.service' "$CF"
  grep -qF 'ln -sf ../yubiOS-rotpk-preflight.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-rotpk-preflight.service' "$CF"
  # F45 base: quay.io or the digest-preserving build-cache mirror, pinned to the PINNED.md digest
  base_digest="$(sed -nE 's#^FROM (quay\.io/fedora/fedora-bootc|docker\.io/0mniteck/build-cache)@(sha256:[0-9a-f]{64}) AS rootfs_prep$#\2#p' "$CF")"
  [ -n "$base_digest" ]
  if [ -f "$(dirname "$CF")/PINNED.md" ]; then grep -qF "\`$base_digest\`" "$(dirname "$CF")/PINNED.md"; fi
  # standing rules: no --quiet/-q on dnf/rpm, python3 always env-prefixed, rpmdb DELETE mode kept
  for f in "$CF" "$CFD" "$CFA"; do
    refute grep -q -- '--quiet' "$f"
    refute grep -qE -- 'dnf[^|&;]* -q( |$)' "$f"
    grep -Fq 'PRAGMA journal_mode=DELETE' "$f"
  done
  # build-time python3 (RUN python3 -c/-m) is env-prefixed; the assured unit's
  # ExecStart=/usr/bin/python3 is runtime config, not a build invocation
  for f in "$CF" "$CFD" "$CFA"; do
    run bash -c "grep -hE 'python3 (-c|-m)' '$f' | grep -v 'PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3'"
    [ "$status" -ne 0 ]
  done
}

# ── PipeWire / WirePlumber (OMN-194 / OMN-218) ───────────────────────────────

@test "PipeWire/WirePlumber user units carry ConditionUser=!root drop-ins that lex-sort last" {
  for u in pipewire.service pipewire.socket wireplumber.service; do
    f="$(resolve "usr/lib/systemd/user/$u.d/yubiOS-no-root.conf")"
    [ -f "$f" ] || skip "repo checkout not available"
    grep -qx '\[Unit\]' "$f"
    grep -qx 'ConditionUser=!root' "$f"
    refute grep -q 'Before=gdm.service' "$f"
    [ "$(printf '%s\n%s\n' yubiOS-no-root.conf 50-upstream.conf | LC_ALL=C sort | tail -n1)" = yubiOS-no-root.conf ]
  done
  grep -qF "find /usr/lib/systemd/user -xdev -type f -name 'yubiOS-*.conf' -exec chmod 0644 {} +" "$CF"
}

@test "WirePlumber: HDMI sink demoted (priority 100) but never disabled" {
  [ -f "$WP" ] || skip "repo checkout not available"
  blk="$(awk '/node.name = "~alsa_output.platform-hdmi\*"/ {f=1} f {print} f && /^  }$/ {exit}' "$WP")"
  [[ "$blk" == *"priority.session = 100"* ]]
  [[ "$blk" == *"priority.driver = 100"* ]]
  refute grep -q 'device.disabled\|node.disabled' "$WP"
  analog="$(awk '/node.name = "~alsa_output.platform-analog-sound\*"/ {f=1} f {print} f && /^  }$/ {exit}' "$WP")"
  [[ "$analog" != *"priority."* ]]
}
