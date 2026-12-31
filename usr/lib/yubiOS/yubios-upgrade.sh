#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/yubios-upgrade.sh (/usr/bin/yubiOS-upgrade), OMN-212.
# Attended owner flow for bootc upgrade -> owner re-sign -> reboot -> rollback.
#
#   status        booted / staged / rollback digests, who signed each BLS UKI
#                 (live and loader/entries.staged/), boot-counter state
#   layer FILE.rpm [FILE.rpm ...]   add signed local RPMs to a copy of the
#                 booted registry image, owner-sign and stage a sealed trial
#   verify-layer  verify the booted layer, signed OCI manifest and RPM inventory
#   verify-binding [booted|staged|rollback]   read-only: verify owner db,
#                 UKI .cmdline, exact bootc entry and measured composefs image
#   check         bootc upgrade --check (or, when spec.image is pinned to a digest,
#                 compare the booted digest with the channel tag), then status
#   upgrade       bootc upgrade, re-sign the staged UKI with the inserted owner key
#                 (primary or backup, slot 9a, PIN + touch), sbverify staged AND
#                 rollback UKIs against db.crt / db-backup.crt, arm the staged
#                 BLS entry with +$YUBIOS_BOOT_TRIES (default 3) boot tries,
#                 sync the ESP.
#                 A spec.image pinned to <repo>@sha256:... is moved onto the channel
#                 tag with `bootc switch` (stages the new image in the same step).
#   resign        re-sign every BLS UKI that is not owner-signed yet (attended)
#   rollback      bootc rollback, make sure the rollback UKI is owner-signed
#   verify        after a reboot: compare the booted composefs digest with the
#                 last staged one (UPGRADE_BOOT_OK / UPGRADE_BOOT_ROLLED_BACK,
#                 auto_fallback=yes when the staged entry ran out of tries)
#   tamper-check  read-only: every UKI an entry references must verify against an
#                 owner cert; --stage-test also writes a one-shot entry with a
#                 byte-flipped copy of the booted UKI (firmware must refuse it and
#                 fall back), --cleanup removes it
#
# Options (check / upgrade):
#   --channel latest|dev  channel tag to track (default: dev on a dev image or when
#                         /etc/yubiOS/dev-mode exists, else latest)
#   --image <ref>         track exactly this image reference instead
#
# "Reboot is safe" also requires readback of the target's owner-signed IMA
# driver. A driver error is reported separately from UKI verification.
#
# Anti-rollback (ADR-038, OMN-46): when the OP-TEE rollback PTA is present,
# status appends rollback_svn=<hardware floor>; upgrade reads the candidate's
# org.yubios.svn OCI label (skopeo) and refuses to stage it (exit 3,
# UPGRADE_REFUSED_SVN) when `yubiOS-rollback-counter check --image-svn` says it
# is below the floor; rollback reads YUBIOS_SVN from the rollback deployment's
# /usr/lib/os-release when it can find it and refuses the same way. Without a
# PTA (x86_64, QEMU, old firmware) nothing changes.
# ADR-039: the ESP is the vfat p1 at /run/yubiOS/efi (YUBIOS_ESP_DIR / ESP_DIR /
# YUBIOS_ESP override it); bootc stages BLS entries in loader/entries.staged/.
# OMN-212: before every bootc upgrade / switch / rollback, /etc/ima/ima-policy is
# swapped for a fresh inode without the boot-time 265-byte security.ima
# (ima/clear-live-ima-xattr.sh): bootc's /etc merge reads xattrs into a 128-byte
# buffer and aborts on ERANGE. After staging (upgrade) or before switching
# (rollback), the target deployment's root is opened read-only (ostree deploy dir,
# or its composefs image mounted from /sysroot/composefs/images/<digest> with
# fs-verity required) so the owner re-signs that deployment's yubios-ima-mokvar
# driver (its IMA CA) onto the ESP, and deployment_svn reads its os-release.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

KEYDIR="${YUBIOS_SB_KEYDIR:-/var/lib/yubiOS/secureboot}"
SB_MARK="${YUBIOS_SB_ENROLLED_MARK:-/var/lib/yubiOS/.sb-enrolled}"
SYSTEM_KEYDIR="${YUBIOS_SYSTEM_SB_KEYDIR:-/usr/lib/yubiOS/secureboot}"
STATE="${YUBIOS_UPGRADE_STATE:-${YUBIOS_STATE_DIR}/upgrade.state}"
PROC_CMDLINE="${YUBIOS_PROC_CMDLINE:-/proc/cmdline}"
UKI_SYNC="${YUBIOS_UKI_SYNC_SH:-/usr/lib/yubiOS/uki/uki-sync-and-sign.sh}"
[[ -x "$UKI_SYNC" ]] || UKI_SYNC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/uki/uki-sync-and-sign.sh"
ESP="${YUBIOS_ESP_DIR:-${ESP_DIR:-${YUBIOS_ESP:-}}}"
if [[ -z "$ESP" ]]; then
  for c in /run/yubiOS/efi /efi /boot/efi /boot; do
    if [[ -d "$c/EFI" ]]; then ESP="$c"; break; fi
  done
