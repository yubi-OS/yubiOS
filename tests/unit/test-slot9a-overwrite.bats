#!/usr/bin/env bats
# Unit tests for OMN-210 PIV slot 9a enrollment and the missing/malformed overwrite:
#   usr/lib/yubiOS/lib.sh                    yubiOS_pkcs11_env, yubiOS_slot9a_state,
#                                            yubiOS_slot9a_decide, yubiOS_slot9a_provision
#   usr/lib/yubiOS/enroll-backup.sh          slot 9a state machine, hard guards,
#                                            non-fatal step_sb, backup-key-state
#   usr/lib/yubiOS/enroll-sb.sh              -check_ss_sig gate before efi-updatevar,
#                                            overwrite only in phase_enroll / SetupMode=1
#   usr/lib/yubiOS/verify-backup.sh          read-only slot9a=<state>
#   scripts/lib/stage-firmware-pkcs11-keys.sh  regenerate vs BURN_OTP_FUSES refusal
# Hermetic: ykman is a PIV simulator (per-serial firmware, key, origin, certificate;
# GET METADATA from 5.3, attestation of generated keys, a certificate-only view of
# the slot on firmware < 5.3). openssl is the real one, except `-provider pkcs11`
# calls, which model libykcs11: they fail unless PKCS11_PROVIDER_MODULE is libykcs11
# (fvf52 p11-kit-proxy), fail on firmware < 5.3 without a slot certificate, and
# embed the CERTIFICATE public key on firmware < 5.3 (stale-certificate hazard).
# No root, no YubiKey, no shell bridges.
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
  LIB="$YUBIOS_LIB_SH"
  BACKUP_SH="$(resolve usr/lib/yubiOS/enroll-backup.sh)"
  SB_SH="$(resolve usr/lib/yubiOS/enroll-sb.sh)"
  VBK="$(resolve usr/lib/yubiOS/verify-backup.sh)"
  STAGE_SH="$(resolve scripts/lib/stage-firmware-pkcs11-keys.sh)"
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
  export YUBIOS_RUN_DIR="$W/run"
  export YUBIOS_PROC_CMDLINE="$W/cmdline"
  export YUBIOS_BACKUP_WAIT_SECS=1
  export YUBIOS_SB_REPLAY_TEST=0
  export YUBIOS_SDBOOT_DRIVERS_DIR="$W/sdboot-drivers"
  export YUBIOS_IMA_DIR="$W/ima"
  # A libykcs11 that exists, and no system search outside the test dir.
  export YUBIOS_PKCS11_LIB="$W/lib/libykcs11.so"
  export YUBIOS_PKCS11_SEARCH="$W/none/libykcs11.so"
  unset PKCS11_PROVIDER_MODULE PKCS11_MODULE_PATH _YUBIOS_PKCS11_LIB_CALLER
  export STUB_LOG="$W/calls.log"
  mkdir -p "$W/bin" "$W/lib" "$W/state" "$W/keys" "$W/usr-sb" "$W/efivars" "$W/yk" "$W/etc" "$W/run" \
    "$W/esp/EFI/yubiOS/secureboot" "$W/esp/EFI/yubiOS/keys"
  : > "$STUB_LOG"
  : > "$YUBIOS_PROC_CMDLINE"
  : > "$W/yk/serials"
  touch "$YUBIOS_PKCS11_LIB"
  printf '[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=x\n' > "$W/openssl.cnf"
  write_ykman_sim
  write_openssl_sim
  export PATH="$W/bin:$PATH"
}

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

# ── PIV simulator ───────────────────────────────────────────────────────────
# $W/yk/serials lists inserted keys; $W/yk/<serial>/{fw,key.pem,alg,origin,cert.pem,certkey.pem}.
write_ykman_sim() {
  cat > "$W/bin/ykman" <<'EOF'
#!/bin/bash
echo "ykman $*" >> "$STUB_LOG"
R="$REAL_OPENSSL"; Y="$W/yk"
if [ "$1" = list ]; then
  if [ "${2:-}" = --serials ]; then cat "$Y/serials"; exit 0; fi
  while read -r s; do [ -n "$s" ] && echo "YubiKey 5 NFC ($(cat "$Y/$s/fw")) [OTP+FIDO+CCID] Serial: $s"; done < "$Y/serials"
  exit 0
fi
dev=""; if [ "$1" = --device ]; then dev="$2"; shift 2; fi
if [ -z "$dev" ]; then
  [ "$(grep -c . "$Y/serials")" -eq 1 ] || { echo "ERROR: Multiple YubiKeys detected, use --device." >&2; exit 2; }
  dev="$(head -n1 "$Y/serials")"
fi
D="$Y/$dev"
[ -d "$D" ] || { echo "ERROR: Failed connecting to the YubiKey." >&2; exit 2; }
fw="$(cat "$D/fw")"
meta() { [ "$(printf '%s\n5.3.0\n' "$fw" | sort -V | head -n1)" = 5.3.0 ]; }
last="${*: -1}"
[ "$1" = piv ] || exit 3
case "$2 $3" in
  "keys info")
    meta || { echo "ERROR: Key metadata not supported by this YubiKey." >&2; exit 1; }
    [ -s "$D/key.pem" ] || { echo "ERROR: No key stored in slot 9A (AUTHENTICATION)." >&2; exit 1; }
    printf 'Key slot:       9A (AUTHENTICATION)\nAlgorithm:      %s\nOrigin:         %s\n' "$(cat "$D/alg")" "$(cat "$D/origin")"
    exit 0 ;;
  "keys attest")
    [ -s "$D/key.pem" ] && [ "$(cat "$D/origin")" = GENERATED ] || { echo "ERROR: Attestation failed." >&2; exit 1; }
    "$R" req -x509 -new -key "$D/key.pem" -subj "/CN=YubiKey PIV Attestation 9a/" -days 3 -out "$last" -config "$W/openssl.cnf" 2>/dev/null
    exit $? ;;
  "keys export")
    if meta && [ -s "$D/key.pem" ]; then "$R" pkey -in "$D/key.pem" -pubout -out "$last" 2>/dev/null; exit $?; fi
    [ -s "$D/cert.pem" ] || { echo "ERROR: No certificate found." >&2; exit 1; }
    "$R" x509 -in "$D/cert.pem" -noout -pubkey > "$last" 2>/dev/null || { echo "ERROR: Failed reading certificate." >&2; exit 1; }
    exit 0 ;;
  "keys generate")
    [ -n "${STUB_GEN_FAIL:-}" ] && { echo "ERROR: Failed to generate key." >&2; exit 1; }
    "$R" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$D/key.pem" 2>/dev/null || exit 1
    echo GENERATED > "$D/origin"; echo RSA2048 > "$D/alg"
    "$R" pkey -in "$D/key.pem" -pubout -out "$last" 2>/dev/null
    echo "Private key generated in slot 9A (AUTHENTICATION), public key written to $last." >&2
    exit 0 ;;
  "certificates generate")
    subj=""; prev=""; for a in "$@"; do [ "$prev" = -s ] && subj="$a"; prev="$a"; done
    [ -s "$D/key.pem" ] || exit 1
    "$R" req -x509 -new -key "$D/key.pem" -subj "/${subj}/" -days 3 -out "$D/cert.pem" -config "$W/openssl.cnf" 2>/dev/null || exit 1
    cp -f "$D/key.pem" "$D/certkey.pem"
    exit 0 ;;
  "certificates export")
    [ -s "$D/cert.pem" ] || { echo "ERROR: No certificate found." >&2; exit 1; }
    cp -f "$D/cert.pem" "$last"; exit 0 ;;
  "certificates import")
    cp -f "$last" "$D/cert.pem"; exit 0 ;;
