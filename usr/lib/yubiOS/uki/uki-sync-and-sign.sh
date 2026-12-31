#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/uki/uki-sync-and-sign.sh (ADR-034, OMN-191)
#
# Unified on-device UKI assembly, U2F/HSM PIV slot 9a re-signing, local UKI
# OCI repository commit (/var/lib/yubiOS/oci), and ESP + Type2 BLSConfig
# deployment for:
#   1. dnf / rpm kernel & initramfs updates (via 05-rpmostree.install,
#      95-yubios-uki-resign.install, and %transfiletriggerin),
#   2. detection of pending signatures (yubiOS-uki-resign.path/.service), and
#   3. Initial yubiOS-enroll (enroll-sb.sh resign / all -> --from-signed-esp).
#   4. yubiOS-upgrade (attended): --resign-entries re-signs every UKI a BLS entry
#      references that is not owner-signed yet (staged + rollback deployments).
#
# OMN-210/212:
#   * The signer is picked by a FRESH slot 9a export matched against db.crt or
#     db-backup.crt (yubiOS_select_db_signer); slot9a-pub.pem is never cached.
#   * A locally built UKI takes its cmdline from bootc kargs.d (the cmdline that
#     boots) plus composefs.digest=/composefs= for the target digest, and
#     always carries --devicetree-auto for rk3399 + rk3588 on aarch64.
#   * BLS entries written by bootc are left alone (their UKI is re-signed in
#     place); the previous bootc_yubios-<ver>-1.conf moves to -2.conf when it
#     points at another existing UKI, so the A/B rollback entry survives.
#   * --check is detect-only (no PIN, no touch): prints UKI_RESIGN_PENDING lines
#     and exits 10 when an entry's UKI is not owner-signed (used by the .path unit).
#
# ADR-039 (boot counting + A/B fallback):
#   * The real vfat ESP (p1) is mounted at /run/yubiOS/efi on booted hardware;
#     /boot is the ext4 /sysroot/boot (p2) and only /boot/EFI is bound to the ESP,
#     so /boot/loader/entries never sees bootc's loader/entries.staged/. Without
#     an explicit --esp / YUBIOS_ESP_DIR / ESP_DIR / YUBIOS_ESP the ESP is looked
#     up as /run/yubiOS/efi, /efi, /boot/efi, /boot (first one holding EFI/).
#   * --check and --resign-entries cover loader/entries/*.conf AND
#     loader/entries.staged/*.conf (bootc upgrade/switch writes the staged BLS
#     pair there until bootc-finalize-staged.service swaps it in at shutdown).
#   * After every local OCI commit, prune_local_oci_repo deletes blobs that
#     index.json no longer references and bootc_composefs-*.efi copies that are
#     neither current nor named by a BLS entry. Temp build files go on exit.

set -euo pipefail

# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"
export PATH="$PATH:/usr/lib/systemd:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

REASON="manual"
KVER=""
KERNEL_IMAGE=""
FROM_SIGNED_ESP=0
ESP="${YUBIOS_ESP_DIR:-${ESP_DIR:-${YUBIOS_ESP:-}}}"
ESP_EXPLICIT=0
[ -n "$ESP" ] && ESP_EXPLICIT=1
BOOT_ENTRIES_DIR="${YUBIOS_BOOT_ENTRIES_DIR:-/boot/loader/entries}"
BINDING="${YUBIOS_UKI_BINDING_HELPER:-$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/composefs-binding.py}"
COMPOSEFS_REPO="${YUBIOS_COMPOSEFS_REPO:-/sysroot/composefs}"
CHECK_ONLY=0
RESIGN_ENTRIES_ONLY=0
DRIVERS_ONLY=0
ARCH="${YUBIOS_ARCH:-$(uname -m)}"
PROC_CMDLINE="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}"
KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
ENROLLED_MARK="${YUBIOS_SB_ENROLLED_MARK:-/var/lib/yubiOS/.sb-enrolled}"
OCI_DIR="${YUBIOS_OCI_DIR:-/var/lib/yubiOS/oci}"
MODULES_DIR="${YUBIOS_MODULES_DIR:-/usr/lib/modules}"
OS_RELEASE="${YUBIOS_OS_RELEASE:-/usr/lib/os-release}"
SB_KEY_URI="${YUBIOS_SB_KEY_URI:-pkcs11:id=%01;type=private}"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --reason) REASON="${2:-manual}"; shift 2 ;;
    --kver) KVER="${2:-}"; shift 2 ;;
    --kernel-image) KERNEL_IMAGE="${2:-}"; shift 2 ;;
    --from-signed-esp) FROM_SIGNED_ESP=1; shift ;;
    --esp) ESP="${2:-/efi}"; ESP_EXPLICIT=1; shift 2 ;;
    --keydir) KEYDIR="${2:-/var/lib/yubiOS/secureboot}"; shift 2 ;;
    --oci-dir) OCI_DIR="${2:-/var/lib/yubiOS/oci}"; shift 2 ;;
    --check) CHECK_ONLY=1; shift ;;
    --resign-entries) RESIGN_ENTRIES_ONLY=1; shift ;;
    --drivers-only) DRIVERS_ONLY=1; shift ;;
    -h|--help)
      echo "usage: uki-sync-and-sign.sh [--reason R] [--kver KVER] [--kernel-image PATH] [--from-signed-esp] [--esp DIR] [--keydir DIR] [--oci-dir DIR] [--check] [--resign-entries|--drivers-only]"
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

# Explicit ESP (caller, unit tests): keep the historical /boot/efi, /boot fallback.
# Auto-detect: the real vfat ESP at /run/yubiOS/efi wins over the /boot bind view.
if [ "$ESP_EXPLICIT" = 1 ]; then
  _esp_cands=("$ESP" /boot/efi /boot)
else
  _esp_cands=(/run/yubiOS/efi /efi /boot/efi /boot)
  ESP=/efi
