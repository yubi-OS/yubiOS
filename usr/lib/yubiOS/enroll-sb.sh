#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS owner Secure Boot enrollment and signing, run on the booted board.
#
# Phases:
#   enroll : only in setup mode. Makes PK, KEK, db from the U2F/HSM PIV slot 9a
#            key (signing only, SIGN.md steps 1-3), writes PK, KEK, db through the
#            StMM variable store with efi-updatevar, then verifies them.
#            Afterwards PK_null.auth / null.esl are purged from KEYDIR and every ESP
#            candidate (OMN-208), the owner .auth timestamp is recorded, and
#            verify-sb-lockdown.sh checks ownership. On a vendor x86_64 Setup Mode
#            boot, enforcement and replay checks may have to wait for the next boot.
#            Works from the CI-staged card (SetupMode=0 -> PK_null.auth -> 1 -> owner -> 0)
#            and from owner-setup-mode media (SetupMode=1 already, no PK_null.auth; OMN-213).
#   resign : signs the systemd-boot loader and every UKI on the ESP with the db
#            key (slot 9a), and verifies each signature against db.crt (or against
#            db-backup.crt when the inserted key is the OMN-210 backup). This includes the
#            systemd-boot drivers in EFI/systemd/drivers (yubios-ima-mokvar-<arch>.efi, which
#            hands the IMA CA to the kernel), populated from /usr/lib/systemd/boot/efi/drivers.
#   all    : enroll, then resign. Never reboots. Reboot only after resign passes,
#            because the next boot enforces Secure Boot.
#
# PIV slot 9a (OMN-210): enroll classifies slot 9a (yubiOS_slot9a_state) on a
# physical key. A missing or malformed slot (no-key, no-cert, bad-cert, mismatch,
# wrong-alg) is regenerated with an on-card self-signed certificate, only in
# SetupMode=1 before the enrolled mark exists, with a [Y/n] prompt on a TTY.
# --overwrite-9a regenerates an ok slot too; --no-overwrite-9a refuses instead;
# --yes skips the prompt. Every minted PK/KEK/db certificate must pass
# openssl verify -check_ss_sig and carry the slot public key BEFORE efi-updatevar.
# resign never touches slot 9a.
#
# Requires: ykman, libykcs11 (YUBIOS_PKCS11_LIB), efitools (cert-to-efi-sig-list,
# sign-efi-sig-list, efi-updatevar, efi-readvar), pkcs11-provider, openssl,
# systemd-sbsign, sbverify (sbsigntools). Keys are RSA-2048 (UEFI needs RSA).
# Owner keys only. No CI keys. Slot 9a (2026-10-11).

set -euo pipefail
# Paths default to production; YUBIOS_* overrides exist so tests/unit/test-enroll-sb.bats
# can run unprivileged without a U2F/HSM or a mounted efivarfs.
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"
export PATH="$PATH:/usr/lib/systemd:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

PHASE=""
OVERWRITE_9A=auto   # auto | force (--overwrite-9a) | never (--no-overwrite-9a)
ASSUME_YES=0
for _arg in "$@"; do
  case "$_arg" in
    --overwrite-9a) OVERWRITE_9A=force ;;
    --no-overwrite-9a) OVERWRITE_9A=never ;;
    --yes|-y) ASSUME_YES=1 ;;
    *) [ -z "$PHASE" ] && PHASE="$_arg" ;;
  esac
done
unset _arg
PHASE="${PHASE:-all}"
ESP="${YUBIOS_ESP:-/efi}"
for _esp_cand in "$ESP" /boot/efi /boot; do
  if [ -d "$_esp_cand/EFI" ]; then ESP="$_esp_cand"; break; fi
done
KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
if [ -n "${YUBIOS_SYSTEM_SB_KEYDIR:-}" ]; then
  SYSTEM_KEYDIR="$YUBIOS_SYSTEM_SB_KEYDIR"
elif [ -n "${YUBIOS_SB_KEYDIR:-}" ]; then
  SYSTEM_KEYDIR="$YUBIOS_SB_KEYDIR"
else
  SYSTEM_KEYDIR="/usr/lib/yubiOS/secureboot"
