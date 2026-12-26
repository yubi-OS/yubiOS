#!/usr/bin/env bash
set -euo pipefail
# Debian/Armbian runner accounts can omit administrative binary directories.
export PATH="/usr/sbin:/sbin:$PATH"
# Disposable installer experiment. No physical media, keys, firmware, VM, or service changes.
die() { echo "::error::$*" >&2; exit 1; }
[ "$(hostname -s)" = rock1 ] && [ "$(uname -m)" = aarch64 ] || die "Expected rock1 ARM64"
[ "$(id -u)" -ne 0 ] || die "Expected runner account"
base=/mnt/extended
[ "$(findmnt -n -o SOURCE -T "$base")" = /dev/sda1 ] || die "Unexpected scratch device"
[ "$(findmnt -n -o SOURCE -T /var/lib/containers)" = '/dev/sda1[/containers]' ] || die "Unexpected container storage"
[ "$(findmnt -n -o FSTYPE -T "$base")" = ext4 ] || die "Expected ext4"
errors=/sys/fs/ext4/sda1/errors_count
[ "$(cat "$errors")" = 0 ] || die "External filesystem has errors"
[ "$(df -PB1 "$base" | awk 'NR==2 {print $4}')" -gt 34359738368 ] || die "Need 32 GiB free"
for t in podman skopeo losetup sfdisk partprobe mkfs.vfat mkfs.ext4 sbverify python3 timeout fallocate; do
  command -v "$t" >/dev/null || die "Missing $t"
done
sudo timeout 120s sync -f /var/lib/containers
[ "$(cat "$errors")" = 0 ] || die "External store health changed"
repo=docker.io/0mniteck/yubios
amd="$repo@sha256:574c3cd362b5e481fa8f964a17d44e99eae15706af117a1cc976db957683ef93"
amd_digest="${amd##*@}"
# Exact sibling from current :dev index, only if the approved AMD64 child is still present.
index="$(sudo timeout 90s skopeo inspect --raw "docker://$repo:dev")"
arm_digest="$(printf '%s' "$index" | python3 -c 'import json,sys,re; d=json.load(sys.stdin); m=d.get("manifests",[]); get=lambda a:[x["digest"] for x in m if x.get("platform",{}).get("architecture")==a and x.get("platform",{}).get("os")=="linux"]; arm=get("arm64"); amd=get("amd64"); assert amd==[sys.argv[1]] and len(arm)==1 and re.fullmatch(r"sha256:[0-9a-f]{64}",arm[0]); print(arm[0])' "$amd_digest")"
arm="$repo@$arm_digest"
echo "stage=native-cross-source-index-verified amd64=$amd_digest arm64=$arm_digest"
[ "$(sudo podman image inspect --format '{{.Architecture}}' "$amd")" = amd64 ] || die "Approved AMD64 image not cached"
[ "$(sudo podman image inspect --format '{{.Id}}' "$amd" | sed 's/^sha256://')" = e52cf12380f4b4e57e076ff5f6f1fbd451f8e276e46edb7e6272287a65240b09 ] || die "AMD64 image config mismatch"
sudo timeout --kill-after=30s 45m nice -n 10 ionice -c2 -n5 podman pull --retry=0 --policy missing --arch arm64 "$arm"
[ "$(sudo podman image inspect --format '{{.Architecture}}' "$arm")" = arm64 ] || die "Native installer architecture mismatch"
# No privileged operation until native image confirms both bootctl controls.
sudo timeout 120s podman run --rm --pull=never --arch arm64 --network=none --read-only --cap-drop=all --entrypoint /bin/sh "$arm" -ec '
  test "$(uname -m)" = aarch64
  bootc --version
  bootctl --version
  bootctl --help | grep -F -- "--all-architectures"
  bootctl --help | grep -F -- "--install-source"
  bootctl --help | grep -F -- "--variables="
  bootc install to-filesystem --help | grep -F -- "--source-imgref"