fi
ESP="${ESP:-/efi}"
TAMPER_NAME="yubios-tamper"
BOOT_TRIES="${YUBIOS_BOOT_TRIES:-3}"
[[ "$BOOT_TRIES" =~ ^[1-9][0-9]*$ ]] || BOOT_TRIES=3
DEV_MODE_MARKER="${YUBIOS_DEV_MODE_MARKER:-/etc/yubiOS/dev-mode}"
ROLLBACK_COUNTER="${YUBIOS_ROLLBACK_COUNTER:-/usr/lib/yubiOS/rollback-counter.sh}"
[[ -x "$ROLLBACK_COUNTER" ]] || ROLLBACK_COUNTER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/rollback-counter.sh"
PTA_HELPER="${YUBIOS_TEE_PTA_HELPER:-$(dirname "$ROLLBACK_COUNTER")/tee-rollback-pta.py}"
DEPLOY_ROOTS="${YUBIOS_DEPLOY_ROOTS:-/sysroot/ostree/deploy/default/deploy /ostree/deploy/default/deploy}"
COMPOSEFS_REPO="${YUBIOS_COMPOSEFS_REPO:-/sysroot/composefs}"
DEPLOY_MNT_BASE="${YUBIOS_RUN_DIR:-/run/yubiOS}"
IMA_ETC_CLEAN="${YUBIOS_IMA_ETC_CLEAN_SH:-/usr/lib/yubiOS/ima/clear-live-ima-xattr.sh}"
[[ -x "$IMA_ETC_CLEAN" ]] || IMA_ETC_CLEAN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/ima/clear-live-ima-xattr.sh"
UPGRADE_DIR=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
BINDING="${YUBIOS_UKI_BINDING_HELPER:-$UPGRADE_DIR/uki/composefs-binding.py}"
# shellcheck source=usr/lib/yubiOS/uki/rpm-deploy.sh
source "$UPGRADE_DIR/uki/rpm-deploy.sh"
OPT_IMAGE=""
OPT_CHANNEL=""

usage() {
  echo "usage: yubiOS-upgrade {status|check|upgrade|layer FILE.rpm...|resign|rollback|verify|verify-layer|verify-binding [booted|staged|rollback]|tamper-check [--stage-test|--cleanup]} [--channel latest|dev] [--image REF]" >&2
  exit 2
}

need_root() {
  if [[ "$(id -u)" -ne 0 && "${YUBIOS_TEST_ALLOW_NONROOT:-0}" != 1 ]]; then
    yubiOS_die "Run as root: sudo yubiOS-upgrade $*"
  fi
}

# bootc status --json -> "booted staged rollback" composefs digests ("none" when absent).
bootc_digests() {
  local json
  json="$(bootc status --json 2>/dev/null)" || { echo "unknown unknown unknown"; return 0; }
  printf '%s' "$json" | PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c '
import json, re, sys
st = json.load(sys.stdin)["status"]
def dig(e):
    if e is None:
        return "none"
    # The integrated OSTree deployment, OCI manifest and bootc composefs
    # image have different identities. Only the last one names a sealed UKI.
    cfs = e.get("composefs") or {}
    if (e.get("downloadOnly") or cfs.get("missingVerityAllowed") or
            str(cfs.get("bootType", "Uki")).lower() != "uki"):
        return "unknown"
    d = cfs.get("verity")
    return d if isinstance(d, str) and re.fullmatch("[0-9a-f]+", d) else "unknown"
print(" ".join(dig(st.get(k)) for k in ("booted", "staged", "rollback")))
' 2>/dev/null || echo "unknown unknown unknown"
}

# bootc status --json -> "<spec.image.image> <booted imageDigest>" ("none" when absent).
bootc_spec_image() {
  local json
  json="$(bootc status --json 2>/dev/null || true)"
  printf '%s' "$json" | PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c '
import json, sys
try:
    d = json.load(sys.stdin) or {}
except Exception:
    d = {}
spec = ((d.get("spec") or {}).get("image") or {}).get("image") or "none"
b = ((d.get("status") or {}).get("booted") or {}).get("image") or {}
dig = b.get("imageDigest") if isinstance(b, dict) else None
print(spec, dig or "none")
' 2>/dev/null || echo "none none"
}

# Repository part of an image reference: drop @digest, then a trailing :tag.
image_repo() {
  local r="${1%%@*}"
  case "${r##*/}" in *:*) r="${r%:*}" ;; esac
  printf '%s\n' "$r"
}

default_channel() {
  if [[ -e "$DEV_MODE_MARKER" ]] || yubiOS_is_dev_image; then echo dev; else echo latest; fi
}

# The reference this system should track. Prints "<target> <reason>":
#   pinned    spec.image is <repo>@sha256:..., target is <repo>:<channel>
#   override  --image / --channel asked for a different reference
#   tracking  spec.image already is a tag; nothing to switch
upgrade_target() {
  local spec="$1" ch t
  if [[ "$spec" == localhost/yubios-reseal:* && ( -z "$OPT_IMAGE" || "$OPT_IMAGE" == localhost/yubios-reseal:* ) ]]; then
    yubiOS_die "Local RPM deployment. Roll back or specify --image with a trusted registry image to replace the layer."
  fi
  if [[ -n "$OPT_IMAGE" ]]; then
    [[ "$OPT_IMAGE" == "$spec" ]] && { echo "$spec tracking"; return 0; }
    echo "$OPT_IMAGE override"; return 0
  fi
  if [[ "$spec" == none ]]; then echo "none tracking"; return 0; fi
  ch="${OPT_CHANNEL:-$(default_channel)}"
  t="$(image_repo "$spec"):$ch"
  if [[ "$spec" == *@sha256:* ]]; then echo "$t pinned"; return 0; fi
  if [[ -n "$OPT_CHANNEL" && "$t" != "$spec" ]]; then echo "$t override"; return 0; fi
  echo "$spec tracking"
}

# Digest of a registry reference (skopeo), "unknown" when it cannot be read.
remote_digest() {
  local d=""
  if command -v skopeo >/dev/null 2>&1; then
    d="$(skopeo inspect --no-tags --format '{{.Digest}}' "docker://$1" 2>/dev/null || true)"
  fi
  printf '%s\n' "${d:-unknown}"
}

booted_cmdline_digest() {
  "$BINDING" cmdline "$PROC_CMDLINE"
}

# Who signed PE $1: db | db-backup | ci | unsigned.
pe_signer() {
  local f="$1" c
  [[ -f "$f" ]] || { echo missing; return 0; }
  for c in db db-backup; do
    [[ -f "$KEYDIR/$c.crt" ]] && sbverify --cert "$KEYDIR/$c.crt" "$f" >/dev/null 2>&1 && { echo "$c"; return 0; }
  done
  [[ -f "$SYSTEM_KEYDIR/db.crt" ]] && sbverify --cert "$SYSTEM_KEYDIR/db.crt" "$f" >/dev/null 2>&1 && { echo ci; return 0; }
  echo unsigned
}
owner_signed() { case "$(pe_signer "$1")" in db|db-backup) return 0 ;; esac; return 1; }

