#!/usr/bin/env bats
# Unit tests for OMN-208 / OMN-209 / OMN-210 / OMN-212:
#   usr/lib/yubiOS/lib.sh                 milestone, efivar, signer selection, dev detection, secret mode
#   usr/lib/yubiOS/verify-sb-lockdown.sh  owner lockdown, replay rejection, self-heal, *.key check
#   usr/lib/yubiOS/enroll-backup.sh       5-boundary backup ceremony, dual-certificate db/KEK
#   usr/lib/yubiOS/verify-backup.sh       read-only backup check
#   usr/lib/yubiOS/uki/uki-sync-and-sign.sh  kargs.d cmdline, A/B entry preservation, --check
#   usr/lib/yubiOS/yubios-upgrade.sh      status / upgrade / resign / verify / tamper-check
#   ADR-039: loader/entries.staged/, +N boot counter arming, auto-fallback verify
# Hermetic: hardware and firmware tools are PATH stubs, efivarfs and the ESP are temp
# dirs, certificates are real (openssl). No root, no YubiKey, no shell bridges.
# shellcheck disable=SC2016  # stub bodies are literal by design

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

GG=8be4df61-93ca-11d2-aa0d-00e098032b8c
GD=d719b2cb-3d3a-4596-a3bc-dad00e67656f

setup() {
  command -v openssl >/dev/null || skip "openssl not installed"
  REAL_OPENSSL="$(command -v openssl)"
  export REAL_OPENSSL
  export YUBIOS_LIB_SH; YUBIOS_LIB_SH="$(resolve usr/lib/yubiOS/lib.sh)"
  VSB="$(resolve usr/lib/yubiOS/verify-sb-lockdown.sh)"
  BACKUP_SH="$(resolve usr/lib/yubiOS/enroll-backup.sh)"
  VBK="$(resolve usr/lib/yubiOS/verify-backup.sh)"
  SYNC_SH="$(resolve usr/lib/yubiOS/uki/uki-sync-and-sign.sh)"
  UPG="$(resolve usr/lib/yubiOS/yubios-upgrade.sh)"
  W="$BATS_TEST_TMPDIR"
  export W
  export YUBIOS_NO_KMSG=1
  export YUBIOS_STATE_DIR="$W/state"
  export YUBIOS_SB_KEYDIR="$W/keys"
  export YUBIOS_SYSTEM_SB_KEYDIR="$W/usr-sb"
  export YUBIOS_SB_ENROLLED_MARK="$W/state/.sb-enrolled"
  export YUBIOS_EFIVARS="$W/efivars"
  export YUBIOS_ESP="$W/esp"
  export YUBIOS_U2F_KEYS_FILE="$W/etc/u2f_keys"
  export YUBIOS_PKCS11_LIB="$W/libykcs11.so"
  export YUBIOS_RUN_DIR="$W/run"
  export YUBIOS_PROC_CMDLINE="$W/cmdline"
  export YUBIOS_BACKUP_WAIT_SECS=1
  export YUBIOS_BOOT_ENTRIES_DIR="$W/boot-entries"
  export STUB_LOG="$W/calls.log"
  mkdir -p "$W/bin" "$W/state" "$W/keys" "$W/usr-sb" "$W/efivars" "$W/esp/EFI/yubiOS/secureboot" \
    "$W/esp/EFI/yubiOS/keys" "$W/etc" "$W/run"
  : > "$STUB_LOG"
  : > "$YUBIOS_PROC_CMDLINE"
  touch "$YUBIOS_PKCS11_LIB"
  export PATH="$W/bin:$PATH"
}

# `! cmd` does not fail a Bats test mid-body; refute does.
refute() {
  if "$@"; then
    echo "refute: unexpectedly succeeded: $*" >&2
    return 1
  fi
  return 0
}

stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

# Real RSA-2048 key + self-signed cert + public key: $W/k/<name>.{key,crt,pub}
mkkey() {
  local n="$1" cnf="$W/openssl.cnf"
  mkdir -p "$W/k"
  printf '[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=x\n' > "$cnf"
  "$REAL_OPENSSL" req -x509 -newkey rsa:2048 -nodes -config "$cnf" -keyout "$W/k/$n.key" \
    -out "$W/k/$n.crt" -days 3 -subj "/CN=YUBIOS $n/" 2>/dev/null
  "$REAL_OPENSSL" pkey -in "$W/k/$n.key" -pubout -out "$W/k/$n.pub" 2>/dev/null
}

der_hex() { "$REAL_OPENSSL" x509 -in "$1" -outform DER | od -An -tx1 -v | tr -d ' \n'; }

set_var() {  # set_var <name> <guid> <data-file>
  { printf '\047\000\000\000'; cat "$3"; } > "$YUBIOS_EFIVARS/$1-$2"
}
set_u8() { printf '%b' "\\0007\\0000\\0000\\0000\\0$(printf '%03o' "$3")" > "$YUBIOS_EFIVARS/$1-$2"; }

# Fake ESL: "ESL:" + DER of the certificate (enough for DER containment checks).
stub_esl_tools() {
  stub cert-to-efi-sig-list '{ printf "ESL:"; "$REAL_OPENSSL" x509 -in "${@: -2:1}" -outform DER; } > "${!#}"'
  # -i <signed> -t T var esl out  -> out = "AUTH" + esl ; otherwise a forsig blob.
  stub sign-efi-sig-list 'if [ "$1" = -i ]; then { printf AUTH; cat "${@: -2:1}"; } > "${!#}"; else echo forsig > "${!#}"; fi'
  # Firmware: User Mode accepts an authenticated write only if STUB_REJECT is unset.
  stub efi-updatevar '[ -n "${STUB_REJECT:-}" ] && exit 1
f=""; prev=""; for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
v="${!#}"; case "$v" in db) g=d719b2cb-3d3a-4596-a3bc-dad00e67656f ;; *) g=8be4df61-93ca-11d2-aa0d-00e098032b8c ;; esac
{ printf "\047\000\000\000"; tail -c +5 "$f"; } > "$YUBIOS_EFIVARS/$v-$g"'
}

# ykman: serials from $W/serials (one per line); key per serial in $W/k/yk-<serial>.pub;
# without --device the single inserted key is $W/k/yk-current.pub.
stub_ykman() {
  stub ykman 'if [ "$1 $2" = "list --serials" ]; then cat "$W/serials" 2>/dev/null; exit 0; fi
dev=""; if [ "$1" = --device ]; then dev="$2"; shift 2; fi
if [ "$1 $2 $3 $4" = "piv keys export 9a" ]; then
  src="$W/k/yk-${dev:-current}.pub"; [ -f "$src" ] || exit 1; cp "$src" "$5"; exit 0
fi
exit 3'
}

# openssl: pkcs11 req/smime are simulated (key chosen from the token URI serial or
# the single current key); everything else is the real openssl.
stub_openssl() {
  cat > "$W/bin/openssl" <<'EOF'
#!/bin/bash
echo "openssl $*" >> "$STUB_LOG"
case " $* " in
  *" -provider pkcs11 "*)
    key=""; out=""; prev=""
    for a in "$@"; do
      case "$prev" in -key|-inkey) key="$a" ;; -out) out="$a" ;; esac
      prev="$a"
    done
    serial="$(printf '%s' "$key" | sed -n 's/.*%23\([0-9]*\).*/\1/p')"
    priv="$W/k/yk-${serial:-current}.key"
    if [ "$1" = req ]; then
      subj=""; prev=""; for a in "$@"; do [ "$prev" = -subj ] && subj="$a"; prev="$a"; done
      exec "$REAL_OPENSSL" req -x509 -sha256 -key "$priv" -subj "$subj" -out "$out" -days 3 -config "$W/openssl.cnf"
    fi
    echo "signed-by:$serial" > "$out"
    exit 0 ;;
esac
exec "$REAL_OPENSSL" "$@"
EOF
  chmod +x "$W/bin/openssl"
}

# Install a real key pair as YubiKey <serial> (and optionally as the single current key).
yk() {  # yk <serial> <keyname> [current]
  cp "$W/k/$2.pub" "$W/k/yk-$1.pub"; cp "$W/k/$2.key" "$W/k/yk-$1.key"
  if [ "${3:-}" = current ]; then cp "$W/k/$2.pub" "$W/k/yk-current.pub"; cp "$W/k/$2.key" "$W/k/yk-current.key"; fi
}

# Owner enrolled with the "primary" key: PK/KEK/db certs, single-cert ESLs, efivars.
owner_enrolled() {
  mkkey primary; mkkey backup
  local K="$YUBIOS_SB_KEYDIR" c
  for c in PK KEK db; do cp "$W/k/primary.crt" "$K/$c.crt"; done
  stub_esl_tools
  for c in PK KEK db; do cert-to-efi-sig-list -g x "$K/$c.crt" "$K/$c.esl"; done
  set_var PK "$GG" "$K/PK.esl"; set_var KEK "$GG" "$K/KEK.esl"; set_var db "$GD" "$K/db.esl"
  set_u8 SetupMode "$GG" 0; set_u8 SecureBoot "$GG" 1
  printf 'T_EPOCH=%s\nT=x\n' "$(( $(date -u +%s) + 86400 ))" > "$K/.sb-auth-time"
  touch "$YUBIOS_SB_ENROLLED_MARK"
  : > "$STUB_LOG"
}

# Two keys inserted: hidraw1 = primary (serial 111), hidraw2 = backup (serial 222),
# mapped through a fake sysfs USB serial attribute.
two_keys() {
  local s
  printf '111\n222\n' > "$W/serials"
  yk 111 primary; yk 222 backup
  stub fido2-token 'printf "/dev/hidraw1: vendor=0x1050 (Yubico)\n/dev/hidraw2: vendor=0x1050 (Yubico)\n"'
  export YUBIOS_SYSFS_ROOT="$W/sysroot"
  for s in 1:111 2:222; do
    mkdir -p "$W/sysroot/sys/devices/usb1/1-${s%%:*}/1-${s%%:*}:1.1/0003:1050:0407.000${s%%:*}" "$W/sysroot/sys/class/hidraw"
    echo "${s#*:}" > "$W/sysroot/sys/devices/usb1/1-${s%%:*}/serial"
    mkdir -p "$W/sysroot/sys/class/hidraw/hidraw${s%%:*}"
    ln -sfn "$W/sysroot/sys/devices/usb1/1-${s%%:*}/1-${s%%:*}:1.1/0003:1050:0407.000${s%%:*}" "$W/sysroot/sys/class/hidraw/hidraw${s%%:*}/device"
  done
}

# ══ lib.sh ═══════════════════════════════════════════════════════════════════

@test "lib: yubiOS_milestone prints one [yubiOS] line and writes <5> to the kmsg sink" {
  export YUBIOS_NO_KMSG=0 YUBIOS_KMSG="$W/kmsg"; : > "$W/kmsg"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_milestone "ENROLL_STEP_OK step=2 name=luks"'
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] ENROLL_STEP_OK step=2 name=luks" ]
  [ "$(cat "$W/kmsg")" = "<5>[yubiOS] ENROLL_STEP_OK step=2 name=luks" ]
}

@test "lib: efivar helpers skip the 4-byte attribute header" {
  set_u8 SetupMode "$GG" 1
  printf 'abc' > "$W/data"; set_var PK "$GG" "$W/data"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_efivar_u8 "$1"; echo; yubiOS_efivar_hex "$2"; echo; yubiOS_efivar_sha256 "$2"' _ \
    "$YUBIOS_EFIVARS/SetupMode-$GG" "$YUBIOS_EFIVARS/PK-$GG"
  [ "${lines[0]}" = 1 ]
  [ "${lines[1]}" = 616263 ]
  [ "${lines[2]}" = "$(printf abc | sha256sum | awk '{print $1}')" ]
}

@test "lib: yubiOS_select_db_signer picks db.crt for the primary and db-backup.crt for the backup (fresh export)" {
  mkkey primary; mkkey backup; stub_ykman
  cp "$W/k/primary.crt" "$W/keys/db.crt"; cp "$W/k/backup.crt" "$W/keys/db-backup.crt"
  echo "STALE" > "$W/keys/slot9a-pub.pem"
  yk 0 primary current
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_select_db_signer "$1"' _ "$W/keys"
  [ "$status" -eq 0 ]
  [ "$output" = "$(printf '%s\t%s\t%s' "$W/keys/db.crt" 'pkcs11:id=%01;type=private' db)" ]
  yk 0 backup current
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_select_db_signer "$1"' _ "$W/keys"
  [ "$output" = "$(printf '%s\t%s\t%s' "$W/keys/db-backup.crt" 'pkcs11:id=%01;type=private' db-backup)" ]
  [ "$(cat "$W/keys/slot9a-pub.pem")" = STALE ]
}

@test "lib: with two keys inserted the signer URI names the matching token serial" {
  mkkey primary; mkkey backup; stub_ykman
  cp "$W/k/primary.crt" "$W/keys/db.crt"; cp "$W/k/backup.crt" "$W/keys/db-backup.crt"
  printf '111\n222\n' > "$W/serials"; yk 111 stranger 2>/dev/null || true
  mkkey stranger; yk 111 stranger; yk 222 backup
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_select_db_signer "$1"' _ "$W/keys"
  [ "$status" -eq 0 ]
  [ "$output" = "$(printf '%s\t%s\t%s' "$W/keys/db-backup.crt" 'pkcs11:token=YubiKey%20PIV%20%23222;id=%01;type=private' db-backup)" ]
}

@test "lib: yubiOS_select_db_signer fails for an unknown key and never matches two unreadable keys" {
  mkkey primary; mkkey stranger; stub_ykman
  cp "$W/k/primary.crt" "$W/keys/db.crt"
  yk 0 stranger current
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_select_db_signer "$1"' _ "$W/keys"
  [ "$status" -ne 0 ]
  echo garbage > "$W/k/yk-current.pub"; echo garbage > "$W/keys/db.crt"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_select_db_signer "$1"' _ "$W/keys"
  [ "$status" -ne 0 ]
}

@test "lib: yubiOS_cert_in_efivar finds a certificate DER inside a two-certificate db" {
  mkkey primary; mkkey backup; mkkey stranger
  { der_hex "$W/k/primary.crt"; der_hex "$W/k/backup.crt"; } | xxd -r -p > "$W/dual" 2>/dev/null \
    || { "$REAL_OPENSSL" x509 -in "$W/k/primary.crt" -outform DER; "$REAL_OPENSSL" x509 -in "$W/k/backup.crt" -outform DER; } > "$W/dual"
  set_var db "$GD" "$W/dual"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_cert_in_efivar "$1" "$2"' _ "$W/k/backup.crt" "$YUBIOS_EFIVARS/db-$GD"
  [ "$status" -eq 0 ]
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_cert_in_efivar "$1" "$2"' _ "$W/k/stranger.crt" "$YUBIOS_EFIVARS/db-$GD"
  [ "$status" -ne 0 ]
}