esac
exit 3
EOF
  chmod +x "$W/bin/ykman"
}

# openssl: `-provider pkcs11` modelled as libykcs11 (see header); the rest is real.
write_openssl_sim() {
  cat > "$W/bin/openssl" <<'EOF'
#!/bin/bash
echo "openssl $*" >> "$STUB_LOG"
R="$REAL_OPENSSL"; Y="$W/yk"
case " $* " in
  *" -provider pkcs11 "*)
    echo "$1 PKCS11_PROVIDER_MODULE=${PKCS11_PROVIDER_MODULE:-} PKCS11_MODULE_PATH=${PKCS11_MODULE_PATH:-}" >> "$W/pkcs11-env.log"
    key=""; out=""; subj=""; prev=""
    for a in "$@"; do
      case "$prev" in -key|-inkey) key="$a" ;; -out) out="$a" ;; -subj) subj="$a" ;; esac
      prev="$a"
    done
    case "${PKCS11_PROVIDER_MODULE:-}" in
      *libykcs11.so) ;;
      *) echo "Could not find or decode private key from $key" >&2
         echo "p11-kit: 'bound != NULL' not true at fixed1_C_CloseSession" >&2; exit 1 ;;
    esac
    [ -n "${STUB_PKCS11_FAIL:-}" ] && { echo "Could not find or decode private key from $key" >&2; exit 1; }
    serial="$(printf '%s' "$key" | sed -n 's/.*%23\([0-9]*\).*/\1/p')"
    dev="${serial:-$(head -n1 "$Y/serials")}"
    D="$Y/$dev"; fw="$(cat "$D/fw")"
    meta=0; [ "$(printf '%s\n5.3.0\n' "$fw" | sort -V | head -n1)" = 5.3.0 ] && meta=1
    [ -s "$D/key.pem" ] || { echo "Could not find or decode private key from $key" >&2; exit 1; }
    if [ "$meta" = 0 ] && [ ! -s "$D/cert.pem" ]; then
      echo "Could not find or decode private key from $key" >&2; exit 1
    fi
    if [ "$1" = req ]; then
      stale=0
      [ -n "${STUB_BAD_MINT:-}" ] && stale=1
      if [ "$meta" = 0 ] && ! cmp -s "$D/certkey.pem" "$D/key.pem"; then stale=1; fi
      if [ "$stale" = 1 ]; then
        # libykcs11 reports the slot CERTIFICATE key; the real slot key signs.
        sk="$D/certkey.pem"
        if [ -n "${STUB_BAD_MINT:-}" ] || [ ! -s "$sk" ]; then
          "$R" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$W/other.pem" 2>/dev/null; sk="$W/other.pem"
        fi
        "$R" req -new -key "$sk" -subj "$subj" -out "$W/stale.csr" -config "$W/openssl.cnf" 2>/dev/null
        "$R" req -x509 -new -key "$D/key.pem" -subj "$subj" -days 3 -out "$W/stale-ca.crt" -config "$W/openssl.cnf" 2>/dev/null
        exec "$R" x509 -req -in "$W/stale.csr" -CA "$W/stale-ca.crt" -CAkey "$D/key.pem" -set_serial 7 -days 3 -out "$out"
      fi
      exec "$R" req -x509 -sha256 -key "$D/key.pem" -subj "$subj" -out "$out" -days 3 -config "$W/openssl.cnf"
    fi
    echo "signed-by:$dev" > "$out"
    exit 0 ;;
esac
exec "$R" "$@"
EOF
  chmod +x "$W/bin/openssl"
}

