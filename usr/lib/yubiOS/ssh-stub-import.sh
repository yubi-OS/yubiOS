#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Runs as the logged-in user (yubiOS-ssh-stub-import.service, systemd --user):
# copy /var/lib/yubiOS/ssh/$USER/id_ed25519_sk{,.pub} into ~/.ssh when missing.
set -euo pipefail

user="$(id -un)"
src="${YUBIOS_SSH_STAGE_DIR:-/var/lib/yubiOS/ssh}/${user}"
home="${HOME:?HOME is not set}"

[ -r "$src/id_ed25519_sk" ] || exit 0
install -d -m 0700 "$home/.ssh"
if [ ! -e "$home/.ssh/id_ed25519_sk" ]; then
  install -m 0600 "$src/id_ed25519_sk" "$home/.ssh/id_ed25519_sk"
fi
if [ -r "$src/id_ed25519_sk.pub" ] && [ ! -e "$home/.ssh/id_ed25519_sk.pub" ]; then
  install -m 0644 "$src/id_ed25519_sk.pub" "$home/.ssh/id_ed25519_sk.pub"
fi
echo "yubiOS: imported ed25519-sk key stub into $home/.ssh"
