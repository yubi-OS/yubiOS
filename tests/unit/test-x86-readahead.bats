#!/usr/bin/env bats
# SPDX-License-Identifier: LGPL-2.1-or-later
# Source the pre-mount hook exactly as dracut does, using fake /dev and /sys.

setup() {
    moddir="$BATS_TEST_DIRNAME/../../usr/lib/dracut/modules.d/99yubios-readahead"
    export YUBIOS_READAHEAD_ROOT="$BATS_TEST_TMPDIR"
    dev="$YUBIOS_READAHEAD_ROOT/dev"
    sys="$YUBIOS_READAHEAD_ROOT/sys"
    mkdir -p "$dev/disk/by-label" "$dev/disk/by-partuuid" "$sys/class/block"
    export arch=x86_64 root_arg=LABEL=yubiOS-root
}

make_partition() {
    mkdir -p "$sys/devices/$1/queue" "$sys/devices/$1/$2"
    echo 128 > "$sys/devices/$1/queue/read_ahead_kb"
    echo "$3" > "$sys/devices/$1/$2/partition"
    ln -s "../../devices/$1/$2" "$sys/class/block/$2"
    touch "$dev/$2"
}

make_esp() {
    make_partition "$1" "$2" 1
    ln -s "../../$2" "$dev/disk/by-partuuid/a1234567-bcde-1234-abcd-1234567890ab"
    mkdir -p "$sys/firmware/efi/efivars"
    {
        printf '\007\000\000\000'
        printf 'A1234567-BCDE-1234-ABCD-1234567890AB\n' | sed 's/./&\x00/g' | tr '\n' '\000'
    } > "$sys/firmware/efi/efivars/LoaderDevicePartUUID-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"
}

run_hook() {
    # shellcheck disable=SC2016
    run sh -ec '
        uname() { echo "$arch"; }
        getarg() { [ "$1" = root= ] && echo "$root_arg"; }
        info() { echo "$*"; }
        warn() { echo "Warning: $*" >&2; }
        . "$1"
        echo continued
    ' dracut "$moddir/yubios-readahead.sh"
    [ "$status" -eq 0 ]
    [[ "$output" == *continued ]]
}

@test "dracut selects pre-mount on x86_64 only and waits for the root device" {
    # shellcheck disable=SC1091
    source "$moddir/module-setup.sh"
    DRACUT_ARCH=x86_64 check
    if DRACUT_ARCH=aarch64 check; then return 1; fi
    [[ " $(depends) " == *" initqueue "* ]]
    inst_multiple() { echo "$*"; }
    inst_hook() { echo "$*"; }
    run install
    [ "$status" -eq 0 ]
    [[ "$output" == *"pre-mount 10 $moddir/yubios-readahead.sh"* ]]
    grep -Fq 'pre-mount/10-yubios-readahead\.sh' "$BATS_TEST_DIRNAME/../../Containerfile"
}

@test "x86 pre-mount changes only the root parent queue and verifies its value" {
    make_partition sda sda2 2
    make_partition sdb sdb2 2
    make_esp sdb sdb1
    ln -s ../../sdb2 "$dev/disk/by-label/yubiOS-root"
    run_hook
    [[ "$output" == *"sdb read_ahead_kb=0 before /sysroot"* ]]
    [ "$(cat "$sys/devices/sdb/queue/read_ahead_kb")" = 0 ]
    [ "$(cat "$sys/devices/sda/queue/read_ahead_kb")" = 128 ]
}

@test "a different root disk name works without a loader variable or diagnostic break" {
    make_partition mmcblk1 mmcblk1p2 2
    make_partition sdb sdb2 2
    ln -s ../../mmcblk1p2 "$dev/disk/by-label/yubiOS-root"
    run_hook
    [ "$(cat "$sys/devices/mmcblk1/queue/read_ahead_kb")" = 0 ]
    [ "$(cat "$sys/devices/sdb/queue/read_ahead_kb")" = 128 ]
}

@test "arm64 and unrelated root= arguments leave all queues unchanged" {
    make_partition sdb sdb2 2
    ln -s ../../sdb2 "$dev/disk/by-label/yubiOS-root"
    arch=aarch64 run_hook
    root_arg=LABEL=other run_hook
    [ "$(cat "$sys/devices/sdb/queue/read_ahead_kb")" = 128 ]
}

@test "a different ESP disk prevents tuning a second card with the same label" {
    make_partition sdb sdb2 2
    make_esp sdc sdc1
    ln -s ../../sdb2 "$dev/disk/by-label/yubiOS-root"
    run_hook
    [[ "$output" == *"cannot match loader ESP"* ]]
    [ "$(cat "$sys/devices/sdb/queue/read_ahead_kb")" = 128 ]
    [ "$(cat "$sys/devices/sdc/queue/read_ahead_kb")" = 128 ]
}

@test "unresolved root and missing queue warn without guessing or blocking other hooks" {
    make_partition sdb sdb2 2
    run_hook
    [[ "$output" == *"cannot resolve"* ]]
    [ "$(cat "$sys/devices/sdb/queue/read_ahead_kb")" = 128 ]
    ln -s ../../sdb2 "$dev/disk/by-label/yubiOS-root"
    rm "$sys/devices/sdb/queue/read_ahead_kb"
    run_hook
    [[ "$output" == *"failed to set"* ]]
    [ ! -e "$sys/devices/sdb/queue/read_ahead_kb" ]
}
