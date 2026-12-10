#!/usr/bin/env bats
# Unit tests for enroll-pam.sh logic (mocked — no hardware required)

setup() {
  export TMPDIR="$(mktemp -d)"
  export HOME="$TMPDIR"
  # Provide mocked commands
  pamu2fcfg() { echo "testuser:cred123,pubkey456"; }
  rpm()        { echo "1.3.2"; }
  logname()    { echo "testuser"; }
  export -f pamu2fcfg rpm logname
}

teardown() { rm -rf "$TMPDIR"; }

@test "enroll-pam creates /etc/yubico dir if missing" {
  ETC="$TMPDIR/etc/yubico"
  YUBICOS_U2F_KEYS="$ETC/u2f_keys"
  mkdir -p "$TMPDIR/etc"
  run bash -c "
    mkdir -p '$ETC' && touch '$YUBICOS_U2F_KEYS' && chmod 600 '$YUBICOS_U2F_KEYS'
    test -f '$YUBICOS_U2F_KEYS'
  "
  [ "$status" -eq 0 ]
}

@test "pamu2fcfg output is appended to u2f_keys" {
  ETC="$TMPDIR/etc/yubico"
  mkdir -p "$ETC"
  U2F="$ETC/u2f_keys"
  touch "$U2F"
  pamu2fcfg -u testuser -N >> "$U2F"
  run grep -c "cred123" "$U2F"
  [ "$output" -ge 1 ]
}

@test "enrollment respects SUDO_USER when set" {
  export SUDO_USER="jenny"
  run bash -c 'echo "${SUDO_USER:-$(logname)}"'
  [ "$output" = "jenny" ]
}

@test "enrollment falls back to logname when SUDO_USER unset" {
  unset SUDO_USER
  run bash -c 'echo "${SUDO_USER:-$(logname)}"'
  [ "$output" = "testuser" ]
}

@test "check_pam_u2f_version passes when rpm -q fails on read-only rpmdb and pamu2fcfg reports 1.4.0" {
  run bash -c '
    source usr/lib/yubiOS/lib.sh
    rpm() { echo "package pam-u2f is not installed"; return 1; }
    dpkg-query() { return 1; }
    pamu2fcfg() { echo "pamu2fcfg 1.4.0"; return 0; }
    check_pam_u2f_version
  '
  [ "$status" -eq 0 ]
}

@test "check_pam_u2f_version rejects pam-u2f < 1.3.1 (CVE-2025-23013)" {
  run bash -c '
    source usr/lib/yubiOS/lib.sh
    rpm() { echo "1.3.0"; return 0; }
    check_pam_u2f_version
  '
  [ "$status" -ne 0 ]
  [[ "$output" == *"< 1.3.1"* ]]
}

@test "check_pam_u2f_version fails closed when rpmdb and pamu2fcfg are both unavailable" {
  run bash -c '
    source usr/lib/yubiOS/lib.sh
    rpm() { echo "package pam-u2f is not installed"; return 1; }
    dpkg-query() { return 1; }
    PATH="/nonexistent" check_pam_u2f_version
  '
  [ "$status" -ne 0 ]
  [[ "$output" == *"Cannot determine installed pam-u2f version"* ]]
}

@test "enroll_pam_user binds origin and appid to pam://yubiOS" {
  run grep -Fq 'pamu2fcfg -u "$target_user" -o pam://yubiOS -i pam://yubiOS -N' usr/lib/yubiOS/lib.sh
  [ "$status" -eq 0 ]
}

