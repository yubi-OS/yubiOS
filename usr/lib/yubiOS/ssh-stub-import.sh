#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Runs as the logged-in user (yubiOS-ssh-stub-import.service, systemd --user):
# copy /var/lib/yubiOS/ssh/$USER/id_ed25519_sk{,.pub} into ~/.ssh when missing, and
# the backup stub id_ed25519_sk_backup{,.pub} staged by yubiOS-enroll-backup
# (enroll-backup.sh) alongside it, so the backup key works for SSH on first login.
# Existing files in ~/.ssh are never overwritten.
set -euo pipefail

user="$(id -un)"
src="${YUBIOS_SSH_STAGE_DIR:-/var/lib/yubiOS/ssh}/${user}"
home="${HOME:?HOME is not set}"

[ -r "$src/id_ed25519_sk" ] || exit 0
install -d -m 0700 "$home/.ssh"
imported=""
for stub in id_ed25519_sk id_ed25519_sk_backup; do
  [ -r "$src/$stub" ] || continue
  if [ ! -e "$home/.ssh/$stub" ]; then
    install -m 0600 "$src/$stub" "$home/.ssh/$stub"
    imported="$imported $stub"
  fi
  if [ -r "$src/$stub.pub" ] && [ ! -e "$home/.ssh/$stub.pub" ]; then
    install -m 0644 "$src/$stub.pub" "$home/.ssh/$stub.pub"
  fi
done
if [ -n "$imported" ]; then
  echo "yubiOS: imported ed25519-sk key stub(s)${imported} into $home/.ssh"
fi