fi
for _esp_cand in "${_esp_cands[@]}"; do
  if [ -d "$_esp_cand/EFI" ]; then ESP="$_esp_cand"; break; fi
done
unset _esp_cands _esp_cand

# Temp files (UKI build, OCI stage tree, config/manifest scratch) are removed on
# every exit path, including a failed sign or an interrupted commit.
TMP_PATHS=()
cleanup_tmp_paths() {
  local t
  for t in ${TMP_PATHS[@]+"${TMP_PATHS[@]}"}; do
    [ -n "$t" ] && rm -rf -- "$t"
  done
  return 0
}
trap cleanup_tmp_paths EXIT

# OMN-210: one resolver (lib.sh) for libykcs11; a caller-set YUBIOS_PKCS11_LIB or
# PKCS11_PROVIDER_MODULE (CI SoftHSM) is kept. Nothing found: env left as it is.
yubiOS_pkcs11_env "" || true

resolve_kver() {
  if [ -n "$KVER" ]; then
    printf '%s\n' "$KVER"
    return 0
  fi
  local latest="" d
  for d in "$MODULES_DIR"/*/; do
    [ -d "$d" ] || continue
    latest="$(basename "$d")"
  done
  if [ -n "$latest" ]; then
    printf '%s\n' "$latest"
    return 0
  fi
  uname -r
}

resolve_composefs_digest() {
  local uki_file="${1:-}"
  if [ -n "${YUBIOS_COMPOSEFS_DIGEST:-}" ]; then
    printf '%s\n' "$YUBIOS_COMPOSEFS_DIGEST"
    return 0
  fi
  if [ -n "$uki_file" ]; then
    local bname
    bname="$(basename "$uki_file")"
    case "$bname" in
      bootc_composefs-*.efi)
        printf '%s\n' "${bname#bootc_composefs-}" | sed 's/\.efi$//'
        return 0
        ;;
    esac
  fi
  if [ -r "$PROC_CMDLINE" ]; then
    local cmd_cfs
    cmd_cfs="$(sed -nE 's/.*composefs\.digest=v[12]-sha(256|512)-[0-9]+:\??([0-9a-fA-F]+).*/\2/p' "$PROC_CMDLINE" | head -n1 || true)"
    [ -z "$cmd_cfs" ] && cmd_cfs="$(sed -nE 's/.*composefs=\??([0-9a-fA-F]+).*/\1/p' "$PROC_CMDLINE" | head -n1 || true)"
    if [ -n "$cmd_cfs" ]; then
      printf '%s\n' "$cmd_cfs"
      return 0
    fi
  fi
  if command -v bootc >/dev/null 2>&1 && [ -n "${YUBIOS_ROOTFS_FOR_DIGEST:-}" ] && [ -d "${YUBIOS_ROOTFS_FOR_DIGEST}" ]; then
    local bc_cfs
    bc_cfs="$(bootc container compute-composefs-digest "${YUBIOS_ROOTFS_FOR_DIGEST}" 2>/dev/null | sed 's/^v1-sha512-12://' | tr -d '[:space:]' || true)"
    if [ -n "$bc_cfs" ]; then
      printf '%s\n' "$bc_cfs"
      return 0
    fi
  fi
  local existing_bootc
  for existing_bootc in "$ESP"/EFI/Linux/bootc/bootc_composefs-*.efi; do
    if [ -f "$existing_bootc" ]; then
      basename "$existing_bootc" .efi | sed 's/^bootc_composefs-//'
      return 0
    fi
  done
  if [ -n "$uki_file" ] && [ -f "$uki_file" ]; then
    if command -v fsverity >/dev/null 2>&1; then
      local fsv
      fsv="$(fsverity digest "$uki_file" 2>/dev/null | awk '{print $1}' || true)"
      if [ -n "$fsv" ]; then
        printf '%s\n' "$fsv"
        return 0
      fi
    fi
    sha512sum "$uki_file" | awk '{print $1}'
    return 0
  fi
  printf '%s\n' "0000000000000000000000000000000000000000000000000000000000000000"
}

ensure_initramfs_same_fs() {
  local kver="$1"
  local mod_dir="$MODULES_DIR/$kver"
  [ -d "$mod_dir" ] || return 0
  local initrd="$mod_dir/initramfs.img"
  local vmlinuz="${KERNEL_IMAGE:-$mod_dir/vmlinuz}"
  if [ ! -s "$initrd" ] || { [ -f "$vmlinuz" ] && [ "$vmlinuz" -nt "$initrd" ]; }; then
    if command -v dracut >/dev/null 2>&1; then
      local tmp_initrd="$mod_dir/.initramfs.img.tmp.$$"
      yubiOS_log "Generating same-FS initramfs for $kver at $tmp_initrd (avoids cross-device EXDEV)"
      dracut --no-hostonly --force --kver "$kver" "$tmp_initrd"
      mv -f "$tmp_initrd" "$initrd"
    fi
  fi
}

# kargs from bootc kargs.d (*.toml, sorted), honouring match-architectures. Prints
# one argument per line. Source dir: YUBIOS_KARGS_DIR, else the staged rootfs,
# else /usr/lib/bootc/kargs.d.
kargs_from_kargs_d() {
  local dir="${YUBIOS_KARGS_DIR:-}" f
  if [ -z "$dir" ]; then
    if [ -n "${YUBIOS_ROOTFS_FOR_UKIFY:-}" ] && [ -d "${YUBIOS_ROOTFS_FOR_UKIFY}/usr/lib/bootc/kargs.d" ]; then
      dir="${YUBIOS_ROOTFS_FOR_UKIFY}/usr/lib/bootc/kargs.d"
    else
      dir=/usr/lib/bootc/kargs.d
    fi
  fi
  for f in "$dir"/*.toml; do
    [ -f "$f" ] || continue
    awk -v arch="$ARCH" '
      function strip(l) { sub(/#.*/, "", l); return l }
      { line = strip($0) }
      line ~ /^[[:space:]]*match-architectures[[:space:]]*=/ {
        archs = line; sub(/^[^=]*=/, "", archs)
        if (archs !~ ("\"" arch "\"")) skip = 1
        next
      }
      line ~ /^[[:space:]]*kargs[[:space:]]*=/ { inside = 1; sub(/^[^=]*=/, "", line) }
      inside {
        while (match(line, /"[^"]*"/)) { out[++n] = substr(line, RSTART + 1, RLENGTH - 2); line = substr(line, RSTART + RLENGTH) }
        if (line ~ /\]/) inside = 0
      }
      END { if (!skip) for (i = 1; i <= n; i++) print out[i] }
    ' "$f"
  done
}

