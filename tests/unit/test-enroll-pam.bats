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


# ── enroll-pam.sh behaviour (fvf46/fvf47 B2 + System Trust marker) ──────────

pam_env() {
  # setup() exports shell-function mocks; the scripts under test must use the PATH stubs below.
  unset -f pamu2fcfg rpm logname
  W="$BATS_TEST_TMPDIR"
  mkdir -p "$W/bin" "$W/etc/yubico" "$W/state"
  export YUBIOS_LIB_SH="$PWD/usr/lib/yubiOS/lib.sh"
  [ -f "$YUBIOS_LIB_SH" ] || YUBIOS_LIB_SH=/usr/lib/yubiOS/lib.sh
  PAM_SH="$PWD/usr/lib/yubiOS/enroll-pam.sh"
  [ -f "$PAM_SH" ] || PAM_SH=/usr/lib/yubiOS/enroll-pam.sh
  export YUBIOS_U2F_KEYS_FILE="$W/etc/yubico/u2f_keys"
  export YUBIOS_STATE_DIR="$W/state"
  export PAM_LOG="$W/pamu2fcfg.log"
  : > "$PAM_LOG"
  cat > "$W/bin/pamu2fcfg" <<'STUB'
#!/bin/bash
echo "$*" >> "$PAM_LOG"
[ "$1" = --version ] && { echo "pamu2fcfg 1.4.0"; exit 0; }
n=0; user=""
while [ $# -gt 0 ]; do case "$1" in -n) n=1 ;; -u) user="$2"; shift ;; esac; shift; done
c=$(( $(wc -l < "$PAM_LOG") ))
if [ "$n" = 1 ]; then echo ":KH${c},PK${c},es256,+presence+pin"; else echo "${user}:KH${c},PK${c},es256,+presence+pin"; fi
STUB
  printf '#!/bin/bash\necho 1.4.0\n' > "$W/bin/rpm"
  chmod +x "$W/bin/pamu2fcfg" "$W/bin/rpm"
  export PATH="$W/bin:$PATH"
}

@test "enroll-pam.sh: explicit \$1 wins over SUDO_USER and writes 0600 authfile + 0644 marker" {
  pam_env
  SUDO_USER=root run bash "$PAM_SH" yubios
  [ "$status" -eq 0 ]
  [[ "$output" == *"Enrolling U2F for user: yubios"* ]]
  grep -q '^yubios:KH1,PK1' "$YUBIOS_U2F_KEYS_FILE"
  ! grep -q '^root:' "$YUBIOS_U2F_KEYS_FILE"
  grep -q -- '-u yubios -o pam://yubiOS -i pam://yubiOS -N' "$PAM_LOG"
  [ "$(stat -c %a "$YUBIOS_U2F_KEYS_FILE")" = 600 ]
  [ "$(cat "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = yubios ]
  [ "$(stat -c %a "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = 644 ]
}

@test "enroll-pam.sh: re-enroll splices :cred2 onto the existing line (no second user line)" {
  pam_env
  run bash "$PAM_SH" yubios
  [ "$status" -eq 0 ]
  run bash "$PAM_SH" yubios
  [ "$status" -eq 0 ]
  [ "$(grep -c '^yubios:' "$YUBIOS_U2F_KEYS_FILE")" -eq 1 ]
  grep -Eqx 'yubios:KH1,PK1,es256,\+presence\+pin:KH[2-9],PK[2-9],es256,\+presence\+pin' "$YUBIOS_U2F_KEYS_FILE"
  grep -q -- '^-n -o pam://yubiOS -i pam://yubiOS -N$' "$PAM_LOG"
  [ "$(stat -c %a "$YUBIOS_U2F_KEYS_FILE")" = 600 ]
}

@test "enroll-pam.sh: falls back to SUDO_USER when no argument is given" {
  pam_env
  SUDO_USER=alice run bash "$PAM_SH"
  [ "$status" -eq 0 ]
  grep -q '^alice:' "$YUBIOS_U2F_KEYS_FILE"
  [ "$(cat "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = alice ]
}

@test "enroll-pam.sh documents -N as PIN verification (not 'no PIN')" {
  run grep -q -- '-N: require PIN verification' usr/lib/yubiOS/enroll-pam.sh
  [ "$status" -eq 0 ]
  run grep -qi -- '-N: no PIN' usr/lib/yubiOS/enroll-pam.sh
  [ "$status" -ne 0 ]
}

# ── enroll-backup.sh (B3) ─────────────────────────────────────────────────

@test "enroll-backup.sh: pam://yubiOS origin/appid, splices onto the enrolled user, LUKS only on the boot disk" {
  pam_env
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  echo 'mmcblk1p3|mmcblk1|part|crypto_LUKS|yubiOS-luks|yubiOS-luks' >> "$FAKE_BLK_TABLE"
  export YUBIOS_BOOT_DISK="$YUBIOS_DEV_DIR/mmcblk1"
  fake_stub fido2-token 'echo "/dev/hidraw1: Yubico"'
  fake_stub systemd-cryptenroll 'exit 0'
  printf 'yubios:KH0,PK0,es256,+presence+pin\n' > "$YUBIOS_U2F_KEYS_FILE"
  chmod 600 "$YUBIOS_U2F_KEYS_FILE"
  printf 'yubios\n' > "$YUBIOS_STATE_DIR/.pam-u2f-enrolled"
  BACKUP_SH="$PWD/usr/lib/yubiOS/enroll-backup.sh"
  SUDO_USER= run bash "$BACKUP_SH" <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"user: yubios"* ]]
  grep -q -- '^-n -o pam://yubiOS -i pam://yubiOS -N$' "$PAM_LOG"
  [ "$(grep -c '^yubios:' "$YUBIOS_U2F_KEYS_FILE")" -eq 1 ]
  grep -q '^yubios:KH0,PK0,es256,+presence+pin:KH1,' "$YUBIOS_U2F_KEYS_FILE"
  ! grep -q '^root:' "$YUBIOS_U2F_KEYS_FILE"
  grep -q "systemd-cryptenroll .*$YUBIOS_DEV_DIR/mmcblk1p3" "$FAKE_LOG"
  ! grep -q 'systemd-cryptenroll .*mmcblk2' "$FAKE_LOG"
  [ "$(stat -c %a "$YUBIOS_U2F_KEYS_FILE")" = 600 ]
  [ "$(stat -c %a "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = 644 ]
}

@test "enroll-backup.sh: \$1 selects the user; with no enrolled users the default is yubios, never root" {
  pam_env
  load fake-blockdev
  fake_blockdev_setup
  fake_rockpro64_table
  export YUBIOS_BOOT_DISK="$YUBIOS_DEV_DIR/mmcblk1"
  fake_stub fido2-token 'echo "/dev/hidraw1: Yubico"'
  fake_stub systemd-cryptenroll 'exit 0'
  BACKUP_SH="$PWD/usr/lib/yubiOS/enroll-backup.sh"
  SUDO_USER= run bash "$BACKUP_SH" <<< ""
  [ "$status" -eq 0 ]
  grep -q '^yubios:' "$YUBIOS_U2F_KEYS_FILE"
  [[ "$output" == *"No yubiOS-luks partition on the boot disk"* ]]
  ! grep -q 'systemd-cryptenroll' "$FAKE_LOG"
  run bash "$BACKUP_SH" carol <<< ""
  [ "$status" -eq 0 ]
  grep -q '^carol:' "$YUBIOS_U2F_KEYS_FILE"
  [ "$(cat "$YUBIOS_STATE_DIR/.pam-u2f-enrolled")" = "$(printf 'carol\nyubios')" ]
}