yk_add() {  # yk_add <serial> <firmware>
  mkdir -p "$W/yk/$1"
  echo "$2" > "$W/yk/$1/fw"
  echo "$1" >> "$W/yk/serials"
}
yk_gen() {  # yk_gen <serial> [rsa|ec] [GENERATED|IMPORTED]
  local d="$W/yk/$1"
  if [ "${2:-rsa}" = ec ]; then
    "$REAL_OPENSSL" genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$d/key.pem" 2>/dev/null
    echo ECCP256 > "$d/alg"
  else
    "$REAL_OPENSSL" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$d/key.pem" 2>/dev/null
    echo RSA2048 > "$d/alg"
  fi
  echo "${3:-GENERATED}" > "$d/origin"
}
yk_cert() {  # self-signed slot certificate from the current slot key
  local d="$W/yk/$1"
  "$REAL_OPENSSL" req -x509 -new -key "$d/key.pem" -subj "/CN=${2:-YUBIOS slot}/" -days 3 -out "$d/cert.pem" -config "$W/openssl.cnf" 2>/dev/null
  cp -f "$d/key.pem" "$d/certkey.pem"
}
yk_badcert() { printf -- '-----BEGIN CERTIFICATE-----\nZ2FyYmFnZQ==\n-----END CERTIFICATE-----\n' > "$W/yk/$1/cert.pem"; }
yk_pub() { "$REAL_OPENSSL" pkey -in "$W/yk/$1/key.pem" -pubout 2>/dev/null; }
crt_pub() { "$REAL_OPENSSL" x509 -in "$1" -noout -pubkey 2>/dev/null; }

set_var() { { printf '\047\000\000\000'; cat "$3"; } > "$YUBIOS_EFIVARS/$1-$2"; }
set_u8() { printf '%b' "\\0007\\0000\\0000\\0000\\0$(printf '%03o' "$3")" > "$YUBIOS_EFIVARS/$1-$2"; }

stub_esl_tools() {
  stub cert-to-efi-sig-list '{ printf "ESL:"; "$REAL_OPENSSL" x509 -in "${@: -2:1}" -outform DER; } > "${!#}"'
  stub sign-efi-sig-list 'if [ "$1" = -i ]; then { printf AUTH; cat "${@: -2:1}"; } > "${!#}"; else echo forsig > "${!#}"; fi'
  stub efi-updatevar '[ -n "${STUB_REJECT:-}" ] && exit 1
f=""; prev=""; for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
v="${!#}"; case "$v" in db) g=d719b2cb-3d3a-4596-a3bc-dad00e67656f ;; *) g=8be4df61-93ca-11d2-aa0d-00e098032b8c ;; esac
{ printf "\047\000\000\000"; tail -c +5 "$f"; } > "$YUBIOS_EFIVARS/$v-$g"'
}

# Primary (serial 111, fw 5.7.1) enrolled as owner: PK/KEK/db.crt = its slot certificate.
owner_enrolled() {
  local K="$YUBIOS_SB_KEYDIR" c
  yk_add 111 5.7.1; yk_gen 111; yk_cert 111 "YUBIOS primary"
  for c in PK KEK db; do cp "$W/yk/111/cert.pem" "$K/$c.crt"; done
  stub_esl_tools
  for c in PK KEK db; do cert-to-efi-sig-list -g x "$K/$c.crt" "$K/$c.esl"; done
  set_var PK "$GG" "$K/PK.esl"; set_var KEK "$GG" "$K/KEK.esl"; set_var db "$GD" "$K/db.esl"
  set_u8 SetupMode "$GG" 0; set_u8 SecureBoot "$GG" 1
  printf 'T_EPOCH=%s\nT=x\n' "$(( $(date -u +%s) + 86400 ))" > "$K/.sb-auth-time"
  touch "$YUBIOS_SB_ENROLLED_MARK"
  stub fido2-token 'printf "/dev/hidraw1: vendor=0x1050 (Yubico)\n/dev/hidraw2: vendor=0x1050 (Yubico)\n"'
  : > "$STUB_LOG"
}

# Backup key 222 in a given slot state.
backup_in_state() {  # backup_in_state <state>
  case "$1" in
    no-key)    yk_add 222 5.2.6 ;;
    no-cert)   yk_add 222 5.2.6; yk_gen 222 ;;
    bad-cert)  yk_add 222 5.7.1; yk_gen 222; yk_badcert 222 ;;
    mismatch)  yk_add 222 5.2.6; yk_gen 222; yk_cert 222 "YUBIOS old"; yk_gen 222 ;;
    wrong-alg) yk_add 222 5.7.1; yk_gen 222 ec; yk_cert 222 ;;
    ok)        yk_add 222 5.2.6; yk_gen 222; yk_cert 222 "YUBIOS db backup" ;;
    unknown)   yk_add 222 5.2.6; yk_gen 222 rsa IMPORTED; yk_cert 222 ;;
  esac
}

line_of() { grep -n -m1 -- "$1" "$STUB_LOG" | cut -d: -f1; }

# ══ yubiOS_pkcs11_env ═══════════════════════════════════════════════════════

@test "pkcs11_env: exports libykcs11 to PKCS11_PROVIDER_MODULE and PKCS11_MODULE_PATH" {
  touch "$W/lib/found-libykcs11.so"
  run env -u YUBIOS_PKCS11_LIB YUBIOS_PKCS11_SEARCH="$W/missing.so $W/lib/found-libykcs11.so" bash -c \
    'source "$1"; yubiOS_pkcs11_env ""; echo "P=$PKCS11_PROVIDER_MODULE M=$PKCS11_MODULE_PATH Y=$YUBIOS_PKCS11_LIB"' _ "$LIB"
  [ "$status" -eq 0 ]
  [ "$output" = "P=$W/lib/found-libykcs11.so M=$W/lib/found-libykcs11.so Y=$W/lib/found-libykcs11.so" ]
}

@test "pkcs11_env: a pre-set SoftHSM PKCS11_PROVIDER_MODULE is never clobbered" {
  touch "$W/lib/libsofthsm2.so" "$W/lib/found-libykcs11.so"
  run env -u YUBIOS_PKCS11_LIB PKCS11_PROVIDER_MODULE="$W/lib/libsofthsm2.so" \
    YUBIOS_PKCS11_SEARCH="$W/lib/found-libykcs11.so" bash -c \
    'source "$1"; yubiOS_pkcs11_env ""; echo "P=$PKCS11_PROVIDER_MODULE M=$PKCS11_MODULE_PATH"; yubiOS_pkcs11_is_softhsm && echo softhsm' _ "$LIB"
  [ "$status" -eq 0 ]
  [ "${lines[0]}" = "P=$W/lib/libsofthsm2.so M=$W/lib/libsofthsm2.so" ]
  [ "${lines[1]}" = softhsm ]
}

