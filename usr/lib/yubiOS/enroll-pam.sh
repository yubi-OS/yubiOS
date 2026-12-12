#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS PAM U2F enrollment for sudo and login
#
# Protocol: FIDO2/U2F via /dev/hidraw* (libfido2)
# pam-u2f >= 1.3.1 required (CVE-2025-23013 partial auth bypass)
# Source: https://www.yubico.com/support/security-advisories/ysa-2025-01/
#
# pamu2fcfg generates a credential handle + public key for the user.
# Stored in /etc/yubico/u2f_keys (central, 0600 root:root).
# Format: username:credentialHandle,publicKey,type,options[:credential2...]
# pam_u2f reads only the FIRST line for a user, so a re-enroll (second key) is
# spliced onto that line as ":cred2" instead of appending a new "user:" line.
# Source: https://github.com/Yubico/pam-u2f (pam-u2f 1.4.0 docs)
#
# Usage: enroll-pam.sh [username]   (explicit argument wins over SUDO_USER)

set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

# Verify pam-u2f is >= 1.3.1
check_pam_u2f_version

TARGET_USER="${1:-${SUDO_USER:-$(logname 2>/dev/null || id -un)}}"

yubiOS_log "Enrolling U2F for user: $TARGET_USER"
yubiOS_log "Touch U2F/HSM when the LED flashes..."

mkdir -p "$(dirname "$YUBICOS_U2F_KEYS")"
if [[ ! -e "$YUBICOS_U2F_KEYS" ]]; then
  install -m 0600 /dev/null "$YUBICOS_U2F_KEYS"
fi
chmod 0600 "$YUBICOS_U2F_KEYS"

# -u: username written at the start of the line (new user only)
# -n: print only ":credential" (no username) so it can be spliced onto an existing line
# -N: require PIN verification (FIDO2 user verification) for this credential
# -o/-i: origin/appid pam://yubiOS, matching `origin=pam://yubiOS` in yubiOS-system-auth and
#        yubiOS-sudo (the default is pam://<hostname>, which never matched; fvf35, OMN-36)
# The authfile is rewritten atomically at 0600 root:root, and the non-secret
# /var/lib/yubiOS/.pam-u2f-enrolled (0644) user list is refreshed for the System Trust panel.
if yubiOS_u2f_has_user "$TARGET_USER"; then
  yubiOS_log "$TARGET_USER already has a PAM U2F credential; adding this key to the same line."
  CRED="$(pamu2fcfg -n -o pam://yubiOS -i pam://yubiOS -N)"
else
  CRED="$(pamu2fcfg -u "$TARGET_USER" -o pam://yubiOS -i pam://yubiOS -N)"
fi
yubiOS_u2f_merge_credential "$TARGET_USER" "$CRED" "$YUBICOS_U2F_KEYS"
yubiOS_sync_pam_u2f_marker "$YUBICOS_U2F_KEYS"

echo ""
echo "PAM U2F enrolled for $TARGET_USER."
echo ""
echo "sudo now requires U2F/HSM touch."
echo "Test it in a new terminal before closing this session:"
echo "  sudo whoami"
echo ""
echo "IMPORTANT: If sudo fails and you are locked out:"
echo "  1. Boot with rd.break karg (edit in UEFI boot menu)"
echo "  2. mount -o remount,rw /sysroot"
echo "  3. Edit /sysroot/etc/pam.d/sudo — comment out pam_u2f line"
echo "  4. Reboot and re-enroll with a working U2F/HSM"