fi
ENROLLED_MARK="${YUBIOS_SB_ENROLLED_MARK:-/var/lib/yubiOS/.sb-enrolled}"
BOOT_MARK="${YUBIOS_RUN_DIR:-/run/yubiOS}/sb-enrolled-this-boot"
SB_KEY_URI="pkcs11:id=%01;type=private"
OWNER_GUID="${YUBIOS_OWNER_GUID:-1404b45e-798b-4249-b5cd-b7f961b44894}"
CN_PREFIX="${YUBIOS_CN_PREFIX:-YUBIOS}"
DAYS=1826
EFIVARS="${YUBIOS_EFIVARS:-/sys/firmware/efi/efivars}"
GUID_GLOBAL=8be4df61-93ca-11d2-aa0d-00e098032b8c
# OMN-210: libykcs11 for the OpenSSL pkcs11-provider; a caller-set YUBIOS_PKCS11_LIB
# or PKCS11_PROVIDER_MODULE (CI SoftHSM) is kept as it is.
yubiOS_pkcs11_env "" || { echo "libykcs11 not found; set YUBIOS_PKCS11_LIB" >&2; exit 1; }
T="$(date -u -d '+1 day' '+%Y-%m-%d %H:%M:%S' 2>/dev/null || date -u '+%Y-%m-%d %H:%M:%S')"

for tool in ykman openssl cert-to-efi-sig-list sign-efi-sig-list efi-updatevar efi-readvar systemd-sbsign sbverify; do
  command -v "$tool" >/dev/null || { yubiOS_log "missing tool: $tool"; exit 1; }
done

ensure_efivars_rw() {
  if [ "$EFIVARS" = "/sys/firmware/efi/efivars" ]; then
    modprobe tee 2>/dev/null || true
    modprobe optee 2>/dev/null || true
    modprobe tee_stmm_efi 2>/dev/null || true
    modprobe efivarfs 2>/dev/null || true
    if [ -d "$EFIVARS" ]; then
      if mountpoint -q "$EFIVARS" 2>/dev/null; then
        mount -o remount,rw "$EFIVARS" 2>/dev/null || {
          umount "$EFIVARS" 2>/dev/null || true
          mount -t efivarfs -o rw efivarfs "$EFIVARS" 2>/dev/null || true
        }
      else
        mount -t efivarfs -o rw efivarfs "$EFIVARS" 2>/dev/null || true
      fi
      chattr -i "$EFIVARS"/PK-* "$EFIVARS"/KEK-* "$EFIVARS"/db-* 2>/dev/null || true
    fi
  fi
}

setup_mode() {
  # SetupMode is 1 while no PK is enrolled. The data byte follows a 4-byte attribute header.
  ensure_efivars_rw
  local f="$EFIVARS/SetupMode-$GUID_GLOBAL"
  [ -r "$f" ] || { yubiOS_log "SetupMode not readable; is efivarfs mounted?" >&2; return 2; }
  od -An -t u1 -j4 -N1 "$f" | tr -d ' '
}

require_slot_9a() {
  mkdir -p "$KEYDIR"
  ykman piv keys export 9a "$KEYDIR/slot9a-pub.pem" >/dev/null 2>&1 || {
    yubiOS_log "No key in PIV slot 9a. Mint it first: ykman piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a <pub.pem>"
    exit 1
  }
  openssl pkey -pubin -in "$KEYDIR/slot9a-pub.pem" -noout -text | grep -q '(2048 bit)' || {
    yubiOS_log "Slot 9a key is not RSA-2048. UEFI needs RSA."
    exit 1
  }
}

# ── OMN-210: slot 9a state machine (phase_enroll only) ─────────────────────
# Overwrite is allowed only here: SetupMode=1, no ENROLLED_MARK, nothing written
# to firmware yet. phase_resign keeps the read-only require_slot_9a.
SLOT9A_STATE=""
SLOT9A_DECISION=""
SLOT9A_EVIDENCE=""

# Provisioning needs a physical PIV device that ykman names (exactly one serial)
# and never runs against a SoftHSM token (VM CI has no PIV applet to overwrite).
slot9a_physical() {
  yubiOS_pkcs11_is_softhsm && return 1
  [ "$(yubiOS_yk_serials | grep -c . || true)" -eq 1 ]
}

# Interactive prompt (default Yes); --yes or a non-interactive run proceeds.
confirm_overwrite_9a() {
  local a=""
  [ "$ASSUME_YES" = 1 ] && return 0
  [ -t 0 ] || return 0
  printf '[yubiOS] PIV slot 9a is %s. Generate a new RSA-2048 key and certificate in slot 9a (PIN + touch)? [Y/n]: ' "$1"
  read -r a || a=""
  case "$a" in [Nn]*) return 1 ;; esac
  return 0
}