@test "pkcs11_env: a caller YUBIOS_PKCS11_LIB (CI SoftHSM) wins; the lib.sh default does not count as the caller's" {
  touch "$W/lib/libsofthsm2.so" "$W/lib/found-libykcs11.so"
  run env YUBIOS_PKCS11_LIB="$W/lib/libsofthsm2.so" YUBIOS_PKCS11_SEARCH="$W/lib/found-libykcs11.so" bash -c \
    'source "$1"; yubiOS_pkcs11_env ""; echo "$PKCS11_PROVIDER_MODULE"' _ "$LIB"
  [ "$output" = "$W/lib/libsofthsm2.so" ]
  run env -u YUBIOS_PKCS11_LIB YUBIOS_PKCS11_SEARCH="$W/lib/found-libykcs11.so" bash -c \
    'source "$1"; echo "default=$YUBIOS_PKCS11_LIB"; yubiOS_pkcs11_env ""; echo "$PKCS11_PROVIDER_MODULE"' _ "$LIB"
  [ "${lines[0]}" = "default=/usr/lib64/libykcs11.so" ]
  [ "${lines[1]}" = "$W/lib/found-libykcs11.so" ]
}

@test "pkcs11_env: p11-kit-proxy is skipped (fvf52 root cause); nothing usable returns 1" {
  touch "$W/lib/p11-kit-proxy.so" "$W/lib/found-libykcs11.so"
  run env -u YUBIOS_PKCS11_LIB PKCS11_PROVIDER_MODULE="$W/lib/p11-kit-proxy.so" \
    YUBIOS_PKCS11_SEARCH="$W/lib/found-libykcs11.so" bash -c \
    'source "$1"; yubiOS_pkcs11_env ""; echo "$PKCS11_PROVIDER_MODULE"' _ "$LIB"
  [ "$output" = "$W/lib/found-libykcs11.so" ]
  run env -u YUBIOS_PKCS11_LIB -u PKCS11_PROVIDER_MODULE -u PKCS11_MODULE_PATH YUBIOS_PKCS11_SEARCH="$W/none.so" bash -c \
    'source "$1"; yubiOS_pkcs11_env ""; echo "rc=$?"' _ "$LIB"
  [ "$output" = "rc=1" ]
}

# ══ yubiOS_slot9a_state / decide ═══════════════════════════════════════════

state_of() { bash -c 'source "$1"; yubiOS_slot9a_state "$2"' _ "$LIB" "$1"; }

@test "slot9a_state: no-key on fw 5.2.6 (nothing readable) and on fw 5.7 (metadata says empty)" {
  yk_add 222 5.2.6; yk_add 333 5.7.1
  [ "$(state_of 222)" = no-key ]
  [ "$(state_of 333)" = no-key ]
}

@test "slot9a_state: no-cert for a fw 5.2.6 key generated without a certificate (fvf52 run 1)" {
  yk_add 222 5.2.6; yk_gen 222
  [ "$(state_of 222)" = no-cert ]
  grep -q '^ykman --device 222 piv keys attest 9a' "$STUB_LOG"
}

@test "slot9a_state: bad-cert for a corrupt slot certificate" {
  yk_add 222 5.7.1; yk_gen 222; yk_badcert 222
  [ "$(state_of 222)" = bad-cert ]
}

@test "slot9a_state: mismatch when a stale certificate key differs from the attested key" {
  yk_add 222 5.2.6; yk_gen 222; yk_cert 222 "YUBIOS old"; yk_gen 222
  [ "$(state_of 222)" = mismatch ]
}

@test "slot9a_state: wrong-alg for ECC P-256 (metadata on 5.7, attestation on 5.2.6)" {
  yk_add 222 5.7.1; yk_gen 222 ec; yk_cert 222
  yk_add 333 5.2.6; yk_gen 333 ec
  [ "$(state_of 222)" = wrong-alg ]
  [ "$(state_of 333)" = wrong-alg ]
}

@test "slot9a_state: ok for a generated RSA-2048 key with its own certificate; unknown for an imported key on fw < 5.3" {
  yk_add 222 5.2.6; yk_gen 222; yk_cert 222
  yk_add 333 5.7.1; yk_gen 333 rsa IMPORTED; yk_cert 333
  yk_add 444 5.2.6; yk_gen 444 rsa IMPORTED; yk_cert 444
  [ "$(state_of 222)" = ok ]
  [ "$(state_of 333)" = ok ]
  [ "$(state_of 444)" = unknown ]
}

@test "slot9a_state: read-only (no generate, import or certificate write) and keeps the evidence" {
  yk_add 222 5.2.6; yk_gen 222
  run bash -c 'source "$1"; yubiOS_slot9a_state 222 "$2"' _ "$LIB" "$W/ev"
  [ "$output" = no-cert ]
  [ "$(cat "$W/ev/source")" = attest ]
  [ "$("$REAL_OPENSSL" pkey -pubin -in "$W/ev/true.pem")" = "$(yk_pub 222)" ]
  refute grep -qE 'generate|import' "$STUB_LOG"
}

@test "slot9a_decide: auto overwrites malformed states, reuses ok, probes unknown; never refuses; force always overwrites" {
  run bash -c 'source "$1"; for s in ok unknown no-key no-cert bad-cert mismatch wrong-alg; do
    printf "%s:%s:%s:%s\n" "$s" "$(yubiOS_slot9a_decide "$s" auto)" "$(yubiOS_slot9a_decide "$s" never)" "$(yubiOS_slot9a_decide "$s" force)"; done' _ "$LIB"
  [ "${lines[0]}" = ok:reuse:reuse:overwrite ]
  [ "${lines[1]}" = unknown:probe:probe:overwrite ]
  for i in 2 3 4 5 6; do [[ "${lines[$i]}" == *:overwrite:refuse:overwrite ]]; done
}

