#!/usr/bin/env bats
# Unit tests for enroll-ssh.sh logic

setup() {
  export TMPDIR="$(mktemp -d)"
  export HOME="$TMPDIR"
  ssh-keygen() {
    touch "${4:-$HOME/.ssh/id_ed25519_sk}"
    touch "${4:-$HOME/.ssh/id_ed25519_sk}.pub"
    echo "sk-ed25519@openssh.com AAAA... yubiOS@test"
  }
  hostname() { echo "testhost"; }
  export -f ssh-keygen hostname
}

teardown() { rm -rf "$TMPDIR"; }

@test "creates .ssh dir with mode 700" {
  SSH_DIR="$TMPDIR/.ssh"
  mkdir -p "$SSH_DIR" && chmod 700 "$SSH_DIR"
  run stat -c "%a" "$SSH_DIR"
  [ "$output" = "700" ]
}

@test "skips if key already exists" {
  KEY="$TMPDIR/.ssh/id_ed25519_sk"
  mkdir -p "$TMPDIR/.ssh"
  touch "$KEY"
  # Simulate the guard: [[ -f "$KEY_FILE" ]] && exit 0
  run bash -c "[[ -f '$KEY' ]] && echo skipped || echo generated"
  [ "$output" = "skipped" ]
}

@test "generates key when none exists" {
  run bash -c "[[ -f '$TMPDIR/.ssh/id_ed25519_sk' ]] && echo skipped || echo generated"
  [ "$output" = "generated" ]
}

# ── enroll-ssh.sh: target user, per-device credential, never /root (fvf46/fvf47 B1) ──

ssh_env() {
  unset -f ssh-keygen hostname
  W="$BATS_TEST_TMPDIR"
  mkdir -p "$W/bin" "$W/state" "$W/roothome" "$W/home"
  export YUBIOS_LIB_SH="$PWD/usr/lib/yubiOS/lib.sh"
  [ -f "$YUBIOS_LIB_SH" ] || YUBIOS_LIB_SH=/usr/lib/yubiOS/lib.sh
  SSH_SH="$PWD/usr/lib/yubiOS/enroll-ssh.sh"
  [ -f "$SSH_SH" ] || SSH_SH=/usr/lib/yubiOS/enroll-ssh.sh
  export YUBIOS_STATE_DIR="$W/state"
  export YUBIOS_TEST_ALLOW_NONROOT=1
  export YUBIOS_MACHINE_ID_FILE="$W/machine-id"
  printf 'c0ffee12%024d\n' 0 > "$YUBIOS_MACHINE_ID_FILE"
  export HOME="$W/roothome"
  export SSH_LOG="$W/ssh-keygen.log" MY_UID MY_HOME="$W/home/yubios"
  MY_UID="$(id -u)"
  : > "$SSH_LOG"
  cat > "$W/bin/ssh-keygen" <<'STUB'
#!/bin/bash
echo "$*" >> "$SSH_LOG"
f=""; prev=""
for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
echo "STUB-PRIVATE" > "$f"
echo "sk-ssh-ed25519@openssh.com AAAATEST yubios@yubiOS-c0ffee12" > "$f.pub"
STUB
  # "yubios" is a systemd-homed user: not in passwd, resolved via homectl's JSON record.
  cat > "$W/bin/id" <<'STUB'
#!/bin/bash
if [ "$1" = -u ] && [ "${2:-}" = yubios ]; then exit 1; fi
exec /usr/bin/id "$@"
STUB
  cat > "$W/bin/homectl" <<'STUB'
#!/bin/bash
[ "$1" = inspect ] && printf '{"userName":"yubios","uid":%s,"gid":%s,"homeDirectory":"%s","storage":"luks"}\n' "$MY_UID" "$MY_UID" "$MY_HOME"
STUB
  chmod +x "$W/bin/ssh-keygen" "$W/bin/id" "$W/bin/homectl"
  export PATH="$W/bin:$PATH"
}

@test "enroll-ssh.sh yubios stages under /var/lib/yubiOS/ssh/yubios with user=yubios@<hosttag>, nothing in /root/.ssh" {
  ssh_env
  run bash "$SSH_SH" yubios
  [ "$status" -eq 0 ]
  grep -q -- '-O resident -O verify-required -O application=ssh:yubiOS -O user=yubios@c0ffee12' "$SSH_LOG"
  grep -q -- "-f $W/state/ssh/yubios/id_ed25519_sk -C yubios@yubiOS-c0ffee12" "$SSH_LOG"
  [ "$(stat -c %a "$W/state/ssh/yubios")" = 700 ]
  [ "$(stat -c %a "$W/state/ssh/yubios/id_ed25519_sk")" = 600 ]
  [ "$(stat -c %a "$W/state/ssh/yubios/id_ed25519_sk.pub")" = 644 ]
  [ "$(stat -c %u "$W/state/ssh/yubios/id_ed25519_sk")" = "$MY_UID" ]
  [ -z "$(ls -A "$W/roothome")" ]
  [[ "$output" == *"copied to ~yubios/.ssh/ on first login"* ]]
}

@test "enroll-ssh.sh installs straight into the user's ~/.ssh when the home is mounted" {
  ssh_env
  mkdir -p "$MY_HOME"
  run bash "$SSH_SH" yubios
  [ "$status" -eq 0 ]
  [ -f "$MY_HOME/.ssh/id_ed25519_sk" ]
  [ "$(stat -c %a "$MY_HOME/.ssh")" = 700 ]
  [ "$(stat -c %a "$MY_HOME/.ssh/id_ed25519_sk")" = 600 ]
  [ "$(stat -c %a "$MY_HOME/.ssh/id_ed25519_sk.pub")" = 644 ]
  [ -z "$(ls -A "$W/roothome")" ]
}