'
echo "stage=native-arm64-installer-preflight-pass"
[ "$(cat "$errors")" = 0 ] || die "External filesystem error"
sudo timeout 120s sync -f "$base"
[ "$(df -PB1 "$base" | awk 'NR==2 {print $4}')" -gt 21474836480 ] || die "Need 20 GiB after image pull"
work="$(sudo mktemp -d "$base"/yubios-native-cross-probe.XXXXXXXX)"
[[ "$work" == "$base"/yubios-native-cross-probe.* ]] && [ "$(realpath "$work")" = "$work" ] || die "Unexpected disposable path"
sudo chown "$(id -u):$(id -g)" "$work"
raw="$work/probe.img"
mnt="$work/target"
loop=""
monitor_pid=""
loop_owned() {
  [[ "$loop" =~ ^/dev/loop[0-9]+$ ]] &&
  [ "$(sudo losetup --noheadings --output BACK-FILE "$loop" | xargs)" = "$raw" ]
}
cleanup(){
  rc=$?
  trap - EXIT
  if [ -n "$monitor_pid" ]; then kill "$monitor_pid" 2>/dev/null || true; wait "$monitor_pid" 2>/dev/null || true; fi
  if [ -n "$loop" ]; then
    if ! loop_owned; then echo "Cleanup refused: loop identity differs" >&2; exit 1; fi
    if mountpoint -q "$mnt/boot"; then sudo umount "$mnt/boot" || { echo "ESP still mounted; preserving $work"; exit 1; }; fi
    if mountpoint -q "$mnt"; then sudo umount "$mnt" || { echo "Root still mounted; preserving $work"; exit 1; }; fi
    sudo losetup --detach "$loop" || { echo "Loop still attached; preserving $work"; exit 1; }
  fi
  if [ -d "$work" ] && [[ "$work" == "$base"/yubios-native-cross-probe.* ]] && [ "$(realpath "$work")" = "$work" ]; then
    sudo rm -f -- "$raw" "$work/ci-db.crt" "$work/bin/bootctl"
    sudo rmdir -- "$work/bin" "$work/tmp" "$mnt" "$work" 2>/dev/null || echo "Temporary path preserved: $work"
  fi
  exit "$rc"
}
trap cleanup EXIT
mkdir "$mnt" "$work/bin" "$work/tmp"
cat > "$work/bin/bootctl" <<'EOF'
#!/bin/sh
set -eu
case "${1:-}" in
  install)
    # The installed tree is AMD64; copy signed loader(s) only from that tree.
    # All architectures mode also prohibits host EFI variable modifications.
    exec /usr/bin/bootctl "$@" --all-architectures --install-source=image --variables=no
    ;;
  --help|--version) exec /usr/bin/bootctl "$@" ;;
  *) echo "Unexpected bootctl invocation; refusing" >&2; exit 64 ;;
esac
EOF
chmod 0755 "$work/bin/bootctl"
# Extract public certificate only. This read-only AMD64 command does not use namespaces.
sudo timeout 120s podman run --rm --pull=never --arch amd64 --network=none --read-only --cap-drop=all --entrypoint /bin/cat "$amd" /usr/lib/yubiOS/secureboot/db.crt > "$work/ci-db.crt"
openssl x509 -in "$work/ci-db.crt" -noout -fingerprint -sha256
[[ ! -e "$raw" ]] || die "Disposable backing file already exists"
# Reserve extents before I/O, then bypass the outer file page cache. Preserve ext4 journal/flushes.
timeout 120s fallocate -l 16928M "$raw"
[ "$(stat -c %s "$raw")" = 17750294528 ] || die "Disposable size mismatch"
[ "$(df -PB1 "$base" | awk 'NR==2 {print $4}')" -gt 17179869184 ] || die "Need 16 GiB remaining after allocation"
loop="$(sudo losetup --find --show --partscan --direct-io=on "$raw")"
loop_owned || die "Not the disposable backing file"
[ "$(sudo losetup --noheadings --output DIO "$loop" | xargs)" = 1 ] || die "Direct I/O not active; no buffered fallback"
echo "stage=disposable-direct-io-verified"
echo "stage=disposable-loop-identity-verified device=$loop"
# Exact x86_64 layout from the existing flasher, never any physical device.
cat <<'EOF' | sudo sfdisk "$loop"
label: gpt
first-lba: 32768
start=32768, size=512M, type=c12a7328-f81f-11d2-ba4b-00a0c93ec93b, name="ESP"
size=16G, type=4f68bce3-e8cd-4db1-96e7-fbcaf984b709, name="yubiOS-root"
EOF
sudo partprobe "$loop"
sudo udevadm settle --timeout=30
p1="${loop}p1"; p2="${loop}p2"
for p in "$p1" "$p2"; do
  [ -b "$p" ] && [ "$(lsblk -ndo PKNAME "$p")" = "${loop##*/}" ] || die "Partition parent mismatch"
