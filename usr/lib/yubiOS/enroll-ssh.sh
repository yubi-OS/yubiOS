#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS SSH key enrollment via FIDO2 ed25519-sk (resident key)
#
# Protocol: FIDO2 via /dev/hidraw* (libfido2)
# ed25519-sk: private key stays on U2F/HSM; stub + pubkey stored on disk.
# -O resident: credential stored in U2F/HSM FIDO2 internal storage.
# Recovery: ssh-keygen -K regenerates stub from U2F/HSM on any new machine.
#
# Usage: enroll-ssh.sh [username]   (default: ${SUDO_USER:-yubios})
#
# Per-device credential (fvf46/fvf47): -O user=<user>@<machine-id[0:8]> makes the
# resident credential unique per board, so enrolling a second board no longer
# overwrites the first board's ssh:yubiOS credential on the same key.
#
# The key stub belongs to the target user, never to root: during first-boot
# enrollment a systemd-homed home is a locked LUKS image, so the stub is staged in
# /var/lib/yubiOS/ssh/<user>/ (0700, owned by the user) and copied into ~/.ssh on
# first login by the yubiOS-ssh-stub-import.service user unit. When the home is
# already mounted and writable (classic users), it is installed there directly.
#
# Source: https://www.openssh.com/txt/release-8.2 (OpenSSH 8.2 FIDO2 support)
# Source: libfido2 v1.16.0 hidraw communication
# Requires: OpenSSH >= 8.2, U2F/HSM firmware >= 5.2.3, libfido2 >= 1.10

set -euo pipefail
# shellcheck source=usr/lib/yubiOS/lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"

HOST_TAG="$(yubiOS_host_tag)"

# Unprivileged self-service (`yubiOS-enroll-ssh` run by a logged-in user): the key goes
# straight into the caller's own ~/.ssh, as before; only root may enroll for others.
if [[ "$(id -u)" -ne 0 && "${YUBIOS_TEST_ALLOW_NONROOT:-0}" != 1 ]]; then
  ME="$(id -un)"
  TARGET_USER="${1:-$ME}"
  [[ "$TARGET_USER" == "$ME" ]] || yubiOS_die "Only root can enroll an SSH key for another user ($TARGET_USER)."
  SSH_DIR="${HOME:?HOME is not set}/.ssh"
  KEY_FILE="${SSH_DIR}/id_ed25519_sk"
  if [[ -f "$KEY_FILE" ]]; then
    yubiOS_warn "Existing key at $KEY_FILE. Skipping. Delete it first to re-enroll."
    exit 0
  fi
  install -d -m 0700 "$SSH_DIR"
  yubiOS_log "Generating ed25519-sk resident key for ${TARGET_USER}@${HOST_TAG} (touch U2F/HSM twice when prompted)..."
  ssh-keygen -t ed25519-sk \
    -O resident \
    -O verify-required \
    -O application=ssh:yubiOS \
    -O "user=${TARGET_USER}@${HOST_TAG}" \
    -f "$KEY_FILE" \
    -C "${TARGET_USER}@yubiOS-${HOST_TAG}"
  chmod 0600 "$KEY_FILE"
  chmod 0644 "${KEY_FILE}.pub"
  echo ""
  echo "SSH key generated: $KEY_FILE"
  echo ""
  cat "${KEY_FILE}.pub"
  exit 0
fi

TARGET_USER="${1:-${SUDO_USER:-yubios}}"
STAGE_ROOT="${YUBIOS_SSH_STAGE_DIR:-${YUBIOS_STATE_DIR}/ssh}"
STAGE_DIR="${STAGE_ROOT}/${TARGET_USER}"
KEY_FILE="${STAGE_DIR}/id_ed25519_sk"

