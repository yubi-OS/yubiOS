#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# yubiOS-usr-txn: run one owner-authorized /usr transaction (ADR-035, OMN-211).
#
#   yubiOS-usr-txn <command> [args...]   e.g. yubiOS-usr-txn dnf install tree
#   yubiOS-usr-txn --refresh-manifest    re-inventory the /usr upper only
#
# ab-etc-merge.sh flags the /usr A/B overlay read-only per mount at boot. This helper
# enters a private mount namespace, re-flags /usr read-write there only, runs <command>
# (dnf -> kernel-install -> 05-rpmostree.install -> uki-sync-and-sign.sh all inherit the
# namespace, so ADR-034 keeps working), refreshes /run/yubiOS/usr-upper.manifest and
# /run/yubiOS/usr-upper.sha256, and exits with <command>'s exit code. The host's /usr
# mount keeps its read-only flag throughout.
#
# Exit codes: <command>'s own code; 64 usage; 75 /usr could not be made writable in the
# private namespace; 77 not root; 1 /usr is not the A/B overlay.
set -euo pipefail

USR_DIR="${YUBIOS_USR_DIR:-/usr}"
UPPER_DIR="${YUBIOS_USR_UPPER_DIR:-/run/yubiOS/ab/usr-a/upper}"
MANIFEST="${YUBIOS_USR_UPPER_MANIFEST:-/run/yubiOS/usr-upper.manifest}"
DIGEST="${YUBIOS_USR_UPPER_SHA256:-/run/yubiOS/usr-upper.sha256}"

usage() {
  cat <<'EOF'
Usage: yubiOS-usr-txn <command> [args...]
       yubiOS-usr-txn --refresh-manifest

Runs <command> with /usr writable in a private mount namespace (ADR-035) and then
refreshes the attested /usr upper manifest. Must run as root.
Use dnf install PACKAGE for a local addition. The upper survives OS rollback.
The transaction itself neither reseals the OS image nor signs a new UKI.
Use yubiOS-upgrade for an image built with the package before sealing.
EOF
}

log() {
  logger -t yubiOS-usr-txn -p auth.notice "$*" 2>/dev/null || true
}

# Same format as ab-etc-merge.sh yubios_usr_upper_manifest (keep the two in lockstep):
# "<path>\t<type>\t<sha256>\t<mode>\t<uid>\t<gid>", LC_ALL=C sorted by path.
yubios_usr_upper_manifest() {
  local upper="$1" manifest="$2" digest="$3" tmp path ty mode uid gid sum
  mkdir -p "$(dirname "$manifest")" "$(dirname "$digest")"
  tmp="${manifest}.tmp"
  : > "$tmp"
  if [ -d "$upper" ]; then
    while IFS=$'\t' read -r -d '' path ty mode uid gid; do
      case "$ty" in
        f) sum="$(sha256sum -- "$upper/$path" 2>/dev/null | cut -d' ' -f1)" ;;
        l) sum="$(readlink -- "$upper/$path" | sha256sum | cut -d' ' -f1)" ;;
        c) sum="whiteout" ;;
        *) continue ;;
      esac
      printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$path" "$ty" "${sum:-unreadable}" "$mode" "$uid" "$gid" >> "$tmp"
    done < <(cd "$upper" && LC_ALL=C find . -xdev -mindepth 1 \( -type f -o -type l -o -type c \) \
               -printf '%P\t%y\t%m\t%U\t%G\0' | LC_ALL=C sort -z)
  fi
  mv -f "$tmp" "$manifest"
  sha256sum "$manifest" | cut -d' ' -f1 > "$digest"
}

refresh_manifest() {
  if yubios_usr_upper_manifest "$UPPER_DIR" "$MANIFEST" "$DIGEST"; then
    log "manifest entries=$(grep -c '' "$MANIFEST" || true) sha256=$(cat "$DIGEST")"
    return 0
  fi
  echo "yubiOS-usr-txn: could not refresh $MANIFEST" >&2
  return 1
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  "") usage >&2; exit 64 ;;
esac

# rpm-ostreed runs outside the caller's private mount namespace. This is a
# usage diagnostic for direct invocations, not a restriction on a root shell.
if [ "${1##*/}" = rpm-ostree ]; then
  echo "yubiOS-usr-txn: rpm-ostree uses the system daemon. Run rpm-ostree status directly." >&2
  echo "Use yubiOS-usr-txn dnf install PACKAGE for the local /usr overlay or yubiOS-upgrade for a sealed image." >&2
  exit 64
fi

if [ "$(id -u)" -ne 0 ]; then
  echo "yubiOS-usr-txn: must run as root" >&2
  exit 77
fi

if [ "$1" = "--refresh-manifest" ]; then
  [ "$#" -eq 1 ] || { usage >&2; exit 64; }
  refresh_manifest
  exit $?
fi

if [ "$(findmnt -n -o FSTYPE "$USR_DIR" 2>/dev/null || true)" != "overlay" ]; then
  echo "yubiOS-usr-txn: $USR_DIR has no A/B overlay. Use yubiOS-upgrade for image changes." >&2
  exit 1
fi

log "begin: $*"
rc=0
# The inner shell re-flags /usr rw only in the new namespace (propagation private, so the
# remount never reaches the host mount table), then execs the command in place.
# shellcheck disable=SC2016 # the inner script expands its own positional arguments
unshare --mount --propagation private -- /bin/bash -c '
  usr="$1"; shift
  if ! mount -o remount,bind,rw "$usr" 2>/dev/null; then
    mount -o remount,rw "$usr" || { echo "yubiOS-usr-txn: cannot make $usr writable" >&2; exit 75; }
  fi
  exec "$@"
' yubiOS-usr-txn "$USR_DIR" "$@" || rc=$?
refresh_manifest || true
log "end rc=$rc: $*"
exit "$rc"