# Fallback-UKI cmdline: kargs.d verbatim (what bootc boots), plus the composefs
# arguments for the target digest. Keeps root=LABEL=yubiOS-root,
# systemd.show_status=1 and (aarch64) rd.driver.pre=tee,optee,tpm_ftpm_tee even if
# kargs.d is missing. Never adds or removes plymouth/quiet/splash arguments.
collect_kargs() {
  local cfs_digest="$1" a cfsargs="" args=""
  local -a list=()
  mapfile -t list < <(kargs_from_kargs_d)
  if [ "${#list[@]}" -eq 0 ]; then
    yubiOS_log "kargs.d not found; using the built-in yubiOS kargs" >&2
    list=(root=LABEL=yubiOS-root rw fsck.repair=yes selinux=0 "rd.driver.pre=tee,optee,tpm_ftpm_tee" ima_policy=tcb ima_hash=sha256 rd.luks=1 "rd.luks.options=fido2-device=auto,fido2-with-client-pin=yes,fido2-with-user-presence=yes" audit=0 splash quiet systemd.show_status=1 no_console_suspend)
    [ "$ARCH" = x86_64 ] && list=("${list[@]/rd.driver.pre=tee,optee,tpm_ftpm_tee/rd.driver.pre=tpm_tis,tpm_crb}")
  fi
  for a in "${list[@]}"; do
    case "$a" in composefs=*|composefs.digest=*) continue ;; esac
    args="${args:+$args }$a"
  done
  case " $args " in *" root="*) ;; *) args="root=LABEL=yubiOS-root $args" ;; esac
  case " $args " in *" systemd.show_status="*) ;; *) args="$args systemd.show_status=1" ;; esac
  if [ "$ARCH" = aarch64 ]; then
    case " $args " in *" rd.driver.pre="*) ;; *) args="$args rd.driver.pre=tee,optee,tpm_ftpm_tee" ;; esac
  fi
  if [ -r "$PROC_CMDLINE" ]; then
    cfsargs="$(tr ' ' '\n' < "$PROC_CMDLINE" | grep -E '^composefs(\.digest)?=' | tr '\n' ' ' | sed 's/ *$//' || true)"
  fi
  case "$cfsargs" in
    *"$cfs_digest"*) ;;
    *) cfsargs="composefs=${cfs_digest}" ;;
  esac
  printf '%s %s\n' "$args" "$cfsargs"
}

build_uki_for_kver() {
  local kver="$1"
  local cfs_digest="$2"
  local out_uki="$3"
  local mod_dir="$MODULES_DIR/$kver"
  local vmlinuz="${KERNEL_IMAGE:-$mod_dir/vmlinuz}"
  local initrd="$mod_dir/initramfs.img"

  ensure_initramfs_same_fs "$kver"

  local splash_bmp="${YUBIOS_SPLASH_BMP:-/usr/share/yubiOS/splash/yubios-owner-orbit.bmp}"
  local -a dtb_ukify=()
  if [ "$ARCH" = "aarch64" ]; then
    local dtb_root="$mod_dir"
    if [ -n "${YUBIOS_ROOTFS_FOR_UKIFY:-}" ] && [ -d "${YUBIOS_ROOTFS_FOR_UKIFY}/usr/lib/modules/$kver" ]; then
      dtb_root="${YUBIOS_ROOTFS_FOR_UKIFY}/usr/lib/modules/$kver"
    fi
    local dtb_cand
    for dtb_cand in "$dtb_root/dtb/rockchip/rk3399-rockpro64.dtb" "$dtb_root/dtb/rockchip/rk3588-rock-5b.dtb"; do
      if [ -s "$dtb_cand" ]; then
        dtb_ukify+=("--devicetree-auto=$dtb_cand")
      else
        yubiOS_milestone "UKI_DTB_MISSING dtb=$dtb_cand (the UKI will not carry this board's .dtbauto)" >&2
      fi
    done
  fi
  if [ -n "${YUBIOS_ROOTFS_FOR_UKIFY:-}" ] && [ -d "${YUBIOS_ROOTFS_FOR_UKIFY}" ] && command -v bootc >/dev/null 2>&1; then
    local -a extra_ukify=()
    [ "${#dtb_ukify[@]}" -gt 0 ] && extra_ukify+=("${dtb_ukify[@]}")
    [ -f "$splash_bmp" ] && extra_ukify+=(--splash "$splash_bmp")
    if bootc container ukify --rootfs "${YUBIOS_ROOTFS_FOR_UKIFY}" -- ${extra_ukify[@]+"${extra_ukify[@]}"} --output "$out_uki" 2>/dev/null; then
      return 0
    fi
  fi

  if command -v ukify >/dev/null 2>&1 && [ -f "$vmlinuz" ] && [ -f "$initrd" ]; then
    local kargs
    kargs="$(collect_kargs "$cfs_digest")"
    yubiOS_milestone "UKI_FALLBACK_CMDLINE kver=$kver cmdline=$kargs" >&2
    local -a ukify_args=(build --linux "$vmlinuz" --initrd "$initrd")
    [ "${#dtb_ukify[@]}" -gt 0 ] && ukify_args+=("${dtb_ukify[@]}")
    ukify_args+=(--cmdline "$kargs" --uname "$kver" --output "$out_uki")
    [ -f "$OS_RELEASE" ] && ukify_args+=(--os-release "@$OS_RELEASE")
    [ -f "$splash_bmp" ] && ukify_args+=(--splash "$splash_bmp")
    ukify "${ukify_args[@]}"
    return 0
  fi

  # Copying an arbitrary ESP binary would retain its old kernel and root.
  yubiOS_log "Cannot build UKI for $kver: need ukify, vmlinuz and initrd"
  return 1
}