@test "slot9a_provision: generate, then an on-card certificate, exported and gated (fw 5.2.6 sequence)" {
  yk_add 222 5.2.6
  run bash -c 'source "$1"; yubiOS_slot9a_provision 222 "YUBIOS db backup" "$2" ALWAYS ALWAYS' _ "$LIB" "$W/out.crt"
  [ "$status" -eq 0 ]
  g=$(line_of 'piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a')
  c=$(line_of 'piv certificates generate -s CN=YUBIOS db backup')
  e=$(line_of 'piv certificates export 9a')
  [ "$g" -lt "$c" ] && [ "$c" -lt "$e" ]
  [ "$(crt_pub "$W/out.crt")" = "$(yk_pub 222)" ]
  "$REAL_OPENSSL" x509 -in "$W/out.crt" -noout -subject | grep -q 'CN *= *YUBIOS db backup'
  [ "$(bash -c 'source "$1"; yubiOS_slot9a_state 222' _ "$LIB")" = ok ]
}

# ══ enroll-backup.sh ════════════════════════════════════════════════════════

@test "backup sb: exports PKCS11_PROVIDER_MODULE / PKCS11_MODULE_PATH = libykcs11 to every openssl pkcs11 call (mint and primary KEK/PK)" {
  owner_enrolled; backup_in_state ok
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"BACKUP_STEP step=sb db=primary+backup kek=primary+backup"* ]]
  grep -q '^req ' "$W/pkcs11-env.log"
  grep -q '^smime ' "$W/pkcs11-env.log"
  refute grep -v "PKCS11_PROVIDER_MODULE=$YUBIOS_PKCS11_LIB PKCS11_MODULE_PATH=$YUBIOS_PKCS11_LIB" "$W/pkcs11-env.log"
}

@test "backup sb: --yes overwrites no-key, no-cert, bad-cert, mismatch, wrong-alg; generate + on-card cert run before any openssl pkcs11 call" {
  for st in no-key no-cert bad-cert mismatch wrong-alg; do
    rm -rf "$W/yk" "$W/keys" "$W/state" "$W/efivars" "$W/esp" "$W/pkcs11-env.log"
    mkdir -p "$W/yk" "$W/keys" "$W/state" "$W/efivars" "$W/esp/EFI/yubiOS/secureboot" "$W/esp/EFI/yubiOS/keys"
    : > "$W/yk/serials"
    owner_enrolled; backup_in_state "$st"
    run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
    echo "state=$st status=$status"; echo "$output"
    [ "$status" -eq 0 ]
    [[ "$output" == *"[yubiOS] SLOT9A_OVERWRITE serial=222 reason=$st"* ]]
    [[ "$output" == *"Backup PIV slot 9a: state=$st decision=overwrite"* ]]
    [[ "$output" == *"BACKUP_STEP step=sb db=primary+backup"* ]]
    g=$(line_of '^ykman --device 222 piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a')
    c=$(line_of '^ykman --device 222 piv certificates generate -s CN=YUBIOS db backup')
    p=$(line_of '^openssl .*-provider pkcs11')
    [ -n "$g" ] && [ -n "$c" ] && [ -n "$p" ]
    [ "$g" -lt "$c" ] && [ "$c" -lt "$p" ]
    # db-backup.crt is the verified on-card certificate of the NEW key; KEK-backup.crt matches it.
    [ "$(crt_pub "$W/keys/db-backup.crt")" = "$(yk_pub 222)" ]
    [ "$(crt_pub "$W/keys/KEK-backup.crt")" = "$(yk_pub 222)" ]
    "$REAL_OPENSSL" verify -no_check_time -check_ss_sig -CAfile "$W/keys/KEK-backup.crt" "$W/keys/KEK-backup.crt"
    grep -qx 'sb=primary+backup' "$W/state/backup-key-state"
  done
}

@test "backup sb: --no-overwrite-9a refuses a malformed slot (no generate, sb=refused:<state>, exit 1)" {
  owner_enrolled; backup_in_state mismatch
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --no-overwrite-9a <<< ""
  [ "$status" -eq 1 ]
  [[ "$output" == *"--no-overwrite-9a was given"* ]]
  [[ "$output" == *"BACKUP_DONE user="*"sb=refused:mismatch"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  refute grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "backup sb: interactive no-cert prompt defaults to Yes ([Y/n], empty answer overwrites)" {
  owner_enrolled; backup_in_state no-cert
  run "$BACKUP_SH" --only sb --backup-serial 222 <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"[Y/n]"* ]]
  grep -q '^ykman --device 222 piv keys generate' "$STUB_LOG"
}

@test "backup sb: an ok slot is reused (no generate); --overwrite-9a regenerates it" {
  owner_enrolled; backup_in_state ok
  old="$(yk_pub 222)"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"state=ok decision=reuse"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  [ "$(crt_pub "$W/keys/db-backup.crt")" = "$old" ]
  : > "$STUB_LOG"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --overwrite-9a --force <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"SLOT9A_OVERWRITE serial=222 reason=ok"* ]]
  grep -q '^ykman --device 222 piv keys generate' "$STUB_LOG"
  [ "$(yk_pub 222)" != "$old" ]
  [ "$(crt_pub "$W/keys/db-backup.crt")" = "$(yk_pub 222)" ]
}