# "<conf>\t<uki path on ESP>" for every BLS entry, live (loader/entries/) first,
# then bootc's staged pair (loader/entries.staged/).
entries() {
  local conf p
  for conf in "$ESP"/loader/entries/*.conf "$ESP"/loader/entries.staged/*.conf; do
    [[ -f "$conf" ]] || continue
    p="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$conf")"
    [[ -n "$p" ]] && printf '%s\t%s\n' "$conf" "$ESP$p"
  done
  return 0
}

# Resolve through the BLS entry. A correctly named orphan on the ESP proves nothing.
uki_for_digest() {
  local d="$1" conf f
  [[ "$d" =~ ^[0-9a-f]+$ ]] || return 0
  while IFS=$'\t' read -r conf f; do
    if [[ "$f" == "$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi" && -f "$f" ]]; then
      printf '%s\n' "$f"
      return 0
    fi
  done < <(entries)
  return 0
}

# A staging preflight checks the binding before asking for a PIN. A final
# check must also read back the owner signature from the actual ESP copy.
require_binding() {
  local role="$1" d="$2" mode="$3" uki signer entry
  if [[ "$role" == staged ]]; then
    entry="$(staged_entry_for_digest "$d")"
  else
    entry="$(entry_for_digest "$d")"
  fi
  uki="$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi"
  if [[ -z "$entry" || ! -f "$uki" ]] || ! "$BINDING" "$d" "$uki" "$COMPOSEFS_REPO"; then
    yubiOS_die "UKI_BINDING_FAIL deployment=$role digest=$d (entry, embedded digest or measured image)"
  fi
  if [[ "$role" == booted && "$(booted_cmdline_digest)" != "$d" ]]; then
    yubiOS_die "UKI_BINDING_FAIL deployment=booted digest=$d (running command line differs)"
  fi
  if [[ "$mode" == owner ]]; then
    signer="$(pe_signer "$uki")"
    case "$signer" in
      db|db-backup) yubiOS_milestone "UKI_BINDING_OK deployment=$role digest=$d signer=$signer" ;;
      *) yubiOS_die "UKI_BINDING_FAIL deployment=$role digest=$d signer=$signer" ;;
    esac
  fi
}

# At shutdown the staged directory replaces the live one. A fallback
# present only in the live directory would disappear during that swap.
require_staged_binding() {
  local staged="$1" current="$2" mode="$3"
  [[ "$staged" != "$current" ]] || yubiOS_die "UKI_BINDING_FAIL staged and running composefs identities are identical"
  [[ -n "$(staged_entry_for_digest "$current")" ]] ||
    yubiOS_die "UKI_BINDING_FAIL no fallback entry for $current in the next boot menu"
  require_binding staged "$staged" "$mode"
}

cmd_binding() {
  local b s r role="${1:-booted}"
  [[ $# -le 1 ]] || usage
  read -r b s r < <(bootc_digests)
  case "$role" in
    booted) require_binding booted "$b" owner ;;
    staged) require_staged_binding "$s" "$b" owner ;;
    rollback) require_binding rollback "$r" owner ;;
    *) usage ;;
  esac
}

# Boot-counter state of a BLS file name: blessed | +N | +L-D | exhausted.
bootcount_of() {
  local stem="${1##*/}" sfx
  stem="${stem%.conf}"
  [[ "$stem" == *+* ]] || { echo blessed; return 0; }
  sfx="${stem##*+}"
  case "$sfx" in
    0|0-*) echo exhausted ;;
    *) echo "+$sfx" ;;
  esac
}

# Live BLS file whose UKI names composefs digest $1.
entry_for_digest() {
  local d="$1" conf f
  [[ -n "$d" && "$d" != none && "$d" != unknown ]] || return 0
  while IFS=$'\t' read -r conf f; do
    [[ "$conf" == "$ESP/loader/entries/"* ]] || continue
    [[ "$(basename "$conf")" == "$TAMPER_NAME".conf ]] && continue
    case "$f" in "$ESP/EFI/Linux/bootc/bootc_composefs-$d.efi") printf '%s\n' "$conf"; return 0 ;; esac
  done < <(entries)
  return 0
}