# True when PE $1 verifies against an owner db certificate (primary or backup).
owner_verifies() {
  local c
  for c in "$KEYDIR/db.crt" "$KEYDIR/db-backup.crt"; do
    [ -f "$c" ] || continue
    sbverify --cert "$c" "$1" >/dev/null 2>&1 && return 0
  done
  return 1
}

sign_and_verify_pe() {
  local pe_path="$1" expected="${2:-}"
  local signer_tag="unsigned"
  if [ -f "$KEYDIR/db.crt" ]; then
    for tool in ykman systemd-sbsign sbverify; do
      command -v "$tool" >/dev/null 2>&1 || { yubiOS_log "missing signing tool: $tool" >&2; return 1; }
    done
    mkdir -p "$KEYDIR"
    # Fresh slot 9a export every run (never a cached slot9a-pub.pem): the inserted
    # key may be the primary (db.crt) or the OMN-210 backup (db-backup.crt).
    local sel sign_cert="$KEYDIR/db.crt" sign_uri="$SB_KEY_URI" tag=db probe
    if sel="$(yubiOS_select_db_signer "$KEYDIR")"; then
      sign_cert="$(printf '%s\n' "$sel" | cut -f1)"
      sign_uri="$(printf '%s\n' "$sel" | cut -f2)"
      tag="$(printf '%s\n' "$sel" | cut -f3)"
    elif [ -f "$KEYDIR/db-backup.crt" ]; then
      yubiOS_log "Inserted YubiKey slot 9a matches neither db.crt nor db-backup.crt; refusing to sign $pe_path" >&2
      return 1
    elif yubiOS_slot9a_mismatch "$KEYDIR/db.crt"; then
      yubiOS_log "Inserted YubiKey slot 9a does not match db.crt (no backup enrolled); refusing to sign $pe_path" >&2
      return 1
    else
      probe="$(mktemp "$KEYDIR/.slot9a-probe-XXXXXX.pem")"
      if ! ykman piv keys export 9a "$probe" >/dev/null 2>&1; then
        rm -f "$probe"
        yubiOS_log "No key in PIV slot 9a; cannot sign $pe_path" >&2
        return 1
      fi
      rm -f "$probe"
    fi
    local tmp_signed
    tmp_signed="$(mktemp "$KEYDIR/signed-uki-XXXXXX.efi")" || return 1
    # Callers use this function in conditionals, where Bash disables errexit.
    yubiOS_log "Signing $(basename "$pe_path") with U2F/HSM PIV slot 9a $tag key ($sign_uri)" >&2
    if ! systemd-sbsign sign \
      --private-key "$sign_uri" \
      --private-key-source "provider:pkcs11" \
      --certificate "$sign_cert" \
      --certificate-source file \
      --output "$tmp_signed" \
      "$pe_path"; then
      rm -f "$tmp_signed"
      yubiOS_log "Signing failed for $pe_path" >&2
      return 1
    fi
    if ! sbverify --cert "$sign_cert" "$tmp_signed" >/dev/null; then
      rm -f "$tmp_signed"
      yubiOS_log "Signature verification against $sign_cert failed for $pe_path" >&2
      return 1
    fi
    if [[ -n "$expected" ]] && ! "$BINDING" "$expected" "$tmp_signed" "$COMPOSEFS_REPO"; then
      rm -f "$tmp_signed"
      return 1
    fi
    mv -f "$tmp_signed" "$pe_path" || { rm -f "$tmp_signed"; return 1; }
    signer_tag="piv-slot-9a"
    [ "$tag" = db ] || signer_tag="piv-slot-9a:$tag"
  elif [ -f "$ENROLLED_MARK" ]; then
    yubiOS_log "System is marked enrolled ($ENROLLED_MARK) but $KEYDIR/db.crt is missing; refusing unsigned UKI update" >&2
    return 1
  else
    yubiOS_log "Setup mode (db.crt not enrolled yet); staging unsigned UKI in local OCI store" >&2
  fi
  printf '%s\n' "$signer_tag"
}

