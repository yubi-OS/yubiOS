#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# /usr/lib/yubiOS/ima/clear-live-ima-xattr.sh (OMN-212, ADR-037 / ADR-039)
#
# Swap the live /etc/ima/ima-policy for a fresh inode that carries no security.ima.
#
# Why: 99yubios-ima/load-ima-key.sh writes the 265-byte RSA-2048 security.ima onto
# $NEWROOT/etc/ima/ima-policy at dracut-pre-pivot, so PID 1 ima_setup() can load the
# signed policy under "appraise func=POLICY_CHECK". Once PID 1 has run, the xattr has
# no further use, and it breaks `bootc upgrade` / `bootc switch` / `bootc rollback`:
# etc-merge collect_xattrs() reads every /etc xattr into a 128-byte buffer and treats
# ERANGE as fatal ("Collecting xattrs: lgetxattr: Numerical result out of range").
#
# How: write the same bytes (from /usr/lib/yubiOS/ima/ima-policy when they match, else
# the current file's own bytes) to /etc/ima/.ima-policy.clean.<pid> with mode 0644,
# owner 0:0 and no xattrs, then rename(2) it over /etc/ima/ima-policy. rename() swaps
# the directory entry; it never touches the old inode's xattrs, so it does not depend
# on removexattr. `setfattr -x security.ima` is only a fallback when the rename fails.
# With 0 xattrs and image-identical bytes/mode/owner, etc-merge sees the file as
# unmodified and takes the new image's copy. The next boot's initramfs (of whichever
# deployment boots) re-copies its own policy and re-applies its own signature, so
# POLICY_CHECK appraisal at switch-root is unchanged.
#
# Runs as yubiOS-ima-etc-clean.service (after switch-root, so strictly after PID 1
# ima_setup()) and from yubiOS-upgrade before every bootc upgrade / switch / rollback.
# Never runs in the initrd (it refuses when /etc/initrd-release exists).
#
# Exit: 0 clean (or nothing to do), 1 the xattr is still present.
# Milestone: [yubiOS] IMA_ETC_CLEAN path=<p> policy_loaded=<yes|tcb|unknown> action=<...>
set -euo pipefail

DST="${YUBIOS_ETC_IMA_POLICY:-/etc/ima/ima-policy}"
SRC="${YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima}/ima-policy"
SECFS="${YUBIOS_IMA_SECFS_POLICY:-/sys/kernel/security/ima/policy}"
INITRD_RELEASE="${YUBIOS_INITRD_RELEASE:-/etc/initrd-release}"

milestone() {
  local m="[yubiOS] $*"
  printf '%s\n' "$m"
  if [[ "${YUBIOS_NO_KMSG:-0}" != 1 && -w "${YUBIOS_KMSG:-/dev/kmsg}" ]]; then
    printf '<5>%s\n' "$m" > "${YUBIOS_KMSG:-/dev/kmsg}" 2>/dev/null || true
  fi
}

# 0 when $1 carries security.ima, 1 when it does not, 2 when getfattr is unavailable.
has_ima_xattr() {
  command -v getfattr >/dev/null 2>&1 || return 2
  getfattr --absolute-names -n security.ima -e hex "$1" 2>/dev/null | grep -q '^security\.ima='
}

# yes: every rule of the signed custom policy is active; tcb: it is not (boot stayed on
# ima_policy=tcb); unknown: the securityfs policy file is not readable.
policy_loaded() {
  local line
  [[ -r "$SECFS" && -s "$SRC" ]] || { echo unknown; return 0; }
  while IFS= read -r line; do
    [[ -z "${line// /}" || "$line" == \#* ]] && continue
    grep -qxF -- "$line" "$SECFS" 2>/dev/null || { echo tcb; return 0; }
  done < "$SRC"
  echo yes
}

if [[ -e "$INITRD_RELEASE" ]]; then
  milestone "IMA_ETC_CLEAN path=$DST policy_loaded=unknown action=skip-initrd"
  exit 0
fi
if [[ ! -f "$DST" ]]; then
  milestone "IMA_ETC_CLEAN path=$DST policy_loaded=$(policy_loaded) action=absent"
  exit 0
fi

loaded="$(policy_loaded)"
rc=0
has_ima_xattr "$DST" || rc=$?
if [[ "$rc" -eq 1 ]]; then
  milestone "IMA_ETC_CLEAN path=$DST policy_loaded=$loaded action=already-clean"
  exit 0
fi

from="$DST"
if [[ -s "$SRC" ]] && cmp -s "$SRC" "$DST"; then
  from="$SRC"
fi
dir="$(dirname "$DST")"
tmp="$dir/.ima-policy.clean.$$"
action=swapped
cleanup() { rm -f "$tmp"; }
trap cleanup EXIT

if install -m 0644 "$from" "$tmp" 2>/dev/null; then
  if [[ "$(id -u)" -eq 0 ]]; then
    chown 0:0 "$tmp"
  fi
  if mv -f "$tmp" "$DST"; then
    :
  else
    action=mv-failed
  fi
else
  action=install-failed
fi

rc=0
has_ima_xattr "$DST" || rc=$?
if [[ "$rc" -eq 0 ]]; then
  # Fallback for a kernel or LSM that kept the xattr on the swapped path.
  if setfattr -x security.ima "$DST" 2>/dev/null; then
    action="${action}+removexattr"
  fi
  rc=0
  has_ima_xattr "$DST" || rc=$?
  if [[ "$rc" -eq 0 ]]; then
    milestone "IMA_ETC_CLEAN_FAIL path=$DST policy_loaded=$loaded action=$action (security.ima still present; bootc /etc merge will hit ERANGE)"
    exit 1
  fi
fi

milestone "IMA_ETC_CLEAN path=$DST policy_loaded=$loaded action=$action"