@test "lib: yubiOS_is_dev_image detects :dev markers and treats a plain image as production" {
  export YUBIOS_IMAGE_ROOT="$W/root"; mkdir -p "$W/root"
  echo "root=LABEL=yubiOS-root quiet splash" > "$W/cmdline"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_is_dev_image'
  [ "$status" -ne 0 ]
  echo "root=LABEL=yubiOS-root plymouth.enable=0 rd.plymouth=0" > "$W/cmdline"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_is_dev_image'
  [ "$status" -eq 0 ]
  : > "$W/cmdline"; touch "$W/root/.yubios-dev-image"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_is_dev_image'
  [ "$status" -eq 0 ]
  rm "$W/root/.yubios-dev-image"
  mkdir -p "$W/root/etc/systemd/system/serial-getty@ttyS2.service.d"; touch "$W/root/etc/systemd/system/serial-getty@ttyS2.service.d/autologin.conf"
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_is_dev_image'
  [ "$status" -eq 0 ]
  run bash -c 'source "$YUBIOS_LIB_SH"; YUBIOS_IMAGE_CHANNEL=production yubiOS_is_dev_image'
  [ "$status" -ne 0 ]
}

@test "lib: yubiOS_secret_mode emits the in-band markers and toggles the mux flag file" {
  run bash -c 'source "$YUBIOS_LIB_SH"; yubiOS_secret_mode on; test -e "$YUBIOS_RUN_DIR/mux-secret-mode" && echo FLAG; yubiOS_secret_mode off; test -e "$YUBIOS_RUN_DIR/mux-secret-mode" || echo GONE'
  [ "$status" -eq 0 ]
  [[ "$output" == *$'\e]777;yubios-secret;on\a'* ]]
  [[ "$output" == *FLAG* ]]
  [[ "$output" == *$'\e]777;yubios-secret;off\a'* ]]
  [[ "$output" == *GONE* ]]
}

@test "enroll.sh mux: production redacts recovery keys and QR blocks on serial, keeps them on tty1, clears tty1 on off" {
  local enroll; enroll="$(resolve usr/lib/yubiOS/enroll.sh)"
  awk "/<< 'PY_MUX'/{f=1;next} /^PY_MUX\$/{f=0} f" "$enroll" > "$W/mux.py"
  # Drive the mux core with pipes standing in for tty1 (local) and ttyS2 (serial).
  cat > "$W/harness.py" <<'PY'
import os, re, sys
src = open(sys.argv[1]).read()
core = src[src.index("SECRET_PREFIX"):src.index("def read_cmdline")] + \
       src[src.index("def write_all"):src.index("master_fd, slave_fd")]
lr, lw = os.pipe(); sr, sw = os.pipe()
g = {"os": os, "re": re, "local_fds": [lw], "serial_fds": [sw], "SERIAL_SECRETS": sys.argv[2] == "dev"}
exec(core, g)
key = b"cbdefghi-jklnrtuv-cbdefghi-jklnrtuv-cbdefghi-jklnrtuv-cbdefghi-jklnrtuv"
stream = [b"Enter PIN: ", b"ok\r\n", g["SECRET_ON"], b"Recovery key: ", key[:20], key[20:] + b"\r\n",
          "\u2584\u2588\u2580 \u2588".encode() + b"\r\n", b"\x1b]777;yubios-sec", b"ret;off\x07", b"after\r\n"]
for chunk in stream:
    g["process"](chunk)
g["flush_serial"](True)
os.close(lw); os.close(sw)
loc = os.read(lr, 1 << 16); ser = os.read(sr, 1 << 16)
open(sys.argv[3] + ".local", "wb").write(loc); open(sys.argv[3] + ".serial", "wb").write(ser)
PY
  python3 "$W/harness.py" "$W/mux.py" production "$W/prod"
  grep -q 'cbdefghi-jklnrtuv-cbdefghi' "$W/prod.local"
  refute grep -q 'cbdefghi-jklnrtuv' "$W/prod.serial"
  grep -q 'recovery key hidden on serial' "$W/prod.serial"
  grep -q 'Enter PIN: ok' "$W/prod.serial"
  grep -q 'after' "$W/prod.serial"
  refute grep -q $'\xe2\x96\x88' "$W/prod.serial"
  grep -q $'\xe2\x96\x88' "$W/prod.local"
  grep -q $'\e\[3J' "$W/prod.local"
  refute grep -q 'yubios-secret' "$W/prod.local" "$W/prod.serial"
  python3 "$W/harness.py" "$W/mux.py" dev "$W/dev"
  grep -q 'cbdefghi-jklnrtuv-cbdefghi' "$W/dev.serial"
  grep -q $'\e\[3J' "$W/dev.serial"
}

@test "enroll.sh: milestones for wizard start, every step and completion; banner points at backup + verify" {
  local enroll; enroll="$(resolve usr/lib/yubiOS/enroll.sh)"
  grep -q 'yubiOS_milestone "ENROLL_WIZARD_START' "$enroll"
  grep -q 'ENROLL_STEP_OK step=' "$enroll"
  grep -q 'yubiOS_milestone "ENROLL_COMPLETE' "$enroll"
  grep -q 'sudo yubiOS-enroll-backup' "$enroll"
  grep -q 'sudo yubiOS-verify-backup' "$enroll"
  refute grep -q 'Run: yubiOS-enroll-luks' "$enroll"
  W2="$W/wiz"; mkdir -p "$W2/bin" "$W2/libexec" "$W2/state"
  for t in modprobe mount umount chvt clear systemd-machine-id-setup sleep hostnamectl; do
    printf '#!/bin/bash\nexit 0\n' > "$W2/bin/$t"; done
  printf '#!/bin/bash\necho "/dev/hidraw1: Yubico"\n' > "$W2/bin/fido2-token"
  for s in sb luks homed ssh pam; do printf '#!/bin/bash\nexit 0\n' > "$W2/libexec/enroll-$s.sh"; done
  chmod +x "$W2/bin/"* "$W2/libexec/"*
  PATH="$W2/bin:$PATH" YUBIOS_LIBEXEC_DIR="$W2/libexec" YUBIOS_STATE_DIR="$W2/state" YUBIOS_ENROLL_USER=yubios \
    YUBIOS_HOSTNAME_FILE="$W2/hostname" YUBIOS_MACHINE_ID_FILE="$W2/mid" YUBIOS_CHIPSEC_GATE="$W2/none" \
    YUBIOS_CHIPSEC_STATE_FILE="$W2/none" YUBIOS_CHIPSEC_PERSIST_FILE="$W2/none" YUBIOS_DUAL_CONSOLE_MUX=1 \
    YUBIOS_IMAGE_CHANNEL=production run bash "$enroll" <<< $'\n\ny\ny\ny\ny\ny\n'
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] ENROLL_WIZARD_START channel=production"* ]]
  for n in 1 2 3 4 5; do [[ "$output" == *"[yubiOS] ENROLL_STEP_OK step=$n "* ]]; done
  [[ "$output" == *"[yubiOS] ENROLL_COMPLETE user=yubios"* ]]
}

@test "enroll-luks/enroll-homed: recovery-key printout is wrapped in secret mode; guard-rail flags unchanged" {
  local luks homed; luks="$(resolve usr/lib/yubiOS/enroll-luks.sh)"; homed="$(resolve usr/lib/yubiOS/enroll-homed.sh)"
  run awk '/yubiOS_secret_mode on/{on=NR} /--recovery-key "\$LUKS_DEV"/{k=NR} /yubiOS_secret_mode off/{off=NR} END{exit !(on && on<k && k<off)}' "$luks"
  [ "$status" -eq 0 ]
  run awk '/yubiOS_secret_mode on/{on=NR} /--recovery-key=yes/{k=NR} /yubiOS_secret_mode off/{off=NR} END{exit !(on && on<k && k<off)}' "$homed"
  [ "$status" -eq 0 ]
  grep -q -- '--luks-discard=no' "$homed"
  grep -q -- '--luks-offline-discard=no' "$homed"
  grep -q 'mkfs.ext4 -F -J size=64 -E nodiscard,lazy_itable_init=1 -L yubios-root' "$luks"
}

# ══ verify-sb-lockdown.sh ════════════════════════════════════════════════════

@test "verify-sb: owner lockdown OK in boot context (efivars == owner ESLs, no leftovers)" {
  owner_enrolled
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 0 ]
  [[ "$output" == "[yubiOS] SB_LOCKDOWN_OK context=boot setupmode=0 secureboot=1 pk=owner kek=owner db=owner pk_null_leftovers=0 private_keys=0 replay=rejected:none notes=replay=disabled" ]]
}

@test "verify-sb: SecureBoot=0 fails only in the boot context; SetupMode=1 always fails" {
  owner_enrolled
  set_u8 SecureBoot "$GG" 0
  run "$VSB" --context enroll --no-replay
  [ "$status" -eq 0 ]
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_LOCKDOWN_FAIL"*"reasons=secureboot=0"* ]]
  set_u8 SetupMode "$GG" 1
  run "$VSB" --context manual --no-replay
  [ "$status" -eq 1 ]
  [[ "$output" == *"setupmode=1"* ]]
}

@test "verify-sb: a firmware db that is not the owner ESL fails (pk=owner db=not-owner)" {
  owner_enrolled
  echo other > "$W/other"; set_var db "$GD" "$W/other"
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 1 ]
  [[ "$output" == *"db=not-owner"* ]]
}

@test "verify-sb: db-backup.crt must be inside the firmware db (db=owner+backup)" {
  owner_enrolled
  cp "$W/k/backup.crt" "$W/keys/db-backup.crt"
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 1 ]
  [[ "$output" == *"db-backup-missing"* ]]
  cat "$W/keys/db.esl" > "$W/dual"; cert-to-efi-sig-list -g x "$W/keys/db-backup.crt" "$W/b.esl"; cat "$W/b.esl" >> "$W/dual"
  cp "$W/dual" "$W/keys/db.esl"; set_var db "$GD" "$W/dual"
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 0 ]
  [[ "$output" == *"db=owner+backup"* ]]
}

@test "verify-sb: PK_null leftovers on the ESP are purged by self-heal; --no-heal reports them" {
  owner_enrolled
  echo x > "$YUBIOS_ESP/EFI/yubiOS/secureboot/PK_null.auth"; echo x > "$YUBIOS_ESP/EFI/yubiOS/keys/null.esl"
  run "$VSB" --context boot --no-replay --no-heal
  [ "$status" -eq 1 ]
  [[ "$output" == *"pk_null_leftovers=2"* ]]
  [[ "$output" == *"leftover=$YUBIOS_ESP/EFI/yubiOS/secureboot/PK_null.auth"* ]]
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 0 ]
  [[ "$output" == *"pk_null_purged=2"* ]]
  [ ! -e "$YUBIOS_ESP/EFI/yubiOS/secureboot/PK_null.auth" ]
}

@test "verify-sb: any private *.key in the image or owner key dirs fails" {
  owner_enrolled
  echo KEY > "$YUBIOS_SYSTEM_SB_KEYDIR/ci-sb-db.key"
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 1 ]
  [[ "$output" == *"private_keys=1"* ]]
  [[ "$output" == *"private-key=$YUBIOS_SYSTEM_SB_KEYDIR/ci-sb-db.key"* ]]
}

@test "verify-sb: the three replays are rejected and the CI PK_null under /usr is reported inert" {
  owner_enrolled
  echo ci > "$YUBIOS_SYSTEM_SB_KEYDIR/PK_null.auth"
  echo auth > "$W/keys/PK.auth"
  export STUB_REJECT=1
  printf '#!/bin/bash\nexit 1\n' > "$W/bin/rawdel"; chmod +x "$W/bin/rawdel"
  export YUBIOS_SB_RAWDEL_CMD="$W/bin/rawdel"
  run "$VSB" --context boot
  [ "$status" -eq 0 ]
  [[ "$output" == *"replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete"* ]]
  [[ "$output" == *"notes=ci_pk_null=/usr(inert)"* ]]
}

@test "verify-sb: an accepted unauthenticated delete fails and heals db, KEK, PK in Setup Mode" {
  owner_enrolled
  for v in db KEK PK; do { printf 'HDR!'; cat "$W/keys/$v.esl"; } > "$W/keys/$v.auth"; done
  export STUB_REJECT=1
  cat > "$W/bin/rawdel" <<EOF
#!/bin/bash
rm -f "\$1"; printf '\\007\\000\\000\\000\\001' > "$YUBIOS_EFIVARS/SetupMode-$GG"
EOF
  chmod +x "$W/bin/rawdel"
  export YUBIOS_SB_RAWDEL_CMD="$W/bin/rawdel"
  # Setup Mode accepts writes: let the heal through.
  stub efi-updatevar 'f=""; prev=""; for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
v="${!#}"; case "$v" in db) g=d719b2cb-3d3a-4596-a3bc-dad00e67656f ;; *) g=8be4df61-93ca-11d2-aa0d-00e098032b8c ;; esac
sm="$(od -An -t u1 -j4 -N1 "$YUBIOS_EFIVARS/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c" | tr -d " ")"
[ "$sm" = 1 ] || exit 1
{ printf "\047\000\000\000"; tail -c +5 "$f"; } > "$YUBIOS_EFIVARS/$v-$g"
[ "$v" = PK ] && printf "\007\000\000\000\000" > "$YUBIOS_EFIVARS/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c"
exit 0'
  run "$VSB" --context boot
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_LOCKDOWN_FAIL"*"replay_unauth_delete_accepted"* ]]
  [[ "$output" == *"healed"* ]]
  run grep -c . "$STUB_LOG"
  run grep '^efi-updatevar -f .*\.auth' "$STUB_LOG"
  [ "${lines[1]}" = "efi-updatevar -f $W/keys/db.auth db" ]
  [ "${lines[2]}" = "efi-updatevar -f $W/keys/KEK.auth KEK" ]
  [ "${lines[3]}" = "efi-updatevar -f $W/keys/PK.auth PK" ]
  [ "$(od -An -t u1 -j4 -N1 "$YUBIOS_EFIVARS/SetupMode-$GG" | tr -d ' ')" = 0 ]
  run "$VSB" --context boot --no-replay
  [ "$status" -eq 0 ]
}