@test "backup sb: never overwrites a key matching PK/KEK/db.crt, even with --overwrite-9a" {
  owner_enrolled
  # 222 holds a clone of the primary key: is_primary_key matches PK/KEK/db.crt.
  yk_add 222 5.7.1; cp "$W/yk/111/key.pem" "$W/yk/222/key.pem"; echo RSA2048 > "$W/yk/222/alg"; echo IMPORTED > "$W/yk/222/origin"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --overwrite-9a <<< ""
  [ "$status" -eq 1 ]
  [[ "$output" == *"Refusing to overwrite PIV slot 9a on this key (primary-key)"* ]]
  [[ "$output" == *"sb=refused:primary-key"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
}

@test "backup sb: a stale slot certificate that is the primary's certificate blocks the overwrite (cert-key guard)" {
  owner_enrolled
  # fw 5.2.6, generated key, but the slot certificate is the primary's db.crt.
  yk_add 222 5.2.6; yk_gen 222; cp "$W/keys/db.crt" "$W/yk/222/cert.pem"; cp "$W/yk/111/key.pem" "$W/yk/222/certkey.pem"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --overwrite-9a <<< ""
  [ "$status" -eq 1 ]
  [[ "$output" == *"(primary-key)"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
}

@test "backup sb: db-backup.crt already in the firmware db for this key is never overwritten without --force" {
  owner_enrolled; backup_in_state ok
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
  [ "$status" -eq 0 ]
  # The ESP copy goes stale, so the idempotent skip does not apply; the slot is forced.
  echo stale > "$W/esp/EFI/yubiOS/secureboot/db.auth"
  : > "$STUB_LOG"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --overwrite-9a <<< ""
  [ "$status" -eq 1 ]
  [[ "$output" == *"(enrolled-backup)"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  : > "$STUB_LOG"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes --overwrite-9a --force <<< ""
  [ "$status" -eq 0 ]
  grep -q '^ykman --device 222 piv keys generate' "$STUB_LOG"
}

@test "backup sb: an unknown slot that cannot mint a verifying certificate is regenerated (probe), not trusted" {
  owner_enrolled; backup_in_state unknown
  # The first pkcs11 mint embeds a foreign key (fails -check_ss_sig); the retry is clean.
  mv "$W/bin/openssl" "$W/bin/openssl.inner"
  cat > "$W/bin/openssl" <<'EOF'
#!/bin/bash
if [ "$1" = req ] && [[ " $* " == *" -provider pkcs11 "* ]] && [ ! -e "$W/bad-done" ]; then
  touch "$W/bad-done"; STUB_BAD_MINT=1 exec "$W/bin/openssl.inner" "$@"
fi
exec "$W/bin/openssl.inner" "$@"
EOF
  chmod +x "$W/bin/openssl"
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" == *"state=unknown decision=probe"* ]]
  [[ "$output" == *"did not mint a certificate that verifies"* ]]
  [[ "$output" == *"SLOT9A_OVERWRITE serial=222 reason=unknown"* ]]
  [ "$(crt_pub "$W/keys/db-backup.crt")" = "$(yk_pub 222)" ]
}

@test "backup: a failing sb step records sb=failed:mint, still runs homed, SSH and PAM, prints BACKUP_DONE, exits 1" {
  owner_enrolled; backup_in_state ok
  # Map hidraw1 -> 111 (primary) and hidraw2 -> 222 (backup) through a fake sysfs.
  export YUBIOS_SYSFS_ROOT="$W/sysroot"
  for s in 1:111 2:222; do
    mkdir -p "$W/sysroot/sys/devices/usb1/1-${s%%:*}/1-${s%%:*}:1.1/0003:1050:0407.000${s%%:*}" "$W/sysroot/sys/class/hidraw/hidraw${s%%:*}"
    echo "${s#*:}" > "$W/sysroot/sys/devices/usb1/1-${s%%:*}/serial"
    ln -sfn "$W/sysroot/sys/devices/usb1/1-${s%%:*}/1-${s%%:*}:1.1/0003:1050:0407.000${s%%:*}" "$W/sysroot/sys/class/hidraw/hidraw${s%%:*}/device"
  done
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
  stub fido2-token 'if [ -e "$W/primary_unplugged" ]; then echo "/dev/hidraw2: Yubico"; else printf "/dev/hidraw1: Yubico\n/dev/hidraw2: Yubico\n"; fi'
  stub sleep 'touch "$W/primary_unplugged"'
  export STUB_PKCS11_FAIL=1
  run "$BACKUP_SH" --user yubios --backup-serial 222 --yes <<< ""
  [ "$status" -eq 1 ]
  [[ "$output" == *"[yubiOS] BACKUP_STEP step=sb state=failed reason=mint"* ]]
  grep -q '^homectl update yubios --fido2-device=/dev/hidraw2' "$STUB_LOG"
  grep -q '^ssh-keygen -t ed25519-sk .*-O device=/dev/hidraw2' "$STUB_LOG"
  grep -q '^pamu2fcfg -n -o pam://yubiOS' "$STUB_LOG"
  [[ "$output" == *"[yubiOS] BACKUP_DONE user=yubios luks=2 homed=2 ssh=1 pam=2 sb=failed:mint"* ]]
  grep -qx 'sb=failed:mint' "$YUBIOS_STATE_DIR/backup-key-state"
  grep -qx 'homed=2' "$YUBIOS_STATE_DIR/backup-key-state"
  # sb failed before any firmware write; db stays single-certificate.
  refute grep -q '^efi-updatevar' "$STUB_LOG"
  refute grep -q 'piv keys generate' "$STUB_LOG"
}

@test "backup sb: without PKCS11_PROVIDER_MODULE the mint fails the fvf52 way; the fixed script sets it" {
  owner_enrolled; backup_in_state ok
  # The old behaviour: no module exported, pkcs11-provider falls back to p11-kit-proxy.
  run env -u PKCS11_PROVIDER_MODULE openssl req -x509 -provider pkcs11 -provider default \
    -key 'pkcs11:token=YubiKey%20PIV%20%23222;id=%01;type=private' -subj /CN=x/ -out "$W/x.crt"
  [ "$status" -ne 0 ]
  [[ "$output" == *"fixed1_C_CloseSession"* ]]
  run "$BACKUP_SH" --only sb --backup-serial 222 --yes <<< ""
  [ "$status" -eq 0 ]
  [[ "$output" != *"fixed1_C_CloseSession"* ]]
}

# ══ verify-backup.sh ════════════════════════════════════════════════════════

@test "verify-backup: reports slot9a=<serial>:<state> per inserted key, read-only" {
  owner_enrolled; backup_in_state no-cert
  run "$VBK" --user yubios
  [[ "$output" == *"slot9a=111:ok,222:no-cert"* ]]
  refute grep -qE 'piv (keys generate|certificates (generate|import))' "$STUB_LOG"
}

# ══ enroll-sb.sh ════════════════════════════════════════════════════════════

sb_env() {
  set_u8 SetupMode "$GG" 1
  stub efi-readvar 'echo "Variable $2, length 1000"'
  stub cert-to-efi-sig-list 'echo esl > "${!#}"'
  stub sign-efi-sig-list 'echo sig > "${!#}"'
  stub efi-updatevar 'f=""; prev=""; for a in "$@"; do [ "$prev" = -f ] && f="$a"; prev="$a"; done
var="${!#}"; case "$var" in db) g=d719b2cb-3d3a-4596-a3bc-dad00e67656f ;; *) g=8be4df61-93ca-11d2-aa0d-00e098032b8c ;; esac
{ printf "\047\000\000\000"; cat "${f%.auth}.esl" 2>/dev/null; } > "$YUBIOS_EFIVARS/$var-$g"
[ "$var" = PK ] && printf "\007\000\000\000\000" > "$YUBIOS_EFIVARS/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c"
exit 0'
  stub systemd-sbsign 'out=""; prev=""; for a in "$@"; do [ "$prev" = "--output" ] && out="$a"; prev="$a"; done; { cat "${!#}"; echo SIGNED; } > "$out"'
  stub sbverify 'echo "Signature verification OK"'
  printf '#!/bin/bash\nexit 0\n' > "$W/bin/verify-sb-lockdown-ok"; chmod +x "$W/bin/verify-sb-lockdown-ok"
  export YUBIOS_VERIFY_SB_SH="$W/bin/verify-sb-lockdown-ok"
  export YUBIOS_UKI_SYNC_SH="$W/none"
  mkdir -p "$W/esp/EFI"
}

@test "enroll-sb: a mismatched slot 9a (stale certificate, fw 5.2.6) is regenerated in SetupMode=1 before any firmware write" {
  sb_env
  yk_add 111 5.2.6; yk_gen 111; yk_cert 111 "YUBIOS old"; yk_gen 111
  run "$SB_SH" enroll --yes
  [ "$status" -eq 0 ]
  [[ "$output" == *"PIV slot 9a state: mismatch (decision: overwrite)"* ]]
  [[ "$output" == *"[yubiOS] SLOT9A_OVERWRITE serial=111 reason=mismatch"* ]]
  g=$(line_of '^ykman piv keys generate')
  r=$(line_of '^openssl req .*-provider pkcs11')
  u=$(line_of '^efi-updatevar')
  [ "$g" -lt "$r" ] && [ "$r" -lt "$u" ]
  for c in PK KEK db; do
    [ "$(crt_pub "$W/keys/$c.crt")" = "$(yk_pub 111)" ]
    "$REAL_OPENSSL" verify -no_check_time -check_ss_sig -CAfile "$W/keys/$c.crt" "$W/keys/$c.crt"
  done
  refute grep -v "PKCS11_PROVIDER_MODULE=$YUBIOS_PKCS11_LIB " "$W/pkcs11-env.log"
}

@test "enroll-sb: aborts BEFORE efi-updatevar when a minted certificate fails -check_ss_sig" {
  sb_env
  yk_add 111 5.7.1; yk_gen 111; yk_cert 111
  export STUB_BAD_MINT=1
  run "$SB_SH" enroll --yes
  [ "$status" -eq 1 ]
  [[ "$output" == *"SB_CERT_GATE_FAIL cert=PK.crt"* ]]
  [[ "$output" == *"Refusing to write PK, KEK, db"* ]]
  refute grep -q '^efi-updatevar' "$STUB_LOG"
  [ ! -e "$YUBIOS_SB_ENROLLED_MARK" ]
}

@test "enroll-sb: --no-overwrite-9a refuses a malformed slot; no generate, no firmware write" {
  sb_env
  yk_add 111 5.2.6; yk_gen 111
  run "$SB_SH" enroll --no-overwrite-9a
  [ "$status" -eq 1 ]
  [[ "$output" == *"PIV slot 9a is no-cert and --no-overwrite-9a was given"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  refute grep -q '^efi-updatevar' "$STUB_LOG"
}

@test "enroll-sb: an ok slot is reused (no generate, no certificate import); db.crt import runs only after the firmware write" {
  sb_env
  yk_add 111 5.7.1; yk_gen 111; yk_cert 111
  run "$SB_SH" enroll
  [ "$status" -eq 0 ]
  [[ "$output" == *"PIV slot 9a state: ok (decision: reuse)"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  refute grep -q 'piv certificates import' "$STUB_LOG"
  [ "$(crt_pub "$W/keys/db.crt")" = "$(yk_pub 111)" ]
  body="$(sed -n '/^phase_enroll() {/,/^}/p' "$SB_SH")"
  u="$(printf '%s\n' "$body" | grep -n 'efi-updatevar -f PK.auth PK' | cut -d: -f1)"
  i="$(printf '%s\n' "$body" | grep -n 'import_db_crt_into_9a' | cut -d: -f1)"
  [ "$u" -lt "$i" ]
}

@test "enroll-sb: resign never regenerates slot 9a, and enroll never runs once enrolled" {
  sb_env
  yk_add 111 5.2.6; yk_gen 111; yk_cert 111 "YUBIOS old"; yk_gen 111
  mkdir -p "$W/esp/EFI/BOOT"; echo loader > "$W/esp/EFI/BOOT/BOOTAA64.EFI"
  cp "$W/yk/111/cert.pem" "$W/keys/db.crt"
  run "$SB_SH" resign --yes --overwrite-9a
  refute grep -qE 'piv (keys generate|certificates (generate|import))' "$STUB_LOG"
  touch "$YUBIOS_SB_ENROLLED_MARK"
  run "$SB_SH" enroll --yes --overwrite-9a
  [ "$status" -eq 1 ]
  refute grep -qE 'piv (keys generate|certificates (generate|import))' "$STUB_LOG"
}

@test "enroll-sb: a SoftHSM module (VM CI) never provisions PIV even with a listed key" {
  sb_env
  touch "$W/lib/libsofthsm2.so"
  export YUBIOS_PKCS11_LIB="$W/lib/libsofthsm2.so"
  yk_add 111 5.2.6; yk_gen 111
  run "$SB_SH" enroll --yes
  refute grep -q 'piv keys generate' "$STUB_LOG"
  refute grep -q 'piv keys info' "$STUB_LOG"
}

# ══ stage-firmware-pkcs11-keys.sh ═══════════════════════════════════════════

stage_env() {
  stub pcscd 'exit 0'
  stub sleep 'exit 0'
  stub lsusb 'exit 0'
  touch "$W/lib/libykcs11.so"
  export YUBIOS_YKCS11_LIB="$W/lib/libykcs11.so"
  unset BURN_OTP_FUSES REQUIRE_HARDWARE_PIV
}

@test "stage-firmware: a mismatched slot 9a is regenerated when BURN_OTP_FUSES=false; ROTPK is the new key" {
  stage_env
  yk_add 111 5.2.6; yk_gen 111; yk_cert 111 "YUBIOS old"; yk_gen 111
  BURN_OTP_FUSES=false run "$STAGE_SH" "$W/fw-keys"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] slot9a=regenerated reason=mismatch"* ]]
  grep -q '^ykman piv keys generate -m 0102' "$STUB_LOG"
  [ "$(cat "$W/fw-keys/key-source.txt")" = u2f_hsm_slot9a ]
  [ "$("$REAL_OPENSSL" pkey -pubin -in "$W/fw-keys/slot9a-pub.pem")" = "$(yk_pub 111)" ]
  [ "$(crt_pub "$W/fw-keys/slot9a-cert.pem")" = "$(yk_pub 111)" ]
  want="$(yk_pub 111 | "$REAL_OPENSSL" pkey -pubin -outform DER | sha256sum | awk '{print $1}')"
  [ "$(cat "$W/fw-keys/rotpk_sha256.hex")" = "$want" ]
}

@test "stage-firmware: BURN_OTP_FUSES=true refuses to rotate a malformed slot 9a and never falls back to swu2f" {
  stage_env
  yk_add 111 5.2.6; yk_gen 111
  BURN_OTP_FUSES=true run "$STAGE_SH" "$W/fw-keys"
  [ "$status" -eq 1 ]
  [[ "$output" == *"[yubiOS] slot9a=refused reason=no-cert burn_otp_fuses=true"* ]]
  [[ "$output" != *"swu2f"*"fallback"*"Staged"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  [ ! -e "$W/fw-keys/key-source.txt" ]
}

@test "stage-firmware: an ok slot 9a is staged as is, also during an OTP burn" {
  stage_env
  yk_add 111 5.7.1; yk_gen 111; yk_cert 111
  BURN_OTP_FUSES=true run "$STAGE_SH" "$W/fw-keys"
  [ "$status" -eq 0 ]
  [[ "$output" == *"PIV slot 9a state: ok"* ]]
  refute grep -q 'piv keys generate' "$STUB_LOG"
  [ "$("$REAL_OPENSSL" pkey -pubin -in "$W/fw-keys/slot9a-pub.pem")" = "$(yk_pub 111)" ]
}

@test "stage-firmware: REQUIRE_HARDWARE_PIV=1 turns a failed physical stage into an error, not a SoftHSM fallback" {
  stage_env
  yk_add 111 5.7.1; yk_gen 111; yk_cert 111
  export STUB_GEN_FAIL=1
  rm -f "$W/yk/111/cert.pem"
  BURN_OTP_FUSES=false REQUIRE_HARDWARE_PIV=1 run "$STAGE_SH" "$W/fw-keys"
  [ "$status" -eq 1 ]
  [[ "$output" == *"REQUIRE_HARDWARE_PIV=1 forbids the swu2f + SoftHSM2 fallback"* ]]
  [ ! -e "$W/fw-keys/key-source.txt" ]
}

@test "stage-firmware: the swu2f path keeps libsofthsm2 (hardware path only exports libykcs11)" {
  grep -q 'yubiOS_pkcs11_env "$pkcs11_lib"' "$STAGE_SH"
  body="$(sed -n '/^stage_via_swu2f() {/,/^}/p' "$STAGE_SH")"
  [[ "$body" != *yubiOS_pkcs11_env* ]]
  [[ "$body" == *libsofthsm2* || "$body" == *softhsm_lib* ]]
}

# ══ style contract (OMN-210 slice) ══════════════════════════════════════════

@test "style: no em dashes and no banned words in the OMN-210 slice" {
  local banned="util""ize|lever""age|rob""ust" ul="un""lock"
  for f in "$LIB" "$BACKUP_SH" "$SB_SH" "$VBK" "$STAGE_SH" "$BATS_TEST_FILENAME"; do
    refute grep -q $'\xe2\x80\x94' "$f"
    refute grep -qiE "\\b($banned)\\b" "$f"
    # systemd-cryptenroll's own flag name is the only allowed spelling.
    refute grep -qiE "\\b$ul(s|ed|ing)?\\b" <(grep -v -- "--$ul-fido2-device" "$f")
  done
}
