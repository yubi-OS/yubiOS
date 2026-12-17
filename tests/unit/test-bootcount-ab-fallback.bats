#!/usr/bin/env bats
# Unit tests for ADR-039 (boot counting + automatic A/B fallback):
#   usr/lib/yubiOS/bootcount-finalize.sh          shutdown arming + unsigned-staged guard
#   usr/lib/yubiOS/boot-health.sh                 health gate, direct ESP bless, fallback reboot
#   usr/lib/systemd/system/yubiOS-boot-health.service, yubiOS-bootcount-finalize.service
#   usr/lib/systemd/system/systemd-bless-boot.service.d/yubiOS-esp.conf
#   usr/lib/systemd/system.conf.d/yubiOS-watchdog.conf, 85-yubiOS.preset
#   usr/lib/bootc/kargs.d/50-yubiOS.toml (panic=10), modprobe.d (dw_wdt), Containerfile*
# Hermetic: systemctl, findmnt, mountpoint and sbverify are PATH stubs; the ESP,
# /proc/cmdline and the state dir are temp paths. No root, no shell bridges.
# shellcheck disable=SC2016  # stub bodies are literal by design

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  export YUBIOS_LIB_SH; YUBIOS_LIB_SH="$(resolve usr/lib/yubiOS/lib.sh)"
  FIN="$(resolve usr/lib/yubiOS/bootcount-finalize.sh)"
  HEALTH="$(resolve usr/lib/yubiOS/boot-health.sh)"
  W="$BATS_TEST_TMPDIR"
  export W
  export YUBIOS_NO_KMSG=1
  export YUBIOS_ESP_DIR="$W/esp"
  export YUBIOS_PROC_CMDLINE="$W/cmdline"
  export YUBIOS_STATE_DIR="$W/state"
  export YUBIOS_SB_KEYDIR="$W/state/secureboot"
  export YUBIOS_SB_ENROLLED_MARK="$W/state/.sb-enrolled"
  export YUBIOS_HEALTH_GDM_WAIT_SEC=1 YUBIOS_HEALTH_POLL_SEC=1
  export YUBIOS_CRYPT_MAPPER="$W/mapper-crypt"
  export YUBIOS_HOME_MOUNT="$W/home"
  export YUBIOS_BLESS_BOOT_BIN="$W/bin/systemd-bless-boot"
  export YUBIOS_BOOT_ENTRIES_DIR="$W/boot-entries"
  export YUBIOS_REBOOT_CMD="$W/bin/fake-reboot now"
  export STUB_LOG="$W/calls.log"
  E="$W/esp/loader/entries"
  mkdir -p "$W/bin" "$E" "$W/esp/EFI/Linux/bootc" "$W/state/secureboot"
  : > "$STUB_LOG"
  echo "BOOT_IMAGE=x root=LABEL=yubiOS-root composefs=aaaa1111" > "$W/cmdline"
  export PATH="$W/bin:$PATH"
  stub fake-reboot 'exit 0'
  stub systemd-bless-boot 'echo "SYSTEMD_ESP_PATH=$SYSTEMD_ESP_PATH" >> "$STUB_LOG"; exit 0'
  # sbverify passes when the PE carries SIG:<cert basename>.
  stub sbverify 'c="$2"; grep -q "SIG:$(basename "$c")" "${!#}"'
  healthy_system
}

refute() {
  if "$@"; then
    echo "refute: unexpectedly succeeded: $*" >&2
    return 1
  fi
  return 0
}

stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

# systemctl/findmnt/mountpoint for a healthy graphical system; knobs via files in $W.
healthy_system() {
  echo composefs > "$W/rootfs"
  stub findmnt 'cat "$W/rootfs"'
  stub mountpoint '[ -e "$W/home-mounted" ]'
  stub systemctl 'case "$1" in
  show) [ -e "$W/no-homed" ] && echo not-found || echo loaded ;;
  is-active) shift; [ "$1" = --quiet ] && shift
    case "$1" in
      systemd-homed.service) [ ! -e "$W/homed-down" ] ;;
      gdm.service) [ ! -e "$W/gdm-down" ] ;;
      yubiOS-lvm-usr-overlay.service) [ ! -e "$W/lvm-down" ] ;;
      *) exit 0 ;;
    esac ;;
  is-enabled) exit 0 ;;
  get-default) echo graphical.target ;;
  --no-block) exit 0 ;;