@test "verify-sb: bad usage exits 2; unit is ordered safely and never before the display manager" {
  run "$VSB" --context bogus
  [ "$status" -eq 2 ]
  local u; u="$(resolve usr/lib/systemd/system/yubiOS-verify-sb-lockdown.service)"
  grep -qx 'After=local-fs.target systemd-modules-load.service yubiOS-enroll.service' "$u"
  grep -qx 'ConditionPathExists=|/var/lib/yubiOS/secureboot/.enrolled' "$u"
  grep -qx 'ConditionPathExists=!/run/yubiOS/sb-enrolled-this-boot' "$u"
  grep -qx 'StandardOutput=journal+console' "$u"
  grep -qx 'WantedBy=multi-user.target' "$u"
  refute grep -qE '^Before=.*(gdm|display-manager)' "$u"
  [ "$(stat -c %a "$u")" = 644 ] || [ "$(( 0$(stat -c %a "$u") & 2 ))" -eq 0 ]
}

# ══ enroll-backup.sh ═════════════════════════════════════════════════════════

@test "backup sb (both keys inserted): dual-certificate db and KEK, primary signs, ESP mirrors both certs" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  run "$BACKUP_SH" --only sb --user yubios <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"Backup FIDO2 device: /dev/hidraw2 (serial 222)"* ]]
  [[ "$output" == *"[yubiOS] BACKUP_STEP step=sb db=primary+backup kek=primary+backup"* ]]
  K="$W/keys"
  # db-backup.crt was minted on the backup token (its key), not the primary.
  [ "$("$REAL_OPENSSL" x509 -in "$K/db-backup.crt" -noout -pubkey)" = "$(cat "$W/k/backup.pub")" ]
  # db.esl = ESL(db.crt) || ESL(db-backup.crt), always rebuilt from both certs.
  cmp -s "$K/db.esl" <(cat "$K/db.esl.primary" "$K/db-backup.esl")
  grep -q "$(der_hex "$K/db.crt")" <(od -An -tx1 -v "$K/db.esl" | tr -d ' \n')
  grep -q "$(der_hex "$K/db-backup.crt")" <(od -An -tx1 -v "$K/db.esl" | tr -d ' \n')
  # firmware db holds the dual ESL, both ESP dirs carry db.auth with the backup DER.
  [ "$(tail -c +5 "$YUBIOS_EFIVARS/db-$GD" | sha256sum)" = "$(sha256sum < "$K/db.esl")" ]
  for d in secureboot keys; do
    cmp -s "$K/db.auth" "$YUBIOS_ESP/EFI/yubiOS/$d/db.auth"
    [ -f "$YUBIOS_ESP/EFI/yubiOS/$d/db-backup.crt" ]
    [ -f "$YUBIOS_ESP/EFI/yubiOS/$d/KEK-backup.crt" ]
  done
  # db update signed by KEK.crt on the PRIMARY token (serial 111); KEK by PK.crt.
  grep -q "^openssl smime .*-in db.dual.forsig .*-signer $K/KEK.crt -inkey pkcs11:token=YubiKey%20PIV%20%23111;id=%01;type=private" "$STUB_LOG"
  grep -q "^openssl smime .*-in KEK.dual.forsig .*-signer $K/PK.crt -inkey pkcs11:token=YubiKey%20PIV%20%23111" "$STUB_LOG"
  grep -q "^openssl req .*-key pkcs11:token=YubiKey%20PIV%20%23222" "$STUB_LOG"
  refute grep -q -- '-a ' <(grep '^sign-efi-sig-list' "$STUB_LOG")
  [ -f "$YUBIOS_STATE_DIR/.sb-backup-enrolled" ]
  [ "$(stat -c %a "$K/db.auth")" = 644 ]
}

@test "backup sb: timestamp is strictly newer than the owner enrollment (.sb-auth-time)" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  prev=$(( $(date -u +%s) + 10 * 86400 ))
  printf 'T_EPOCH=%s\nT=x\n' "$prev" > "$W/keys/.sb-auth-time"
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  [ "$(sed -n 's/^T_EPOCH=//p' "$W/keys/.sb-auth-time")" -eq $((prev + 120)) ]
  want="$(date -u -d "@$((prev + 120))" '+%Y-%m-%d %H:%M:%S')"
  grep -q "^sign-efi-sig-list -c $W/keys/KEK.crt -t $want -o db db.dual.esl" "$STUB_LOG"
}

@test "backup sb: rerun is idempotent (backup already in firmware db and ESP db.auth)" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  : > "$STUB_LOG"
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"db already holds the backup certificate"* ]]
  refute grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "backup sb: Setup Mode (primary lost, PK cleared) is handled with re-enroll guidance, no write" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  set_u8 SetupMode "$GG" 1
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"Setup Mode"* ]]
  [[ "$output" == *"yubiOS-enroll-sb all"* ]]
  [[ "$output" == *"sb=setup-mode"* ]]
  refute grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "backup sb: firmware rejecting the update fails closed and leaves db.auth untouched" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  echo owner-db-auth > "$W/keys/db.auth"
  export STUB_REJECT=1
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -ne 0 ]
  [ "$(cat "$W/keys/db.auth")" = owner-db-auth ]
}

