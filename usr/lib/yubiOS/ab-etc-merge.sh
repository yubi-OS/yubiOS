#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# yubiOS /etc housekeeping, LVM Activation, /usr A/B 3-Way OverlayFS Mount, and yubios-root Mount
#
# Part 1 (always, independent of disk encryption): /etc housekeeping
#   - purge stale libfast_homed /etc drop-ins, clock floor (/usr/lib/clock-epoch, home mtimes),
#     PAM system-auth re-sync, kernel-install hook sync, PAM-U2F marker, IMA policy sync.
#
# Part 2 (only when /dev/mapper/crypt exists):
#   - /dev/mapper/crypt (LUKS2)
#     - LVM VG 'lvm':
#       * /dev/lvm/usr_a       (1%VG)  : mounted at /run/yubiOS/ab/usr-a (rw)
#       * /dev/lvm/usr_b       (1%VG)  : mounted at /run/yubiOS/ab/usr-b (rw)
#       * /dev/lvm/yubios-var  (12%VG) : mounted at /run/yubiOS/var-bulk, its oci/ and containers/
#                                        bind-mounted onto /var/lib/yubiOS/oci and /var/lib/containers
#                                        (optional: cards enrolled before Wave 2B have no yubios-var)
#       * /dev/lvm/yubios-root (84%VG) : mounted at /var/home (rw) for systemd-homed
#       * 2%VG unallocated at end
#   - A /dev/mapper/crypt that holds any other VG (fvf47: Ubuntu 'ubuntu-vg') is refused
#     loudly (exit 1) instead of silently skipping the overlay.
#
# Mounts a 3-way upper/lower/work OverlayFS directly onto /usr (NOT on /):
#   - lowerdir : /run/yubiOS/ab/usr-b/lower:/run/yubiOS/ab/usr-base
#   - upperdir : /run/yubiOS/ab/usr-a/upper
#   - workdir  : /run/yubiOS/ab/usr-a/work
#
# ADR-035 (OMN-211): after the overlay is up, the upper is inventoried into
# /run/yubiOS/usr-upper.manifest (+ .sha256, reported by yubiOS-attestd) and the /usr
# mount is flagged read-only per mount. yubiOS-usr-txn <cmd> is the only writer: it
# re-flags /usr rw inside a private mount namespace. /etc/yubiOS/usr-upper-writable
# opts a machine out (developer use; attestation still reports the real mount state).

set -euo pipefail

# ── Part 1: /etc housekeeping (runs before and without LUKS) ───────────────

# Purge the libfast_homed.so LD_PRELOAD drop-ins that fccd6e43/2641a872 copied into the persistent
# /etc on every boot. A same-named /etc drop-in overrides the image's /usr/lib copy, so without
# this purge an already-enrolled device would keep preloading the shim into systemd-homed,
# systemd-homework and the whole GDM process tree (fallocate>64MiB -> EOPNOTSUPP, fsck skipped,
# syncfs() stubbed, D-Bus secrets rewritten, all sd_bus_call timeouts forced to >=600s).
# The image's /usr/lib/systemd/system/systemd-homed.service.d/yubiOS-homed.conf (mkfs journal
# size only) stays authoritative.
for unit_dropin in systemd-homed.service.d gdm.service.d; do
  stale="/etc/systemd/system/${unit_dropin}/yubiOS-homed.conf"
  if [ -f "$stale" ] && grep -qE 'LD_PRELOAD|libfast_homed|assume_storage_prezeroed' "$stale" 2>/dev/null; then
    rm -f "$stale"
    rmdir "/etc/systemd/system/${unit_dropin}" 2>/dev/null || true
    YUBIOS_NEED_DAEMON_RELOAD=1
  fi
done
if [ "${YUBIOS_NEED_DAEMON_RELOAD:-0}" = 1 ]; then
  # This runs Before=systemd-homed.service, so a reload makes the purge effective this boot.
  systemctl daemon-reload >/dev/null 2>&1 || true
fi

