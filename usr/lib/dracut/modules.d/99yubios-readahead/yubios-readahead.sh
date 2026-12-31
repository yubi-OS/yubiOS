#!/bin/sh
# SPDX-License-Identifier: LGPL-2.1-or-later
# dracut sources this hook before fsck and sysroot.mount. On x86, disable
# speculative reads on the backing disk before composefs reads verity files.
# Keep variables and exits local to this subshell. Never guess a disk name.
(
    [ "$(uname -m)" = x86_64 ] || exit 0
    [ "$(getarg root=)" = LABEL=yubiOS-root ] || exit 0
    prefix=${YUBIOS_READAHEAD_ROOT:-}  # temporary /dev and /sys trees in tests

    # Follow the same udev link as sysroot.mount. In sysfs a partition is
    # nested directly under its disk, even for mmcblk0p2 and nvme0n1p2.
    partition_disk() {
        node=$(readlink -e "$1") || return 1
        part=$(readlink -e "$prefix/sys/class/block/${node##*/}") || return 1
        [ -f "$part/partition" ] || return 1
        printf '%s\n' "${part%/*}"
    }

    if ! disk=$(partition_disk "$prefix/dev/disk/by-label/yubiOS-root"); then
        warn "yubiOS: cannot resolve yubiOS-root partition, leaving read-ahead unchanged"
        exit 0
    fi

    # A second flashed disk can claim the same label. When systemd-boot
    # identifies the ESP, require it to be on the selected disk as well.
    loader="$prefix/sys/firmware/efi/efivars/LoaderDevicePartUUID-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"
    if [ -r "$loader" ]; then
        uuid=$(dd if="$loader" bs=1 skip=4 2>/dev/null | tr -d '\000' | tr 'A-F' 'a-f')
        if ! esp_disk=$(partition_disk "$prefix/dev/disk/by-partuuid/$uuid") || [ "$esp_disk" != "$disk" ]; then
            warn "yubiOS: cannot match loader ESP to yubiOS-root disk, leaving read-ahead unchanged"
            exit 0
        fi
    fi

    knob="$disk/queue/read_ahead_kb"
    if [ -f "$knob" ] && printf '0\n' > "$knob" && IFS= read -r value < "$knob" && [ "$value" = 0 ]; then
        info "yubiOS: ${disk##*/} read_ahead_kb=0 before /sysroot"
    else
        warn "yubiOS: failed to set $knob to 0 before /sysroot"
    fi
)