esac'
}

entry() {  # entry <file> <digest> [sort-key]
  printf 'title %s\nversion 45\nuki /EFI/Linux/bootc/bootc_composefs-%s.efi\noptions root=LABEL=yubiOS-root composefs=%s\nsort-key %s\n' \
    "$1" "$2" "$2" "${3:-bootc-fedora-1}" > "$E/$1"
}

uki() { echo "uki ${2:-SIG:db.crt}" > "$W/esp/EFI/Linux/bootc/bootc_composefs-$1.efi"; }

owner_keys() { echo db > "$W/state/secureboot/db.crt"; touch "$YUBIOS_SB_ENROLLED_MARK"; }

# ══ bootcount-finalize.sh ═══════════════════════════════════════════════════

@test "finalize: scripts are 0755, pass bash -n and source lib.sh" {
  for s in "$FIN" "$HEALTH"; do
    [ -x "$s" ]
    [ "$(stat -c %a "$s")" = 755 ]
    bash -n "$s"
    grep -q 'source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"' "$s"
  done
}

@test "finalize: fewer than two entries exits 0 and renames nothing" {
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  run "$FIN"
  [ "$status" -eq 0 ]
  [ -f "$E/bootc_fedora-45-1.conf" ]
  [ -z "$output" ]
}

@test "finalize: arms the new primary -1 entry with +3 after bootc-finalize-staged swapped it in" {
  owner_keys; uki bbbb2222; uki aaaa1111
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111 bootc-fedora-1
  run "$FIN"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] BOOTCOUNT_ARMED entry=bootc_fedora-45-1+3.conf"* ]]
  [ -f "$E/bootc_fedora-45-1+3.conf" ]
  [ ! -e "$E/bootc_fedora-45-1.conf" ]
  [ -f "$E/bootc_fedora-45-0.conf" ]
}

@test "finalize: an entry already carrying a counter (yubiOS-upgrade armed it) is left alone" {
  owner_keys; uki bbbb2222; uki aaaa1111
  entry bootc_fedora-45-1+3.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  run "$FIN"
  [ "$status" -eq 0 ]
  [ -f "$E/bootc_fedora-45-1+3.conf" ]
  [[ "$output" != *BOOTCOUNT_ARMED* ]]
}