# Prevent RTC-less cold-boot clock skew (e.g. ROCK 5B resetting to TIME_EPOCH 00:00:00 UTC)
# from placing /var/home/*.home superblocks or homed identity records in the "future", which
# otherwise forces e2fsck inside systemd-homework activate to scan the full 164 GiB home image.
printf '[options]\nbroken_system_clock = true\n' > /etc/e2fsck.conf 2>/dev/null || true

# Never let the clock run behind the image build: /usr/lib/clock-epoch carries the
# SOURCE_DATE_EPOCH mtime (Containerfile), and homes/identity records only move forward.
yubios_clock_floor() {
  local max_ts=0 ts ref_path now_ts
  for ref_path in /usr/lib/clock-epoch /var/home /var/home/*.home /var/lib/systemd/home/*.identity; do
    [ -e "$ref_path" ] || continue
    ts="$(stat -c %Y "$ref_path" 2>/dev/null || echo 0)"
    if [ "${ts:-0}" -gt "$max_ts" ] 2>/dev/null; then
      max_ts="$ts"
    fi
  done
  now_ts="$(date +%s 2>/dev/null || echo 0)"
  if [ "$max_ts" -gt 0 ] && [ "$now_ts" -le "$max_ts" ] 2>/dev/null; then
    date -s "@$((max_ts + 1))" >/dev/null 2>&1 || true
  fi
}
yubios_clock_floor

# Ensure authselect-apply-changes cannot overwrite yubiOS PAM system-auth/password-auth
# (which otherwise strips pam_systemd_home.so from login on tty1/kmsconvt and causes
# user@<uid>.service's (sd-pam) helper to broadcast the U2F/HSM PIN prompt to serial wall).
if [ -f /usr/lib/pam.d/yubiOS-system-auth ]; then
  for pam_target in /etc/pam.d/system-auth /etc/pam.d/password-auth; do
    if [ -L "$pam_target" ] || ! cmp -s /usr/lib/pam.d/yubiOS-system-auth "$pam_target" 2>/dev/null; then
      rm -f "$pam_target"
      cp /usr/lib/pam.d/yubiOS-system-auth "$pam_target"
    fi
  done
fi

# Ensure kernel-install hooks in /etc/kernel/install.d stay synced to yubiOS's
# same-FS dracut + U2F/HSM UKI re-sign + local composefs OCI repository hooks (ADR-034),
# so a package upgrade of rpm-ostree or systemd-udev in the /usr overlay cannot
# restore the cross-device EXDEV 05-rpmostree.install scriptlet.
if [ -d /usr/lib/kernel/install.d ]; then
  mkdir -p /etc/kernel/install.d /var/lib/yubiOS/oci
  for khook in 05-rpmostree.install 95-yubios-uki-resign.install; do
    if [ -f "/usr/lib/kernel/install.d/$khook" ]; then
      cp -f "/usr/lib/kernel/install.d/$khook" "/etc/kernel/install.d/$khook"
      chmod 0755 "/etc/kernel/install.d/$khook"
    fi
  done
fi

# Publish the non-secret PAM-U2F enrolled-user list (0644) derived from the 0600 authfile so
# the unprivileged GNOME System Trust panel sees owner-key evidence (fvf46/fvf47 "Partial").
u2f_keys="/etc/yubico/u2f_keys"
if [ -f "$u2f_keys" ]; then
  mkdir -p /var/lib/yubiOS
  if u2f_tmp="$(mktemp /var/lib/yubiOS/.pam-u2f-enrolled.XXXXXX 2>/dev/null)"; then
    awk -F: '/^[^#[:space:]]/ && NF >= 2 && $2 != "" { print $1 }' "$u2f_keys" 2>/dev/null \
      | LC_ALL=C sort -u > "$u2f_tmp" || true
    chmod 0644 "$u2f_tmp"
    mv -f "$u2f_tmp" /var/lib/yubiOS/.pam-u2f-enrolled
  fi
fi

# Keep the signed IMA custom policy (stage-ima-policy.sh) in /etc in step with the A/B /usr:
# copy /usr/lib/yubiOS/ima/ima-policy to /etc/ima/ima-policy, but only when this boot's %:.ima
# holds the yubios-ima signer. Without the key a signed policy cannot load, and 99yubios-ima's
# pre-pivot guard removes it to keep PID 1's ima_setup() from freezing; it reinstates the file
# itself on the next boot that has the key.
# OMN-212: no security.ima here. PID 1 has already loaded the policy by now, and the 265-byte
# signature on the live /etc makes the bootc /etc merge fail with ERANGE (128-byte lgetxattr
# buffer). The copy goes to a fresh inode (temp file + rename), and the next boot's initramfs
# re-applies ima-policy.sig.hex at pre-pivot. yubiOS-ima-etc-clean.service runs after this
# unit and clears an xattr the initramfs left on an unchanged file.
ima_src="${YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima}/ima-policy"
ima_hex="${YUBIOS_IMA_DIR:-/usr/lib/yubiOS/ima}/ima-policy.sig.hex"
ima_dst="${YUBIOS_ETC_DIR:-/etc}/ima/ima-policy"
if [ -s "$ima_src" ] && [ -s "$ima_hex" ] && command -v keyctl >/dev/null 2>&1 \
   && keyctl list %:.ima 2>/dev/null | grep -q 'yubios-ima'; then
  mkdir -p "$(dirname "$ima_dst")"
  if ! cmp -s "$ima_src" "$ima_dst" 2>/dev/null; then
    ima_tmp="$(dirname "$ima_dst")/.ima-policy.sync.$$"
    if ! { install -m 0644 "$ima_src" "$ima_tmp" && mv -f "$ima_tmp" "$ima_dst"; }; then
      rm -f "$ima_tmp"
    fi
  fi
fi

# ── Part 2: crypt > lvm > /usr A/B overlay + /var/home ─────────────────────

if [ ! -e /dev/mapper/crypt ]; then
  exit 0
fi

USR_A="/dev/lvm/usr_a"
USR_B="/dev/lvm/usr_b"
YUBIOS_ROOT_LV="/dev/lvm/yubios-root"
YUBIOS_VAR_LV="/dev/lvm/yubios-var"

udevadm settle --timeout=10 >/dev/null 2>&1 || true
pv_vg="$(lvm pvs --noheadings -o vg_name /dev/mapper/crypt 2>/dev/null | tr -d '[:space:]' || true)"
if [ -n "$pv_vg" ] && [ "$pv_vg" != "lvm" ]; then
  echo "<3>yubiOS: /dev/mapper/crypt holds foreign VG '$pv_vg' (expected 'lvm'); refusing overlay mount" >&2
  exit 1
fi

for _ in $(seq 1 10); do
  lvm vgchange -ay lvm >/dev/null 2>&1 || true
  if [ -b "$USR_A" ] && [ -b "$USR_B" ]; then
    break
  fi
  udevadm settle --timeout=1 >/dev/null 2>&1 || true
  sleep 1
done

if [ ! -b "$USR_A" ] || [ ! -b "$USR_B" ]; then
  if [ -f /var/lib/yubiOS/.luks-enrolled ]; then
    echo "<3>yubiOS: VG 'lvm' (usr_a/usr_b) not found inside /dev/mapper/crypt on an enrolled device; refusing to continue without the /usr overlay and /var/home" >&2
    exit 1
  fi
  echo "<5>yubiOS: /dev/mapper/crypt has no VG 'lvm' and LUKS enrollment has not completed; skipping overlay mount" >&2
  exit 0
fi

# fsck the LVs before mounting them (fvf46: "EXT4-fs warning: mounting unchecked fs").
for lv in "$USR_A" "$USR_B" "$YUBIOS_ROOT_LV"; do
  [ -b "$lv" ] || continue
  if ! findmnt -rn -S "$lv" >/dev/null 2>&1; then
    fsck_rc=0
    e2fsck -p "$lv" >/dev/null 2>&1 || fsck_rc=$?
    if [ "$fsck_rc" -ge 4 ]; then
      echo "<4>yubiOS: e2fsck -p $lv left errors uncorrected (rc=$fsck_rc)" >&2
    fi
  fi
done

mkdir -p /run/yubiOS/ab/usr-a /run/yubiOS/ab/usr-b /run/yubiOS/ab/usr-base

if ! mountpoint -q /run/yubiOS/ab/usr-a; then
  mount -o rw "$USR_A" /run/yubiOS/ab/usr-a 2>/dev/null || { echo "<3>yubiOS: cannot mount $USR_A" >&2; exit 1; }
fi

if ! mountpoint -q /run/yubiOS/ab/usr-b; then
  mount -o rw "$USR_B" /run/yubiOS/ab/usr-b 2>/dev/null || { echo "<3>yubiOS: cannot mount $USR_B" >&2; exit 1; }
fi

mkdir -p /run/yubiOS/ab/usr-a/upper /run/yubiOS/ab/usr-a/lower /run/yubiOS/ab/usr-a/work
mkdir -p /run/yubiOS/ab/usr-b/upper /run/yubiOS/ab/usr-b/lower /run/yubiOS/ab/usr-b/work

if [ "$(findmnt -n -o FSTYPE /usr 2>/dev/null || true)" != "overlay" ]; then
  if ! mountpoint -q /run/yubiOS/ab/usr-base; then
    mount --bind /usr /run/yubiOS/ab/usr-base
    mount -o remount,ro,bind /run/yubiOS/ab/usr-base 2>/dev/null || true
  fi
  # F2: keep the base bind out of /usr's shared peer group, so the overlay mounted on
  # /usr below does not propagate onto it and the lazy detach after the overlay mount
  # cannot propagate back to /usr.
  mount --make-private /run/yubiOS/ab/usr-base 2>/dev/null || true
  # F1: the merged /usr root reports the upper dir's mtime. Pin it to the image /usr
  # mtime that systemd-update-done stamped into /etc/.updated on Boot 1, so
  # ConditionNeedsUpdate=/etc stays false and ldconfig.service does not rerun on Boot 2+.
  touch -c -m -r /run/yubiOS/ab/usr-base /run/yubiOS/ab/usr-a/upper 2>/dev/null || true
  mount -t overlay overlay     -o "lowerdir=/run/yubiOS/ab/usr-b/lower:/run/yubiOS/ab/usr-base,upperdir=/run/yubiOS/ab/usr-a/upper,workdir=/run/yubiOS/ab/usr-a/work"     /usr
  # F2: overlayfs holds private clones of its layers, and nothing reads the base bind
  # after this point. Detach it now so no run-yubiOS-ab-usr\x2dbase.mount unit is left
  # for umount.target to fail on (EBUSY) at shutdown.
  umount -l /run/yubiOS/ab/usr-base 2>/dev/null || true
fi

# ADR-035 begin: /usr upper inventory + read-only-by-default /usr mount
# Manifest line: "<path>\t<type>\t<sha256>\t<mode>\t<uid>\t<gid>", LC_ALL=C sorted by path.
# Type f hashes the content, l hashes the symlink target, c (overlay whiteout: a file
# deleted from the image) records "whiteout". Same format as usr-txn.sh --refresh-manifest.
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

usr_upper_dir="/run/yubiOS/ab/usr-a/upper"
usr_upper_manifest="/run/yubiOS/usr-upper.manifest"
usr_upper_sha256="/run/yubiOS/usr-upper.sha256"
if yubios_usr_upper_manifest "$usr_upper_dir" "$usr_upper_manifest" "$usr_upper_sha256"; then
  echo "<6>yubiOS: /usr upper entries=$(grep -c '' "$usr_upper_manifest" || true) sha256=$(cat "$usr_upper_sha256")" >&2
else
  echo "<4>yubiOS: could not inventory the /usr upper ($usr_upper_dir)" >&2
fi

if [ -e /etc/yubiOS/usr-upper-writable ]; then
  echo "<5>yubiOS: /etc/yubiOS/usr-upper-writable present; /usr overlay left read-write" >&2
elif [ "$(findmnt -n -o FSTYPE /usr 2>/dev/null || true)" = "overlay" ]; then
  # Per-mount flag first (the overlay superblock stays rw for yubiOS-usr-txn); fall back to
  # a superblock remount only when the bind remount is refused.
  if ! mount -o remount,bind,ro /usr 2>/dev/null; then
    mount -o remount,ro /usr 2>/dev/null || echo "<4>yubiOS: could not flag /usr read-only" >&2
  fi
fi
# ADR-035 end

if [ -b "$YUBIOS_ROOT_LV" ]; then
  mkdir -p /var/home
  if ! mountpoint -q /var/home; then
    mount -o noatime,noinit_itable "$YUBIOS_ROOT_LV" /var/home 2>/dev/null \
      || mount "$YUBIOS_ROOT_LV" /var/home 2>/dev/null || true
  fi
  if [ ! -e /home ] && [ ! -L /home ]; then
    ln -s var/home /home
  fi
fi

# Wave 2B: the yubios-var LV carries the local composefs OCI repository and podman storage,
# so bulk image data lives inside the encrypted VG and never fills p2 (/sysroot). Data that
# an earlier boot left on p2 is copied onto the LV first, then cleared from p2 so its blocks
# are freed and nothing stays shadowed under the bind mount. A card without yubios-var
# (enrolled before Wave 2B) skips this block and keeps both directories on p2.
#   $1 = directory on the LV, $2 = directory on p2, $3 = file that marks an LV copy as done
#        ("" = the LV directory counts as done once it is non-empty)
yubios_bind_var_bulk() {
  local lv_dir="$1" p2_dir="$2" done_marker="$3" lv_done=0
  mkdir -p "$lv_dir" "$p2_dir"
  chmod 0755 "$lv_dir"
  if mountpoint -q "$p2_dir"; then
    return 0
  fi
  if [ -n "$done_marker" ]; then
    [ -f "$lv_dir/$done_marker" ] && lv_done=1
  else
    [ -n "$(ls -A "$lv_dir" 2>/dev/null || true)" ] && lv_done=1
  fi
  if [ -n "$(ls -A "$p2_dir" 2>/dev/null || true)" ]; then
    if [ "$lv_done" = 0 ]; then
      if ! cp -a "$p2_dir/." "$lv_dir/"; then
        echo "<4>yubiOS: copying $p2_dir onto yubios-var failed; leaving it on p2" >&2
        return 0
      fi
    fi
    rm -rf "${p2_dir:?}/"* "${p2_dir:?}/".[!.]* "${p2_dir:?}/"..?* 2>/dev/null || true
  fi
  mount --bind "$lv_dir" "$p2_dir" 2>/dev/null \
    || echo "<4>yubiOS: cannot bind $lv_dir onto $p2_dir" >&2
}

if [ -b "$YUBIOS_VAR_LV" ]; then
  mkdir -p "/run/yubiOS/var-bulk" "/var/lib/yubiOS/oci" "/var/lib/containers"
  if ! mountpoint -q "/run/yubiOS/var-bulk"; then
    e2fsck -p "$YUBIOS_VAR_LV" >/dev/null 2>&1 || true
    mount -o noatime,noinit_itable "$YUBIOS_VAR_LV" "/run/yubiOS/var-bulk" 2>/dev/null \
      || mount "$YUBIOS_VAR_LV" "/run/yubiOS/var-bulk" 2>/dev/null \
      || echo "<4>yubiOS: cannot mount $YUBIOS_VAR_LV; OCI and podman storage stay on p2" >&2
  fi
  if mountpoint -q "/run/yubiOS/var-bulk"; then
    yubios_bind_var_bulk "/run/yubiOS/var-bulk/oci" "/var/lib/yubiOS/oci" index.json
    yubios_bind_var_bulk "/run/yubiOS/var-bulk/containers" "/var/lib/containers" ""
  fi
fi

# /var/home now holds the LV: re-apply the clock floor against the real home images.
if command -v yubios_clock_floor >/dev/null 2>&1; then
  yubios_clock_floor
fi
