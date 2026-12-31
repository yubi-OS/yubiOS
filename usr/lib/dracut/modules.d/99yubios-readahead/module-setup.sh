#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later

# Included by default in generic images and kernel-install rebuilds on x86_64.
check() {
    [[ $DRACUT_ARCH == x86_64 ]]
}

depends() {
    # dracut's initqueue waits for the root= device before pre-mount runs.
    echo "base initqueue"
}

install() {
    inst_multiple uname readlink dd tr
    # shellcheck disable=SC2154  # $moddir is supplied by dracut
    inst_hook pre-mount 10 "$moddir/yubios-readahead.sh"
}
