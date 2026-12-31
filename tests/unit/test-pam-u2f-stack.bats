#!/usr/bin/env bats
# Static tests for the pam-u2f auth path in the shipped PAM stacks (no hardware).
# Asserts the U2F/HSM touch is REQUIRED (not sufficient) on both system-auth and sudo,
# uses the central authfile, and that the version floor matches the CVE fix.
# Run: bats tests/unit/test-pam-u2f-stack.bats

SYS="usr/lib/pam.d/yubiOS-system-auth"
SUDO="usr/lib/pam.d/yubiOS-sudo"

setup() {
  [ -f "$SYS" ]  || SYS="/usr/lib/pam.d/yubiOS-system-auth"
  [ -f "$SUDO" ] || SUDO="/usr/lib/pam.d/yubiOS-sudo"
}

pam_u2f_auth_line() { grep -E '^[[:space:]]*auth[[:space:]].*pam_u2f\.so' "$1" | head -n1; }

# -- system-auth ------------------------------------------------------------

@test "system-auth: pam_u2f is in the auth stack" {
  run pam_u2f_auth_line "$SYS"
  [ "$status" -eq 0 ]
  [ -n "$output" ]
}

@test "system-auth: pam_u2f is 'required' (touch always enforced, never sufficient)" {
  line="$(pam_u2f_auth_line "$SYS")"
  [[ "$line" == *required* ]]
  [[ "$line" != *sufficient* ]]
}

@test "system-auth: pam_u2f points at the central authfile" {
  line="$(pam_u2f_auth_line "$SYS")"
  [[ "$line" == *"authfile=/etc/yubico/u2f_keys"* ]]
}

@test "system-auth: pam_u2f sets cue and origin" {
  line="$(pam_u2f_auth_line "$SYS")"
  [[ "$line" == *" cue"* ]]
  [[ "$line" == *"origin=pam://yubiOS"* ]]
}

@test "system-auth: pam_unix cannot pass auth alone (deny terminator present)" {
  run grep -E '^[[:space:]]*auth[[:space:]]+required[[:space:]]+pam_deny\.so' "$SYS"
  [ "$status" -eq 0 ]
}

@test "system-auth: only user_unknown falls through pam_systemd_home (homed errors die)" {
  run grep -E '^-auth[[:space:]].*pam_systemd_home\.so' "$SYS"
  [ "$status" -eq 0 ]
  [[ "$output" == *"success=done"* ]]
  [[ "$output" == *"user_unknown=ignore"* ]]
  [[ "$output" == *"default=die"* ]]
  [[ "$output" != *"default=ignore"* ]]
}

@test "system-auth: pam_u2f uses nouserok for classic users without a key" {
  line="$(pam_u2f_auth_line "$SYS")"
  [[ "$line" == *" nouserok"* ]]
}

# -- sudo -------------------------------------------------------------------

@test "sudo: pam_u2f is required before the system-auth include" {
  line="$(pam_u2f_auth_line "$SUDO")"
  [[ "$line" == *required* ]]
  [[ "$line" == *"authfile=/etc/yubico/u2f_keys"* ]]
}

@test "sudo: pam_u2f origin matches enrollment (pam://yubiOS), no nouserok" {
  line="$(pam_u2f_auth_line "$SUDO")"
  [[ "$line" == *"origin=pam://yubiOS"* ]]
  [[ "$line" != *"nouserok"* ]]
}

@test "sudo: pam_u2f is the FIRST auth module (the only FIDO2 factor for homed users)" {
  first="$(grep -E '^[[:space:]]*auth[[:space:]]' "$SUDO" | head -n1)"
  [[ "$first" == *pam_u2f.so* ]]
}

@test "sudo: homed UIDs end the auth stack right after pam_u2f (no second PIN + touch, no pam_unix 'Password:')" {
  run grep -nE '^[[:space:]]*auth[[:space:]]' "$SUDO"
  [ "$status" -eq 0 ]
  # line order: pam_u2f, homed short-circuit, include system-auth
  [[ "$(sed -n 1p <<< "$output")" == *pam_u2f.so* ]]
  [[ "$(sed -n 2p <<< "$output")" == *"[success=done default=ignore] pam_succeed_if.so"* ]]
  [[ "$(sed -n 2p <<< "$output")" == *"uid >= 60001 uid <= 60513"* ]]
  [[ "$(sed -n 3p <<< "$output")" == *"include"*"system-auth"* ]]
  # never 'sufficient' or 'ok' on the short-circuit: done keeps an earlier pam_u2f failure
  [[ "$(sed -n 2p <<< "$output")" != *sufficient* ]]
  [[ "$(sed -n 2p <<< "$output")" != *"default=ok"* ]]
}

@test "sudo: account and session still include system-auth (pam_systemd_home session ref)" {
  grep -qE '^[[:space:]]*account[[:space:]]+include[[:space:]]+system-auth' "$SUDO"
  grep -qE '^[[:space:]]*session[[:space:]]+include[[:space:]]+system-auth' "$SUDO"
}

@test "system-auth (GDM/login) is untouched: pam_systemd_home first, then pam_u2f, pam_unix, pam_deny" {
  run grep -nE '^-?auth[[:space:]]' "$SYS"
  [[ "$(sed -n 1p <<< "$output")" == *pam_systemd_home.so* ]]
  [[ "$(sed -n 2p <<< "$output")" == *pam_u2f.so* ]]
  [[ "$(sed -n 3p <<< "$output")" == *pam_unix.so* ]]
  [[ "$(sed -n 4p <<< "$output")" == *pam_deny.so* ]]
  refute_succeed_if() { ! grep -q pam_succeed_if "$SYS"; }
  refute_succeed_if
}

# -- version floor (CVE fix) ------------------------------------------------

@test "pam-u2f version floor is documented at >= 1.3.1 and enforced in lib.sh" {
  run grep -REo '1\.3\.1' "$SYS" "$SUDO" usr/lib/yubiOS/lib.sh
  [ "$status" -eq 0 ]
}

@test "installed pam-u2f (if present) meets the 1.3.1 floor" {
  command -v rpm >/dev/null 2>&1 || skip "rpm not available"
  if ! v="$(rpm -q --qf '%{VERSION}' pam-u2f 2>/dev/null)"; then
    skip "pam-u2f not installed in this environment"
  fi
  [ -n "$v" ] || skip "pam-u2f not installed in this environment"
  run bash -c "printf '%s\n%s\n' '1.3.1' '$v' | sort -V | head -n1"
  [ "$output" = "1.3.1" ]
}

@test "all Containerfiles convert rpmdb.sqlite from WAL to DELETE journal mode before rootfs freeze" {
  # Containerfiles live at the repo root, two levels above this suite: the checkout
  # itself, or / inside the image where the hardening harness mounts each one.
  local root cf
  root="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd -P)"
  for cf in Containerfile Containerfile.dev Containerfile.assured; do
    [ -f "$root/$cf" ]
    grep -Fq 'PRAGMA journal_mode=DELETE' "$root/$cf"
    grep -Fq 'rpmdb.sqlite-wal' "$root/$cf"
  done
}