# Staged deployment's BLS entry: loader/entries.staged/ first (bootc upgrade before
# the shutdown swap), else loader/entries/ (already finalized).
staged_entry_for_digest() {
  local d="$1" dir conf p
  [[ -n "$d" && "$d" != none && "$d" != unknown ]] || return 0
  dir="$ESP/loader/entries.staged"
  if ! compgen -G "$dir/*.conf" >/dev/null; then dir="$ESP/loader/entries"; fi
  for conf in "$dir"/*.conf; do
    [[ -f "$conf" ]] || continue
    [[ "$(basename "$conf")" == "$TAMPER_NAME".conf ]] && continue
    p="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$conf")"
    case "$p" in "/EFI/Linux/bootc/bootc_composefs-$d.efi") printf '%s\n' "$conf"; return 0 ;; esac
  done
  return 0
}

# ADR-039: rename the staged entry <stem>.conf -> <stem>+$BOOT_TRIES.conf (any old
# +L or +L-D suffix is dropped first). bootc parses *.conf by content, so bootc
# status and bootc-finalize-staged keep working with the counted name. Prints the
# resulting file name (empty when there is no staged entry).
arm_staged_boot_counter() {
  local d="$1" conf dir stem new
  conf="$(staged_entry_for_digest "$d")"
  [[ -n "$conf" ]] || return 0
  dir="$(dirname "$conf")"
  stem="$(basename "$conf" .conf)"
  stem="${stem%%+*}"
  new="$dir/${stem}+${BOOT_TRIES}.conf"
  if [[ "$conf" != "$new" ]]; then
    mv -f "$conf" "$new"
  fi
  basename "$new"
}

# Hardware anti-rollback floor from the OP-TEE rollback PTA; empty when there is
# no PTA or the backend is blocked (rk3399 HUK or RPMB key unprovisioned).
rollback_floor() {
  local out
  [[ -r "$PTA_HELPER" ]] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  out="$(PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 "$PTA_HELPER" state 2>/dev/null)" || return 0
  [[ "$out" =~ ^hw=([0-9]+)\ .*\ mode=([a-z-]+)\  ]] || return 0
  case "${BASH_REMATCH[2]}" in blocked-huk|rpmb-no-key) return 0 ;; esac
  printf '%s\n' "${BASH_REMATCH[1]}"
}

# org.yubios.svn label of a registry image (empty when skopeo, the image or the
# label is unavailable).
image_svn_label() {
  local v=""
  command -v skopeo >/dev/null 2>&1 || return 0
  v="$(skopeo inspect --no-tags --format '{{index .Labels "org.yubios.svn"}}' "docker://$1" 2>/dev/null || true)"
  [[ "$v" =~ ^[0-9]{1,9}$ ]] && printf '%s\n' "$v"
  return 0
}

# OMN-212: swap /etc/ima/ima-policy for a fresh inode without security.ima before
# bootc walks /etc. Fails closed: bootc would abort with ERANGE anyway.
# $1 = strict (upgrade / switch: stop before bootc) or warn (rollback: never block it).
clear_etc_ima_xattr_for_merge() {
  local mode="${1:-strict}"
  [[ -x "$IMA_ETC_CLEAN" ]] || { yubiOS_warn "IMA /etc helper missing ($IMA_ETC_CLEAN); bootc may fail with ERANGE"; return 0; }
  "$IMA_ETC_CLEAN" && return 0
  [[ "$mode" == strict ]] && yubiOS_die "Could not clear security.ima on /etc/ima/ima-policy; bootc's /etc merge would fail with ERANGE (os error 34). Nothing was staged."
  yubiOS_warn "Could not clear security.ima on /etc/ima/ima-policy; continuing with bootc rollback."
  return 0
}

# Unmount every deployment root this process mounted (EXIT trap; subshell-safe:
# the mounts are found by the $$ in their directory name).
umount_deployment_roots() {
  local base
  for base in "$DEPLOY_MNT_BASE/.deploy-root.$$."*; do
    [[ -d "$base" ]] || continue
    umount "$base/root" 2>/dev/null || umount -l "$base/root" 2>/dev/null || true
    umount "$base/meta" 2>/dev/null || umount -l "$base/meta" 2>/dev/null || true
    rm -f "$base/.mounted"
    rmdir "$base/root" "$base/meta" "$base" 2>/dev/null || true
  done
  return 0
}

# Ostree deploy dir for digest $1 in DEPLOY_ROOTS (empty when none).
ostree_deploy_dir() {
  local root dir
  for root in $DEPLOY_ROOTS; do
    for dir in "$root"/*"$1"*; do
      [[ -d "$dir/usr" ]] && { printf '%s\n' "$dir"; return 0; }
    done
  done
  return 0
}

# Read-only root of the deployment for digest $1, printed on stdout (empty when it
# cannot be opened). Order: the bootc composefs image $COMPOSEFS_REPO/images/<digest>
# (bootc v1.17 composefs backend, composefs-rs repository layout), then an ostree
# deploy dir in DEPLOY_ROOTS. The image is mounted the way composefs-rs mounts it
# (EROFS metadata + overlayfs with the object store as the data-only lower,
# metacopy=on, redirect_dir=on, verity=require), under
# $DEPLOY_MNT_BASE/.deploy-root.<pid>.<digest>/root. When `fsverity` is available
# the image's own fs-verity digest must equal $1.
deployment_root() {
  local d="$1" img base meta mnt got
  [[ "$d" =~ ^[0-9a-fA-F]{8,128}$ ]] || return 0
  base="$DEPLOY_MNT_BASE/.deploy-root.$$.$d"
  [[ -e "$base/.mounted" ]] && { printf '%s\n' "$base/root"; return 0; }
  img="$COMPOSEFS_REPO/images/$d"
  if [[ ! -f "$img" || ! -d "$COMPOSEFS_REPO/objects" ]]; then
    ostree_deploy_dir "$d"
    return 0
  fi
  if command -v fsverity >/dev/null 2>&1; then
    got="$(fsverity measure "$img" 2>/dev/null | awk '{print $1}')"
    got="${got#*:}"
    if [[ "${got,,}" != "${d,,}" ]]; then
      yubiOS_warn "composefs image $img measures ${got:-none}, expected $d; not mounting it."
      return 0
    fi
  fi
  meta="$base/meta"; mnt="$base/root"
  mkdir -p "$meta" "$mnt" || return 0
  if ! mount -t erofs -o ro "$img" "$meta" 2>/dev/null; then
    rmdir "$meta" "$mnt" "$base" 2>/dev/null || true
    yubiOS_warn "Could not mount the EROFS image $img."
    return 0
  fi
  if ! mount -t overlay overlay -o "ro,metacopy=on,redirect_dir=on,lowerdir=$meta::$COMPOSEFS_REPO/objects,verity=require" "$mnt" 2>/dev/null; then
    umount "$meta" 2>/dev/null || true
    rmdir "$meta" "$mnt" "$base" 2>/dev/null || true
    yubiOS_warn "Could not mount the composefs deployment $d (overlayfs data-only lower, verity=require)."
    return 0
  fi
  : > "$base/.mounted"
  printf '%s\n' "$mnt"
}

# YUBIOS_SVN of the deployment for digest $1, from its /usr/lib/os-release when
# its deployment root can be opened (empty when not found).
deployment_svn() {
  local d="$1" root f v
  [[ -n "$d" && "$d" != none && "$d" != unknown ]] || return 0
  root="$(deployment_root "$d")"
  [[ -n "$root" ]] || return 0
  f="$root/usr/lib/os-release"
  [[ -r "$f" ]] || return 0
  v="$(sed -n "s/^YUBIOS_SVN=[\"']\{0,1\}\([0-9]\{1,9\}\)[\"']\{0,1\}\$/\1/p" "$f" | tail -n 1)"
  printf '%s\n' "${v:-0}"
  return 0
}

# OMN-212: the booted build's driver can also verify against db. Require both
# the signed digest from this invocation and an owner signature on the ESP.
ima_driver_sync=unavailable
sync_deployment_ukis() {
  local d="$1" why="$2" root name='' drivers=/dev/null expected actual dst rc=0
  shift 2
  root="$(deployment_root "$d")"
  case "${YUBIOS_ARCH:-$(uname -m)}" in
    aarch64|arm64) name=yubios-ima-mokvar-aa64.efi ;;
    x86_64|amd64) name=yubios-ima-mokvar-x64.efi ;;
  esac
  # Never substitute the booted build's drivers when the target is unavailable.
  if [[ -n "$root" && -n "$name" && -f "$KEYDIR/db.crt" &&
        -f "$root/usr/lib/systemd/boot/efi/drivers/$name" && -s "$root/usr/lib/yubiOS/ima/$name.patched" ]]; then
    drivers="$root/usr/lib/systemd/boot/efi/drivers"
  elif [[ "$why" == yubios-rollback && ( -z "$root" || ! -d "$root/usr/lib/yubiOS/ima" || ! -f "$KEYDIR/db.crt" ) ]]; then
    yubiOS_milestone "IMA_DRIVER_SYNC_SKIP target=$d reason=$why detail=target-unavailable"
    return 0
  fi
  # Capture only FD 3. Keep the helper's stdout live for attended signing.
  {
    expected="$(YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" YUBIOS_FORCE_DRIVER_SYNC=1 \
      YUBIOS_IMA_DIR="$root/usr/lib/yubiOS/ima" YUBIOS_SDBOOT_DRIVERS_DIR="$drivers" \
      YUBIOS_IMA_RECEIPT_FOR="$name" "$UKI_SYNC" "$@" --esp "$ESP" --keydir "$KEYDIR" --reason "$why" 3>&1 >&4)" || rc=$?
  } 4>&1
  dst="$ESP/EFI/systemd/drivers/$name"
  if [[ "$rc" == 11 ]]; then
    ima_driver_sync=failed
    yubiOS_milestone "IMA_DRIVER_SYNC_FAIL target=$d reason=$why detail=driver-sync"
  elif [[ "$rc" != 0 ]]; then
    yubiOS_milestone "IMA_DRIVER_SYNC_SKIP target=$d reason=$why detail=helper-error rc=$rc"
    return "$rc"
  elif [[ "$drivers" == /dev/null || -z "$expected" ]]; then
    yubiOS_milestone "IMA_DRIVER_SYNC_SKIP target=$d reason=$why detail=no-evidence"
  elif [[ "$expected" =~ ^[0-9a-f]{64}$ && -f "$dst" ]] &&
       actual="$(sha256sum < "$dst")" && [[ "${actual%% *}" == "$expected" ]] && owner_signed "$dst"; then
    ima_driver_sync=verified
    ima_driver_digest=$expected
    yubiOS_milestone "IMA_DRIVER_SYNCED name=$name src=$root/usr/lib/yubiOS/ima/$name.patched"
    yubiOS_milestone "IMA_DRIVER_SYNC target=$d reason=$why root=$root name=$name sha256=$expected"
  else
    ima_driver_sync=failed
    yubiOS_milestone "IMA_DRIVER_SYNC_FAIL target=$d reason=$why detail=esp-verification"
  fi
}

# Refuses (exit 3) to continue when image SVN $2 of $1 is below the hardware floor.
# $3 names the action for the milestone (UPGRADE or ROLLBACK).
svn_gate() {
  local what="$1" svn="$2" kind="$3" floor out rc=0
  floor="$(rollback_floor)"
  [[ -n "$floor" ]] || return 0
  if [[ -z "$svn" ]]; then
    yubiOS_milestone "${kind}_SVN_GATE target=$what floor=$floor result=skip reason=svn-unknown"
    return 0
  fi
  out="$("$ROLLBACK_COUNTER" check --image-svn "$svn" 2>&1)" || rc=$?
  case "$rc" in
    0)
      yubiOS_milestone "${kind}_SVN_GATE target=$what image_svn=$svn floor=$floor result=allow"
      ;;
    3)
      yubiOS_milestone "${kind}_REFUSED_SVN target=$what image_svn=$svn floor=$floor"
      echo "Refusing: $what carries security version $svn, below the hardware anti-rollback floor $floor (ADR-038). Nothing was staged." >&2
      exit 3
      ;;
    *)
      yubiOS_milestone "${kind}_SVN_GATE target=$what image_svn=$svn floor=$floor result=error rc=$rc"
      printf '%s\n' "$out" >&2
      exit 1
      ;;
  esac
}

cmd_status() {
  local b s r signers="" conf f tag bc sbc="" se svn
  read -r b s r < <(bootc_digests)
  [[ "$b" == unknown || "$b" == none ]] && b="$(booted_cmdline_digest || true)"
  while IFS=$'\t' read -r conf f; do
    tag="$(basename "$conf" .conf)"
    [[ "$(basename "$(dirname "$conf")")" == entries.staged ]] && tag="staged/$tag"
    signers="${signers:+$signers,}$tag=$(pe_signer "$f")"
  done < <(entries)
  bc=unknown
  conf="$(entry_for_digest "$b")"
  [[ -n "$conf" ]] && bc="$(bootcount_of "$conf")"
  if [[ -n "$s" && "$s" != none ]]; then
    se="$(staged_entry_for_digest "$s")"
    [[ -n "$se" ]] && sbc=" staged_bootcount=$(bootcount_of "$se")"
  fi
  svn="$(rollback_floor)"
  yubiOS_milestone "UPGRADE_STATUS booted=${b:-unknown} staged=${s:-none} rollback=${r:-none} signers=${signers:-none} bootcount=${bc}${sbc}${svn:+ rollback_svn=$svn}"
}

cmd_check() {
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  local spec bdig target why rdig upd
  read -r spec bdig < <(bootc_spec_image)
  read -r target why < <(upgrade_target "$spec")
  if [[ "$why" == tracking ]]; then
    bootc upgrade --check || true
  else
    # bootc upgrade --check on a digest-pinned spec can only ever say "No changes".
    rdig="$(remote_digest "$target")"
    upd=unknown
    if [[ "$rdig" != unknown && "$bdig" != none ]]; then
      if [[ "$rdig" == "$bdig" ]]; then upd=no; else upd=yes; fi
    fi
    yubiOS_milestone "UPGRADE_CHECK spec=$spec ($why) target=$target target_digest=$rdig booted_digest=$bdig update=$upd"
    echo "spec.image is $([[ "$why" == pinned ]] && echo "pinned to a digest" || echo "$spec"); 'sudo yubiOS-upgrade upgrade' switches it to $target and stages that image." >&2
  fi
  cmd_status
}

# Both the staged (or newly default) UKI and the rollback UKI must be owner-signed.
verify_pair() {
  local staged_uki="$1" rollback_uki="$2" ok=1 ss rs
  ss="$(pe_signer "$staged_uki")"
  rs="none"
  [[ -n "$rollback_uki" ]] && rs="$(pe_signer "$rollback_uki")"
  case "$ss" in db|db-backup) ;; *) ok=0 ;; esac
  case "$rs" in db|db-backup) ;; *) ok=0 ;; esac
  printf '%s %s %s\n' "$ok" "$ss" "$rs"
}

cmd_resign() {
  need_root resign
  [[ -f "$KEYDIR/db.crt" ]] || yubiOS_die "Owner Secure Boot keys are not enrolled ($KEYDIR/db.crt missing)."
  local b0 s target
  read -r b0 s _ < <(bootc_digests)
  require_binding booted "$b0" preflight
  if [[ "$s" != none ]]; then
    require_staged_binding "$s" "$b0" preflight
  fi
  target="$b0"
  [[ "$s" == none ]] || target="$s"
  sync_deployment_ukis "$target" yubios-upgrade-resign --resign-entries
  local conf f bad=0
  while IFS=$'\t' read -r conf f; do
    owner_signed "$f" || { bad=$((bad + 1)); yubiOS_warn "Still not owner-signed: $f ($(basename "$conf"))"; }
  done < <(entries)
  [[ "$bad" -eq 0 ]] || { yubiOS_milestone "UPGRADE_RESIGN_FAIL unsigned=$bad"; exit 1; }
  # A staged deployment whose staged + rollback UKIs are now owner-signed gets its
  # boot counter armed, the same as after `yubiOS-upgrade upgrade`.
  local armed=""
  require_binding booted "$b0" owner
  if [[ "$s" != none ]]; then
    require_staged_binding "$s" "$b0" owner
    armed="$(arm_staged_boot_counter "$s")"
    [[ -n "$armed" ]] || yubiOS_die "No counted entry for staged image $s"
    write_state "$s" "$b0"
  fi
  sync -f "$ESP" 2>/dev/null || sync
  if [[ "$ima_driver_sync" == failed ]]; then
    yubiOS_milestone "UPGRADE_RESIGN_FAIL reason=driver-sync"
    return 1
  fi
  yubiOS_milestone "UPGRADE_RESIGN_OK esp=$ESP${armed:+ bootcount_entry=$armed tries=$BOOT_TRIES} ima_driver_sync=$ima_driver_sync"
}

# /var/lib/yubiOS/upgrade.state: STAGED/PREVIOUS (read by verify) plus the ADR-039
# staged_digest / rollback_digest / tries keys.
write_state() {
  local tmp
  mkdir -p "$(dirname "$STATE")"
  tmp=$(mktemp "$STATE.XXXXXXXX")
  {
    printf 'STAGED=%s\nPREVIOUS=%s\nTIME=%s\nstaged_digest=%s\nrollback_digest=%s\ntries=%s\n' \
      "$1" "$2" "$(date -u +%s)" "$1" "$2" "$BOOT_TRIES"
    if [[ -n ${3:-} ]]; then
      printf 'layer_boot_id=%s\nlayer_driver_sha256=%s\n' "$3" "${ima_driver_digest:?}"
    fi
  } > "$tmp"
  mv -fT "$tmp" "$STATE"
}

cmd_upgrade() {
  need_root upgrade
  [[ -e "$SB_MARK" ]] || yubiOS_die "Owner Secure Boot is not enrolled ($SB_MARK missing). Run yubiOS-enroll first."
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  local b0 s current staged_uki rollback_uki ok ss rs spec bdig target why spec2
  read -r b0 _ _ < <(bootc_digests)
  require_binding booted "$b0" preflight
  read -r spec bdig < <(bootc_spec_image)
  read -r target why < <(upgrade_target "$spec")
  # ADR-038: refuse a candidate whose org.yubios.svn is below the hardware floor
  # before bootc pulls or stages anything.
  if [[ -n "$(rollback_floor)" && "$target" != none ]]; then
    svn_gate "$target" "$(image_svn_label "$target")" UPGRADE
  fi
  clear_etc_ima_xattr_for_merge strict
  if [[ "$why" == tracking ]]; then
    bootc upgrade
  else
    # A digest-pinned spec (flashed with --target-imgref left at the source digest)
    # never moves with `bootc upgrade`. bootc switch rewrites spec.image to the
    # channel tag and stages its current image in one step.
    yubiOS_milestone "UPGRADE_SWITCH from=$spec to=$target reason=$why"
    bootc switch "$target"
  fi
  read -r current s _ < <(bootc_digests)
  [[ "$current" == "$b0" ]] || yubiOS_die "Booted deployment changed or bootc status unavailable"
  if [[ "$s" == none ]]; then
    read -r spec2 _ < <(bootc_spec_image)
    yubiOS_milestone "UPGRADE_NONE booted=$b0 spec=$spec2 (no staged deployment; already up to date?)"
    return 0
  fi
  # Sealed upgrades supply their own kernel, initramfs and command line.
  # Never substitute the running kernel or a different UKI from the ESP.
  require_staged_binding "$s" "$b0" preflight
  require_binding booted "$b0" preflight
  sync_deployment_ukis "$s" yubios-upgrade --resign-entries
  staged_uki="$(uki_for_digest "$s")"
  rollback_uki="$(uki_for_digest "$b0")"
  read -r ok ss rs < <(verify_pair "$staged_uki" "$rollback_uki")
  if [[ "$ok" != 1 ]]; then
    sync -f "$ESP" 2>/dev/null || sync
    write_state "$s" "$b0"
    yubiOS_milestone "UPGRADE_NOT_SAFE staged=$s signer=$ss rollback=$b0 rollback_signer=$rs"
    echo "Do NOT reboot: the staged or the rollback UKI is not owner-signed. Run: sudo yubiOS-upgrade resign" >&2
    exit 1
  fi
  require_staged_binding "$s" "$b0" owner
  require_binding booted "$b0" owner
  # ADR-039: both UKIs are owner-signed, so the staged entry gets +N boot tries. A
  # trial boot that never reaches yubiOS-boot-health.service falls back on its own.
  local armed
  armed="$(arm_staged_boot_counter "$s")"
  [[ -n "$armed" ]] || yubiOS_die "No counted entry for staged image $s"
  sync -f "$ESP" 2>/dev/null || sync
  write_state "$s" "$b0"
  yubiOS_milestone "UPGRADE_STAGED digest=$s signer=piv-slot-9a:$ss rollback=$b0 rollback_signer=$rs tries=$BOOT_TRIES${armed:+ entry=$armed} ima_driver_sync=$ima_driver_sync"
  if [[ "$ima_driver_sync" == verified ]]; then
    echo "Reboot is safe: staged and rollback UKIs verify against the owner db."
  else
    yubiOS_warn "UKI checks passed. IMA driver sync $ima_driver_sync. Check the target driver before rebooting."
    [[ "$ima_driver_sync" != failed ]]
  fi
}

cmd_rollback() {
  need_root rollback
  command -v bootc >/dev/null 2>&1 || yubiOS_die "bootc not found"
  local b0 r uki
  read -r b0 _ r < <(bootc_digests)
  if is_layer "$b0" || [[ -d "$LAYER_DIR/$r" ]]; then
    layer_rollback "$b0" "$r"
    return
  fi
  if [[ -n "$(rollback_floor)" ]]; then
    svn_gate "rollback:${r:-unknown}" "$(deployment_svn "$r")" ROLLBACK
  fi
  require_binding rollback "$r" preflight
  require_binding booted "$b0" preflight
  clear_etc_ima_xattr_for_merge warn
  bootc rollback
  sync_deployment_ukis "$r" yubios-rollback --resign-entries
  uki="$(uki_for_digest "$r")"
  if [[ -n "$uki" ]] && ! owner_signed "$uki"; then
    yubiOS_log "Rollback UKI is not owner-signed; re-signing (PIN + touch)."
    YUBIOS_ESP="$ESP" YUBIOS_SB_KEYDIR="$KEYDIR" YUBIOS_SDBOOT_DRIVERS_DIR=/dev/null \
      "$UKI_SYNC" --resign-entries --esp "$ESP" --keydir "$KEYDIR" --reason yubios-rollback
  fi
  if [[ -n "$uki" ]] && ! owner_signed "$uki"; then
    yubiOS_milestone "ROLLBACK_NOT_SAFE target=$r signer=$(pe_signer "$uki")"
    exit 1
  fi
  sync -f "$ESP" 2>/dev/null || sync
  require_binding rollback "$r" owner
  require_binding booted "$b0" owner
  write_state "$r" "$b0"
  yubiOS_milestone "ROLLBACK_STAGED target=${r:-unknown} signer=$([[ -n "$uki" ]] && pe_signer "$uki" || echo unknown) from=$b0 ima_driver_sync=$ima_driver_sync"
  [[ "$ima_driver_sync" != failed ]]
}

cmd_verify() {
  local booted staged prev prior_id
  booted="$(booted_cmdline_digest)"
  if [[ -f "$ESP/loader/entries/$TAMPER_NAME.conf" ]]; then
    yubiOS_milestone "TAMPER_REJECTED booted=$booted (firmware refused the byte-flipped UKI and fell back)"
    rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
    sync -f "$ESP" 2>/dev/null || sync
  fi
  if [[ ! -r "$STATE" ]]; then
    yubiOS_milestone "UPGRADE_VERIFY booted=$booted state=none"
    if is_layer "$booted"; then return 1; fi
    return 0
  fi
  prior_id=$(sed -n 's/^layer_boot_id=//p' "$STATE")
  if [[ -n $prior_id && ( ! -r "$BOOT_ID_FILE" || "$prior_id" == "$(<"$BOOT_ID_FILE")" ) ]]; then
    yubiOS_milestone "RPM_LAYER_PENDING booted=$booted"
    return 1
  fi
  staged="$(sed -n 's/^staged_digest=//p' "$STATE" | head -n1)"
  [[ -n "$staged" ]] || staged="$(sed -n 's/^STAGED=//p' "$STATE" | head -n1)"
  prev="$(sed -n 's/^rollback_digest=//p' "$STATE" | head -n1)"
  [[ -n "$prev" ]] || prev="$(sed -n 's/^PREVIOUS=//p' "$STATE" | head -n1)"
  local fallback=no conf p
  # ADR-039: an exhausted (+0 / +0-N) live entry for the staged digest means the
  # boot loader used up every try and fell back to the rollback entry by itself.
  if [[ -n "$staged" ]]; then
    for conf in "$ESP"/loader/entries/*+0.conf "$ESP"/loader/entries/*+0-*.conf; do
      [[ -f "$conf" ]] || continue
      p="$(awk '$1 == "uki" || $1 == "efi" {print $2; exit}' "$conf")"
      case "$p" in "/EFI/Linux/bootc/bootc_composefs-$staged.efi") fallback=yes; break ;; esac
    done
  fi
  if [[ -n "$booted" && "$booted" == "$staged" ]]; then
    if is_layer "$booted"; then
      cmd_verify_layer
    else
      cmd_binding booted
      if [[ -n $prior_id ]]; then
        layer_lockdown
        layer_check_order "$booted" "$prev"
        layer_driver_readback
      fi
    fi
    yubiOS_milestone "UPGRADE_BOOT_OK booted=$booted"
  elif [[ ( "$fallback" == yes && -z "$prior_id" ) || ( -n "$prev" && "$booted" == "$prev" ) ]]; then
    if [[ -n "$prior_id" ]]; then cmd_binding booted; fi
    yubiOS_milestone "UPGRADE_BOOT_ROLLED_BACK booted=$booted expected=$staged auto_fallback=$fallback"
    return 1
  else
    yubiOS_milestone "UPGRADE_BOOT_UNKNOWN booted=$booted expected=$staged previous=$prev"
    return 1
  fi
}

cmd_tamper_check() {
  local mode="${1:-}" conf f bad=0 total=0 booted src
  case "$mode" in
    --cleanup)
      rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
      sync -f "$ESP" 2>/dev/null || sync
      yubiOS_milestone "TAMPER_TEST_CLEANED esp=$ESP"
      return 0 ;;
    --stage-test)
      need_root tamper-check --stage-test
      booted="$(booted_cmdline_digest)"
      src="$(uki_for_digest "$booted")"
      [[ -n "$src" && -f "$src" ]] || yubiOS_die "Cannot find the booted UKI on $ESP."
      mkdir -p "$ESP/EFI/Linux/bootc"
      cp -f "$src" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
      # Flip one byte well inside the image (past the PE headers) so the
      # Authenticode digest no longer matches the signature.
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 - "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi" <<'PY'
import sys
p = sys.argv[1]
b = bytearray(open(p, "rb").read())
i = max(4096, len(b) // 2)
if i >= len(b):
    i = len(b) - 1
b[i] ^= 0xFF
open(p, "wb").write(b)
PY
      printf 'title yubiOS tamper test (must be refused)\nuki /EFI/Linux/bootc/%s.efi\nsort-key zz-yubios-tamper\n' "$TAMPER_NAME" \
        > "$ESP/loader/entries/$TAMPER_NAME.conf"
      if owner_signed "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"; then
        rm -f "$ESP/loader/entries/$TAMPER_NAME.conf" "$ESP/EFI/Linux/bootc/$TAMPER_NAME.efi"
        yubiOS_die "The tampered copy still verifies; refusing to stage the test."
      fi
      bootctl set-oneshot "$TAMPER_NAME.conf" 2>/dev/null || true
      sync -f "$ESP" 2>/dev/null || sync
      yubiOS_milestone "TAMPER_TEST_STAGED entry=$TAMPER_NAME.conf (reboot; then run: sudo yubiOS-upgrade verify)"
      return 0 ;;
    "") ;;
    *) usage ;;
  esac
  while IFS=$'\t' read -r conf f; do
    [[ "$(basename "$conf")" == "$TAMPER_NAME.conf" ]] && continue
    total=$((total + 1))
    if ! owner_signed "$f"; then
      bad=$((bad + 1))
      yubiOS_warn "Not owner-signed: $f ($(basename "$conf"), signer=$(pe_signer "$f"))"
    fi
  done < <(entries)
  if [[ "$bad" -eq 0 ]]; then
    yubiOS_milestone "TAMPER_CHECK_OK entries=$total esp=$ESP"
    return 0
  fi
  yubiOS_milestone "TAMPER_CHECK_FAIL entries=$total not_owner_signed=$bad"
  return 1
}

trap umount_deployment_roots EXIT
NARGS=$#
args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --image) OPT_IMAGE="${2:?--image needs an image reference}"; shift 2 ;;
    --image=*) OPT_IMAGE="${1#*=}"; shift ;;
    --channel) OPT_CHANNEL="${2:?--channel needs latest or dev}"; shift 2 ;;
    --channel=*) OPT_CHANNEL="${1#*=}"; shift ;;
    *) args+=("$1"); shift ;;
  esac
done
case "$OPT_CHANNEL" in ""|latest|dev) ;; *) yubiOS_die "--channel must be latest or dev (got '$OPT_CHANNEL')" ;; esac
set -- ${args[@]+"${args[@]}"}
cmd="${1:-status}"
[[ $# -gt 0 ]] && shift
case "$cmd" in
  layer|upgrade|--apply|resign|--resign|rollback|--rollback)
    need_root "$cmd"
    mkdir -p "$YUBIOS_STATE_DIR"
    exec 9>"$YUBIOS_STATE_DIR/upgrade.lock"
    flock -n 9 || yubiOS_die "Another yubiOS upgrade is in progress"
    # Never replace or implicitly unlock an in-flight layer. In particular,
    # bootc rollback would discard that download and toggle the old pair.
    if [[ -d "$LAYER_DIR" && "$cmd" != layer ]] &&
       bootc status --json | jq -e '(.status.staged.image.image.image // "") | startswith("localhost/yubios-reseal:")' >/dev/null; then
      yubiOS_die "Pending RPM trial. Inspect bootc status --json before any further change."
    fi ;;
esac
case "$cmd" in
  status)
    cmd_status
    if [[ "$NARGS" -eq 0 ]]; then
      echo "Hint: 'sudo yubiOS-upgrade check' looks for a newer image; 'sudo yubiOS-upgrade upgrade' pulls, signs (slot 9a) and stages it." >&2
    fi ;;
  check) cmd_check ;;
  layer) cmd_layer "$@" ;;
  verify-layer) cmd_verify_layer ;;
  upgrade|--apply) cmd_upgrade ;;
  resign|--resign) cmd_resign ;;
  rollback|--rollback) cmd_rollback ;;
  verify|--verify) cmd_verify ;;
  verify-binding) cmd_binding "$@" ;;
  tamper-check|--tamper-test) cmd_tamper_check "$@" ;;
  -h|--help|help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//' ;;
  *) usage ;;
esac