@test "backup sb (one key at a time): backup cert minted, then the swapped-in primary signs" {
  owner_enrolled; stub_ykman; stub_openssl
  stub fido2-token 'echo "/dev/hidraw1: Yubico"'
  yk 0 backup current
  # The swap happens while enroll-backup waits at the prompt. Serial listings:
  # 1 identify, 2 step_sb key count, 3 signer probe (backup: no match, prompt),
  # 4 signer probe after the prompt: by then the user has swapped in the primary.
  mv "$W/bin/ykman" "$W/bin/ykman.inner"
  cat > "$W/bin/ykman" <<'EOF'
#!/bin/bash
if [ "$1 $2" = "list --serials" ]; then
  n=$(( $(cat "$W/lists" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$W/lists"
  [ "$n" -ge 4 ] && { cp "$W/k/primary.pub" "$W/k/yk-current.pub"; cp "$W/k/primary.key" "$W/k/yk-current.key"; }
fi
exec "$W/bin/ykman.inner" "$@"
EOF
  chmod +x "$W/bin/ykman"
  run "$BACKUP_SH" --only sb <<< $'\n\n'
  [ "$status" -eq 0 ]
  [[ "$output" == *"Remove the BACKUP key, insert the PRIMARY key"* ]]
  [[ "$output" == *"BACKUP_STEP step=sb db=primary+backup"* ]]
  [ "$("$REAL_OPENSSL" x509 -in "$W/keys/db-backup.crt" -noout -pubkey)" = "$(cat "$W/k/backup.pub")" ]
  grep -q "^openssl smime .*-signer $W/keys/KEK.crt -inkey pkcs11:id=%01;type=private" "$STUB_LOG"
}

@test "backup: refuses when the only inserted key is the primary" {
  owner_enrolled; stub_ykman; stub_openssl
  stub fido2-token 'echo "/dev/hidraw1: Yubico"'
  yk 0 primary current
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -ne 0 ]
  [[ "$output" == *"The inserted key is the PRIMARY"* ]]
}

backup_tool_stubs() {
  stub pamu2fcfg '[ "$1" = --version ] && { echo "pamu2fcfg 1.4.0"; exit 0; }
n=0; u=""; while [ $# -gt 0 ]; do case "$1" in -n) n=1;; -u) u="$2"; shift;; esac; shift; done
[ "$n" = 1 ] && echo ":KH9,PK9,es256,+presence+pin" || echo "$u:KH9,PK9,es256,+presence+pin"'
  printf '#!/bin/bash\necho 1.4.0\n' > "$W/bin/rpm"; chmod +x "$W/bin/rpm"
  stub ssh-keygen 'f=""; prev=""; for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done; echo priv > "$f"; echo "sk-ssh-ed25519@openssh.com AAAA backup" > "$f.pub"'
  echo 1 > "$W/luks_tokens"
  stub cryptsetup '[ "$1" = luksDump ] && printf "{\"tokens\":{%s}}" "$(seq 1 "$(cat "$W/luks_tokens")" | sed "s/.*/\"&\":{\"type\":\"systemd-fido2\"}/" | paste -sd, -)"; exit 0'
  stub systemd-cryptenroll 'echo 2 > "$W/luks_tokens"'
  echo 1 > "$W/homed_creds"
  stub homectl 'case "$1" in inspect) [ "$2" = --json=short ] && printf "{\"userName\":\"yubios\",\"fido2HmacCredential\":[%s]}" "$(seq 1 "$(cat "$W/homed_creds")" | sed "s/.*/\"c&\"/" | paste -sd, -)"; exit 0 ;; update) echo 2 > "$W/homed_creds" ;; esac; exit 0'
  stub systemctl 'exit 0'
  export YUBIOS_BOOT_DISK=/dev/fakedisk
  stub lsblk 'case "$*" in *-nP*) echo "NAME=\"/dev/fakedisk3\" TYPE=\"part\" FSTYPE=\"crypto_LUKS\" PARTLABEL=\"yubiOS-luks\" LABEL=\"yubiOS-luks\"";; *) echo fakedisk;; esac'
  mkdir -p "$YUBIOS_STATE_DIR/ssh/yubios"; echo primary > "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk"
  printf 'yubios:KH0,PK0,es256,+presence+pin\n' > "$YUBIOS_U2F_KEYS_FILE"; chmod 600 "$YUBIOS_U2F_KEYS_FILE"
}

@test "backup (both keys): LUKS2 unlocks with the primary and enrolls the exact backup hidraw; homed appends; SSH stub; PAM last" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman; backup_tool_stubs
  # PAM runs after the primary is unplugged: from the 2nd device listing on, only hidraw2.
  stub fido2-token 'n=$(( $(cat "$W/fido_calls" 2>/dev/null || echo 0) + 1 )); echo $n > "$W/fido_calls"
if [ -e "$W/primary_unplugged" ]; then echo "/dev/hidraw2: Yubico"; else printf "/dev/hidraw1: Yubico\n/dev/hidraw2: Yubico\n"; fi'
  stub sleep 'touch "$W/primary_unplugged"'
  run "$BACKUP_SH" --user yubios --only luks,homed,ssh,pam --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  grep -qx "systemd-cryptenroll --fido2-device=/dev/hidraw2 --unlock-fido2-device=/dev/hidraw1 --fido2-with-client-pin=yes --fido2-with-user-presence=yes /dev/fakedisk3" "$STUB_LOG"
  refute grep -q 'fido2-device=auto' "$STUB_LOG"
  grep -qx "homectl update yubios --fido2-device=/dev/hidraw2 --fido2-with-client-pin=yes --fido2-with-user-presence=yes" "$STUB_LOG"
  refute grep -qE 'homectl .*luks-discard|systemctl restart' "$STUB_LOG"
  grep -q "^ssh-keygen -t ed25519-sk .*-O device=/dev/hidraw2 .*-f $YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup" "$STUB_LOG"
  [ -s "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup.pub" ]
  grep -qx 'yubios:KH0,PK0,es256,+presence+pin:KH9,PK9,es256,+presence+pin' "$YUBIOS_U2F_KEYS_FILE"
  grep -q -- '^pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N' "$STUB_LOG"
  [[ "$output" == *"BACKUP_DONE user=yubios luks=2 homed=2 ssh=1 pam=2"* ]]
}

@test "backup (one key, primary not available): LUKS2 asks for the recovery key; reruns are idempotent" {
  stub_ykman; backup_tool_stubs
  stub fido2-token 'echo "/dev/hidraw1: Yubico"'
  run "$BACKUP_SH" --only pam,luks,homed <<< ""
  [ "$status" -eq 0 ]
  grep -qx "systemd-cryptenroll --fido2-device=/dev/hidraw1 --fido2-with-client-pin=yes --fido2-with-user-presence=yes /dev/fakedisk3" "$STUB_LOG"
  [[ "$output" == *"recovery key"* ]]
  : > "$STUB_LOG"
  run "$BACKUP_SH" --only pam,luks,homed <<< ""
  [ "$status" -eq 0 ]
  refute grep -q '^systemd-cryptenroll' "$STUB_LOG"
  refute grep -q '^homectl update' "$STUB_LOG"
  refute grep -q '^pamu2fcfg -n' "$STUB_LOG"
  [[ "$output" == *"already has 2 FIDO2 tokens"* ]]
}

@test "backup --verify-backup execs the read-only checker" {
  run "$BACKUP_SH" --verify-backup --user nobody-here
  [[ "$output" == *"[yubiOS] BACKUP_"*"user=nobody-here"* ]]
}

# ══ verify-backup.sh ═════════════════════════════════════════════════════════

@test "verify-backup: all five boundaries ready -> BACKUP_READY; a missing one -> BACKUP_INCOMPLETE" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl; backup_tool_stubs
  touch "$YUBIOS_STATE_DIR/.luks-enrolled" "$YUBIOS_STATE_DIR/.homed-enrolled"
  echo 2 > "$W/luks_tokens"; echo 2 > "$W/homed_creds"
  printf 'yubios:A:B\n' > "$YUBIOS_U2F_KEYS_FILE"
  echo pub > "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup.pub"
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  run "$VBK" --user yubios
  [ "$status" -eq 0 ]
  [[ "$output" == "[yubiOS] BACKUP_READY user=yubios luks=2 homed=2 pam=2 ssh=1 sb_db=primary+backup sb_kek=primary+backup resign="* ]]
  echo 1 > "$W/homed_creds"; rm "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup.pub"
  run "$VBK" --user yubios
  [ "$status" -eq 1 ]
  [[ "$output" == *"BACKUP_INCOMPLETE"*"missing=homed,ssh"* ]]
  [[ "$output" == *"--only homed,ssh"* ]]
}

@test "verify-backup: db-backup.crt in firmware but missing from the ESP db.auth is incomplete" {
  owner_enrolled; two_keys; stub_ykman; stub_openssl
  run "$BACKUP_SH" --only sb <<< ""
  [ "$status" -eq 0 ]
  echo stale > "$YUBIOS_ESP/EFI/yubiOS/secureboot/db.auth"
  run "$VBK" --user yubios
  [ "$status" -eq 1 ]
  [[ "$output" == *"sb_db=primary(backup:firmware=1,esp=0)"* ]]
}

# ══ uki-sync-and-sign.sh ═════════════════════════════════════════════════════

uki_env() {
  # The shell fixtures use short ids and text files in place of PE binaries.
  stub binding 'if [[ "$1" == cmdline ]]; then sed -n "s/^composefs=//p" "$2"
    else [[ -s "$2" ]] && ! grep -q WRONG-ROOT "$2"; fi'
  export YUBIOS_UKI_BINDING_HELPER="$W/bin/binding"
  export YUBIOS_OCI_DIR="$W/oci" YUBIOS_MODULES_DIR="$W/modules" YUBIOS_OS_RELEASE="$W/os-release"
  export YUBIOS_SDBOOT_DRIVERS_DIR="$W/sdboot" YUBIOS_IMA_DIR="$W/ima" YUBIOS_KARGS_DIR="$W/kargs.d"
  export YUBIOS_ARCH=aarch64
  K=7.3.4-300.fc45.aarch64
  mkdir -p "$W/modules/$K/dtb/rockchip" "$W/kargs.d" "$YUBIOS_ESP/EFI/Linux/bootc" "$YUBIOS_ESP/loader/entries"
  printf 'ID="yubios"\nVERSION_ID="45"\n' > "$W/os-release"
  echo vmlinuz > "$W/modules/$K/vmlinuz"; echo initrd > "$W/modules/$K/initramfs.img"
  touch -d '-1 hour' "$W/modules/$K/vmlinuz"
  echo dtb > "$W/modules/$K/dtb/rockchip/rk3399-rockpro64.dtb"; echo dtb > "$W/modules/$K/dtb/rockchip/rk3588-rock-5b.dtb"
  cat > "$W/kargs.d/50-yubiOS.toml" <<'EOF'
# yubiOS persistent kernel arguments
kargs = [
  # comment line
  "root=LABEL=yubiOS-root",
  "rw",
  "rd.driver.pre=tee,optee,tpm_ftpm_tee",
  "splash",
  "quiet",
  "systemd.show_status=1",
  "no_console_suspend",
]
EOF
  printf 'kargs = ["x86-only"]\nmatch-architectures = ["x86_64"]\n' > "$W/kargs.d/60-x86.toml"
  stub ukify 'out=""; prev=""; for a in "$@"; do [ "$prev" = --output ] && out="$a"; prev="$a"; done; printf "UKI %s\n" "$*" > "$out"'
  stub dracut 'exit 0'
  # Signatures: systemd-sbsign appends SIG:<cert basename>; sbverify passes when present.
  stub systemd-sbsign 'out=""; c=""; prev=""; for a in "$@"; do [ "$prev" = --output ] && out="$a"; [ "$prev" = --certificate ] && c="$a"; prev="$a"; done; { cat "${!#}"; echo "SIG:$(basename "$c")"; } > "$out"'
  stub sbverify 'c="$2"; grep -q "SIG:$(basename "$c")" "${!#}"'
}

@test "uki-sync: fallback UKI cmdline = kargs.d (match-architectures honoured) + composefs args; --devicetree-auto for rk3399 and rk3588" {
  uki_env
  export YUBIOS_COMPOSEFS_DIGEST=aaaa1111
  echo "BOOT_IMAGE=x root=LABEL=yubiOS-root composefs.digest=v1-sha512-12:aaaa1111 composefs=aaaa1111" > "$W/cmdline"
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  [[ "$output" == *"UKI_FALLBACK_CMDLINE"* ]]
  cmd="$(grep '^ukify build' "$STUB_LOG")"
  [[ "$cmd" == *"--cmdline root=LABEL=yubiOS-root rw rd.driver.pre=tee,optee,tpm_ftpm_tee splash quiet systemd.show_status=1 no_console_suspend composefs.digest=v1-sha512-12:aaaa1111 composefs=aaaa1111 --uname"* ]]
  [[ "$cmd" != *x86-only* ]]
  [[ "$cmd" == *"--devicetree-auto=$W/modules/$K/dtb/rockchip/rk3399-rockpro64.dtb"* ]]
  [[ "$cmd" == *"--devicetree-auto=$W/modules/$K/dtb/rockchip/rk3588-rock-5b.dtb"* ]]
}

@test "uki-sync: staged digest != booted digest uses composefs=<staged>; missing kargs.d keeps the required args" {
  uki_env
  export YUBIOS_COMPOSEFS_DIGEST=bbbb2222
  echo "composefs=aaaa1111" > "$W/cmdline"
  rm -f "$W/kargs.d"/*.toml
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  cmd="$(grep '^ukify build' "$STUB_LOG")"
  [[ "$cmd" == *"composefs=bbbb2222 --uname"* ]]
  [[ "$cmd" != *aaaa1111* ]]
  for a in root=LABEL=yubiOS-root systemd.show_status=1 rd.driver.pre=tee,optee,tpm_ftpm_tee; do [[ "$cmd" == *" $a "* || "$cmd" == *"--cmdline $a "* ]]; done
  [[ "$cmd" != *plymouth* ]]
}

@test "uki-sync: a new digest keeps the previous UKI as the -2 rollback entry instead of clobbering it" {
  uki_env
  echo "old-uki" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  printf 'title yubios 45 (k, bootc, uki)\nversion k\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\nsort-key bootc-yubios-1\n' \
    > "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf"
  printf 'title ostree\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\n' > "$YUBIOS_ESP/loader/entries/ostree-1.conf"
  export YUBIOS_COMPOSEFS_DIGEST=bbbb2222
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  grep -qx 'uki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi' "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf"
  grep -qx 'uki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi' "$YUBIOS_ESP/loader/entries/bootc_yubios-45-2.conf"
  grep -qx 'sort-key bootc-yubios-2' "$YUBIOS_ESP/loader/entries/bootc_yubios-45-2.conf"
  grep -q '(rollback)$' "$YUBIOS_ESP/loader/entries/bootc_yubios-45-2.conf"
  [ "$(cat "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi")" = old-uki ]
  grep -qx 'uki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi' "$YUBIOS_ESP/loader/entries/ostree-1.conf"
}

@test "uki-sync: a bootc-owned entry for the digest is left untouched (re-sign in place only)" {
  uki_env
  printf 'title bootc staged\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\nsort-key 0\n' > "$YUBIOS_ESP/loader/entries/bootc-staged.conf"
  cp "$YUBIOS_ESP/loader/entries/bootc-staged.conf" "$W/before.conf"
  export YUBIOS_COMPOSEFS_DIGEST=bbbb2222
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  [[ "$output" == *"already references it (left untouched)"* ]]
  cmp -s "$W/before.conf" "$YUBIOS_ESP/loader/entries/bootc-staged.conf"
  [ ! -e "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf" ]
}

@test "uki-sync: ostree-1.conf is repointed only when its UKI is missing" {
  uki_env
  printf 'title ostree\nuki /EFI/Linux/bootc/bootc_composefs-gone.efi\n' > "$YUBIOS_ESP/loader/entries/ostree-1.conf"
  export YUBIOS_COMPOSEFS_DIGEST=bbbb2222
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  grep -qx 'uki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi' "$YUBIOS_ESP/loader/entries/ostree-1.conf"
}

@test "uki-sync: inserted backup key signs with db-backup.crt (signer piv-slot-9a:db-backup), rollback UKI re-signed too" {
  uki_env; mkkey primary; mkkey backup; stub_ykman
  cp "$W/k/primary.crt" "$W/keys/db.crt"; cp "$W/k/backup.crt" "$W/keys/db-backup.crt"; touch "$YUBIOS_SB_ENROLLED_MARK"
  yk 0 backup current
  echo "ci-signed SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  printf 'title old\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\nsort-key bootc-yubios-1\n' > "$YUBIOS_ESP/loader/entries/bootc_yubios-45-1.conf"
  export YUBIOS_COMPOSEFS_DIGEST=bbbb2222
  run "$SYNC_SH" --kver "$K" --reason t
  [ "$status" -eq 0 ]
  grep -q '"signer":"piv-slot-9a:db-backup"' "$W/oci/last-deployed.json"
  grep -q 'SIG:db-backup.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  grep -q 'SIG:db-backup.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  [[ "$output" == *"UKI_RESIGNED entry=bootc_yubios-45-2.conf digest=aaaa1111"* ]]
  [ ! -e "$W/keys/slot9a-pub.pem" ]
}

@test "uki-sync --check: detect-only, exit 10 with UKI_RESIGN_PENDING; 0 with UKI_SIGNATURES_OK" {
  uki_env; mkkey primary
  cp "$W/k/primary.crt" "$W/keys/db.crt"
  echo "uki SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-cccc.efi"
  printf 'title x\nuki /EFI/Linux/bootc/bootc_composefs-cccc.efi\n' > "$YUBIOS_ESP/loader/entries/x.conf"
  run "$SYNC_SH" --check
  [ "$status" -eq 10 ]
  [[ "$output" == *"[yubiOS] UKI_RESIGN_PENDING entry=x.conf digest=cccc run: sudo yubiOS-upgrade resign"* ]]
  refute grep -qE '^(systemd-sbsign|ykman)' "$STUB_LOG"
  echo "uki SIG:db.crt" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-cccc.efi"
  run "$SYNC_SH" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"UKI_SIGNATURES_OK"* ]]
}

@test "uki-resign units: path watches EFI/Linux/bootc and /ostree/deploy; service is detect-only (no PIN wait)" {
  local p s; p="$(resolve usr/lib/systemd/system/yubiOS-uki-resign.path)"; s="$(resolve usr/lib/systemd/system/yubiOS-uki-resign.service)"
  grep -qx 'PathChanged=/boot/EFI/Linux' "$p"
  grep -qx 'PathChanged=/boot/EFI/Linux/bootc' "$p"
  grep -qx 'PathChanged=/ostree/deploy' "$p"
  grep -qx 'ExecStart=/usr/lib/yubiOS/uki/uki-sync-and-sign.sh --check --reason systemd-unit' "$s"
  grep -qx 'SuccessExitStatus=10' "$s"
  grep -qx 'StandardOutput=journal+console' "$s"
  refute grep -qE '^Before=.*(gdm|display-manager)' "$p" "$s"
}

# ══ yubios-upgrade.sh ════════════════════════════════════════════════════════

rollback_entry() {
  echo "rollback-uki SIG:db.crt" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-cccc3333.efi"
  printf 'title c\nuki /EFI/Linux/bootc/bootc_composefs-cccc3333.efi\n' > "$YUBIOS_ESP/loader/entries/bootc-c.conf"
}

upgrade_env() {
  uki_env; mkkey primary
  cp "$W/k/primary.crt" "$W/keys/db.crt"; touch "$YUBIOS_SB_ENROLLED_MARK"
  stub_ykman; yk 0 primary current
  export YUBIOS_TEST_ALLOW_NONROOT=1 YUBIOS_UKI_SYNC_SH="$SYNC_SH"
  # OMN-212: never touch the host /etc/ima or /sysroot from the suite.
  export YUBIOS_ETC_IMA_POLICY="$W/etc/ima/ima-policy" YUBIOS_COMPOSEFS_REPO="$W/sysroot/composefs"
  echo "booted SIG:db.crt" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  printf 'title a\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\n' > "$YUBIOS_ESP/loader/entries/bootc-a.conf"
  echo "composefs=aaaa1111" > "$W/cmdline"
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":null}}' > "$W/bootc.json"
  stub bootc 'case "$1" in
  status) cat "$W/bootc.json" ;;
  upgrade) [ "$2" = --check ] && exit 0
    echo "staged-uki SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
    printf "title b\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\n" > "$YUBIOS_ESP/loader/entries/bootc-b.conf"
    echo "{\"status\":{\"booted\":{\"composefs\":{\"verity\":\"aaaa1111\"}},\"staged\":{\"composefs\":{\"verity\":\"bbbb2222\"}},\"rollback\":null}}" > "$W/bootc.json" ;;
  rollback) exit 0 ;;
esac'
}

@test "composefs-binding: reads the PE command line and rejects fallback-only matches and unmeasured files" {
  local helper primary other
  helper="$(resolve usr/lib/yubiOS/uki/composefs-binding.py)"
  primary="$(printf 'a%.0s' {1..128})"
  other="$(printf 'b%.0s' {1..128})"
  python3 - "$W/kernel.efi" "$primary" "$other" <<'PY'
import pathlib, struct, sys
path, primary, other = sys.argv[1:]
cmd = f"composefs.digest=v1-sha512-12:{primary} composefs={other}\0".encode()
pe = bytearray(2048)
pe[:2] = b"MZ"
struct.pack_into("<I", pe, 60, 128)
struct.pack_into("<4sHH12xH", pe, 128, b"PE\0\0", 0x8664, 3, 224)
struct.pack_into("<H", pe, 152, 0x20b)
for i, (name, payload) in enumerate([(b".linux", b"K"), (b".initrd", b"I"), (b".cmdline", cmd)]):
    offset = 512 * (i + 1)
    struct.pack_into("<8sI4xII", pe, 376 + 40*i, name, len(payload), 512, offset)
    pe[offset:offset + len(payload)] = payload
pathlib.Path(path).write_bytes(pe)
PY
  "$helper" "$primary" "$W/kernel.efi"
  "$helper" pair "$primary" "$other" "$W/kernel.efi"
  run "$helper" pair "$primary" "$(printf 'c%.0s' {1..128})" "$W/kernel.efi"
  [ "$status" -ne 0 ]
  run "$helper" pair "$other" "$primary" "$W/kernel.efi"
  [ "$status" -ne 0 ]
  run "$helper" "$other" "$W/kernel.efi"
  [ "$status" -ne 0 ]
  [[ "$output" == *".cmdline does not bind"* ]]
  mkdir "$W/images"
  echo plain > "$W/images/$primary"
  run "$helper" "$primary" "$W/kernel.efi" "$W"
  [ "$status" -ne 0 ]
  truncate -s 1024 "$W/kernel.efi"
  run "$helper" "$primary" "$W/kernel.efi"
  [ "$status" -ne 0 ]
}

@test "composefs-binding: requires strict unambiguous full digests" {
  local helper d line
  helper="$(resolve usr/lib/yubiOS/uki/composefs-binding.py)"
  d="$(printf 'a%.0s' {1..128})"
  echo "root=LABEL=yubiOS-root composefs=$d" > "$W/cmdline"
  [ "$("$helper" cmdline "$W/cmdline")" = "$d" ]
  for line in "composefs=?$d" "composefs.digest=v1-sha512-12:?$d" "composefs=aaaa" \
      "composefs=$d composefs=$d" "composefs=$d composefs.digest=v1-sha512-12:$d" \
      "quiet -- composefs=$d" "ostree=/ostree/boot.1/default/$d"; do
    echo "$line" > "$W/cmdline"
    run "$helper" cmdline "$W/cmdline"
    [ "$status" -ne 0 ]
  done
}

@test "yubios-upgrade verify-binding: read-only, requires owner certificate and exact current command line" {
  upgrade_env
  run "$UPG" verify-binding booted
  [ "$status" -eq 0 ]
  [[ "$output" == *"UKI_BINDING_OK deployment=booted digest=aaaa1111 signer=db"* ]]
  echo composefs=aaaa > "$W/cmdline"
  run "$UPG" verify-binding booted
  [ "$status" -ne 0 ]
  echo composefs=aaaa1111 > "$W/cmdline"
  echo "SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  run "$UPG" verify-binding booted
  [ "$status" -ne 0 ]
  refute grep -qE '^(systemd-sbsign|ykman|bootc (upgrade|switch|rollback))' "$STUB_LOG"
  [ ! -e "$YUBIOS_STATE_DIR/upgrade.state" ]
}

@test "yubios-upgrade: OSTree, OCI and optional verity identities cannot authorize an upgrade" {
  upgrade_env
  local fields
  for fields in '"ostree":{"checksum":"aaaa1111"}' '"image":{"imageDigest":"sha256:aaaa1111"}' \
    '"composefs":{"verity":"aaaa1111","missingVerityAllowed":true}' \
    '"composefs":{"verity":"aaaa1111","bootType":"Bls"}'; do
    printf '{"status":{"booted":{%s}}}\n' "$fields" > "$W/bootc.json"
    run "$UPG" --apply
    [ "$status" -ne 0 ]
    [[ "$output" == *"UKI_BINDING_FAIL"* ]]
  done
  refute grep -qE '^(bootc (upgrade|switch)|systemd-sbsign)' "$STUB_LOG"
}

@test "yubios-upgrade: missing staged UKI, orphan or stale owner-signed UKI cannot be signed or armed" {
  staged_dir_env; bootc upgrade
  stub bootc 'if [[ "$1" == status ]]; then cat "$W/bootc.json"; fi'
  local uki="$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  rm "$uki"
  run "$UPG" --apply
  [ "$status" -ne 0 ]
  [[ "$output" == *"UKI_BINDING_FAIL deployment=staged"* ]]
  echo "SIG:db.crt WRONG-ROOT" > "$uki"
  run "$UPG" resign
  [ "$status" -ne 0 ]
  [[ "$output" == *"UKI_BINDING_FAIL deployment=staged"* ]]
  echo "SIG:db.crt" > "$uki"
  mv "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1.conf" "$YUBIOS_ESP/loader/entries/old.conf"
  run "$UPG" --apply
  [ "$status" -ne 0 ]
  [[ "$output" == *"UKI_BINDING_FAIL deployment=staged"* ]]
  refute grep -qE '^(ukify build|systemd-sbsign|ykman)' "$STUB_LOG"
  [ ! -e "$YUBIOS_STATE_DIR/upgrade.state" ]
}

@test "yubios-upgrade: the next boot menu must retain a fallback for the current root" {
  staged_dir_env; bootc upgrade
  rm "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-0.conf"
  run "$UPG" resign
  [ "$status" -ne 0 ]
  [[ "$output" == *"UKI_BINDING_FAIL no fallback entry for aaaa1111"* ]]
  refute grep -q '^systemd-sbsign' "$STUB_LOG"
  [ ! -e "$YUBIOS_STATE_DIR/upgrade.state" ]
}

@test "yubios-upgrade: a changed command line after signing cannot replace the staged UKI" {
  upgrade_env
  stub binding 'if [[ "$1" == cmdline ]]; then echo aaaa1111
    elif [[ "$2" == */signed-uki-* ]]; then exit 1; fi'
  run "$UPG" --apply
  [ "$status" -ne 0 ]
  grep -q '^systemd-sbsign' "$STUB_LOG"
  grep -qx 'staged-uki SIG:ci' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  refute compgen -G "$YUBIOS_ESP/loader/entries/*+*.conf"
  [ ! -e "$YUBIOS_STATE_DIR/upgrade.state" ]
}