# Keep ESP/EFI/systemd/drivers populated with the image's systemd-boot drivers (the
# yubios-ima-mokvar driver hands the IMA CA to the kernel via LINUX_EFI_MOK_VARIABLE_TABLE).
# Owner-enrolled (db.crt present): sign the unsigned CA-patched copy with PIV slot 9a unless the
# ESP copy already verifies against db.crt. Not enrolled: copy the CI-signed driver if missing.
# --from-signed-esp (called by enroll-sb.sh resign, which already signed the drivers): copy only.
# OMN-212: YUBIOS_FORCE_DRIVER_SYNC=1 re-signs even when the ESP copy already verifies. An
# owner-signed driver from the booted build verifies too, but it carries the booted build's IMA
# CA. yubiOS-upgrade upgrade/rollback sets it together with YUBIOS_IMA_DIR (and
# YUBIOS_SDBOOT_DRIVERS_DIR) pointing into the target deployment's read-only root, so the ESP
# gets the CA of the deployment that boots next.
sync_sdboot_drivers_to_esp() {
  local src_dir="${YUBIOS_SDBOOT_DRIVERS_DIR:-/usr/lib/systemd/boot/efi/drivers}"
  local ima_dir="${YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima}"
  local force="${YUBIOS_FORCE_DRIVER_SYNC:-0}"
  local f name dst tmp signed_hash
  # An attended deployment requests just its native driver. FD 3 carries the
  # digest of the freshly signed bytes, separate from logs and PIN prompts.
  local receipt_for="${YUBIOS_IMA_RECEIPT_FOR:-}"
  [ -d "$src_dir" ] || return 0
  mkdir -p "$ESP/EFI/systemd/drivers" || return 1
  for f in "$src_dir"/*.efi; do
    [ -f "$f" ] || continue
    name="$(basename "$f")"
    dst="$ESP/EFI/systemd/drivers/$name"
    if [[ -n "$receipt_for" ]]; then
      [[ "$name" == "$receipt_for" && -s "$ima_dir/$name.patched" ]] || continue
    fi
    if [ "$FROM_SIGNED_ESP" != "1" ] && [ -f "$KEYDIR/db.crt" ] && [ -f "$ima_dir/$name.patched" ]; then
      if [ "$force" != 1 ] && [ -f "$dst" ] && owner_verifies "$dst"; then
        continue
      fi
      tmp="$(mktemp "$KEYDIR/signed-drv-XXXXXX.efi")" || return 1
      TMP_PATHS+=("$tmp")
      if ! cp -f "$ima_dir/$name.patched" "$tmp" || ! sign_and_verify_pe "$tmp" >/dev/null; then
        yubiOS_log "Could not sign systemd-boot driver $name; leaving $dst unchanged" >&2
        return 1
      fi
      if [[ -n "$receipt_for" ]]; then
        signed_hash="$(sha256sum < "$tmp")" || return 1
      fi
      mv -fT "$tmp" "$dst" || return 1
      yubiOS_log "Signed systemd-boot driver $name onto $dst"
      if [[ -n "$receipt_for" ]]; then
        printf '%s\n' "${signed_hash%% *}" >&3 || return 1
      elif [[ "$force" == 1 && "$name" == yubios-ima-mokvar-*.efi ]]; then
        owner_verifies "$dst" || return 1
        yubiOS_milestone "IMA_DRIVER_SYNCED name=$name src=$ima_dir/$name.patched"
      fi
    elif [ ! -f "$dst" ]; then
      cp -f "$f" "$dst" || return 1
      yubiOS_log "Staged systemd-boot driver $name onto $dst"
    fi
  done
}

commit_to_local_oci_repo() {
  local signed_uki="$1"
  local kver="$2"
  local cfs_digest="$3"
  local signer_tag="$4"

  # If /var/home is a mounted persistent volume (lvm-yubios--root) and OCI_DIR is the default
  # /var/lib/yubiOS/oci path, mirror/store under /var/home/.yubios-oci when /var/lib is transient.
  mkdir -p "$OCI_DIR/blobs/sha256" "$OCI_DIR/composefs"
  printf '{"imageLayoutVersion":"1.0.0"}\n' > "$OCI_DIR/oci-layout"

  local cfs_uki="$OCI_DIR/composefs/bootc_composefs-${cfs_digest}.efi"
  cp -f "$signed_uki" "$cfs_uki"

  # Build a reproducible single-layer tar.gz matching the Containerfile uki/prefinal layout:
  #   boot/EFI/Linux/<kver>.efi
  #   boot/EFI/Linux/bootc/bootc_composefs-<cfs_digest>.efi
  #   usr/lib/yubiOS/uki/yubios.efi
  local stage_tree
  stage_tree="$(mktemp -d "$OCI_DIR/.stage-XXXXXX")"
  TMP_PATHS+=("$stage_tree" "$OCI_DIR/.config-tmp.json" "$OCI_DIR/.manifest-tmp.json")
  mkdir -p "$stage_tree/boot/EFI/Linux/bootc" "$stage_tree/usr/lib/yubiOS/uki"
  cp -f "$signed_uki" "$stage_tree/boot/EFI/Linux/${kver}.efi"
  cp -f "$signed_uki" "$stage_tree/boot/EFI/Linux/bootc/bootc_composefs-${cfs_digest}.efi"
  cp -f "$signed_uki" "$stage_tree/usr/lib/yubiOS/uki/yubios.efi"

  local epoch="${SOURCE_DATE_EPOCH:-1700000000}"
  find "$stage_tree" -exec touch -h -d "@${epoch}" {} + 2>/dev/null || true

  local layer_tar="$stage_tree/layer.tar"
  local layer_tgz="$stage_tree/layer.tar.gz"
  tar --sort=name --mtime="@${epoch}" --owner=0 --group=0 --numeric-owner -cf "$layer_tar" \
    -C "$stage_tree" boot usr 2>/dev/null || tar -cf "$layer_tar" -C "$stage_tree" boot usr
  gzip -n -c "$layer_tar" > "$layer_tgz"

  local diff_id layer_sha layer_size
  diff_id="$(sha256sum "$layer_tar" | awk '{print $1}')"
  layer_sha="$(sha256sum "$layer_tgz" | awk '{print $1}')"
  layer_size="$(wc -c < "$layer_tgz" | tr -d '[:space:]')"
  mv -f "$layer_tgz" "$OCI_DIR/blobs/sha256/$layer_sha"
  rm -rf "$stage_tree"

  local uki_sha256
  uki_sha256="$(sha256sum "$signed_uki" | awk '{print $1}')"
  local go_arch="arm64"
  case "$ARCH" in
    x86_64) go_arch="amd64" ;;
    aarch64|arm64) go_arch="arm64" ;;
  esac

  local cfg_file="$OCI_DIR/.config-tmp.json"
  cat > "$cfg_file" <<EOF_CFG
{"architecture":"${go_arch}","os":"linux","config":{"Cmd":["/sbin/init"],"Labels":{"containers.bootc":"1","ostree.bootable":"true","org.yubios.uki.kver":"${kver}","org.yubios.uki.composefs":"${cfs_digest}","org.yubios.uki.sha256":"${uki_sha256}","org.yubios.uki.signer":"${signer_tag}","org.yubios.uki.reason":"${REASON}"}},"rootfs":{"type":"layers","diff_ids":["sha256:${diff_id}"]},"history":[{"created":"2026-01-01T00:00:00Z","created_by":"yubiOS uki-sync-and-sign.sh (${REASON})"}]}
EOF_CFG
  local cfg_sha cfg_size
  cfg_sha="$(sha256sum "$cfg_file" | awk '{print $1}')"
  cfg_size="$(wc -c < "$cfg_file" | tr -d '[:space:]')"
  mv -f "$cfg_file" "$OCI_DIR/blobs/sha256/$cfg_sha"

  local manifest_file="$OCI_DIR/.manifest-tmp.json"
  cat > "$manifest_file" <<EOF_MAN
{"schemaVersion":2,"mediaType":"application/vnd.oci.image.manifest.v1+json","config":{"mediaType":"application/vnd.oci.image.config.v1+json","digest":"sha256:${cfg_sha}","size":${cfg_size}},"layers":[{"mediaType":"application/vnd.oci.image.layer.v1.tar+gzip","digest":"sha256:${layer_sha}","size":${layer_size}}],"annotations":{"containers.bootc":"1","ostree.bootable":"true","org.yubios.uki.kver":"${kver}","org.yubios.uki.composefs":"${cfs_digest}","org.yubios.uki.sha256":"${uki_sha256}","org.yubios.uki.signer":"${signer_tag}"}}
EOF_MAN
  local man_sha man_size
  man_sha="$(sha256sum "$manifest_file" | awk '{print $1}')"
  man_size="$(wc -c < "$manifest_file" | tr -d '[:space:]')"
  mv -f "$manifest_file" "$OCI_DIR/blobs/sha256/$man_sha"

  cat > "$OCI_DIR/index.json" <<EOF_IDX
{"schemaVersion":2,"mediaType":"application/vnd.oci.image.index.v1+json","manifests":[{"mediaType":"application/vnd.oci.image.manifest.v1+json","digest":"sha256:${man_sha}","size":${man_size},"platform":{"architecture":"${go_arch}","os":"linux"},"annotations":{"org.opencontainers.image.ref.name":"yubios-local:latest"}},{"mediaType":"application/vnd.oci.image.manifest.v1+json","digest":"sha256:${man_sha}","size":${man_size},"platform":{"architecture":"${go_arch}","os":"linux"},"annotations":{"org.opencontainers.image.ref.name":"yubios-local:${kver}"}},{"mediaType":"application/vnd.oci.image.manifest.v1+json","digest":"sha256:${man_sha}","size":${man_size},"platform":{"architecture":"${go_arch}","os":"linux"},"annotations":{"org.opencontainers.image.ref.name":"yubios-uki:${cfs_digest}"}}]}
EOF_IDX

  cat > "$OCI_DIR/last-deployed.json" <<EOF_LAST
{"transport":"oci:${OCI_DIR}:yubios-local:latest","manifest_digest":"sha256:${man_sha}","layer_digest":"sha256:${layer_sha}","composefs_digest":"${cfs_digest}","kver":"${kver}","uki_sha256":"${uki_sha256}","signer":"${signer_tag}","reason":"${REASON}"}
EOF_LAST

  yubiOS_log "Committed signed UKI to local composefs OCI repository: oci:${OCI_DIR}:yubios-local:latest (manifest sha256:${man_sha}, composefs=${cfs_digest})"
  prune_local_oci_repo "$cfs_digest"
}

# BLS entry directories: the ESP's live and staged entries, plus /boot's entries
# when that is a separate directory (ext4 /sysroot/boot on yubiOS hardware).
bls_entry_dirs() {
  printf '%s\n' "$ESP/loader/entries" "$ESP/loader/entries.staged"
  if [ -d "$BOOT_ENTRIES_DIR" ] && [ "$(readlink -f "$BOOT_ENTRIES_DIR")" != "$(readlink -f "$ESP/loader/entries")" ]; then
    printf '%s\n' "$BOOT_ENTRIES_DIR"
  fi
}

# Composefs digests named by any BLS entry (uki/efi path or composefs= option).
referenced_cfs_digests() {
  local d conf
  while IFS= read -r d; do
    for conf in "$d"/*.conf; do
      [ -f "$conf" ] || continue
      grep -oE 'bootc_composefs-[0-9A-Za-z]+\.efi' "$conf" | sed -e 's/^bootc_composefs-//' -e 's/\.efi$//' || true
      grep -oE '(^|[[:space:]])composefs=\??[0-9A-Fa-f]+' "$conf" | sed -E 's/.*composefs=\??//' || true
    done
  done < <(bls_entry_dirs)
  return 0
}

# Keep-set for blobs/sha256: every manifest index.json names, plus its config and
# layers. Prints one hex digest per line.
oci_referenced_blobs() {
  local idx="$OCI_DIR/index.json"
  [ -f "$idx" ] || return 1
  if command -v python3 >/dev/null 2>&1; then
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - "$OCI_DIR" <<'PY_KEEP'
import json, os, sys
root = sys.argv[1]
blobs = os.path.join(root, "blobs", "sha256")
keep = set()
def hexd(d):
    return d.split(":", 1)[1] if isinstance(d, str) and d.startswith("sha256:") else None
idx = json.load(open(os.path.join(root, "index.json")))
for m in idx.get("manifests", []):
    h = hexd(m.get("digest"))
    if not h:
        continue
    keep.add(h)
    p = os.path.join(blobs, h)
    if not os.path.isfile(p):
        continue
    man = json.load(open(p))
    c = hexd((man.get("config") or {}).get("digest"))
    if c:
        keep.add(c)
    for layer in man.get("layers") or []:
        h2 = hexd(layer.get("digest"))
        if h2:
            keep.add(h2)
for h in sorted(keep):
    print(h)
PY_KEEP
    return $?
  fi
  if command -v jq >/dev/null 2>&1; then
    local m
    for m in $(jq -r '.manifests[].digest' "$idx" | sed 's/^sha256://'); do
      printf '%s\n' "$m"
      [ -f "$OCI_DIR/blobs/sha256/$m" ] || continue
      jq -r '.config.digest, .layers[].digest' "$OCI_DIR/blobs/sha256/$m" | sed 's/^sha256://'
    done
    return 0
  fi
  return 1
}

# Garbage-collect the local OCI repository after a commit (ADR-039): drop blobs no
# manifest in index.json references and bootc_composefs-<d>.efi copies whose <d>
# is neither the current digest nor named by a live or staged BLS entry.
prune_local_oci_repo() {
  local current="$1" keep f name d removed=0
  local -A keep_blob=() keep_cfs=()
  if keep="$(oci_referenced_blobs)"; then
    while IFS= read -r d; do [ -n "$d" ] && keep_blob["$d"]=1; done <<< "$keep"
    for f in "$OCI_DIR"/blobs/sha256/*; do
      [ -f "$f" ] || continue
      name="$(basename "$f")"
      [ -n "${keep_blob[$name]:-}" ] && continue
      rm -f -- "$f"
      removed=$((removed + 1))
    done
  else
    yubiOS_log "OCI GC: neither python3 nor jq can read $OCI_DIR/index.json; blobs left as-is" >&2
  fi
  keep_cfs["$current"]=1
  while IFS= read -r d; do [ -n "$d" ] && keep_cfs["$d"]=1; done < <(referenced_cfs_digests)
  for f in "$OCI_DIR"/composefs/bootc_composefs-*.efi; do
    [ -f "$f" ] || continue
    name="$(basename "$f" .efi)"
    name="${name#bootc_composefs-}"
    [ -n "${keep_cfs[$name]:-}" ] && continue
    rm -f -- "$f"
    removed=$((removed + 1))
  done
  yubiOS_log "OCI GC: removed $removed unreferenced file(s) from $OCI_DIR"
}

# BLS entries that reference a UKI path ("uki" or "efi" key), one "<conf>\t<path>" per
# line: live entries first, then bootc's staged pair in loader/entries.staged/.
bls_entry_ukis() {
  local conf p
  for conf in "$ESP"/loader/entries/*.conf "$ESP"/loader/entries.staged/*.conf; do
    [ -f "$conf" ] || continue
    p="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$conf")"
    [ -n "$p" ] && printf '%s\t%s\n' "$conf" "$p"
  done
  return 0
}

deploy_uki_to_esp_and_bls() {
  local signed_uki="$1"
  local kver="$2"
  local cfs_digest="$3"

  local os_id="yubios"
  local version="0"
  if [ -r "$OS_RELEASE" ]; then
    version="$(awk -F'"' '/^VERSION_ID=/{print $2;exit}' "$OS_RELEASE" 2>/dev/null || true)"
    [ -z "$version" ] && version="$(awk -F= '/^VERSION_ID=/{gsub(/"/,"",$2);print $2;exit}' "$OS_RELEASE" 2>/dev/null || true)"
  fi
  version="${version:-0}"

  mkdir -p "$ESP/EFI/Linux/bootc" "$ESP/loader/entries"
  local rel_uki="/EFI/Linux/bootc/bootc_composefs-${cfs_digest}.efi"
  local target_uki="$ESP$rel_uki"
  if [ "$signed_uki" != "$target_uki" ]; then
    cp -f "$signed_uki" "$target_uki"
  fi

  local base="bootc_${os_id//-/_}-${version}"
  local entry_conf="$ESP/loader/entries/${base}-1.conf"
  local rollback_conf="$ESP/loader/entries/${base}-2.conf"

  # bootc already owns an entry for this digest: the UKI was re-signed in place
  # above; leave bootc's BLS entries exactly as bootc wrote them.
  local line conf path owned=""
  while IFS=$'\t' read -r conf path; do
    [ -n "$conf" ] || continue
    case "$(basename "$conf")" in "${base}"-[12].conf) continue ;; esac
    [ "$path" = "$rel_uki" ] && owned="$conf"
  done < <(bls_entry_ukis)
  if [ -n "$owned" ]; then
    yubiOS_log "Deployed signed UKI to $target_uki; bootc entry $owned already references it (left untouched)"
    return 0
  fi

  # Keep the A/B fallback: the entry we are about to replace becomes -2.conf when it
  # points at a different UKI that still exists on the ESP.
  if [ -f "$entry_conf" ]; then
    local prev
    prev="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$entry_conf")"
    if [ -n "$prev" ] && [ "$prev" != "$rel_uki" ] && [ -f "$ESP$prev" ]; then
      sed -e 's/^sort-key .*/sort-key bootc-'"${os_id}"'-2/' \
          -e '/^title /{/(rollback)$/!s/$/ (rollback)/}' "$entry_conf" > "$rollback_conf.tmp"
      mv -f "$rollback_conf.tmp" "$rollback_conf"
      yubiOS_log "Preserved previous UKI entry as $(basename "$rollback_conf") (uki $prev)"
    fi
  fi
  cat > "$entry_conf.tmp" <<EOF_BLS
title ${os_id} ${version} (${kver}, bootc, uki)
version ${kver}
uki ${rel_uki}
sort-key bootc-${os_id}-1
EOF_BLS
  mv -f "$entry_conf.tmp" "$entry_conf"
  if [ -d /run/yubiOS/efi/loader/entries ] && [ "$ESP" != "/run/yubiOS/efi" ]; then
    cp -f "$entry_conf" "/run/yubiOS/efi/loader/entries/$(basename "$entry_conf")" 2>/dev/null || true
  fi
  # Repoint ostree-1.conf only when the UKI it names is gone (never clobber a live entry).
  if [ -f "$ESP/loader/entries/ostree-1.conf" ]; then
    line="$(awk '$1 == "uki" {print $2; exit}' "$ESP/loader/entries/ostree-1.conf")"
    if [ -n "$line" ] && [ ! -f "$ESP$line" ]; then
      sed -i "s|^uki .*|uki ${rel_uki}|" "$ESP/loader/entries/ostree-1.conf" 2>/dev/null || true
    fi
  fi

  if [ "${YUBIOS_BOOTC_SWITCH_LOCAL_OCI:-0}" = "1" ] && command -v bootc >/dev/null 2>&1; then
    bootc switch --transport oci "$OCI_DIR:yubios-local:latest" 2>/dev/null || true
  fi
  yubiOS_log "Deployed signed UKI to $target_uki and updated Type2 BLSConfig $entry_conf"
}