@test "finalize: YUBIOS_BOOT_TRIES changes the counter; no new digest means nothing to do" {
  uki bbbb2222; uki aaaa1111
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  YUBIOS_BOOT_TRIES=5 run "$FIN"
  [ -f "$E/bootc_fedora-45-1+5.conf" ]
  rm -f "$E"/*.conf
  entry bootc_fedora-45-1.conf aaaa1111 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  run "$FIN"
  [ "$status" -eq 0 ]
  [ -f "$E/bootc_fedora-45-1.conf" ]
}

@test "finalize guard: an un-resigned staged UKI on an enrolled system is demoted, rollback stays default" {
  owner_keys; uki bbbb2222 "SIG:ci"; uki aaaa1111
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111 bootc-fedora-1
  run "$FIN"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] BOOTCOUNT_GUARD_UNSIGNED_STAGED uki=$W/esp/EFI/Linux/bootc/bootc_composefs-bbbb2222.efi (kept owner-signed rollback as default; run yubiOS-upgrade resign)"* ]]
  grep -qx 'sort-key zzz-unsigned-staged' "$E/bootc_fedora-45-1.conf"
  grep -qx 'sort-key bootc-fedora-0' "$E/bootc_fedora-45-0.conf"
  refute compgen -G "$E/*+*.conf"
}

@test "finalize guard: db-backup.crt counts as owner-signed; a missing sort-key line is added on demotion" {
  owner_keys; echo backup > "$W/state/secureboot/db-backup.crt"
  uki bbbb2222 "SIG:db-backup.crt"; uki aaaa1111
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  run "$FIN"
  [ -f "$E/bootc_fedora-45-1+3.conf" ]
  rm -f "$E"/*.conf
  uki cccc3333 "SIG:ci"
  printf 'title new\nuki /EFI/Linux/bootc/bootc_composefs-cccc3333.efi\n' > "$E/bootc_fedora-46-1.conf"
  entry bootc_fedora-45-0.conf aaaa1111
  run "$FIN"
  grep -qx 'sort-key zzz-unsigned-staged' "$E/bootc_fedora-46-1.conf"
}

@test "finalize: setup-mode system (no .sb-enrolled) arms without the guard; tamper test entry is ignored" {
  uki bbbb2222 "SIG:ci"; uki aaaa1111
  entry bootc_fedora-45-1.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  printf 'title t\nuki /EFI/Linux/bootc/yubios-tamper.efi\nsort-key zz-yubios-tamper\n' > "$E/yubios-tamper.conf"
  run "$FIN"
  [ "$status" -eq 0 ]
  [ -f "$E/bootc_fedora-45-1+3.conf" ]
  [ -f "$E/yubios-tamper.conf" ]
}

# ══ boot-health.sh ═════════════════════════════════════════════════════════

@test "health OK: blesses the booted +2-1 trial entry directly on the ESP and calls systemd-bless-boot" {
  entry bootc_fedora-45-1+2-1.conf aaaa1111 bootc-fedora-0
  entry bootc_fedora-45-0.conf 9999eeee
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] BOOT_HEALTH_OK composefs=aaaa1111 blessed=yes"* ]]
  [ -f "$E/bootc_fedora-45-1.conf" ]
  [ ! -e "$E/bootc_fedora-45-1+2-1.conf" ]
  grep -q "SYSTEMD_ESP_PATH=$W/esp" "$STUB_LOG"
  grep -q '^systemd-bless-boot good' "$STUB_LOG"
}

@test "health OK: an already-blessed entry reports blessed=already; /boot/loader/entries copy is blessed too" {
  entry bootc_fedora-45-1.conf aaaa1111 bootc-fedora-0
  mkdir -p "$W/boot-entries"
  printf 'uki /EFI/Linux/bootc/bootc_composefs-aaaa1111.efi\n' > "$W/boot-entries/bootc_fedora-45-1+1-2.conf"
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"blessed=yes"* ]]
  [ -f "$W/boot-entries/bootc_fedora-45-1.conf" ]
  run "$HEALTH"
  [[ "$output" == *"BOOT_HEALTH_OK composefs=aaaa1111 blessed=already"* ]]
}

@test "health OK on the rollback: an exhausted +0-3 entry for another digest logs UPGRADE_AUTO_FALLBACK" {
  entry bootc_fedora-45-1+0-3.conf bbbb2222 bootc-fedora-0
  entry bootc_fedora-45-0.conf aaaa1111
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] UPGRADE_AUTO_FALLBACK booted=aaaa1111 exhausted_entry=bootc_fedora-45-1+0-3.conf"* ]]
  [[ "$output" == *"BOOT_HEALTH_OK composefs=aaaa1111 blessed=already"* ]]
  [ -f "$E/bootc_fedora-45-1+0-3.conf" ]
}

@test "health FAIL on a trial entry with a rollback entry: reboots into the boot-counter fallback" {
  entry bootc_fedora-45-1+2-1.conf aaaa1111 bootc-fedora-0
  entry bootc_fedora-45-0.conf 9999eeee
  touch "$W/gdm-down"
  run "$HEALTH"
  [ "$status" -eq 1 ]
  [[ "$output" == *"[yubiOS] BOOT_HEALTH_FAIL_REBOOT composefs=aaaa1111 reason=gdm-inactive-after-1s -> rebooting into boot-counter fallback"* ]]
  grep -qx 'fake-reboot now' "$STUB_LOG"
  [ -f "$E/bootc_fedora-45-1+2-1.conf" ]
}

@test "health FAIL on a blessed or single-entry system only warns (never a boot loop)" {
  entry bootc_fedora-45-1.conf aaaa1111 bootc-fedora-0
  entry bootc_fedora-45-0.conf 9999eeee
  echo ext4 > "$W/rootfs"
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] BOOT_HEALTH_WARN composefs=aaaa1111 reason=rootfs=ext4 (steady-state or no rollback entry; skipping reboot)"* ]]
  refute grep -q fake-reboot "$STUB_LOG"
  rm -f "$E"/*.conf
  entry bootc_fedora-45-1+3.conf aaaa1111 bootc-fedora-0
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *BOOT_HEALTH_WARN* ]]
  refute grep -q fake-reboot "$STUB_LOG"
}

@test "health checks: homed inactive, LUKS2 overlay inactive and /var/home unmounted are each reported" {
  entry bootc_fedora-45-1.conf aaaa1111
  touch "$W/homed-down" "$W/mapper-crypt" "$W/lvm-down"
  run "$HEALTH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"reason=systemd-homed-inactive,lvm-usr-overlay-inactive,home-not-mounted"* ]]
  rm -f "$W/homed-down" "$W/lvm-down"; touch "$W/home-mounted" "$W/no-homed"
  run "$HEALTH"
  [[ "$output" == *"BOOT_HEALTH_OK"* ]]
}

@test "health: gdm wait is bounded by YUBIOS_HEALTH_GDM_WAIT_SEC and polls is-active" {
  entry bootc_fedora-45-1.conf aaaa1111
  touch "$W/gdm-down"
  YUBIOS_HEALTH_GDM_WAIT_SEC=0 run "$HEALTH"
  [[ "$output" == *"reason=gdm-inactive-after-0s"* ]]
  grep -q 'YUBIOS_HEALTH_GDM_WAIT_SEC="${YUBIOS_HEALTH_GDM_WAIT_SEC:-60}"' "$HEALTH" || grep -q 'GDM_WAIT="${YUBIOS_HEALTH_GDM_WAIT_SEC:-60}"' "$HEALTH"
  grep -q 'systemctl is-active --quiet gdm.service' "$HEALTH"
}

# ══ units, preset, kargs, modprobe, watchdog, Containerfiles ═══════════════

@test "yubiOS-boot-health.service: oneshot before boot-complete.target, never ordered against the display manager" {
  u="$(resolve usr/lib/systemd/system/yubiOS-boot-health.service)"
  grep -qx 'Type=oneshot' "$u"
  grep -qx 'RemainAfterExit=yes' "$u"
  grep -qx 'After=multi-user.target systemd-homed.service' "$u"
  grep -qx 'Before=boot-complete.target' "$u"
  grep -qx 'Wants=boot-complete.target' "$u"
  grep -qx 'ExecStart=/usr/lib/yubiOS/boot-health.sh' "$u"
  grep -qx 'WantedBy=multi-user.target' "$u"
  refute grep -qE '^(Before|After|Requires|Wants|RequiredBy|WantedBy)=.*(gdm|display-manager)' "$u"
  refute grep -qE 'gdm\.service\.d|Before=gdm|Before=display-manager' "$HEALTH" "$FIN"
  [ ! -e "$(resolve usr/lib/systemd/system/gdm.service.d)" ] || refute compgen -G "$(resolve usr/lib/systemd/system/gdm.service.d)/*boot*"
}

@test "yubiOS-bootcount-finalize.service: shutdown ExecStop ordered so bootc-finalize-staged stops first" {
  u="$(resolve usr/lib/systemd/system/yubiOS-bootcount-finalize.service)"
  grep -qx 'DefaultDependencies=no' "$u"
  grep -qE '^Before=.*bootc-finalize-staged\.service' "$u"
  grep -qE '^After=local-fs\.target' "$u"
  grep -qx 'Conflicts=shutdown.target' "$u"
  grep -qx 'Type=oneshot' "$u"
  grep -qx 'RemainAfterExit=yes' "$u"
  grep -qx 'ExecStart=/usr/bin/true' "$u"
  grep -qx 'ExecStop=/usr/lib/yubiOS/bootcount-finalize.sh' "$u"
  grep -qx 'WantedBy=multi-user.target' "$u"
}

@test "bless-boot drop-in, watchdog drop-in and preset" {
  grep -qx 'Environment=SYSTEMD_ESP_PATH=/run/yubiOS/efi' "$(resolve usr/lib/systemd/system/systemd-bless-boot.service.d/yubiOS-esp.conf)"
  wd="$(resolve usr/lib/systemd/system.conf.d/yubiOS-watchdog.conf)"
  grep -qx '\[Manager\]' "$wd"
  grep -qx 'RuntimeWatchdogSec=30s' "$wd"
  grep -qx 'RebootWatchdogSec=10min' "$wd"
  [ "$(printf '%s\n%s\n' yubiOS-watchdog.conf 50-upstream.conf | LC_ALL=C sort | tail -n1)" = yubiOS-watchdog.conf ]
  p="$(resolve usr/lib/systemd/system-preset/85-yubiOS.preset)"
  grep -qx 'enable yubiOS-boot-health.service' "$p"
  grep -qx 'enable yubiOS-bootcount-finalize.service' "$p"
}

@test "kargs.d keeps every karg, adds panic=10, audit=1 stays on its own line; dw_wdt only omitted from dracut" {
  k="$(resolve usr/lib/bootc/kargs.d/50-yubiOS.toml)"
  grep -qx '  "panic=10",' "$k"
  grep -qx '  "audit=1",' "$k"
  for a in root=LABEL=yubiOS-root rw fsck.repair=yes selinux=0 rd.driver.pre=tee,optee,tpm_ftpm_tee ima_policy=tcb ima_hash=sha256 rd.luks=1 audit_backlog_limit=8192 splash quiet systemd.show_status=1 no_console_suspend; do
    grep -qF "\"$a\"," "$k"
  done
  m="$(resolve usr/lib/modprobe.d/yubiOS-rockchip.conf)"
  refute grep -qx 'blacklist dw_wdt' "$m"
  grep -qx 'blacklist rk3399_dmc' "$m"
  grep -qx 'blacklist rk_crypto' "$m"
  grep -q 'omit_drivers+=" dw_wdt' "$(resolve usr/lib/dracut.conf.d/53-yubiOS-optee-ftpm.conf)"
}

@test "Containerfile wires symlinks, wants links and build-time checks; Containerfile.dev re-checks; no --quiet" {
  cf="$(resolve Containerfile)"; cfd="$(resolve Containerfile.dev)"
  [ -f "$cf" ] || skip "repo checkout not available"
  grep -qF 'ln -sf /usr/lib/yubiOS/boot-health.sh           /usr/bin/yubiOS-boot-health' "$cf"
  grep -qF 'ln -sf /usr/lib/yubiOS/bootcount-finalize.sh    /usr/bin/yubiOS-bootcount-finalize' "$cf"
  grep -qF 'ln -sf ../yubiOS-boot-health.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-boot-health.service' "$cf"
  grep -qF 'ln -sf ../yubiOS-bootcount-finalize.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-bootcount-finalize.service' "$cf"
  grep -qF '/usr/lib/systemd/system.conf.d/yubiOS-watchdog.conf' "$cf"
  grep -qF 'systemd-bless-boot.service.d/yubiOS-esp.conf' "$cf"
  grep -qF '"panic=10",' "$cfd"
  refute grep -qE -- '--quiet' "$cf" "$cfd"
}