@test "yubios-upgrade: verify never accepts a prefix of the saved digest" {
  upgrade_env
  echo staged_digest=aaaa > "$YUBIOS_STATE_DIR/upgrade.state"
  run "$UPG" --verify
  [ "$status" -ne 0 ]
  [[ "$output" != *"UPGRADE_BOOT_OK"* ]]
}

@test "yubios-upgrade status: booted/staged/rollback digests and per-entry signers" {
  upgrade_env
  run "$UPG" status
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] UPGRADE_STATUS booted=aaaa1111 staged=none rollback=none signers=bootc-a=db bootcount=blessed" ]
}

@test "yubios-upgrade upgrade: verifies both UKIs and arms the staged entry even when IMA evidence is unavailable" {
  upgrade_env
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] UPGRADE_STAGED digest=bbbb2222 signer=piv-slot-9a:db rollback=aaaa1111 rollback_signer=db tries=3 entry=bootc-b+3.conf"* ]]
  [[ "$output" == *"ima_driver_sync=unavailable"* ]]
  [[ "$output" != *"Reboot is safe"* ]]
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  [ ! -e "$YUBIOS_ESP/loader/entries/bootc-b.conf" ]
  grep -qx 'uki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi' "$YUBIOS_ESP/loader/entries/bootc-b+3.conf"
  [ -f "$YUBIOS_ESP/loader/entries/bootc-a.conf" ]
  grep -qx 'STAGED=bbbb2222' "$YUBIOS_STATE_DIR/upgrade.state"
  grep -qx 'staged_digest=bbbb2222' "$YUBIOS_STATE_DIR/upgrade.state"
  grep -qx 'rollback_digest=aaaa1111' "$YUBIOS_STATE_DIR/upgrade.state"
  grep -qx 'tries=3' "$YUBIOS_STATE_DIR/upgrade.state"
  echo "composefs=bbbb2222" > "$W/cmdline"
  echo '{"status":{"booted":{"composefs":{"verity":"bbbb2222"}}}}' > "$W/bootc.json"
  run "$UPG" verify
  [ "$status" -eq 0 ]
  [[ "$output" == *"UPGRADE_BOOT_OK booted=bbbb2222"* ]]
  echo "composefs=aaaa1111" > "$W/cmdline"
  run "$UPG" verify
  [ "$status" -ne 0 ]
  [[ "$output" == *"UPGRADE_BOOT_ROLLED_BACK booted=aaaa1111 expected=bbbb2222 auto_fallback=no"* ]]
}

@test "yubios-upgrade upgrade: refuses 'reboot is safe' when the staged UKI stays unsigned" {
  upgrade_env
  printf '#!/bin/bash\nexit 0\n' > "$W/bin/noop-sync"; chmod +x "$W/bin/noop-sync"
  export YUBIOS_UKI_SYNC_SH="$W/bin/noop-sync"
  run "$UPG" upgrade
  [ "$status" -eq 1 ]
  [[ "$output" == *"UPGRADE_NOT_SAFE staged=bbbb2222 signer=unsigned"* ]]
  [[ "$output" != *"Reboot is safe"* ]]
  # No boot counter on an entry that is not owner-signed.
  [ -f "$YUBIOS_ESP/loader/entries/bootc-b.conf" ]
  refute compgen -G "$YUBIOS_ESP/loader/entries/*+*.conf"
}

@test "yubios-upgrade tamper-check: OK when every entry is owner-signed, FAIL otherwise; --stage-test flips a byte" {
  upgrade_env
  run "$UPG" tamper-check
  [ "$status" -eq 0 ]
  [[ "$output" == *"TAMPER_CHECK_OK entries=1"* ]]
  head -c 9000 /dev/zero > "$W/big"; { cat "$W/big"; echo "SIG:db.crt"; } > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  stub bootctl 'exit 0'
  run "$UPG" tamper-check --stage-test
  [[ "$output" == *"TAMPER_TEST_STAGED entry=yubios-tamper.conf"* ]] || [[ "$output" == *"still verifies"* ]]
  run "$UPG" tamper-check --cleanup
  [ "$status" -eq 0 ]
  [ ! -e "$YUBIOS_ESP/loader/entries/yubios-tamper.conf" ]
  echo "foreign" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  run "$UPG" tamper-check
  [ "$status" -eq 1 ]
  [[ "$output" == *"TAMPER_CHECK_FAIL entries=1 not_owner_signed=1"* ]]
}

@test "yubios-upgrade: unknown subcommand exits 2" {
  run "$UPG" bogus
  [ "$status" -eq 2 ]
}

# ══ fvf52: backup PIN preflight, idempotent rerun, homed with both keys ══════

# fido2-token: -L lists the keys in $W/hids (one per line); -I <dev> prints the CTAP
# options, with noclientPin until $W/pin_set exists.
stub_fido2_pin() {
  stub fido2-token 'if [ "$1" = -I ]; then
  if [ -e "$W/pin_set" ]; then echo "options: rk, up, noplat, clientPin, credMgmt"; else echo "options: rk, up, noplat, noclientPin, credMgmt"; fi
  exit 0
fi
sed "s/$/: Yubico/" "$W/hids"'
}

@test "backup preflight: a backup key without a FIDO2 PIN stops before pamu2fcfg with the exact fix" {
  stub_ykman; backup_tool_stubs; stub_fido2_pin
  echo /dev/hidraw7 > "$W/hids"
  run "$BACKUP_SH" --only pam,ssh <<< ""
  [ "$status" -ne 0 ]
  [[ "$output" == *"has no FIDO2 PIN"* ]]
  [[ "$output" == *"fido access change-pin"* ]]
  [[ "$output" == *"SAME PIN as the primary"* ]]
  refute grep -q '^pamu2fcfg -' "$STUB_LOG"
  refute grep -q '^ssh-keygen' "$STUB_LOG"
}

@test "backup preflight: --yes sets the PIN with ykman on the spot, then enrolls PAM" {
  backup_tool_stubs; stub_fido2_pin
  echo /dev/hidraw7 > "$W/hids"; echo 12382359 > "$W/serials"
  stub ykman 'if [ "$1 $2" = "list --serials" ]; then cat "$W/serials"; exit 0; fi
case "$*" in *"fido access change-pin"*) touch "$W/pin_set"; exit 0 ;; esac
exit 3'
  run "$BACKUP_SH" --yes --only pam <<< ""
  [ "$status" -eq 0 ]
  grep -q '^ykman --device 12382359 fido access change-pin' "$STUB_LOG"
  grep -q '^pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N' "$STUB_LOG"
  [[ "$output" == *"BACKUP_DONE user=yubios pam=2"* ]]
}

@test "backup preflight: nothing left to do on the backup FIDO2 app means no PIN check at all" {
  stub_ykman; backup_tool_stubs; stub_fido2_pin
  echo /dev/hidraw7 > "$W/hids"
  printf 'yubios:KH0,PK0,es256,+presence+pin:KH9,PK9,es256,+presence+pin\n' > "$YUBIOS_U2F_KEYS_FILE"
  run "$BACKUP_SH" --only pam <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" != *"no FIDO2 PIN"* ]]
  [[ "$output" == *"already has 2 credentials"* ]]
}

@test "backup rerun after PAM+SSH+LUKS (fvf52 board state): only homed runs, no duplicate PAM/SSH/LUKS, no unplug wait" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman; backup_tool_stubs
  printf 'yubios:KH0,PK0,es256,+presence+pin:KH9,PK9,es256,+presence+pin\n' > "$YUBIOS_U2F_KEYS_FILE"
  echo priv > "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup"
  echo "sk-ssh-ed25519@openssh.com AAAA backup" > "$YUBIOS_STATE_DIR/ssh/yubios/id_ed25519_sk_backup.pub"
  echo 2 > "$W/luks_tokens"; echo 1 > "$W/homed_creds"
  cp "$YUBIOS_U2F_KEYS_FILE" "$W/u2f.before"
  run "$BACKUP_SH" --user yubios --step luks,homed,ssh,pam --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  refute grep -q '^pamu2fcfg -' "$STUB_LOG"
  refute grep -q '^ssh-keygen' "$STUB_LOG"
  refute grep -q '^systemd-cryptenroll' "$STUB_LOG"
  [ "$(grep -c '^homectl update' "$STUB_LOG")" -eq 1 ]
  grep -qx "homectl update yubios --fido2-device=/dev/hidraw2 --fido2-with-client-pin=yes --fido2-with-user-presence=yes" "$STUB_LOG"
  cmp -s "$YUBIOS_U2F_KEYS_FILE" "$W/u2f.before"
  [ "$(grep -c '^yubios:' "$YUBIOS_U2F_KEYS_FILE")" -eq 1 ]
  [[ "$output" != *"Unplug the PRIMARY"* ]]
  [[ "$output" == *"same FIDO2 PIN"* || "$output" == *"SAME FIDO2 PIN"* ]]
  [[ "$output" == *"BACKUP_DONE user=yubios luks=2 homed=2 ssh=1 pam=2"* ]]
  # And once more: everything is skipped, homectl is not called again.
  : > "$STUB_LOG"
  run "$BACKUP_SH" --user yubios --step luks,homed,ssh,pam --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  refute grep -q '^homectl update' "$STUB_LOG"
  [[ "$output" == *"already has 2 FIDO2 credentials"* ]]
}

@test "backup homed: never runs homectl update without the primary inserted (homework needs every token)" {
  stub_ykman; backup_tool_stubs
  stub fido2-token 'echo "/dev/hidraw7: Yubico"'
  run "$BACKUP_SH" --only homed <<< ""
  [ "$status" -eq 0 ]
  refute grep -q '^homectl update' "$STUB_LOG"
  [[ "$output" == *"BOTH keys inserted"* ]]
  [[ "$output" == *"BACKUP_DONE user=yubios homed=pending-primary"* ]]
}