provision_primary_9a() {  # $1 reason (slot state)
  local s
  if [ -f "$ENROLLED_MARK" ]; then
    yubiOS_log "Already enrolled ($ENROLLED_MARK). Slot 9a is never overwritten after enrollment."
    exit 1
  fi
  if ! confirm_overwrite_9a "$1"; then
    yubiOS_log "Slot 9a left as it is ($1). Fix it, then rerun: sudo yubiOS-enroll-sb enroll"
    exit 1
  fi
  s="$(yubiOS_yk_serials | head -n1)"
  yubiOS_milestone "SLOT9A_OVERWRITE serial=${s:-default} reason=$1"
  mkdir -p "$KEYDIR"
  if ! yubiOS_slot9a_provision "" "${CN_PREFIX} db" "$KEYDIR/slot9a-cert.pem" ALWAYS ALWAYS; then
    yubiOS_log "Slot 9a provisioning failed; no firmware variable was written."
    exit 1
  fi
  SLOT9A_STATE=ok
}

prepare_slot_9a_enroll() {
  SLOT9A_STATE=""
  SLOT9A_DECISION=""
  if slot9a_physical; then
    SLOT9A_EVIDENCE="$(mktemp -d)"
    SLOT9A_STATE="$(yubiOS_slot9a_state "" "$SLOT9A_EVIDENCE")"
    SLOT9A_DECISION="$(yubiOS_slot9a_decide "$SLOT9A_STATE" "$OVERWRITE_9A")"
    yubiOS_log "PIV slot 9a state: $SLOT9A_STATE (decision: $SLOT9A_DECISION)"
    case "$SLOT9A_DECISION" in
      overwrite) provision_primary_9a "$SLOT9A_STATE"; rm -rf "$SLOT9A_EVIDENCE"; SLOT9A_EVIDENCE="" ;;
      refuse)
        yubiOS_log "PIV slot 9a is $SLOT9A_STATE and --no-overwrite-9a was given. Refusing to enroll."
        exit 1 ;;
    esac
  fi
  require_slot_9a
}

# The public key every minted owner certificate must carry: the true key from
# metadata/attestation when known, else the slot export.
slot9a_want_pub() {
  if [ -n "$SLOT9A_EVIDENCE" ] && [ -s "$SLOT9A_EVIDENCE/true.pem" ]; then
    printf '%s\n' "$SLOT9A_EVIDENCE/true.pem"
  else
    printf '%s\n' "$KEYDIR/slot9a-pub.pem"
  fi
}

# Every owner certificate verifies with its own key (-check_ss_sig) and carries the
# slot 9a public key, BEFORE any efi-updatevar: a stale slot certificate can then
# never put a PK into firmware that the slot key does not match (User Mode lockout).
gate_owner_certs() {
  local c want
  want="$(slot9a_want_pub)"
  for c in PK.crt KEK.crt db.crt; do
    if ! yubiOS_cert_gate "$KEYDIR/$c" "$want"; then
      yubiOS_milestone "SB_CERT_GATE_FAIL cert=$c check=check_ss_sig+pubkey"
      return 1
    fi
  done
  return 0
}

# PK, KEK, db certificates and signed .auth payloads from slot 9a (cwd = KEYDIR).
mint_owner_keys() {
  yubiOS_log "PK: self-signed certificate on slot 9a (PIN and touch)"
  openssl req -x509 -sha256 -provider pkcs11 -provider default -key "$SB_KEY_URI" \
    -subj "/CN=${CN_PREFIX} PK/" -out PK.crt -nodes -days "$DAYS" || return 1
  cert-to-efi-sig-list -g "$OWNER_GUID" PK.crt PK.esl || return 1
  sign-efi-sig-list -c PK.crt -t "$T" -o PK PK.esl PK.forsig || return 1
  openssl smime -sign -binary -provider pkcs11 -provider default -in PK.forsig -out PK.signed \
    -signer PK.crt -inkey "$SB_KEY_URI" -outform DER -md sha256 || return 1
  sign-efi-sig-list -i PK.signed -t "$T" PK PK.esl PK.auth || return 1

  yubiOS_log "KEK: certificate signed by PK (PIN and touch)"
  openssl req -x509 -sha256 -provider pkcs11 -provider default -key "$SB_KEY_URI" \
    -subj "/CN=${CN_PREFIX} KEK/" -out KEK.crt -nodes -days "$DAYS" || return 1
  cert-to-efi-sig-list -g "$OWNER_GUID" KEK.crt KEK.esl || return 1
  sign-efi-sig-list -c PK.crt -t "$T" -o KEK KEK.esl KEK.forsig || return 1
  openssl smime -sign -binary -provider pkcs11 -provider default -in KEK.forsig -out KEK.signed \
    -signer PK.crt -inkey "$SB_KEY_URI" -outform DER -md sha256 || return 1
  sign-efi-sig-list -i KEK.signed -t "$T" KEK KEK.esl KEK.auth || return 1

  yubiOS_log "db: certificate signed by KEK (PIN and touch)"
  openssl req -x509 -sha256 -provider pkcs11 -provider default -key "$SB_KEY_URI" \
    -subj "/CN=${CN_PREFIX} db/" -out db.crt -nodes -days "$DAYS" || return 1
  cert-to-efi-sig-list -g "$OWNER_GUID" db.crt db.esl || return 1
  sign-efi-sig-list -c KEK.crt -t "$T" -o db db.esl db.forsig || return 1
  openssl smime -sign -binary -provider pkcs11 -provider default -in db.forsig -out db.signed \
    -signer KEK.crt -inkey "$SB_KEY_URI" -outform DER -md sha256 || return 1
  sign-efi-sig-list -i db.signed -t "$T" db db.esl db.auth || return 1
}