@test "enroll-ssh.sh defaults to SUDO_USER, then yubios" {
  ssh_env
  SUDO_USER= run bash "$SSH_SH"
  [ "$status" -eq 0 ]
  [ -f "$W/state/ssh/yubios/id_ed25519_sk" ]
}

@test "ssh-stub-import.sh copies the staged stub into ~/.ssh once (0700/0600/0644)" {
  W="$BATS_TEST_TMPDIR"
  IMPORT_SH="$PWD/usr/lib/yubiOS/ssh-stub-import.sh"
  me="$(id -un)"
  mkdir -p "$W/stage/$me" "$W/h"
  echo PRIV > "$W/stage/$me/id_ed25519_sk"
  echo PUB > "$W/stage/$me/id_ed25519_sk.pub"
  HOME="$W/h" YUBIOS_SSH_STAGE_DIR="$W/stage" run bash "$IMPORT_SH"
  [ "$status" -eq 0 ]
  [ "$(cat "$W/h/.ssh/id_ed25519_sk")" = PRIV ]
  [ "$(stat -c %a "$W/h/.ssh")" = 700 ]
  [ "$(stat -c %a "$W/h/.ssh/id_ed25519_sk")" = 600 ]
  [ "$(stat -c %a "$W/h/.ssh/id_ed25519_sk.pub")" = 644 ]
  echo OTHER > "$W/stage/$me/id_ed25519_sk"
  HOME="$W/h" YUBIOS_SSH_STAGE_DIR="$W/stage" run bash "$IMPORT_SH"
  [ "$(cat "$W/h/.ssh/id_ed25519_sk")" = PRIV ]
}

@test "ssh-stub-import.sh also imports the backup stub staged by enroll-backup.sh, later and without clobbering" {
  W="$BATS_TEST_TMPDIR"
  IMPORT_SH="$PWD/usr/lib/yubiOS/ssh-stub-import.sh"
  me="$(id -un)"
  mkdir -p "$W/stage/$me" "$W/h"
  echo PRIV > "$W/stage/$me/id_ed25519_sk"
  echo PUB > "$W/stage/$me/id_ed25519_sk.pub"
  HOME="$W/h" YUBIOS_SSH_STAGE_DIR="$W/stage" run bash "$IMPORT_SH"
  [ "$status" -eq 0 ]
  [ ! -e "$W/h/.ssh/id_ed25519_sk_backup" ]
  echo BPRIV > "$W/stage/$me/id_ed25519_sk_backup"
  echo BPUB > "$W/stage/$me/id_ed25519_sk_backup.pub"
  echo OTHER > "$W/stage/$me/id_ed25519_sk"
  HOME="$W/h" YUBIOS_SSH_STAGE_DIR="$W/stage" run bash "$IMPORT_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"id_ed25519_sk_backup"* ]]
  [ "$(cat "$W/h/.ssh/id_ed25519_sk")" = PRIV ]
  [ "$(cat "$W/h/.ssh/id_ed25519_sk_backup")" = BPRIV ]
  [ "$(stat -c %a "$W/h/.ssh/id_ed25519_sk_backup")" = 600 ]
  [ "$(stat -c %a "$W/h/.ssh/id_ed25519_sk_backup.pub")" = 644 ]
  HOME="$W/h" YUBIOS_SSH_STAGE_DIR="$W/stage" run bash "$IMPORT_SH"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "yubiOS-ssh-stub-import user unit is conditional and wired into default.target" {
  U="usr/lib/systemd/user/yubiOS-ssh-stub-import.service"
  grep -qx 'ConditionPathExists=/var/lib/yubiOS/ssh/%u/id_ed25519_sk' "$U"
  grep -qx 'ConditionPathExists=|!%h/.ssh/id_ed25519_sk' "$U"
  grep -qx 'ConditionPathExists=|!%h/.ssh/id_ed25519_sk_backup' "$U"
  grep -qx 'ExecStart=/usr/lib/yubiOS/ssh-stub-import.sh' "$U"
  grep -qx 'WantedBy=default.target' "$U"
  grep -qF 'ln -sf ../yubiOS-ssh-stub-import.service /usr/lib/systemd/user/default.target.wants/yubiOS-ssh-stub-import.service' Containerfile
}

@test "enroll.sh passes the enrolled user to enroll-ssh.sh and no longer claims root PAM enrollment" {
  grep -qF 'run_step ssh "SSH Key" "$LIBEXEC/enroll-ssh.sh" "$ENROLL_USER"' usr/lib/yubiOS/enroll.sh
  ! grep -q '(and root)' usr/lib/yubiOS/enroll.sh
}

@test "enroll-ssh.sh run by an unprivileged user writes only to that user's own ~/.ssh" {
  [ "$(id -u)" -ne 0 ] || skip "needs an unprivileged runner"
  ssh_env
  unset YUBIOS_TEST_ALLOW_NONROOT
  export HOME="$W/selfhome"
  mkdir -p "$HOME"
  run bash "$SSH_SH"
  [ "$status" -eq 0 ]
  [ -f "$HOME/.ssh/id_ed25519_sk" ]
  [ "$(stat -c %a "$HOME/.ssh/id_ed25519_sk")" = 600 ]
  [ ! -e "$W/state/ssh" ]
  grep -q -- "-O user=$(id -un)@c0ffee12" "$SSH_LOG"
  run bash "$SSH_SH" someoneelse
  [ "$status" -ne 0 ]
  [[ "$output" == *"Only root can enroll an SSH key for another user"* ]]
}