@test "backup homed: record lists 2 credentials but the image has fewer LUKS keyslots -> unsynced, no third credential" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman; backup_tool_stubs
  touch "$W/yubios.home"
  stub homectl 'case "$1" in inspect) [ "$2" = --json=short ] && printf "{\"userName\":\"yubios\",\"imagePath\":\"%s\",\"fido2HmacCredential\":[\"c1\",\"c2\"],\"privileged\":{\"hashedPassword\":[\"h\"],\"recoveryKey\":[{}],\"fido2HmacSalt\":[{},{}]}}" "$W/yubios.home"; exit 0 ;; esac; exit 0'
  stub cryptsetup 'case "$*" in *yubios.home*) echo "{\"keyslots\":{\"0\":{},\"1\":{},\"2\":{}}}" ;; *) echo "{\"tokens\":{}}" ;; esac; exit 0'
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  refute grep -q '^homectl update' "$STUB_LOG"
  [[ "$output" == *"3 of 4 LUKS keyslots"* ]]
  [[ "$output" == *"homectl passwd yubios"* ]]
  [[ "$output" == *"BACKUP_STEP step=homed user=yubios fido2_credentials=2 keyslots=3/4 state=unsynced"* ]]
}

@test "backup homed: a failing homectl is bounded and reported, no 900 s wait on an idle home, no restart or discard flags" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman; backup_tool_stubs
  stub homectl 'case "$1" in inspect) if [ "$2" = --json=short ]; then printf "{\"userName\":\"yubios\",\"fido2HmacCredential\":[\"c1\"]}"; else echo "   State: active"; fi; exit 0 ;; update) echo "Operation on home yubios failed: Failed to execute operation: Input/output error" >&2; exit 1 ;; esac; exit 0'
  stub sleep 'echo slept >> "$W/slept"'
  export YUBIOS_HOMED_UPDATE_TIMEOUT=5
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  [ ! -e "$W/slept" ]
  [[ "$output" == *"did not add the backup credential (homectl rc=1)"* ]]
  [[ "$output" == *"journalctl -b -u systemd-homed"* ]]
  [[ "$output" == *"BACKUP_DONE user=yubios homed=1"* ]]
  refute grep -qE 'homectl .*(luks-discard|luks-offline-discard)|systemctl restart|LD_PRELOAD' "$STUB_LOG"
  refute grep -q 'fido2-device=auto' "$STUB_LOG"
}

@test "backup: no GDM drop-ins, LD_PRELOAD or display-manager ordering; homed create flags intact" {
  refute grep -nE 'gdm\.service\.d|LD_PRELOAD|Before=(gdm|display-manager)' "$BACKUP_SH"
  local homed; homed="$(resolve usr/lib/yubiOS/enroll-homed.sh)"
  grep -q -- '--luks-discard=no' "$homed"
  grep -q -- '--luks-offline-discard=no' "$homed"
}

# ══ fvf52 wave 2: sb before homed, firmware gate, PIN pre-verify, loop guard ══

# ykman with firmware per serial ($W/fw-<serial>) and verify-pin against $W/pin-<serial>
# (the PIN arrives on stdin, never in argv). Everything else goes to stub_ykman.
stub_ykman_fw() {
  stub_ykman
  mv "$W/bin/ykman" "$W/bin/ykman.inner"
  cat > "$W/bin/ykman" <<'EOF2'
#!/bin/bash
dev=""; [ "$1" = --device ] && dev="$2"
case "$*" in
  *" info")
    echo "ykman $*" >> "$STUB_LOG"
    [ -f "$W/fw-$dev" ] || exit 1
    echo "Device type: YubiKey 5 NFC"; echo "Serial number: $dev"; echo "Firmware version: $(cat "$W/fw-$dev")"; exit 0 ;;
  *"fido access verify-pin"*)
    echo "ykman $*" >> "$STUB_LOG"
    IFS= read -r p || p=""
    [ -f "$W/pin-$dev" ] && [ "$p" = "$(cat "$W/pin-$dev")" ] && exit 0
    echo "Error: Wrong PIN" >&2; exit 1 ;;
esac
exec "$W/bin/ykman.inner" "$@"
EOF2
  chmod +x "$W/bin/ykman"
}

@test "backup wave2 (both keys, backup fw 5.2.6): Secure Boot db enrolls BEFORE homed; homed skipped-fw-5.2.6, rc 0" {
  owner_enrolled; two_keys; stub_ykman_fw; stub_openssl; backup_tool_stubs
  echo 5.2.6 > "$W/fw-222"; echo 5.7.1 > "$W/fw-111"
  run "$BACKUP_SH" --user yubios --only luks,homed,sb --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"BACKUP_STEP step=sb db=primary+backup"* ]]
  [[ "$output" == *"[yubiOS] BACKUP_STEP step=homed user=yubios state=skipped-fw-5.2.6"* ]]
  [[ "$output" == *"systemd#27909"* ]]
  [[ "$output" == *"--force-homed"* ]]
  [[ "$output" == *"homed=skipped-fw-5.2.6"* ]]
  [[ "$output" == *"sb=primary+backup"* ]]
  refute grep -q '^homectl update' "$STUB_LOG"
  # Order: luks, then sb, then homed.
  l=$(printf '%s\n' "$output" | grep -n 'BACKUP_STEP step=luks' | cut -d: -f1)
  s=$(printf '%s\n' "$output" | grep -n 'BACKUP_STEP step=sb' | cut -d: -f1)
  h=$(printf '%s\n' "$output" | grep -n 'BACKUP_STEP step=homed' | cut -d: -f1)
  [ "$l" -lt "$s" ] && [ "$s" -lt "$h" ]
  [ -f "$W/keys/db-backup.crt" ] && [ -f "$W/keys/KEK-backup.crt" ]
}

@test "backup wave2 (one key at a time): sb still runs before homed in the single-key branch" {
  grep -q 'offer_primary' "$BACKUP_SH"
  body="$(sed -n '/^else$/,/^fi$/p' "$BACKUP_SH" | tr -d ' ')"
  [[ "$body" == *$'step_pam\nstep_ssh\noffer_primary\nstep_luks\nstep_sb\nstep_homed'* ]]
  dual="$(sed -n '/^if \[\[ -n "\$PRIMARY_HID" \]\]; then$/,/^else$/p' "$BACKUP_SH" | grep -E '^  step_' | tr -d ' ')"
  [ "$dual" = "$(printf 'step_luks\nstep_sb\nstep_homed\nstep_ssh')" ]
}

@test "backup wave2: --force-homed runs homectl update on a 5.2.6 key; 5.4.3 is never gated" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman_fw; backup_tool_stubs
  echo 5.2.6 > "$W/fw-222"
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 --force-homed <<< ""
  [ "$status" -eq 0 ]
  grep -qx "homectl update yubios --fido2-device=/dev/hidraw2 --fido2-with-client-pin=yes --fido2-with-user-presence=yes" "$STUB_LOG"
  [[ "$output" == *"BACKUP_DONE user=yubios homed=2"* ]]
  echo 1 > "$W/homed_creds"; echo 5.4.3 > "$W/fw-222"; : > "$STUB_LOG"
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  grep -q '^homectl update yubios' "$STUB_LOG"
  [[ "$output" != *"skipped-fw"* ]]
  echo 1 > "$W/homed_creds"; echo 4.3.7 > "$W/fw-222"; : > "$STUB_LOG"
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [[ "$output" == *"state=skipped-fw-4.3.7"* ]]
  refute grep -q '^homectl update' "$STUB_LOG"
}

@test "backup wave2: the shared PIN is verified on both keys before homectl; a PRIMARY mismatch never starts homectl" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman_fw; backup_tool_stubs
  echo 5.7.1 > "$W/fw-222"; echo 1234 > "$W/pin-222"; echo 9999 > "$W/pin-111"
  export YUBIOS_TEST_ASSUME_TTY=1
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< $'\n1234\n'
  [ "$status" -eq 0 ]
  grep -q '^ykman --device 222 fido access verify-pin$' "$STUB_LOG"
  grep -q '^ykman --device 111 fido access verify-pin$' "$STUB_LOG"
  refute grep -q '1234' "$STUB_LOG"
  refute grep -q '^homectl update' "$STUB_LOG"
  [[ "$output" == *"not the PRIMARY (serial 111)"* ]]
  [[ "$output" == *"state=pin-mismatch key=primary"* ]]
  [[ "$output" == *"homed=pin-mismatch"* ]]
}

@test "backup wave2: a verified PIN reaches homectl through the PIN variable only, never argv" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman_fw; backup_tool_stubs
  echo 1234 > "$W/pin-222"; echo 1234 > "$W/pin-111"
  stub homectl 'case "$1" in inspect) [ "$2" = --json=short ] && printf "{\"userName\":\"yubios\",\"fido2HmacCredential\":[%s]}" "$(seq 1 "$(cat "$W/homed_creds")" | sed "s/.*/\"c&\"/" | paste -sd, -)"; exit 0 ;; update) echo "${PIN-unset}" > "$W/pinenv"; echo 2 > "$W/homed_creds" ;; esac; exit 0'
  export YUBIOS_TEST_ASSUME_TTY=1
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< $'\n1234\n'
  [ "$status" -eq 0 ]
  [ "$(cat "$W/pinenv")" = 1234 ]
  [[ "$output" == *"PIN verified on the BACKUP and the PRIMARY key"* ]]
  refute grep -q '1234' "$STUB_LOG"
  [[ "$output" == *"BACKUP_DONE user=yubios homed=2"* ]]
  # Off a TTY (or with YUBIOS_SKIP_PIN_PREVERIFY=1) no PIN is asked and PIN stays unset.
  echo 1 > "$W/homed_creds"; : > "$STUB_LOG"
  YUBIOS_SKIP_PIN_PREVERIFY=1 run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  [ "$(cat "$W/pinenv")" = unset ]
  refute grep -q 'verify-pin' "$STUB_LOG"
}

@test "backup wave2: homectl stuck on the systemd#27909 presence loop is stopped after 6 prompts, not after 600 s" {
  mkkey primary; mkkey backup
  two_keys; stub_ykman_fw; backup_tool_stubs
  stub homectl 'case "$1" in inspect) if [ "$2" = --json=short ]; then printf "{\"userName\":\"yubios\",\"fido2HmacCredential\":[\"c1\"]}"; else echo "   State: active"; fi; exit 0 ;; update) for i in $(seq 1 400); do echo "👆 Please confirm presence on security token." >&2; sleep 0.05; done; exit 0 ;; esac; exit 0'
  export YUBIOS_HOMED_UPDATE_TIMEOUT=120
  start=$SECONDS
  run "$BACKUP_SH" --user yubios --only homed --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  [ $((SECONDS - start)) -lt 15 ]
  [[ "$output" == *"repeated the presence prompt 6 times"* ]]
  [[ "$output" == *"stopped after 6 identical presence prompts"* ]]
  [ "$(printf '%s\n' "$output" | grep -c 'Please confirm presence on security token\.$')" -lt 20 ]
  [[ "$output" == *"did not add the backup credential"* ]]
  [[ "$output" == *"BACKUP_DONE user=yubios homed=1"* ]]
}

# ══ fvf52: yubios-upgrade leaves a digest-pinned spec.image ══════════════════

pinned_env() {
  upgrade_env
  echo '{"spec":{"image":{"image":"docker.io/0mniteck/yubios@sha256:11815701f7fadbc37317fe7053e8bb5d8f6161c87c11ecfb584a16ee4ce51127","transport":"registry"}},"status":{"booted":{"image":{"imageDigest":"sha256:11815701f7fadbc37317fe7053e8bb5d8f6161c87c11ecfb584a16ee4ce51127"},"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":null}}' > "$W/bootc.json"
  stub bootc 'case "$1" in
  status) cat "$W/bootc.json" ;;
  upgrade) [ "$2" = --check ] && { echo "No changes in: pinned"; exit 0; }; echo "No changes in: pinned"; exit 0 ;;
  switch)
    echo "staged-uki SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
    printf "title b\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\n" > "$YUBIOS_ESP/loader/entries/bootc-b.conf"
    echo "{\"spec\":{\"image\":{\"image\":\"$2\"}},\"status\":{\"booted\":{\"composefs\":{\"verity\":\"aaaa1111\"}},\"staged\":{\"composefs\":{\"verity\":\"bbbb2222\"}},\"rollback\":null}}" > "$W/bootc.json" ;;
  rollback) exit 0 ;;
esac'
}

@test "yubios-upgrade upgrade: a @sha256-pinned spec.image is switched to :latest, re-signed with slot 9a and verified" {
  pinned_env
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  grep -qx 'bootc switch docker.io/0mniteck/yubios:latest' "$STUB_LOG"
  refute grep -qx 'bootc upgrade' "$STUB_LOG"
  [[ "$output" == *"UPGRADE_SWITCH from=docker.io/0mniteck/yubios@sha256:11815701"*" to=docker.io/0mniteck/yubios:latest reason=pinned"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222 signer=piv-slot-9a:db rollback=aaaa1111 rollback_signer=db tries=3"* ]]
  [[ "$output" == *"ima_driver_sync=unavailable"* ]]
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
}

@test "yubios-upgrade upgrade: dev mode (/etc/yubiOS/dev-mode) switches a pinned spec to :dev" {
  pinned_env
  export YUBIOS_DEV_MODE_MARKER="$W/dev-mode"; touch "$YUBIOS_DEV_MODE_MARKER"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  grep -qx 'bootc switch docker.io/0mniteck/yubios:dev' "$STUB_LOG"
}

@test "yubios-upgrade upgrade: --channel and --image overrides; a tag spec keeps plain bootc upgrade" {
  pinned_env
  run "$UPG" upgrade --channel dev
  [ "$status" -eq 0 ]
  grep -qx 'bootc switch docker.io/0mniteck/yubios:dev' "$STUB_LOG"
  pinned_env; : > "$STUB_LOG"
  run "$UPG" --image quay.io/example/yubios:v1 upgrade
  [ "$status" -eq 0 ]
  grep -qx 'bootc switch quay.io/example/yubios:v1' "$STUB_LOG"
  upgrade_env; : > "$STUB_LOG"
  echo '{"spec":{"image":{"image":"docker.io/0mniteck/yubios:latest"}},"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":null}}' > "$W/bootc.json"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  grep -qx 'bootc upgrade' "$STUB_LOG"
  refute grep -q '^bootc switch' "$STUB_LOG"
  run "$UPG" upgrade --channel nightly
  [ "$status" -ne 0 ]
}

@test "yubios-upgrade check: a pinned spec is compared with the channel tag, not 'bootc upgrade --check'" {
  pinned_env
  stub skopeo 'echo sha256:2222222222222222222222222222222222222222222222222222222222222222'
  run "$UPG" check
  [ "$status" -eq 0 ]
  refute grep -q '^bootc upgrade --check' "$STUB_LOG"
  [[ "$output" == *"UPGRADE_CHECK spec=docker.io/0mniteck/yubios@sha256:11815701"*"(pinned) target=docker.io/0mniteck/yubios:latest target_digest=sha256:2222"*" update=yes"* ]]
  [[ "$output" == *"switches it to docker.io/0mniteck/yubios:latest"* ]]
  [[ "$output" == *"UPGRADE_STATUS booted=aaaa1111"* ]]
  stub skopeo 'echo sha256:11815701f7fadbc37317fe7053e8bb5d8f6161c87c11ecfb584a16ee4ce51127'
  run "$UPG" check
  [[ "$output" == *"update=no"* ]]
}

@test "yubios-upgrade with no arguments: machine line on stdout, one hint line on stderr only" {
  upgrade_env
  run --separate-stderr "$UPG"
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] UPGRADE_STATUS booted=aaaa1111 staged=none rollback=none signers=bootc-a=db bootcount=blessed" ]
  [ "$(printf '%s\n' "$stderr" | grep -c .)" -eq 1 ]
  [[ "$stderr" == *"sudo yubiOS-upgrade upgrade"* ]]
  run --separate-stderr "$UPG" status
  [ -z "$stderr" ]
}

# ══ ADR-039: loader/entries.staged/, +N boot counter, auto-fallback verify ═══

# bootc writes the staged pair into loader/entries.staged/ (primary -1 names the new
# digest, -0 the current one); bootc-finalize-staged swaps it in at shutdown.
staged_dir_env() {
  upgrade_env
  stub bootc 'case "$1" in
  status) cat "$W/bootc.json" ;;
  upgrade) [ "$2" = --check ] && exit 0
    mkdir -p "$YUBIOS_ESP/loader/entries.staged"
    echo "staged-uki SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
    printf "title new\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\nsort-key bootc-fedora-0\n" > "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1.conf"
    printf "title old\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\nsort-key bootc-fedora-1\n" > "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-0.conf"
    echo "{\"status\":{\"booted\":{\"composefs\":{\"verity\":\"aaaa1111\"}},\"staged\":{\"composefs\":{\"verity\":\"bbbb2222\"}},\"rollback\":null}}" > "$W/bootc.json" ;;
  rollback) exit 0 ;;