# Every UKI a BLS entry references (booted, staged, rollback) must verify against an
# owner cert. --check: report only (exit 10 when something is pending). Otherwise
# re-sign each pending UKI in place (attended: PIN + touch).
check_or_resign_entry_ukis() {
  local mode="$1" conf path f pending=0 digest
  local -A seen=()
  [ -f "$KEYDIR/db.crt" ] || { [ "$mode" = check ] && return 0; yubiOS_log "db.crt missing; nothing to re-sign" >&2; return 1; }
  while IFS=$'\t' read -r conf path; do
    [ -n "$conf" ] || continue
    f="$ESP$path"
    digest="$(basename "$f" .efi)"
    digest="${digest#bootc_composefs-}"
    # During attended upgrades validate the payload even when it already
    # carries an owner signature. A PE signature cannot change its cmdline.
    if [[ "$RESIGN_ENTRIES_ONLY" == 1 ]]; then
      if [[ "$path" != "/EFI/Linux/bootc/bootc_composefs-$digest.efi" || ! -f "$f" ]] ||
         ! "$BINDING" "$digest" "$f" "$COMPOSEFS_REPO"; then
        yubiOS_log "UKI_BINDING_FAIL entry=$(basename "$conf") path=$path" >&2
        return 1
      fi
    fi
    [ -f "$f" ] || continue
    # A staged entry and a live entry can name the same UKI: handle it once.
    [ -n "${seen[$f]:-}" ] && continue
    seen["$f"]=1
    owner_verifies "$f" && continue
    pending=$((pending + 1))
    if [ "$mode" = check ]; then
      yubiOS_milestone "UKI_RESIGN_PENDING entry=$(basename "$conf") digest=$digest run: sudo yubiOS-upgrade resign"
      continue
    fi
    local expected=""
    [[ "$RESIGN_ENTRIES_ONLY" == 1 ]] && expected="$digest"
    if sign_and_verify_pe "$f" "$expected" >/dev/null; then
      yubiOS_milestone "UKI_RESIGNED entry=$(basename "$conf") digest=$digest"
    else
      yubiOS_log "Could not re-sign $f (entry $(basename "$conf"))" >&2
      return 1
    fi
  done < <(bls_entry_ukis)
  if [ "$mode" = check ]; then
    [ "$pending" -eq 0 ] && { yubiOS_milestone "UKI_SIGNATURES_OK esp=$ESP"; return 0; }
    return 10
  fi
  return 0
}