done
[ "$(lsblk -ndo PARTTYPE "$p2")" = 4f68bce3-e8cd-4db1-96e7-fbcaf984b709 ] || die "Unexpected x64 GPT root partition type"
loop_owned || die "Loop identity changed"
sudo mkfs.vfat -F32 -n EFI "$p1"
sudo mkfs.ext4 -F -q -O verity -J size=64 -m 1 -E lazy_itable_init=1,nodiscard -L yubiOS-root "$p2"
sudo mount -o noatime "$p2" "$mnt"
sudo mkdir "$mnt/boot"
sudo mount "$p1" "$mnt/boot"
[ "$(findmnt -n -o SOURCE -T "$mnt")" = "$p2" ] && [ "$(findmnt -n -o SOURCE -T "$mnt/boot")" = "$p1" ] || die "Disposable mount identity differs"
loop_owned || die "Loop identity changed"
# Read only the exact new loop device counters; no directory traversal or bulk diagnostics.
(
  while sleep 60; do
    [ -r "/sys/class/block/${loop##*/}/stat" ] || exit 0
    awk -v dev="${loop##*/}" '{printf "stage=disposable-loop-progress device=%s read_sectors=%s written_sectors=%s in_flight=%s io_ms=%s\n",dev,$3,$7,$9,$10}' "/sys/class/block/${loop##*/}/stat"
  done
) &
monitor_pid=$!
# Native bootc reads the cached, digest-pinned AMD64 OCI; no target media other than loop.
sudo timeout --kill-after=30s 40m nice -n 10 ionice -c2 -n5 podman run --rm --pull=never --arch arm64 --privileged --pid=host --ipc=host \
  --security-opt label=type:unconfined_t \
  -v /var/lib/containers:/var/lib/containers \
  -v "$work/bin:/native-probe-bin:ro" -v "$work/tmp:/var/tmp" \
  -e PATH=/native-probe-bin:/usr/sbin:/usr/bin:/sbin:/bin -e TMPDIR=/var/tmp -e TOKIO_WORKER_THREADS=1 -e RAYON_NUM_THREADS=1 \
  -v "$mnt:/target" --entrypoint /bin/sh "$arm" -ec '
    test "$(uname -m)" = aarch64
    test "$(command -v bootctl)" = /native-probe-bin/bootctl
    exec taskset -c 0 bootc install to-filesystem --source-imgref="$1" --target-imgref="$2" --composefs-backend --disable-selinux --bootloader=systemd --generic-image --root-mount-spec="" --skip-finalize /target
  ' native-probe "containers-storage:$amd" "$repo:dev"
kill "$monitor_pid" 2>/dev/null || true
wait "$monitor_pid" 2>/dev/null || true
monitor_pid=""
echo "stage=native-arm64-bootc-amd64-install-pass"
loop_owned || die "Loop identity changed"
[ "$(findmnt -n -o SOURCE -T "$mnt/boot")" = "$p1" ] || die "ESP mount lost"
# Require the actual x64 loader and UKI and their CI signature, not just bootc exit status.
entry="$(sudo find "$mnt/boot/loader/entries" -maxdepth 1 -type f -name '*.conf' | head -1)"
[ -n "$entry" ] || die "Missing BLS entry"
uki_rel="$(sudo awk '$1=="uki" || $1=="efi" {print $2; exit}' "$entry")"
[[ "$uki_rel" == /EFI/* && "$uki_rel" != *..* ]] || die "Unexpected UKI path"
for f in "$mnt/boot/EFI/BOOT/BOOTX64.EFI" "$mnt/boot/EFI/systemd/systemd-bootx64.efi" "$mnt/boot$uki_rel"; do
  sudo test -f "$f" || die "AMD64 EFI component absent: $f"
  sudo python3 -c 'import sys,struct; f=open(sys.argv[1],"rb"); assert f.read(2)==b"MZ"; f.seek(0x3c); o=struct.unpack("<I",f.read(4))[0]; f.seek(o); assert f.read(4)==b"PE\x00\x00"; assert struct.unpack("<H",f.read(2))[0]==0x8664' "$f"
  sudo sbverify --cert "$work/ci-db.crt" "$f"
  sudo sha256sum "$f"
done
sudo test ! -e "$mnt/boot/EFI/BOOT/BOOTAA64.EFI" || die "Unexpected ARM64 boot loader"
cmdline="$(sudo python3 scripts/extract_uki_cmdline.py "$mnt/boot$uki_rel" | tr -d '\0\r\n')"
cd_digest="$(printf '%s' "$cmdline" | grep -oE 'composefs(\.digest=v[12]-sha(256|512)-[0-9]+:|=)\??[0-9a-f]{64,128}' | sed -E 's/^.*[:=]\??//')"
[[ "$cd_digest" =~ ^[0-9a-f]{64,128}$ ]] || die "Missing or ambiguous composefs digest in signed UKI"
echo "stage=native-cross-signed-x64-esp-verified"
# Verify the exact deployed manifest and configured upgrade track from bootc origin state.
sudo python3 -c 'import configparser,pathlib,sys; root=pathlib.Path(sys.argv[1]); a=list((root/"state/deploy").glob("*/*.origin")); assert len(a)==1, a; assert a[0].parent.name==sys.argv[4], (a[0].parent.name,sys.argv[4]); c=configparser.ConfigParser(); c.read(a[0]); assert c["image"]["manifest_digest"]==sys.argv[2], c["image"]["manifest_digest"]; assert any(v.endswith("docker://"+sys.argv[3]) or v.endswith("registry:"+sys.argv[3]) or v.endswith(":"+sys.argv[3]) for v in c["origin"].values()), list(c["origin"].values()); print("stage=native-cross-origin-verified",c["image"]["manifest_digest"],sys.argv[3])' "$mnt" "$amd_digest" "$repo:dev" "$cd_digest"
sudo timeout 120s sync -f "$mnt/boot"
sudo timeout 120s sync -f "$mnt"
[ "$(cat "$errors")" = 0 ] || die "External filesystem error"
echo "stage=native-cross-disposable-probe-passed source=$amd_digest target=$repo:dev"