# After the owner write: a physical slot 9a without a valid certificate gets
# db.crt, so libykcs11 (fw < 5.3) and later uki-sync / enroll-backup runs see it.
import_db_crt_into_9a() {
  local c cst
  local -a m=()
  slot9a_physical || return 0
  c="$(mktemp)"
  cst="$(_yubiOS_slot9a_cert_fetch "" "$c")"
  if [ "$cst" = missing ] || { [ "$cst" = present ] && ! yubiOS_cert_selfsig_ok "$c"; }; then
    [ -n "${YUBIOS_PIV_MGM_KEY:-}" ] && m=(-m "$YUBIOS_PIV_MGM_KEY")
    yubiOS_log "Writing db.crt into PIV slot 9a (management key) so every firmware finds the key"
    ykman piv certificates import ${m[@]+"${m[@]}"} 9a "$KEYDIR/db.crt" \
      || yubiOS_log "Could not write db.crt into slot 9a (not fatal; the keys are enrolled)."
  fi
  rm -f "$c"
  return 0
}

# KEYDIR holds only public material (PK/KEK/db certs, ESLs, signed .auth); the private
# key stays in PIV slot 9a. Keep it world-readable so the unprivileged GNOME System
# Trust probe can see secureboot/db.crt; anything private-looking stays 0600.
fix_keydir_perms() {
  local f
  chmod 0755 "$KEYDIR"
  for f in "$KEYDIR"/*.crt "$KEYDIR"/*.cer "$KEYDIR"/*.esl "$KEYDIR"/*.auth; do
    [ -f "$f" ] && chmod 0644 "$f"
  done
  for f in "$KEYDIR"/*.key; do
    [ -f "$f" ] && chmod 0600 "$f"
  done
  return 0
}

mark_enrolled() {
  mkdir -p "$(dirname "$ENROLLED_MARK")"
  touch "$ENROLLED_MARK"
  chmod 0644 "$ENROLLED_MARK"
  # Second, KEYDIR-local marker for yubiOS-verify-sb-lockdown.service.
  if : > "$KEYDIR/.enrolled" 2>/dev/null; then chmod 0644 "$KEYDIR/.enrolled" 2>/dev/null || true; fi
}

# OMN-208: remember the owner auth timestamp so every later authenticated write
# (backup db/KEK, OMN-210) can use a strictly newer one (User Mode rejects <=).
record_auth_time() {
  local epoch
  epoch="$(date -u -d "$T" +%s 2>/dev/null || date -u +%s)"
  printf 'T_EPOCH=%s\nT=%s\n' "$epoch" "$T" > "$KEYDIR/.sb-auth-time"
  chmod 0644 "$KEYDIR/.sb-auth-time"
}

# Every directory that may hold the Boot-1 key-clear payload. With YUBIOS_ESP set
# only that ESP is touched; otherwise $ESP plus /efi, /boot, /boot/efi.
pk_null_dirs() {
  local c
  printf '%s\n' "$KEYDIR"
  if [ -n "${YUBIOS_ESP:-}" ]; then
    printf '%s\n' "$ESP/EFI/yubiOS/secureboot" "$ESP/EFI/yubiOS/keys"
    return 0
  fi
  for c in "$ESP" /efi /boot /boot/efi; do
    [ -d "$c/EFI/yubiOS" ] && printf '%s\n' "$c/EFI/yubiOS/secureboot" "$c/EFI/yubiOS/keys"
  done
  return 0
}

# OMN-208: remove PK_null.auth / null.esl (and the owner-null intermediates) so the
# CI-signed key-clear payload can never be replayed from writable storage. U-Boot
# reloads ESP secureboot/*.auth on every cold boot, so the ESP copies matter most.
purge_pk_null() {
  local -a dirs=()
  local d f removed=0
  mapfile -t dirs < <(pk_null_dirs | awk '!seen[$0]++')
  for d in "${dirs[@]}"; do
    [ -d "$d" ] || continue
    for f in PK_null.auth null.esl PK_null.forsig PK_null.signed PK_owner_null.auth PK_owner_null.forsig PK_owner_null.signed; do
      if [ -e "$d/$f" ]; then
        rm -f "$d/$f" && removed=$((removed + 1))
      fi
    done
    sync -f "$d" 2>/dev/null || sync
  done
  for d in "${dirs[@]}"; do
    for f in PK_null.auth null.esl; do
      if [ -e "$d/$f" ]; then
        yubiOS_log "PK_null purge failed: $d/$f is still present"
        return 1
      fi
    done
  done
  yubiOS_milestone "PK_NULL_PURGED removed=$removed dirs=${#dirs[@]}"
}

# Run verify-sb-lockdown.sh next to this script when the image path is absent
# (repo checkout, unit tests).
verify_sb_sh() {
  local c="${YUBIOS_VERIFY_SB_SH:-/usr/lib/yubiOS/verify-sb-lockdown.sh}"
  if [ ! -x "$c" ]; then
    c="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/verify-sb-lockdown.sh"
  fi
  printf '%s\n' "$c"
}

verify_owner_keys() {
  local ctx="$1" vsb vflags=()
  vsb="$(verify_sb_sh)"
  [ "${YUBIOS_SB_REPLAY_TEST:-1}" = 1 ] || vflags+=(--no-replay)
  if ! YUBIOS_EFIVARS="$EFIVARS" YUBIOS_SB_KEYDIR="$KEYDIR" YUBIOS_SYSTEM_SB_KEYDIR="$SYSTEM_KEYDIR" \
      "$vsb" --context "$ctx" "${vflags[@]}"; then
    yubiOS_log "Secure Boot lockdown self-test FAILED (see SB_LOCKDOWN_FAIL above). Do not reboot."
    exit 1
  fi
}

# OMN-210: pick the db cert/URI that matches the inserted YubiKey (primary db.crt or
# backup db-backup.crt). Fresh slot 9a export every run; sets SIGN_CERT, SIGN_URI.
select_resign_signer() {
  local sel
  SIGN_CERT="$KEYDIR/db.crt"
  SIGN_URI="$SB_KEY_URI"
  if sel="$(yubiOS_select_db_signer "$KEYDIR")"; then
    SIGN_CERT="$(printf '%s\n' "$sel" | cut -f1)"
    SIGN_URI="$(printf '%s\n' "$sel" | cut -f2)"
    yubiOS_log "Inserted YubiKey slot 9a matches $(basename "$SIGN_CERT")"
  elif [ -f "$KEYDIR/db-backup.crt" ]; then
    yubiOS_log "Inserted YubiKey slot 9a matches neither db.crt nor db-backup.crt. Insert the primary or the enrolled backup key."
    exit 1
  elif yubiOS_slot9a_mismatch "$KEYDIR/db.crt"; then
    yubiOS_log "Inserted YubiKey slot 9a does not match db.crt (no backup enrolled). Insert the primary key."
    exit 1
  fi
}

# sbverify against the selected signer. The primary db.crt keeps its literal form
# for the contract tests.
verify_signed() {
  local cert="$1" img="$2"
  if [ "$cert" = "$KEYDIR/db.crt" ]; then
    sbverify --cert "$KEYDIR/db.crt" "$img" >/dev/null
  else
    sbverify --cert "$cert" "$img" >/dev/null
  fi
}

phase_enroll() {
  local sm vendor_setup=0 ctx=enroll
  [ -x "$(verify_sb_sh)" ] || { yubiOS_log "Missing owner key verifier. Refusing to write keys."; exit 1; }
  sm="$(setup_mode)" || exit 1
  # Capture the entry state before any PK clear. The CI key-swap path still
  # requires an immediate transition back to User Mode, including on x86.
  if [ "$sm" = 1 ] && [ "$(uname -m)" = x86_64 ] &&
     [ "$(yubiOS_efivar_u8 "$EFIVARS/SecureBoot-$GUID_GLOBAL")" = 0 ]; then
    vendor_setup=1
  fi
  if [ "$sm" != "1" ] && [ ! -f "$ENROLLED_MARK" ]; then
    local pk_null=""
    local cand
    for cand in \
      "$ESP/EFI/yubiOS/keys/PK_null.auth" \
      "$ESP/EFI/yubiOS/secureboot/PK_null.auth" \
      "$KEYDIR/PK_null.auth" \
      "$SYSTEM_KEYDIR/PK_null.auth"; do
      if [ -f "$cand" ]; then
        pk_null="$cand"
        break
      fi
    done
    if [ -n "$pk_null" ]; then
      yubiOS_log "SetupMode=$sm: applying initial $pk_null to clear PK and enter SetupMode=1"
      ensure_efivars_rw
      if efi-updatevar -f "$pk_null" PK; then
        sm="$(setup_mode)" || exit 1
      fi
    fi
    if [ "$sm" != "1" ] && [ -f "$KEYDIR/PK.crt" ]; then
      yubiOS_log "SetupMode=$sm: signing blank ESL with $KEYDIR/PK.crt (slot 9a) to clear partial PK and enter SetupMode=1"
      : > "$KEYDIR/null.esl"
      sign-efi-sig-list -c "$KEYDIR/PK.crt" -t "$T" -o PK "$KEYDIR/null.esl" "$KEYDIR/PK_owner_null.forsig"
      if openssl smime -sign -binary -provider pkcs11 -provider default \
        -in "$KEYDIR/PK_owner_null.forsig" -out "$KEYDIR/PK_owner_null.signed" \
        -signer "$KEYDIR/PK.crt" -inkey "$SB_KEY_URI" -outform DER -md sha256; then
        sign-efi-sig-list -i "$KEYDIR/PK_owner_null.signed" -t "$T" PK "$KEYDIR/null.esl" "$KEYDIR/PK_owner_null.auth"
        ensure_efivars_rw
        if efi-updatevar -f "$KEYDIR/PK_owner_null.auth" PK; then
          sm="$(setup_mode)" || exit 1
          T="$(date -u -d '+1 day +1 minute' '+%Y-%m-%d %H:%M:%S' 2>/dev/null || date -u '+%Y-%m-%d %H:%M:%S')"
        fi
      fi
      rm -f "$KEYDIR/PK_owner_null.forsig" "$KEYDIR/PK_owner_null.signed" "$KEYDIR/PK_owner_null.auth" 2>/dev/null || true
    fi
  fi
  if [ "$sm" != "1" ]; then
    yubiOS_log "Not in setup mode (SetupMode=$sm). Refusing to write keys."
    exit 1
  fi
  if [ -f "$ENROLLED_MARK" ]; then
    yubiOS_log "Already enrolled ($ENROLLED_MARK). Refusing to write again."
    exit 1
  fi
  # SetupMode=1 and no ENROLLED_MARK here: the only place slot 9a may be overwritten.
  prepare_slot_9a_enroll
  chmod 0755 "$KEYDIR"
  cd "$KEYDIR"

  if ! mint_owner_keys || ! gate_owner_certs; then
    if [ "$SLOT9A_DECISION" = probe ] && [ "$OVERWRITE_9A" != never ] && slot9a_physical; then
      yubiOS_log "Slot 9a ($SLOT9A_STATE) did not mint certificates that verify with its key; regenerating it (nothing written to firmware yet)."
      provision_primary_9a "$SLOT9A_STATE"
      rm -rf "$SLOT9A_EVIDENCE"; SLOT9A_EVIDENCE=""
      require_slot_9a
      cd "$KEYDIR"
      if ! mint_owner_keys || ! gate_owner_certs; then
        yubiOS_log "Owner certificates still fail the slot 9a check_ss_sig/public-key gate. Refusing to write PK, KEK, db."
        exit 1
      fi
    else
      yubiOS_log "An owner certificate failed the slot 9a check_ss_sig/public-key gate (stale or mismatched slot 9a certificate?). Refusing to write PK, KEK, db."
      exit 1
    fi
  fi
  [ -z "$SLOT9A_EVIDENCE" ] || rm -rf "$SLOT9A_EVIDENCE"

  yubiOS_log "Writing db, KEK, PK to firmware (PK last to lock User Mode)"
  ensure_efivars_rw
  efi-updatevar -f db.auth db
  ensure_efivars_rw
  efi-updatevar -f KEK.auth KEK
  ensure_efivars_rw
  efi-updatevar -f PK.auth PK

  yubiOS_log "Verifying enrolled variables"
  for v in PK KEK db; do efi-readvar -v "$v"; done
  sm="$(setup_mode)" || exit 1
  case "$sm:$vendor_setup" in
    0:*) ;;
    1:1)
      # Some PCs still report Setup Mode after accepting the owner PK. Check
      # its payload (skip the efivarfs attributes) before syncing the ESP.
      if [ ! -s PK.esl ] || ! cmp -s "$EFIVARS/PK-$GUID_GLOBAL" PK.esl 4 0; then
        yubiOS_log "SetupMode=1 and firmware PK missing or different from the owner PK. Do not reboot."
        exit 1
      fi
      ctx=enroll-pending
      yubiOS_log "SetupMode=1 after owner PK write on x86_64. Secure Boot must be verified after reboot."
      ;;
    1:*) yubiOS_log "SetupMode still 1 after PK write"; exit 1 ;;
    *) yubiOS_log "Invalid SetupMode after PK write"; exit 1 ;;
  esac
  openssl x509 -in db.crt -outform DER -out "$KEYDIR/yubiOS-db.cer"
  import_db_crt_into_9a
  if [ -d "$ESP/EFI" ]; then
    mkdir -p "$ESP/EFI/yubiOS/secureboot" "$ESP/EFI/yubiOS/keys" 2>/dev/null || true
    cp -f PK.auth KEK.auth db.auth PK.crt KEK.crt db.crt PK.esl KEK.esl db.esl "$KEYDIR/yubiOS-db.cer" "$ESP/EFI/yubiOS/secureboot/" 2>/dev/null || true
    cp -f PK.auth KEK.auth db.auth PK.crt KEK.crt db.crt PK.esl KEK.esl db.esl "$KEYDIR/yubiOS-db.cer" "$ESP/EFI/yubiOS/keys/" 2>/dev/null || true
    sync -f "$ESP/EFI/yubiOS/secureboot" 2>/dev/null || sync
    # Volatile StMM: U-Boot re-applies ESP secureboot/*.auth on every cold boot.
    if ! cmp -s PK.auth "$ESP/EFI/yubiOS/secureboot/PK.auth"; then
      yubiOS_log "ESP PK.auth copy does not match $KEYDIR/PK.auth (the next cold boot reloads it). Do not reboot."
      exit 1
    fi
  fi
  purge_pk_null || exit 1
  fix_keydir_perms
  record_auth_time
  # In Setup Mode require full owner readback before recording enrollment.
  # In User Mode keep the write-once guard even if a replay test later fails.
  if [ "$ctx" = enroll-pending ]; then verify_owner_keys "$ctx"; fi
  mark_enrolled
  mkdir -p "$(dirname "$BOOT_MARK")"
  printf '%s\n' "$ctx" > "$BOOT_MARK"
  yubiOS_milestone "SB_OWNER_ENROLLED setupmode=$sm T=$(printf '%s' "$T" | tr ' ' 'T')"
  if [ "$ctx" = enroll ]; then verify_owner_keys "$ctx"; fi
  yubiOS_log "Keys enrolled. Next: resign the loader and UKIs before any reboot."
}

# systemd-boot drivers (\EFI\systemd\drivers\*{x64,aa64}.efi) shipped by the image: the
# yubios-ima-mokvar driver installs LINUX_EFI_MOK_VARIABLE_TABLE so the IMA CA reaches .machine.
# Make sure the ESP carries them before resigning, so they are signed with the owner db key too.
sync_sdboot_drivers_to_esp() {
  local src_dir="${YUBIOS_SDBOOT_DRIVERS_DIR:-/usr/lib/systemd/boot/efi/drivers}" f
  [ -d "$src_dir" ] || return 0
  mkdir -p "$ESP/EFI/systemd/drivers"
  for f in "$src_dir"/*.efi; do
    [ -f "$f" ] || continue
    [ -f "$ESP/EFI/systemd/drivers/$(basename "$f")" ] || cp -f "$f" "$ESP/EFI/systemd/drivers/"
  done
}

# Sign drivers from the image's unsigned CA-patched copy when available, so the ESP driver carries
# only the owner signature (not the CI signature plus the owner one).
resign_source() {
  local f="$1" ima_dir="${YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima}"
  case "$f" in
    "$ESP"/EFI/systemd/drivers/*)
      if [ -f "$ima_dir/$(basename "$f").patched" ]; then printf '%s\n' "$ima_dir/$(basename "$f").patched"; return; fi ;;
  esac
  printf '%s\n' "$f"
}

phase_resign() {
  require_slot_9a
  [ -f "$KEYDIR/db.crt" ] || { yubiOS_log "db.crt missing. Run the enroll phase first."; exit 1; }
  local SIGN_CERT SIGN_URI
  select_resign_signer
  sync_sdboot_drivers_to_esp
  local -a images=()
  local f
  for f in "$ESP"/EFI/systemd/systemd-bootaa64.efi "$ESP"/EFI/systemd/systemd-bootx64.efi "$ESP"/EFI/BOOT/BOOTAA64.EFI "$ESP"/EFI/BOOT/BOOTX64.EFI "$ESP"/EFI/Linux/*.efi "$ESP"/EFI/Linux/bootc/*.efi "$ESP"/EFI/systemd/drivers/*.efi; do
    [ -f "$f" ] && images+=("$f")
  done
  [ "${#images[@]}" -gt 0 ] || { yubiOS_log "No loader or UKI found under $ESP"; exit 1; }
  for f in "${images[@]}"; do
    yubiOS_log "Signing with the db key (touch): $f"
    local tmp src
    src="$(resign_source "$f")"
    tmp="$(mktemp "$KEYDIR/signed-XXXXXX.efi")"
    systemd-sbsign sign \
      --private-key "$SIGN_URI" \
      --private-key-source "provider:pkcs11" \
      --certificate "$SIGN_CERT" \
      --certificate-source file \
      --output "$tmp" \
      "$src"
    if ! verify_signed "$SIGN_CERT" "$tmp"; then
      rm -f "$tmp"
      yubiOS_log "Signature did not verify against $(basename "$SIGN_CERT"): $f. Original left in place."
      exit 1
    fi
    mv -f "$tmp" "$f"
  done
  local uki_sync="${YUBIOS_UKI_SYNC_SH:-/usr/lib/yubiOS/uki/uki-sync-and-sign.sh}"
  if [ -x "$uki_sync" ]; then
    YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" YUBIOS_SB_ENROLLED_MARK="$ENROLLED_MARK"       "$uki_sync" --reason "enroll-sb-resign" --from-signed-esp --esp "$ESP" --keydir "$KEYDIR" || true
  fi
  if grep -qx enroll-pending "$BOOT_MARK" 2>/dev/null; then
    printf '%s\n' enroll-pending-signed > "$BOOT_MARK"
  fi
  yubiOS_milestone "SB_RESIGN_OK images=${#images[@]} signer=$(basename "$SIGN_CERT" .crt)"
  yubiOS_log "Resigned ${#images[@]} image(s) with the db key. Reboot is now safe."
}

phase_prebuilt() {
  local sm
  sm="$(setup_mode)" || exit 1
  if [ "$sm" != "1" ]; then
    yubiOS_log "Not in setup mode (SetupMode=$sm). Refusing to write keys."
    exit 1
  fi
  local src_dir=""
  for cand in "$ESP/EFI/yubiOS/secureboot" "$ESP/EFI/yubiOS/keys" "/usr/lib/yubiOS/secureboot" "$KEYDIR"; do
    if [ -f "$cand/PK.auth" ] && [ -f "$cand/KEK.auth" ] && [ -f "$cand/db.auth" ]; then
      src_dir="$cand"
      break
    fi
  done
  [ -n "$src_dir" ] || { yubiOS_log "No prebuilt PK.auth/KEK.auth/db.auth found under $ESP/EFI/yubiOS/{secureboot,keys} or /usr/lib/yubiOS/secureboot"; exit 1; }
  install -d -m 0755 "$KEYDIR"
  chmod 0755 "$KEYDIR"
  if [ "$src_dir" != "$KEYDIR" ]; then
    cp -f "$src_dir"/* "$KEYDIR/" 2>/dev/null || true
  fi
  yubiOS_log "Writing prebuilt db, KEK, PK from $src_dir through the StMM store"
  ensure_efivars_rw
  efi-updatevar -f "$src_dir/db.auth" db
  ensure_efivars_rw
  efi-updatevar -f "$src_dir/KEK.auth" KEK
  ensure_efivars_rw
  efi-updatevar -f "$src_dir/PK.auth" PK
  for v in PK KEK db; do efi-readvar -v "$v"; done
  [ "$(setup_mode)" = "0" ] || { yubiOS_log "SetupMode still 1 after PK write"; exit 1; }
  fix_keydir_perms
  mark_enrolled
  yubiOS_log "Prebuilt Secure Boot keys enrolled (SetupMode=0)."
}

case "$PHASE" in
  enroll)   phase_enroll ;;
  resign)   phase_resign ;;
  prebuilt) phase_prebuilt ;;
  all)
    if [ -f "$ENROLLED_MARK" ] && grep -qx enroll-pending "$BOOT_MARK" 2>/dev/null; then
      # A failed touch or signature verification can be retried in the wizard.
      # Recheck ownership without regenerating slot 9a or rewriting firmware.
      verify_owner_keys enroll-pending
    else
      phase_enroll
    fi
    phase_resign ;;
  *)        echo "usage: enroll-sb.sh [enroll|resign|all] (or prebuilt) [--overwrite-9a|--no-overwrite-9a] [--yes]"; exit 2 ;;
esac

echo "Done. Do not reboot until resign reports success. Verify Secure Boot on the next boot."
