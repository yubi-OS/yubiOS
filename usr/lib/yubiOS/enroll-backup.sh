#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS backup U2F/HSM enrollment
# Enrolls a second U2F/HSM for all active trust anchors.
# Run after primary enrollment. Both keys will unlock the system.
#
# Usage: enroll-backup.sh [username]
#   username defaults to the first PAM-U2F-enrolled user
#   (/var/lib/yubiOS/.pam-u2f-enrolled, else /etc/yubico/u2f_keys), then ${SUDO_USER:-yubios}.
# The LUKS2 target is always the yubiOS-luks partition on the boot disk
# (detect_luks2_partition, lib.sh); LUKS volumes on other disks are never touched.
set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

default_backup_user() {
  local u="" marker="${YUBIOS_STATE_DIR}/.pam-u2f-enrolled"
  if [[ -r "$marker" ]]; then
    u="$(grep -Em1 '^[^#[:space:]]+' "$marker" 2>/dev/null || true)"
  fi
  if [[ -z "$u" && -r "$YUBICOS_U2F_KEYS" ]]; then
    u="$(awk -F: '/^[^#[:space:]]/ && NF >= 2 && $2 != "" { print $1; exit }' "$YUBICOS_U2F_KEYS" 2>/dev/null || true)"
  fi
  printf '%s\n' "${u:-${SUDO_USER:-yubios}}"
}

TARGET_USER="${1:-$(default_backup_user)}"

yubiOS_log "Backup U2F/HSM enrollment (user: $TARGET_USER)"
yubiOS_log "Insert your BACKUP U2F/HSM and press Enter."
read -rp ""

wait_for_u2f_hsm

yubiOS_log "Enrolling backup: LUKS2 FIDO2"
LUKS_PART=""
if BOOT_DISK="$(yubiOS_boot_disk)"; then
  LUKS_PART="$(detect_luks2_partition "$BOOT_DISK" || true)"
fi
if [[ -n "$LUKS_PART" ]]; then
  systemd-cryptenroll \
    --fido2-device=auto \
    --fido2-with-client-pin=yes \
    --fido2-with-user-presence=yes \
    "$LUKS_PART"
  yubiOS_log "Backup LUKS2 FIDO2 enrolled on $LUKS_PART."
else
  yubiOS_warn "No yubiOS-luks partition on the boot disk; skipping the LUKS2 backup key."
fi

yubiOS_log "Enrolling backup: PAM U2F"
mkdir -p "$(dirname "$YUBICOS_U2F_KEYS")"
if [[ ! -e "$YUBICOS_U2F_KEYS" ]]; then
  install -m 0600 /dev/null "$YUBICOS_U2F_KEYS"
fi
# -n: credential only (":cred"), spliced onto $TARGET_USER's existing line (pam_u2f reads
#     only the first line per user); -o/-i must match origin=pam://yubiOS in the PAM stacks;
#     -N: require PIN verification.
if yubiOS_u2f_has_user "$TARGET_USER"; then
  CRED="$(pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N)"
else
  CRED="$(pamu2fcfg -u "$TARGET_USER" -o pam://yubiOS -i pam://yubiOS -N)"
fi
yubiOS_u2f_merge_credential "$TARGET_USER" "$CRED" "$YUBICOS_U2F_KEYS"
yubiOS_sync_pam_u2f_marker "$YUBICOS_U2F_KEYS"
yubiOS_log "Backup PAM U2F enrolled for $TARGET_USER."

echo ""
echo "Backup U2F/HSM enrolled. Test sudo with the backup key."
