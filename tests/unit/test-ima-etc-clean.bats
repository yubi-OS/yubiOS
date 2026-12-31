#!/usr/bin/env bats
# Unit tests for OMN-212 (fvf52 `yubiOS-upgrade upgrade` ERANGE):
#   usr/lib/yubiOS/ima/clear-live-ima-xattr.sh
#   usr/lib/systemd/system/yubiOS-ima-etc-clean.service (+ Containerfile / preset wiring)
# bootc etc-merge collect_xattrs() reads /etc xattrs into a 128-byte buffer and aborts on
# ERANGE; the boot-time security.ima on /etc/ima/ima-policy is 265 bytes.
# Hermetic: getfattr/setfattr are stubbed with an xattr store keyed by inode number, so a
# rename(2) onto the path drops the xattr exactly like the kernel, and `setfattr -x` fails
# with EPERM to prove the swap never depends on removexattr.
# shellcheck disable=SC2016

bats_require_minimum_version 1.5.0

resolve() {
  if [ -f "$1" ]; then printf '%s/%s\n' "$(pwd -P)" "$1"; else printf '/%s\n' "$1"; fi
}

setup() {
  CLEAN_SH="$(resolve usr/lib/yubiOS/ima/clear-live-ima-xattr.sh)"
  POLICY="$(resolve usr/lib/yubiOS/ima/ima-policy)"
  UNIT="$(resolve usr/lib/systemd/system/yubiOS-ima-etc-clean.service)"
  W="$BATS_TEST_TMPDIR"
  export W STUB_LOG="$W/calls.log" XSTORE="$W/xstore"
  export YUBIOS_NO_KMSG=1
  export YUBIOS_IMA_DIR="$W/usrima"
  export YUBIOS_ETC_IMA_POLICY="$W/etc/ima/ima-policy"
  export YUBIOS_IMA_SECFS_POLICY="$W/secfs-policy"
  export YUBIOS_INITRD_RELEASE="$W/initrd-release"
  mkdir -p "$W/bin" "$XSTORE" "$YUBIOS_IMA_DIR" "$W/etc/ima"
  : > "$STUB_LOG"
  cp "$POLICY" "$YUBIOS_IMA_DIR/ima-policy"
  # getfattr -n security.ima: value stored per inode number.
  stub getfattr 'f="${!#}"; i="$(stat -c %i "$f" 2>/dev/null)" || exit 1
[ -f "$XSTORE/$i" ] || { echo "$f: security.ima: No such attribute" >&2; exit 1; }
echo "security.ima=$(cat "$XSTORE/$i")"'
  # setfattr -n security.ima -v <hex> <f> works; setfattr -x fails like a refused removexattr.
  stub setfattr 'if [ "$1" = -x ]; then echo "setfattr: ${!#}: Operation not permitted" >&2; exit 1; fi
i="$(stat -c %i "${!#}")"; echo "$4" > "$XSTORE/$i"'
  export PATH="$W/bin:$PATH"
}

stub() {
  printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\n%s\n' "$1" "$2" > "$W/bin/$1"
  chmod +x "$W/bin/$1"
}

# A 265-byte security.ima v2 blob as hex (03 02 04 <keyid> 0100 <256-byte sig>).
sig_hex() { printf '0x030204aabbccdd0100'; printf 'f%.0s' $(seq 1 512); }

boot_time_policy() {
  cp "$POLICY" "$YUBIOS_ETC_IMA_POLICY"
  chmod 0644 "$YUBIOS_ETC_IMA_POLICY"
  setfattr -n security.ima -v "$(sig_hex)" "$YUBIOS_ETC_IMA_POLICY"
  : > "$STUB_LOG"
}

@test "fixture: the boot-time security.ima is 265 bytes (> bootc etc-merge 128-byte buffer)" {
  hex="$(sig_hex)"; hex="${hex#0x}"
  [ "$(( ${#hex} / 2 ))" -eq 265 ]
}

@test "clear-live-ima-xattr: swaps in a fresh inode with no security.ima while removexattr is EPERM; bytes and 0644 kept" {
  boot_time_policy
  ino_before="$(stat -c %i "$YUBIOS_ETC_IMA_POLICY")"
  getfattr -n security.ima "$YUBIOS_ETC_IMA_POLICY"
  grep -v '^#' "$POLICY" | grep -v '^$' > "$YUBIOS_IMA_SECFS_POLICY"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"[yubiOS] IMA_ETC_CLEAN path=$YUBIOS_ETC_IMA_POLICY policy_loaded=yes action=swapped"* ]]
  [ "$(stat -c %i "$YUBIOS_ETC_IMA_POLICY")" != "$ino_before" ]
  run getfattr -n security.ima "$YUBIOS_ETC_IMA_POLICY"
  [ "$status" -ne 0 ]
  cmp "$POLICY" "$YUBIOS_ETC_IMA_POLICY"
  [ "$(stat -c %a "$YUBIOS_ETC_IMA_POLICY")" = 644 ]
  [ -z "$(find "$W/etc/ima" -name '.ima-policy.clean.*')" ]
  # The swap never needed removexattr.
  run ! grep -q '^setfattr -x' "$STUB_LOG"
}