case "$TARGET_USER" in
  ""|*/*|.*) yubiOS_die "Invalid target user '$TARGET_USER'" ;;
esac

# Resolve the target UID and home: classic passwd users first, then systemd-homed.
TARGET_UID=""
TARGET_HOME=""
if TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null)"; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
else
  TARGET_UID=""
  homed_json="$(homectl inspect --json=short "$TARGET_USER" 2>/dev/null || true)"
  if [[ -n "$homed_json" ]]; then
    TARGET_UID="$(printf '%s' "$homed_json" | sed -n 's/.*"uid"[[:space:]]*:[[:space:]]*\([0-9][0-9]*\).*/\1/p' | head -n1)"
    TARGET_HOME="$(printf '%s' "$homed_json" | sed -n 's/.*"homeDirectory"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)"
  fi
fi
[[ -n "$TARGET_HOME" ]] || TARGET_HOME="/home/${TARGET_USER}"
if [[ "$TARGET_USER" != root && "$TARGET_HOME" == /root* ]]; then
  yubiOS_die "Refusing to place ${TARGET_USER}'s SSH key under $TARGET_HOME"
fi

if [[ -f "$KEY_FILE" ]]; then
  yubiOS_warn "Existing staged key at $KEY_FILE. Skipping. Delete it first to re-enroll."
  exit 0
fi

install -d -m 0755 "$STAGE_ROOT"
install -d -m 0700 "$STAGE_DIR"

yubiOS_log "Generating ed25519-sk resident key for ${TARGET_USER}@${HOST_TAG} (touch U2F/HSM twice when prompted)..."
yubiOS_log "First touch: create credential. Second touch: verify."

# -O resident: store discoverable credential on U2F/HSM (limited slots)
# -O verify-required: require FIDO2 PIN on every use (not just touch)
# -O application: namespaced so credential is identifiable on the key
# -O user: per-user, per-device credential id (no cross-board overwrite)
# Source: ssh-keygen(1) man page, OpenSSH 8.3+
ssh-keygen -t ed25519-sk \
  -O resident \
  -O verify-required \
  -O application=ssh:yubiOS \
  -O "user=${TARGET_USER}@${HOST_TAG}" \
  -f "$KEY_FILE" \
  -C "${TARGET_USER}@yubiOS-${HOST_TAG}"

chmod 0600 "$KEY_FILE"
chmod 0644 "${KEY_FILE}.pub"
if [[ -n "$TARGET_UID" ]]; then
  chown -R "${TARGET_UID}:${TARGET_UID}" "$STAGE_DIR"
else
  yubiOS_warn "Could not resolve a UID for $TARGET_USER; staged key stays root-owned until first login import."
fi

INSTALLED=""
if [[ -n "$TARGET_UID" && -d "$TARGET_HOME" && -w "$TARGET_HOME" ]]; then
  install -d -m 0700 -o "$TARGET_UID" -g "$TARGET_UID" "$TARGET_HOME/.ssh"
  if [[ ! -e "$TARGET_HOME/.ssh/id_ed25519_sk" ]]; then
    install -m 0600 -o "$TARGET_UID" -g "$TARGET_UID" "$KEY_FILE" "$TARGET_HOME/.ssh/id_ed25519_sk"
    install -m 0644 -o "$TARGET_UID" -g "$TARGET_UID" "${KEY_FILE}.pub" "$TARGET_HOME/.ssh/id_ed25519_sk.pub"
    INSTALLED="$TARGET_HOME/.ssh/id_ed25519_sk"
  fi
fi

echo ""
echo "SSH key generated for ${TARGET_USER}: staged at $KEY_FILE"
if [[ -n "$INSTALLED" ]]; then
  echo "Installed into $INSTALLED"
else
  echo "It will be copied to ~${TARGET_USER}/.ssh/ on first login (yubiOS-ssh-stub-import.service)."
fi
echo ""
echo "Your public key (add to remote ~/.ssh/authorized_keys):"
echo ""
cat "${KEY_FILE}.pub"
echo ""
echo "Copy to remote hosts:"
echo "  ssh-copy-id -i ~/.ssh/id_ed25519_sk.pub user@hostname"
echo ""
echo "On a new machine, recover stub from U2F/HSM:"
echo "  ssh-keygen -K"
echo ""
echo "GitHub: Settings -> SSH Keys -> New -> paste the public key above."