esac'
}

@test "uki-sync --check and --resign-entries cover loader/entries.staged/ (one signature per shared UKI)" {
  uki_env; mkkey primary; stub_ykman; yk 0 primary current
  cp "$W/k/primary.crt" "$W/keys/db.crt"; touch "$YUBIOS_SB_ENROLLED_MARK"
  mkdir -p "$YUBIOS_ESP/loader/entries.staged"
  echo "booted SIG:db.crt" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  echo "staged SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  printf 'title a\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\n' > "$YUBIOS_ESP/loader/entries/a.conf"
  printf 'title new\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\n' > "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1.conf"
  printf 'title old\nuki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\n' > "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-0.conf"
  printf 'title dup\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\n' > "$YUBIOS_ESP/loader/entries/zz-dup.conf"
  run "$SYNC_SH" --check
  [ "$status" -eq 10 ]
  [ "$(printf '%s\n' "$output" | grep -c 'UKI_RESIGN_PENDING')" -eq 1 ]
  [[ "$output" == *"digest=bbbb2222"* ]]
  run "$SYNC_SH" --resign-entries --reason t
  [ "$status" -eq 0 ]
  [ "$(grep -c 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi")" -eq 1 ]
  [ "$(grep -c '^systemd-sbsign' "$STUB_LOG")" -eq 1 ]
  run "$SYNC_SH" --check
  [ "$status" -eq 0 ]
}

@test "yubios-upgrade upgrade: staged pair in loader/entries.staged/ is re-signed and the -1 entry armed with +3" {
  staged_dir_env
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+3.conf" ]
  [ ! -e "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1.conf" ]
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-0.conf" ]
  [ -f "$YUBIOS_ESP/loader/entries/bootc-a.conf" ]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222 signer=piv-slot-9a:db rollback=aaaa1111 rollback_signer=db tries=3 entry=bootc_fedora-45-1+3.conf"* ]]
  run "$UPG" status
  [ "$status" -eq 0 ]
  [[ "$output" == *"signers=bootc-a=db,staged/bootc_fedora-45-0=db,staged/bootc_fedora-45-1+3=db"* ]]
  [[ "$output" == *"bootcount=blessed staged_bootcount=+3"* ]]
}

@test "yubios-upgrade upgrade: YUBIOS_BOOT_TRIES sets the counter; an old +L-D suffix is replaced" {
  staged_dir_env
  export YUBIOS_BOOT_TRIES=5
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+5.conf" ]
  grep -qx 'tries=5' "$YUBIOS_STATE_DIR/upgrade.state"
  mv "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+5.conf" "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+1-4.conf"
  export YUBIOS_BOOT_TRIES=3
  run "$UPG" resign
  [ "$status" -eq 0 ]
  [[ "$output" == *"UPGRADE_RESIGN_OK esp=$YUBIOS_ESP bootcount_entry=bootc_fedora-45-1+3.conf tries=3"* ]]
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+3.conf" ]
  [ ! -e "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+1-4.conf" ]
}

@test "yubios-upgrade resign: re-signs a CI-signed staged UKI found only in entries.staged/ and arms it" {
  staged_dir_env
  bootc upgrade
  : > "$STUB_LOG"
  run "$UPG" resign
  [ "$status" -eq 0 ]
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+3.conf" ]
  grep -qx 'staged_digest=bbbb2222' "$YUBIOS_STATE_DIR/upgrade.state"
}

@test "yubios-upgrade resign: a driver error propagates after the UKI checks" {
  staged_dir_env; bootc upgrade
  stub_composefs_mount; composefs_deployment bbbb2222
  sed -i '2i case "${!#}" in */signed-drv-*) exit 1 ;; esac' "$W/bin/systemd-sbsign"
  run "$UPG" resign
  [ "$status" -ne 0 ]
  [[ "$output" == *"UPGRADE_RESIGN_FAIL reason=driver-sync"* ]]
  [[ "$output" != *"UPGRADE_RESIGN_OK"* ]]
  [ -f "$YUBIOS_ESP/loader/entries.staged/bootc_fedora-45-1+3.conf" ]
}

@test "yubios-upgrade status: bootcount reports +N, +L-D and exhausted from the booted entry" {
  upgrade_env
  mv "$YUBIOS_ESP/loader/entries/bootc-a.conf" "$YUBIOS_ESP/loader/entries/bootc-a+2-1.conf"
  run "$UPG" status
  [[ "$output" == *"signers=bootc-a+2-1=db bootcount=+2-1"* ]]
  mv "$YUBIOS_ESP/loader/entries/bootc-a+2-1.conf" "$YUBIOS_ESP/loader/entries/bootc-a+0-3.conf"
  run "$UPG" status
  [[ "$output" == *"bootcount=exhausted"* ]]
  mv "$YUBIOS_ESP/loader/entries/bootc-a+0-3.conf" "$YUBIOS_ESP/loader/entries/bootc-a+3.conf"
  run "$UPG" status
  [[ "$output" == *"bootcount=+3"* ]]
}

@test "yubios-upgrade verify: an exhausted +0-3 entry for the staged digest reports auto_fallback=yes" {
  upgrade_env
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  mv "$YUBIOS_ESP/loader/entries/bootc-b+3.conf" "$YUBIOS_ESP/loader/entries/bootc-b+0-3.conf"
  echo "composefs=aaaa1111" > "$W/cmdline"
  run "$UPG" verify
  [ "$status" -eq 1 ]
  [[ "$output" == *"UPGRADE_BOOT_ROLLED_BACK booted=aaaa1111 expected=bbbb2222 auto_fallback=yes"* ]]
  # Even without the previous digest in the state file the exhausted entry is proof.
  printf 'staged_digest=bbbb2222\ntries=3\n' > "$YUBIOS_STATE_DIR/upgrade.state"
  run "$UPG" verify
  [[ "$output" == *"auto_fallback=yes"* ]]
}

@test "yubios-upgrade: ESP auto-detect prefers /run/yubiOS/efi; YUBIOS_ESP_DIR wins over YUBIOS_ESP" {
  grep -qF 'for c in /run/yubiOS/efi /efi /boot/efi /boot; do' "$UPG"
  upgrade_env
  mkdir -p "$W/esp-dir/loader/entries" "$W/esp-dir/EFI"
  YUBIOS_ESP_DIR="$W/esp-dir" run "$UPG" status
  [[ "$output" == *"signers=none bootcount=unknown"* ]]
}

# ══ ADR-038 / OMN-46: YUBIOS_SVN anti-rollback gate in yubios-upgrade ══════════
# The OP-TEE rollback PTA is a JSON mock (tee-rollback-pta.py, YUBIOS_TEE_MOCK_STATE);
# skopeo is a stub that prints the org.yubios.svn label.

svn_pta() { # hw_index [flags]
  export YUBIOS_TEE_MOCK_STATE="$W/tee.json"
  printf '{"rollback": {"backend": "rk3588-otp", "capacity": 64, "hw_index": %s, "sim_index": %s, "flags": %s}}\n' \
    "$1" "$1" "${2:-1}" > "$YUBIOS_TEE_MOCK_STATE"
}

@test "yubios-upgrade status: rollback_svn=<floor> is appended only when the rollback PTA answers" {
  command -v python3 >/dev/null || skip "python3 not installed"
  upgrade_env
  svn_pta 2
  run "$UPG" status
  [ "$status" -eq 0 ]
  [ "$output" = "[yubiOS] UPGRADE_STATUS booted=aaaa1111 staged=none rollback=none signers=bootc-a=db bootcount=blessed rollback_svn=2" ]
  # a blocked rk3399 counter (HUK unprovisioned) publishes no floor
  printf '{"rollback": {"backend": "rk3399-rpmb", "capacity": 64, "hw_index": 0, "flags": 17}}\n' > "$YUBIOS_TEE_MOCK_STATE"
  run "$UPG" status
  [ "$output" = "[yubiOS] UPGRADE_STATUS booted=aaaa1111 staged=none rollback=none signers=bootc-a=db bootcount=blessed" ]
}

@test "yubios-upgrade upgrade: refuses a candidate whose org.yubios.svn is below the floor before bootc stages it" {
  command -v python3 >/dev/null || skip "python3 not installed"
  pinned_env
  svn_pta 3
  stub skopeo 'echo 2'
  run "$UPG" upgrade
  [ "$status" -eq 3 ]
  [[ "$output" == *"[yubiOS] UPGRADE_REFUSED_SVN target=docker.io/0mniteck/yubios:latest image_svn=2 floor=3"* ]]
  [[ "$output" == *"Nothing was staged"* ]]
  refute grep -q '^bootc switch' "$STUB_LOG"
  refute grep -qx 'bootc upgrade' "$STUB_LOG"
  grep -q '^skopeo inspect --no-tags --format {{index .Labels "org.yubios.svn"}} docker://docker.io/0mniteck/yubios:latest$' "$STUB_LOG"
  # an equal SVN is allowed and the normal flow continues
  stub skopeo 'echo 3'
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"UPGRADE_SVN_GATE target=docker.io/0mniteck/yubios:latest image_svn=3 floor=3 result=allow"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222"* ]]
  grep -qx 'bootc switch docker.io/0mniteck/yubios:latest' "$STUB_LOG"
}

@test "yubios-upgrade upgrade: no PTA or no org.yubios.svn label leaves the existing flow unchanged" {
  command -v python3 >/dev/null || skip "python3 not installed"
  pinned_env
  stub skopeo 'echo 0'
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  refute grep -q '^skopeo' "$STUB_LOG"
  [[ "$output" != *"SVN_GATE"* ]]
  pinned_env; : > "$STUB_LOG"
  svn_pta 3
  stub skopeo 'echo "<no value>"'
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"UPGRADE_SVN_GATE target=docker.io/0mniteck/yubios:latest floor=3 result=skip reason=svn-unknown"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222"* ]]
}

@test "yubios-upgrade rollback: refuses a rollback deployment whose YUBIOS_SVN is below the floor" {
  command -v python3 >/dev/null || skip "python3 not installed"
  upgrade_env
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":{"composefs":{"verity":"cccc3333"}}}}' > "$W/bootc.json"
  export YUBIOS_DEPLOY_ROOTS="$W/deploy"
  rollback_entry
  mkdir -p "$W/deploy/cccc3333.0/usr/lib"
  printf 'ID=fedora\nYUBIOS_SVN=1\n' > "$W/deploy/cccc3333.0/usr/lib/os-release"
  svn_pta 2
  run "$UPG" rollback
  [ "$status" -eq 3 ]
  [[ "$output" == *"[yubiOS] ROLLBACK_REFUSED_SVN target=rollback:cccc3333 image_svn=1 floor=2"* ]]
  refute grep -q '^bootc rollback' "$STUB_LOG"
  printf 'ID=fedora\nYUBIOS_SVN="2"\n' > "$W/deploy/cccc3333.0/usr/lib/os-release"
  run "$UPG" rollback
  [ "$status" -eq 0 ]
  [[ "$output" == *"ROLLBACK_SVN_GATE target=rollback:cccc3333 image_svn=2 floor=2 result=allow"* ]]
  grep -q '^bootc rollback' "$STUB_LOG"
  # deployment os-release not found: logged, not refused (the boot-time check still runs)
  rm -rf "$W/deploy"
  run "$UPG" rollback
  [ "$status" -eq 0 ]
  [[ "$output" == *"ROLLBACK_SVN_GATE target=rollback:cccc3333 floor=2 result=skip reason=svn-unknown"* ]]
}

# ══ OMN-212: /etc/ima/ima-policy security.ima vs bootc etc-merge ERANGE ══════

# A bootc composefs repository on a fake /sysroot holding the image for digest $1,
# whose (stubbed) mount exposes $W/tree-$1 as the deployment root.
composefs_deployment() {
  local d="$1" svn="${2:-1}" tag="${3:-$1}"
  mkdir -p "$W/sysroot/composefs/images" "$W/sysroot/composefs/objects/ab"
  echo "erofs-$d" > "$W/sysroot/composefs/images/$d"
  mkdir -p "$W/tree-$d/usr/lib/yubiOS/ima" "$W/tree-$d/usr/lib/systemd/boot/efi/drivers"
  printf 'ID=fedora\nYUBIOS_SVN=%s\n' "$svn" > "$W/tree-$d/usr/lib/os-release"
  echo "ci-driver-$tag" > "$W/tree-$d/usr/lib/systemd/boot/efi/drivers/yubios-ima-mokvar-aa64.efi"
  echo "patched-driver-ca-$tag" > "$W/tree-$d/usr/lib/yubiOS/ima/yubios-ima-mokvar-aa64.efi.patched"
}