@test "clear-live-ima-xattr: policy_loaded=tcb when the securityfs policy lacks the custom rules" {
  boot_time_policy
  printf 'measure func=BPRM_CHECK\n' > "$YUBIOS_IMA_SECFS_POLICY"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"policy_loaded=tcb action=swapped"* ]]
  rm -f "$YUBIOS_IMA_SECFS_POLICY"
  boot_time_policy
  run "$CLEAN_SH"
  [[ "$output" == *"policy_loaded=unknown action=swapped"* ]]
}

@test "clear-live-ima-xattr: an owner-edited policy keeps its own bytes, only the xattr goes" {
  printf 'measure func=BPRM_CHECK\n# owner edit\n' > "$YUBIOS_ETC_IMA_POLICY"
  cp "$YUBIOS_ETC_IMA_POLICY" "$W/expected"
  setfattr -n security.ima -v "$(sig_hex)" "$YUBIOS_ETC_IMA_POLICY"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  cmp "$W/expected" "$YUBIOS_ETC_IMA_POLICY"
  run getfattr -n security.ima "$YUBIOS_ETC_IMA_POLICY"
  [ "$status" -ne 0 ]
}

@test "clear-live-ima-xattr: already clean, absent and initrd are no-ops" {
  cp "$POLICY" "$YUBIOS_ETC_IMA_POLICY"
  ino="$(stat -c %i "$YUBIOS_ETC_IMA_POLICY")"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"action=already-clean"* ]]
  [ "$(stat -c %i "$YUBIOS_ETC_IMA_POLICY")" = "$ino" ]
  rm -f "$YUBIOS_ETC_IMA_POLICY"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"action=absent"* ]]
  boot_time_policy
  touch "$YUBIOS_INITRD_RELEASE"
  run "$CLEAN_SH"
  [ "$status" -eq 0 ]
  [[ "$output" == *"action=skip-initrd"* ]]
  getfattr -n security.ima "$YUBIOS_ETC_IMA_POLICY"
}

@test "clear-live-ima-xattr: fails (exit 1) when the xattr survives both the swap and removexattr" {
  boot_time_policy
  # A getfattr that always reports the xattr models a path the swap cannot clear.
  stub getfattr 'echo "security.ima=0x030204"'
  run "$CLEAN_SH"
  [ "$status" -eq 1 ]
  [[ "$output" == *"IMA_ETC_CLEAN_FAIL path=$YUBIOS_ETC_IMA_POLICY"* ]]
  grep -q '^setfattr -x security.ima' "$STUB_LOG"
}

@test "yubiOS-ima-etc-clean.service: early after local-fs + A/B /etc sync, before sysinit, never before gdm" {
  grep -qx 'DefaultDependencies=no' "$UNIT"
  grep -qx 'After=local-fs.target yubiOS-lvm-usr-overlay.service' "$UNIT"
  grep -qx 'Before=sysinit.target yubiOS-boot-health.service shutdown.target' "$UNIT"
  grep -qx 'ConditionPathExists=/etc/ima/ima-policy' "$UNIT"
  grep -qx 'ConditionPathExists=!/etc/initrd-release' "$UNIT"
  grep -qx 'Type=oneshot' "$UNIT"
  grep -qx 'ExecStart=/usr/lib/yubiOS/ima/clear-live-ima-xattr.sh' "$UNIT"
  grep -qx 'WantedBy=sysinit.target' "$UNIT"
  run ! grep -Eq '(gdm|display-manager)' "$UNIT"
}

@test "wiring: Containerfile enables the unit in sysinit.target.wants and chmods the helper; preset enables it" {
  cf="$(resolve Containerfile)"
  [ -f "$cf" ] || skip "Containerfile not present (running inside the image)"
  grep -qF '/usr/lib/yubiOS/ima/clear-live-ima-xattr.sh /usr/lib/dracut/modules.d/99yubios-ima/*.sh' "$cf"
  grep -qF 'ln -sf ../yubiOS-ima-etc-clean.service /usr/lib/systemd/system/sysinit.target.wants/yubiOS-ima-etc-clean.service' "$cf"
  grep -qF 'test -L /usr/lib/systemd/system/sysinit.target.wants/yubiOS-ima-etc-clean.service' "$cf"
  grep -qx 'enable yubiOS-ima-etc-clean.service' "$(resolve usr/lib/systemd/system-preset/85-yubiOS.preset)"
  [ -x "$CLEAN_SH" ]
  bash -n "$CLEAN_SH"
}

@test "POLICY_CHECK path unchanged: the pre-pivot hook still copies the policy and sets security.ima" {
  hook="$(resolve usr/lib/dracut/modules.d/99yubios-ima/load-ima-key.sh)"
  grep -qF 'setfattr -n security.ima -v "$_hex" "$_dst"' "$hook"
  grep -qF '_dst="$_root/etc/ima/ima-policy"' "$hook"
}
