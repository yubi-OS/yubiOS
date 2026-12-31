#!/usr/bin/env bash
# Original V00–V14 /boot experiments and C01 known-answer control. Measure
# a fresh, never-started container filesystem for each row. The old bind
# mount of the running container included changes made by the runtime.
set -euo pipefail
REFERENCE=docker.io/0mniteck/yubios@sha256:d7e662449bd853d26627971c495789ef6c2721410f4149aec6f09aedd2cb4858
IMAGE=${IMAGE:-$REFERENCE}
if [[ ! "$IMAGE" =~ ^docker\.io/0mniteck/yubios@sha256:[a-f0-9]{64}$ ]]; then
  echo "Expected a digest-pinned yubiOS image from Docker Hub" >&2
  exit 2
fi
OUT=matrix-out
INSTALL_EXPECTED=f074a281da7257fa300eeffeec5c376208541789c18f61dc7381da698d32bb9d134d1fe90b8979c06cf81ff610858f48fd89fff4850d8e72bb6a2a2c7d634e1b
UKI_STAGE=f03d2f8d4d0ee09f61a934ea5112930d5a1b20bdef3833cfe085a9b0f4720e8025b0940353591eed89a4a319d4546309771306233c60b873e7f2235169fdefea
REF_MTIME=1792321520 # final image /boot mtime
SDE=1792321149       # SOURCE_DATE_EPOCH of that build
if [[ "$IMAGE" != "$REFERENCE" ]]; then
  if [[ ! ${CUSTOM_INSTALL:-} =~ ^[0-9a-f]{128}$ || ! ${CUSTOM_UKI:-} =~ ^[0-9a-f]{128}$ ||
        ! ${CUSTOM_EPOCH:-} =~ ^[0-9]{1,11}$ ]]; then
    echo "Custom images require both expected SHA-512 values and a source timestamp" >&2
    exit 2
  fi
  INSTALL_EXPECTED=$CUSTOM_INSTALL
  UKI_STAGE=$CUSTOM_UKI
  SDE=$((10#$CUSTOM_EPOCH))
fi
VARIANTS=(V00 V01 V02 V03 V04 V05 V06 V07 V08 V09 V10 V11 V12 V13 V14)
# C01 is a known-answer control measured on rock1.
CTRL_IMAGE=docker.io/0mniteck/yubios@sha256:fa02a22209108dec899281a7fff43599600564b1f05ea3e703e16714843f3ee7
CTRL_EXPECTED=a3156f146d291ec7f087d849fdeca1328067f73b243a0cc6502576bcd1427ead93458e6bdd6412fa76a2c94cfdb812ea9af56580b67053d21a5940ee1e853d25
EMPTY='find /target/boot -mindepth 1 -maxdepth 1 -exec rm -rf {} +'
RMEFI='rm -rf /target/boot/EFI /target/boot/yubios-diag'
T_SDE="touch -h -d @$SDE /target/boot"
T_REF="touch -h -d @$REF_MTIME /target/boot"
T_0='touch -h -d @0 /target/boot'
declare -A APPLY=(
  [V00]=':' [V01]="$RMEFI" [V02]="$EMPTY" [V03]="$EMPTY; $T_SDE" [V04]="$EMPTY; $T_REF"
  [V05]="$RMEFI; $T_SDE" [V06]="$RMEFI; $T_REF" [V07]="$T_SDE" [V08]="$T_REF" [V09]="$T_0"
  [V10]="$EMPTY; $T_0" [V11]='rm -rf /target/boot/EFI/Linux' [V12]='rm -rf /target/boot/EFI/systemd /target/boot/EFI/BOOT'
  [V13]="touch -h -d @$SDE /target/boot/EFI" [V14]="$T_SDE; touch -h -d @$SDE /target/boot/EFI"
  [C01]=':'
)
declare -A DESC=(
  [V00]="baseline, untouched"
  [V01]="rm boot/EFI + boot/yubios-diag; boot mtime not pinned (rm sets now)"
  [V02]="empty boot incl. dotfiles; boot mtime not pinned (rm sets now)"
  [V03]="V02 + boot mtime=SDE"
  [V04]="V02 + boot mtime=REF"
  [V05]="V01 + boot mtime=SDE"
  [V06]="V01 + boot mtime=REF"
  [V07]="V00 + boot mtime=SDE"
  [V08]="V00 + boot mtime=REF"
  [V09]="V00 + boot mtime=0"
  [V10]="V02 + boot mtime=0"
  [V11]="rm boot/EFI/Linux only"
  [V12]="rm boot/EFI/systemd + boot/EFI/BOOT only"
  [V13]="V00 + boot/EFI mtime=SDE"
  [V14]="V00 + boot mtime=SDE and boot/EFI mtime=SDE"
  [C01]="CONTROL fa02a222 image, no change (V00 style); expected a3156f14"
)

# Only Podman needs host mount privileges. All edits are made inside a
# network-isolated helper on a disposable mount. Bootc gets a read-only view.
measure() (
  set -euo pipefail
  local id=$1 image=$2 cid root digest mtime
  cid=$(sudo podman create --pull=never --network=none --image-volume=ignore "$image" /bin/true)
  trap 'sudo podman rm -f "$cid" >/dev/null' EXIT
  root=$(sudo podman mount "$cid")
  trap 'sudo podman unmount "$cid" >/dev/null; sudo podman rm -f "$cid" >/dev/null' EXIT
  local -a helper=(sudo podman run --rm --pull=never --network=none --security-opt=no-new-privileges)
  mtime=$("${helper[@]}" --entrypoint /bin/bash -v "$root:/target:rw" "$image" \
    -euc "${APPLY[$id]}; stat -c %Y /target/boot")
  digest=$("${helper[@]}" --entrypoint /usr/bin/bootc -v "$root:/target:ro" "$image" \
    container compute-composefs-digest /target)
  digest=${digest#v1-sha512-12:}
  [[ "$digest" =~ ^[0-9a-f]{128}$ && "$mtime" =~ ^[0-9]+$ ]] || {
    echo "Invalid measurement for $id: $digest (mtime=$mtime)" >&2
    exit 2
  }
  printf '%s %s\n' "$digest" "$mtime"
)

mkdir -p "$OUT"
: > "$OUT/results.jsonl"
printf '# Composefs matrix\n\nImage: %s\n\n' "$IMAGE" > "$OUT/summary.md"
echo '| Row | Digest prefix | Installer | UKI | Boot mtime | Change |' >> "$OUT/summary.md"
echo '|---|---|---|---|---|---|' >> "$OUT/summary.md"
sudo podman pull "$CTRL_IMAGE"
sudo podman pull "$IMAGE"
for id in C01 "${VARIANTS[@]}"; do
  img=$IMAGE
  expected=$INSTALL_EXPECTED
  if [[ $id == C01 ]]; then
    img=$CTRL_IMAGE
    expected=$CTRL_EXPECTED
  fi
  result=$(measure "$id" "$img")
  read -r digest mtime <<< "$result"
  row=$(jq -cn --arg id "$id" --arg desc "${DESC[$id]}" --arg digest "$digest" \
    --arg expect "$expected" --arg stage "$UKI_STAGE" --argjson t "$mtime" \
    '{id:$id,description:$desc,digest:$digest,boot_mtime_after:$t,rc:0,error:null,
      matches_install:($digest==$expect),matches_stage:($digest==$stage)}')
  echo "$row" >> "$OUT/results.jsonl"
  jq -r '"| \(.id) | \(.digest[:16]) | \(.matches_install) | \(.matches_stage) | \(.boot_mtime_after) | \(.description) |"' \
    <<< "$row" >> "$OUT/summary.md"
  if [[ $id == V00 ]]; then
    if [[ "$IMAGE" != "$REFERENCE" ]]; then
      REF_MTIME=$mtime
      APPLY[V04]="$EMPTY; touch -h -d @$REF_MTIME /target/boot"
      APPLY[V06]="$RMEFI; touch -h -d @$REF_MTIME /target/boot"
      APPLY[V08]="touch -h -d @$REF_MTIME /target/boot"
    fi
    jq --arg image "$IMAGE" --argjson ref "$REF_MTIME" --argjson epoch "$SDE" \
      '{image:$image,method:"podman-mount",boot_mtime:.boot_mtime_after,boot_mtime_is_ref:(.boot_mtime_after==$ref),
        ref_boot_mtime:$ref,source_date_epoch:$epoch}' <<< "$row" > "$OUT/baseline.json"
  fi
  if [[ $id == C01 || $id == V00 ]] && [[ "$digest" != "$expected" ]]; then
    echo "Invalid $id baseline ($digest), expected $expected" | tee -a "$OUT/summary.md" >&2
    exit 3
  fi
done
cat "$OUT/summary.md"
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then cat "$OUT/summary.md" >> "$GITHUB_STEP_SUMMARY"; fi