# mount: erofs is recorded; the overlay copies the tree of the digest named in the
# image path recorded by the erofs call. fsverity measures every image as its name.
stub_composefs_mount() {
  stub mount 'if [ "$2" = erofs ]; then echo "${@: -2:1}" > "$W/last-erofs-img"; exit 0; fi
if [ "$2" = overlay ]; then d="$(basename "$(cat "$W/last-erofs-img")")"; cp -a "$W/tree-$d/." "${!#}/"; exit 0; fi
exit 1'
  stub umount 'find "${!#}" -mindepth 1 -delete 2>/dev/null; exit 0'
  stub fsverity '[ "$1" = measure ] && echo "sha512:$(basename "$2") $2"'
}

@test "yubios-upgrade upgrade: /etc/ima/ima-policy clean-inode swap runs BEFORE bootc upgrade and bootc switch" {
  upgrade_env
  printf '#!/bin/bash\necho "ima-etc-clean" >> "$STUB_LOG"\nexit 0\n' > "$W/bin/ima-etc-clean"; chmod +x "$W/bin/ima-etc-clean"
  export YUBIOS_IMA_ETC_CLEAN_SH="$W/bin/ima-etc-clean"
  echo '{"spec":{"image":{"image":"docker.io/0mniteck/yubios:latest"}},"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":null}}' > "$W/bootc.json"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  c="$(grep -n '^ima-etc-clean$' "$STUB_LOG" | head -n1 | cut -d: -f1)"
  u="$(grep -n '^bootc upgrade$' "$STUB_LOG" | head -n1 | cut -d: -f1)"
  [ -n "$c" ] && [ -n "$u" ] && [ "$c" -lt "$u" ]
  pinned_env; : > "$STUB_LOG"
  export YUBIOS_IMA_ETC_CLEAN_SH="$W/bin/ima-etc-clean"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  c="$(grep -n '^ima-etc-clean$' "$STUB_LOG" | head -n1 | cut -d: -f1)"
  u="$(grep -n '^bootc switch ' "$STUB_LOG" | head -n1 | cut -d: -f1)"
  [ -n "$c" ] && [ -n "$u" ] && [ "$c" -lt "$u" ]
}

@test "yubios-upgrade upgrade: the real helper swaps a 265-byte security.ima away before bootc; a failed clean stops before bootc" {
  upgrade_env
  export XSTORE="$W/xstore"; mkdir -p "$XSTORE" "$W/etc/ima"
  stub getfattr 'f="${!#}"; i="$(stat -c %i "$f" 2>/dev/null)" || exit 1; [ -f "$XSTORE/$i" ] || exit 1; echo "security.ima=$(cat "$XSTORE/$i")"'
  stub setfattr '[ "$1" = -x ] && exit 1; i="$(stat -c %i "${!#}")"; echo "$4" > "$XSTORE/$i"'
  echo 'measure func=BPRM_CHECK' > "$W/etc/ima/ima-policy"
  setfattr -n security.ima -v "0x030204$(printf 'f%.0s' $(seq 1 524))" "$W/etc/ima/ima-policy"
  stub bootc 'case "$1" in
  status) cat "$W/bootc.json" ;;
  upgrade) if getfattr -n security.ima "$YUBIOS_ETC_IMA_POLICY" >/dev/null 2>&1; then echo "error: Collecting xattrs: lgetxattr: Numerical result out of range (os error 34)" >&2; exit 1; fi ;;
esac'
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] IMA_ETC_CLEAN path=$W/etc/ima/ima-policy"*"action=swapped"* ]]
  [[ "$output" != *"os error 34"* ]]
  # A clean that cannot drop the xattr fails closed before bootc runs.
  stub getfattr 'echo "security.ima=0x030204"'
  : > "$STUB_LOG"
  run "$UPG" upgrade
  [ "$status" -eq 1 ]
  [[ "$output" == *"IMA_ETC_CLEAN_FAIL"* ]]
  [[ "$output" == *"Nothing was staged."* ]]
  refute grep -q '^bootc upgrade' "$STUB_LOG"
}

@test "yubios-upgrade upgrade: mounts the staged composefs image read-only (verity) and re-signs ITS IMA mokvar driver over an owner-signed old one" {
  upgrade_env; stub_composefs_mount
  composefs_deployment bbbb2222 1 staged
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  # The booted build's driver is already owner-signed: a plain sync would skip it.
  echo "patched-driver-ca-booted SIG:db.crt" > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  grep -q 'patched-driver-ca-staged' "$drv"
  grep -q 'SIG:db.crt' "$drv"
  refute grep -q 'patched-driver-ca-booted' "$drv"
  [[ "$output" == *"IMA_DRIVER_SYNCED name=yubios-ima-mokvar-aa64.efi src=$W/run/.deploy-root."*".bbbb2222/root/usr/lib/yubiOS/ima/yubios-ima-mokvar-aa64.efi.patched"* ]]
  [[ "$output" == *"IMA_DRIVER_SYNC target=bbbb2222 reason=yubios-upgrade"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222"*"ima_driver_sync=verified"* ]]
  grep -Fxq "sbverify --cert $W/keys/db.crt $drv" "$STUB_LOG"
  [[ "$output" == *"Reboot is safe"* ]]
  grep -q "^mount -t erofs -o ro $W/sysroot/composefs/images/bbbb2222 " "$STUB_LOG"
  grep -q "^mount -t overlay overlay -o ro,metacopy=on,redirect_dir=on,lowerdir=.*::$W/sysroot/composefs/objects,verity=require " "$STUB_LOG"
  # The EXIT trap unmounts and removes the deployment root.
  grep -q '^umount .*\.bbbb2222/root' "$STUB_LOG"
  grep -q '^umount .*\.bbbb2222/meta' "$STUB_LOG"
  [ -z "$(compgen -G "$W/run/.deploy-root.*" || true)" ]
}

@test "yubios-upgrade upgrade: a composefs image whose fs-verity digest does not match is never mounted; ESP driver unchanged" {
  upgrade_env; stub_composefs_mount
  composefs_deployment bbbb2222 1 staged
  stub fsverity 'echo "sha512:deadbeef $2"'
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo "patched-driver-ca-booted SIG:db.crt" > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  refute grep -q '^mount ' "$STUB_LOG"
  [[ "$output" == *"IMA_DRIVER_SYNC_SKIP target=bbbb2222"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* ]]
  grep -q 'patched-driver-ca-booted' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
}

@test "yubios-upgrade rollback: YUBIOS_SVN read from the composefs rollback image; its IMA driver re-signed onto the ESP" {
  command -v python3 >/dev/null || skip "python3 not installed"
  upgrade_env; stub_composefs_mount
  composefs_deployment cccc3333 1 rollback
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":null,"rollback":{"composefs":{"verity":"cccc3333"}}}}' > "$W/bootc.json"
  rollback_entry
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo "patched-driver-ca-booted SIG:db.crt" > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  svn_pta 2
  run "$UPG" rollback
  [ "$status" -eq 3 ]
  [[ "$output" == *"ROLLBACK_REFUSED_SVN target=rollback:cccc3333 image_svn=1 floor=2"* ]]
  refute grep -q '^bootc rollback' "$STUB_LOG"
  grep -q 'patched-driver-ca-booted' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  printf 'ID=fedora\nYUBIOS_SVN=2\n' > "$W/tree-cccc3333/usr/lib/os-release"
  run "$UPG" rollback
  [ "$status" -eq 0 ]
  [[ "$output" == *"ROLLBACK_SVN_GATE target=rollback:cccc3333 image_svn=2 floor=2 result=allow"* ]]
  [[ "$output" == *"IMA_DRIVER_SYNC target=cccc3333 reason=yubios-rollback"* ]]
  [[ "$output" == *"ROLLBACK_STAGED target=cccc3333"*"ima_driver_sync=verified"* ]]
  grep -q 'patched-driver-ca-rollback' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  [[ "$output" == *"ROLLBACK_STAGED target=cccc3333"* ]]
}

# Even a signer that left verifiable bytes behind must not be credited on error.
fail_driver_signing() {
  echo 'case "${!#}" in */signed-drv-*) exit 7 ;; esac' >> "$W/bin/systemd-sbsign"
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo 'old-ca SIG:db.crt' > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
}

@test "yubios-upgrade upgrade: failed driver signing cannot borrow the old driver's owner signature" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  fail_driver_signing
  run "$UPG" upgrade
  [ "$status" -ne 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_FAIL target=bbbb2222 reason=yubios-upgrade"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222"*"ima_driver_sync=failed"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"IMA_DRIVER_SYNCED "* ]]
  [[ "$output" != *"Reboot is safe"* && "$output" != *"UPGRADE_NOT_SAFE"* ]]
  grep -qx 'old-ca SIG:db.crt' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  refute compgen -G "$W/keys/signed-*.efi"
}

@test "yubios-upgrade rollback: driver failure is reported separately from a valid rollback UKI" {
  upgrade_env; stub_composefs_mount; composefs_deployment cccc3333
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"rollback":{"composefs":{"verity":"cccc3333"}}}}' > "$W/bootc.json"
  rollback_entry
  fail_driver_signing
  run "$UPG" rollback
  [ "$status" -ne 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_FAIL target=cccc3333 reason=yubios-rollback"* ]]
  [[ "$output" == *"ROLLBACK_STAGED target=cccc3333"*"ima_driver_sync=failed"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"ROLLBACK_NOT_SAFE"* ]]
  grep -qx 'old-ca SIG:db.crt' "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
}

@test "yubios-upgrade upgrade: a different patched driver cannot stand in for a missing IMA payload" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  lib="$W/tree-bbbb2222/usr/lib"
  mv "$lib/yubiOS/ima/yubios-ima-mokvar-aa64.efi.patched" "$lib/yubiOS/ima/other.efi.patched"
  touch "$lib/systemd/boot/efi/drivers/other.efi"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_SKIP target=bbbb2222"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"IMA_DRIVER_SYNCED "* ]]
  [ ! -e "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi" ]
}

@test "yubios-upgrade upgrade: an owner-signed stale driver substituted after helper success fails readback" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  export REAL_SYNC="$SYNC_SH" YUBIOS_UKI_SYNC_SH="$W/bin/replace-driver"
  stub replace-driver '"$REAL_SYNC" "$@" || exit $?
echo "old-ca SIG:db.crt" > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"'
  run "$UPG" upgrade
  [ "$status" -ne 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_FAIL target=bbbb2222"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"Reboot is safe"* ]]
}

@test "yubios-upgrade upgrade: the ESP driver must pass sbverify even when its signed hash matches" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  stub sbverify 'case "${!#}" in */EFI/systemd/drivers/*) exit 1 ;; esac
grep -q "SIG:$(basename "$2")" "${!#}"'
  run "$UPG" upgrade
  [ "$status" -ne 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_FAIL target=bbbb2222 reason=yubios-upgrade detail=esp-verification"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"IMA_DRIVER_SYNCED "* ]]
}

@test "yubios-upgrade upgrade: no receipt from an older helper is unavailable even with a valid old driver" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  mkdir -p "$YUBIOS_ESP/EFI/systemd/drivers"
  echo 'old-ca SIG:db.crt' > "$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-aa64.efi"
  stub old-sync 'echo "SIG:db.crt" >> "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"'
  run env YUBIOS_UKI_SYNC_SH="$W/bin/old-sync" "$UPG" upgrade
  [ "$status" -eq 0 ]
  [[ "$output" == *"IMA_DRIVER_SYNC_SKIP target=bbbb2222"*"ima_driver_sync=unavailable"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* && "$output" != *"Reboot is safe"* ]]
}

@test "yubios-upgrade rollback: missing driver still checks other entry UKIs" {
  upgrade_env; stub_composefs_mount; composefs_deployment cccc3333
  rm "$W/tree-cccc3333/usr/lib/systemd/boot/efi/drivers/yubios-ima-mokvar-aa64.efi"
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"rollback":{"composefs":{"verity":"cccc3333"}}}}' > "$W/bootc.json"
  rollback_entry
  echo 'other SIG:ci' > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  run "$UPG" rollback
  [ "$status" -eq 0 ]
  grep -q 'SIG:db.crt' "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-aaaa1111.efi"
  [[ "$output" == *"IMA_DRIVER_SYNC_SKIP target=cccc3333"*"ROLLBACK_STAGED"*"ima_driver_sync=unavailable"* ]]
  [[ "$output" != *"IMA_DRIVER_SYNC target="* ]]
}

@test "yubios-upgrade upgrade: supplied UKI and x64 driver verify with the backup key" {
  upgrade_env; stub_composefs_mount; composefs_deployment bbbb2222
  export YUBIOS_ARCH=x86_64
  mkkey backup; cp "$W/k/backup.crt" "$W/keys/db-backup.crt"; yk 0 backup current
  lib="$W/tree-bbbb2222/usr/lib"
  echo ci > "$lib/systemd/boot/efi/drivers/yubios-ima-mokvar-x64.efi"
  echo ca-x64 > "$lib/yubiOS/ima/yubios-ima-mokvar-x64.efi.patched"
  echo '{"status":{"booted":{"composefs":{"verity":"aaaa1111"}},"staged":{"composefs":{"verity":"bbbb2222"}}}}' > "$W/bootc.json"
  stub bootc 'if [ "$1" = status ]; then cat "$W/bootc.json"; fi'
  echo "staged SIG:ci" > "$YUBIOS_ESP/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi"
  printf 'title b\nuki /EFI/Linux/bootc/bootc_composefs-bbbb2222.efi\n' > "$YUBIOS_ESP/loader/entries/bootc-b.conf"
  run "$UPG" upgrade
  [ "$status" -eq 0 ]
  refute grep -q '^ukify build ' "$STUB_LOG"
  drv="$YUBIOS_ESP/EFI/systemd/drivers/yubios-ima-mokvar-x64.efi"
  grep -qx ca-x64 "$drv"
  grep -Fxq "sbverify --cert $W/keys/db-backup.crt $drv" "$STUB_LOG"
  [[ "$output" == *"IMA_DRIVER_SYNC target=bbbb2222"*"name=yubios-ima-mokvar-x64.efi sha256=$(sha256sum < "$drv" | cut -d' ' -f1)"* ]]
  [[ "$output" == *"UPGRADE_STAGED digest=bbbb2222 signer=piv-slot-9a:db-backup"*"ima_driver_sync=verified"* ]]
}