main() {
  # Exit 11 distinguishes a driver error from a UKI signing failure.
  local kver driver_rc=0
  if [ "$CHECK_ONLY" = 1 ]; then
    local rc=0
    check_or_resign_entry_ukis check || rc=$?
    exit "$rc"
  fi
  if [[ "$RESIGN_ENTRIES_ONLY" = 1 || "$DRIVERS_ONLY" = 1 ]]; then
    # The RPM path has already verified the exact signed UKI from the OCI.
    # Do not re-sign a different live or staged entry during its driver sync.
    if [[ "$DRIVERS_ONLY" != 1 ]]; then check_or_resign_entry_ukis resign || exit 1; fi
    sync_sdboot_drivers_to_esp || driver_rc=11
    sync -f "$ESP" 2>/dev/null || sync
    exit "$driver_rc"
  fi
  kver="$(resolve_kver)"

  if [ "$FROM_SIGNED_ESP" = "1" ]; then
    local found_uki="" f
    for f in "$ESP"/EFI/Linux/bootc/*.efi "$ESP"/EFI/Linux/*.efi; do
      if [ -f "$f" ]; then
        found_uki="$f"
        break
      fi
    done
    [ -n "$found_uki" ] || { yubiOS_log "No signed UKI found on $ESP to commit"; exit 1; }
    local cfs_digest
    cfs_digest="$(resolve_composefs_digest "$found_uki")"
    local signer_tag="unsigned"
    [ -f "$KEYDIR/db.crt" ] && signer_tag="piv-slot-9a"
    commit_to_local_oci_repo "$found_uki" "$kver" "$cfs_digest" "$signer_tag"
    deploy_uki_to_esp_and_bls "$found_uki" "$kver" "$cfs_digest"
    sync_sdboot_drivers_to_esp || true
    exit 0
  fi

  mkdir -p "$OCI_DIR"
  local staged_uki
  staged_uki="$(mktemp "$OCI_DIR/.uki-build-XXXXXX.efi")"
  TMP_PATHS+=("$staged_uki")
  local cfs_digest
  cfs_digest="$(resolve_composefs_digest "")"

  if ! build_uki_for_kver "$kver" "$cfs_digest" "$staged_uki"; then
    rm -f "$staged_uki"
    exit 1
  fi

  if [ "$cfs_digest" = "0000000000000000000000000000000000000000000000000000000000000000" ]; then
    cfs_digest="$(resolve_composefs_digest "$staged_uki")"
  fi

  local signer_tag
  if ! signer_tag="$(sign_and_verify_pe "$staged_uki" | tail -n1)"; then
    rm -f "$staged_uki"
    exit 1
  fi

  commit_to_local_oci_repo "$staged_uki" "$kver" "$cfs_digest" "$signer_tag"
  deploy_uki_to_esp_and_bls "$staged_uki" "$kver" "$cfs_digest"
  rm -f "$staged_uki"
  sync_sdboot_drivers_to_esp || driver_rc=11
  # The rollback/staged entries must stay bootable under the owner db as well.
  if [ "$signer_tag" != unsigned ]; then
    check_or_resign_entry_ukis resign || exit 1
  fi
  sync -f "$ESP" 2>/dev/null || true
  return "$driver_rc"
}

main "$@"
