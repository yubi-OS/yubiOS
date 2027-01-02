<div align="center">

<img src="https://raw.githubusercontent.com/yubi-OS/assets/main/logo.png" alt="yubiOS logo" width="220" style="border-radius:16px;"/>

# yubiOS

**FIDO2-first immutable OS — HSM/U2F as the root of trust**

[![License: LGPL-2.1](https://img.shields.io/badge/license-LGPL--2.1-magenta?style=flat-square)](LICENSE)
[![Status: Groundwork](https://img.shields.io/badge/status-groundwork-blueviolet?style=flat-square)](docs/TODO.md)
[![U2F/HSM 5](https://img.shields.io/badge/YubiKey-5%20series-ff1493?style=flat-square)](https://www.yubico.com)
[![FIDO2](https://img.shields.io/badge/FIDO2-hidraw-purple?style=flat-square)](https://fidoalliance.org)

*No OEM. No vendors. No trust anchors you don't control.*
### 🦴 🚧 Work In Progress 🚧 Technical Preview 🚧 Work In Progress 🚧

</div>

---

## What it is

yubiOS is an immutable, bootc-delivered Linux OS that treats the owner's U2F/HSM as the user-facing identity, unlock, and authorization boundary. It combines:

| Layer | Inspiration | What it gives us |
|---|---|---|
| particleos ethos | [systemd/particleos](https://github.com/systemd/particleos) | Immutable `/usr`, UKIs, dm-verity, composefs, systemd-boot |
| bootc design | [bootc-dev/bootc](https://github.com/bootc-dev/bootc) | OCI image as OS delivery unit, day-2 upgrades via registry pull |
| systemd image model | [Fitting Everything Together](https://0pointer.net/blog/fitting-everything-together.html) | DPS partitions, systemd-repart first boot, A/B sysupdate, systemd-homed |
| U2F/HSM owner-control plane | FIDO2 / PIV / OATH | Owner-held authorization for signing, unlock, SSH, PAM, and app 2FA |

ARM64 is the primary target platform because it is where yubiOS can work toward owning the firmware stack below the UKI through TF-A, OP-TEE, fTPM, and U-Boot. x86-64 remains fully supported above the UKI, but its firmware and optional TPM are platform/OEM trust anchors.

### Ecosystem alignment

In January 2026 the core systemd team and the engineers behind, composefs, runc, Flatcar,
ParticleOS, and Ubuntu Core — founded [Amutable](https://amutable.com) with the mission:

> *“Deliver determinism and verifiable integrity to Linux workloads everywhere.”*

yubiOS is independently building toward the same architecture, with one additional constraint:
the owner-facing authority should live with the machine owner. A U2F/HSM provides the signing,
unlock, SSH, PAM, and application-2FA boundary, while TPM/fTPM measurement and firmware
state remain separate platform-integrity signals where they are useful. The "Fitting Everything
Together" essay at [0pointer.net](https://0pointer.net/blog/fitting-everything-together.html) is the
primary design reference for yubiOS — hermetic /usr, DPS partitions, systemd-repart first-boot,
A/B sysupdate, systemd-homed per-user encryption, and UKI + dm-verity trust chain.

[Steady Control Plane](docs/STEADY_CONTROL_PLANE.md) provides opt-in, read-only
[fleet inventory on staging](tools/steady-control-plane/README.md). Signing keys stay with
the owner. The separate Quarry rollout preview runs locally.

<img src="https://raw.githubusercontent.com/yubi-OS/assets/main/yubiOS_slide_2.png" width="80%" >

## Trust chain

```text
U2F/HSM 5
- PIV slot 9a via CCID: Secure Boot / UKI signing with systemd-sbsign + PKCS#11
- FIDO2 hmac-secret via hidraw: LUKS2 root and systemd-homed unlock
- FIDO2 ed25519-sk via hidraw: SSH resident keys
- FIDO2 U2F via hidraw: sudo/login with pam-u2f
- OATH via hidraw: application 2FA
```

Secure Boot signing uses PIV/CCID, not hidraw. Full rationale: [ADR-002](docs/ADR.md#adr-002-secure-boot-signing-via-piv-ccid-not-fido2-hidraw).

## Get yubiOS

<div align="center">

<a href="TECHNICAL_PREVIEW.md">
  <img src="https://raw.githubusercontent.com/yubi-OS/assets/main/ads/yubiOS_Technical_Preview.jpg" alt="yubiOS Technical Preview — Assume Nothing. Prove Everything." width="92%" style="border-radius:12px;"/>
</a>

**[Beta Operator Quick Start (`v0.9.0-beta.1`)](TECHNICAL_PREVIEW.md)** · **[Install Guide (`docs/INSTALL.md`)](docs/INSTALL.md)** · **[Apps, `/usr` and upgrades](docs/USAGE.md)** · **[Beta Promotion Contract (`docs/BETA.md`)](docs/BETA.md)** · **[Operational Playbook](PLAYBOOK.md)** · **[Live Hardware Asciicast Demo](https://asciinema.org/a/Dkrz2ygBlVlRFF8W)**

**Production enrollment on all three primary targets · January 1, 2027**

The same `:latest` release from [build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413) (`fe3a528f`) completed all five enrollment steps on the [Surface Pro 3 (FVF59)](refs/logs/fvf59-fe3a528f.new), [RockPro64 (FVF60)](refs/logs/fvf60-fe3a528f.new) and [ROCK 5B (FVF61)](refs/logs/fvf61-fe3a528f.new). Each reboot verified the owner's Secure Boot keys. [OMN-209](https://linear.app/omni-agent/issue/OMN-209) is closed.

**Runtime integrity.** In [lifecycle run #60](https://github.com/yubi-OS/yubiOS/actions/runs/52966294170), amd64 and arm64 VMs rejected direct `/usr` writes and execution of a tampered composefs binary. A managed RPM reinstall changed the upper-layer digest, which persisted across reboot. [OMN-211 still requires one physical board](docs/BETA.md#runtime-integrity-verification). [Six Beta gates remain](docs/BETA.md#gate-status), including [the first RockPro64 inventory report on SCP staging](docs/BETA.md#scp-staging-enrollment).

For signed self-service media, follow [the install guide](docs/INSTALL.md) when the release assets are available.

</div>

yubiOS currently publishes a pre-launch multi-arch [bootc](https://github.com/bootc-dev/bootc) OCI image on Docker Hub:

```sh
docker pull 0mniteck/yubios:latest
```

For repeatable artifact selection, pin the image by the digest produced by the
latest green `yubiOS-ci.yml` publish for the intended release. A pinned digest
does not by itself prove the image was reproducibly built; the CI two-build
evidence described below does. Do not treat a run-specific digest in an old PR
or research note as evergreen.

> **Warning:** yubiOS is groundwork / work in progress. The install flows below can destroy data on the target disk. Test on disposable hardware or a VM, back up recovery material first, and use the current [TODO.md](docs/TODO.md), [BLOCKERS.md](docs/BLOCKERS.md), and [PR.md](docs/PR.md) before treating any image as safe for broader use.

## Flash from the OCI image

For a complete flash, use the [workflow](.github/workflows/ci_flash-device-e2e.yml)
and [installer](scripts/flash-device-e2e.sh). They prepare the disk, install
the OS, stage and verify the EFI files, and write board firmware where needed.

The Docker commands below run **only the filesystem installation step** on a
Linux host matching the target architecture. Use a local, rootful Docker
daemon. Verify the target device before running either command. Both expect
these partitions to be mounted already.

| Partition | Filesystem | Host mount | Container mount |
|---|---|---|---|
| p2, 16 GiB root | ext4 with fs-verity enabled | `/mnt/yubios-sd-target` | `/target` |
| p1, 512 MiB EFI System Partition | FAT32 | `/mnt/yubios-sd-target/boot` | `/target/boot` |

Docker runs the pinned image and `bootc` fetches the same digest over the
network with `registry:`. The rock1 jobs used rootful Podman with
`--source-imgref="containers-storage:${IMAGE}"` for the local image.
Both examples use production build #428 and track `:latest` for future upgrades.

### x86_64 UEFI from rock1

Follow the [x86_64 flash and first-boot steps](TECHNICAL_PREVIEW.md#x86_64-uefi-from-rock1).
[Production build #428](https://github.com/yubi-OS/yubiOS/actions/runs/52929843413/job/163870107833) and [flash #113](https://github.com/yubi-OS/yubiOS/actions/runs/52936738834/job/163892673454)
both ran at `fe3a528f`. The runner resolved `docker.io/0mniteck/yubios:latest`
to the AMD64 manifest below and kept `:latest` as the upgrade target.
With `sign_with_u2f_hsm=false`, rock1 staged CI-signed EFI files. The PC
owner enrolled the keys and re-signed four images during first boot.
[The next boot](refs/logs/fvf59-fe3a528f.new#L5477-L5478) verified the owner PK, KEK and db
with Secure Boot enabled and Setup Mode off.

The [x86_64 installer](https://github.com/yubi-OS/yubiOS/blob/fe3a528f8a286aa8ec582d46ecdf4cdb82f0ac84/scripts/flash-device-e2e.sh#L970-L992) runs native `bootc` 1.17.1
on ARM64 with `podman run --rm --pull=never --arch arm64` and the
[cached installer](docs/CI_MAP.md#hardware-flash-lane-flash-group) from
[PINNED.md](https://github.com/yubi-OS/yubiOS/blob/fe3a528f8a286aa8ec582d46ecdf4cdb82f0ac84/PINNED.md#container-images). Its
`bootctl install` wrapper adds `--all-architectures --install-source=image --variables=no`.
The AMD64 image supplies the OS, `EFI/BOOT/BOOTX64.EFI`, UKI and certificates.
The script skips Rockchip firmware.

**Docker on an x86_64 Linux host.** To flash from ARM64 rock1, use the
workflow above. It supplies the cross-architecture `bootctl` wrapper.

```sh
(
  set -eu
  ROOT=/mnt/yubios-sd-target
  IMAGE=docker.io/0mniteck/yubios@sha256:a81bf33279bc7f2346c356bb53458a84e523f95312a60902d25bf1b0cf5195ed
  test "$(uname -m)" = x86_64 || { echo "Requires an x86_64 host" >&2; exit 1; }
  mountpoint "$ROOT" && mountpoint "$ROOT/boot" || exit 1

  docker run --rm --privileged --pid=host --ipc=host \
    --platform linux/amd64 --security-opt label=type:unconfined_t \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers \
    --mount "type=bind,src=$ROOT,dst=/target" \
    "$IMAGE" bootc install to-filesystem \
      --source-imgref="registry:${IMAGE}" \
      --target-imgref="docker.io/0mniteck/yubios:latest" \
      --composefs-backend --disable-selinux --bootloader=systemd \
      --generic-image --root-mount-spec="" --skip-finalize /target
)
```

### RockPro64 and ROCK 5B from rock1

The [RockPro64](refs/logs/fvf60-fe3a528f.new#L1653) ([flash #114](https://github.com/yubi-OS/yubiOS/actions/runs/52949331503/job/163934752388)) and [ROCK 5B](refs/logs/fvf61-fe3a528f.new#L1524) ([flash #115](https://github.com/yubi-OS/yubiOS/actions/runs/52964731119/job/164264109972)) used the same [native ARM64 installer](https://github.com/yubi-OS/yubiOS/blob/fe3a528f8a286aa8ec582d46ecdf4cdb82f0ac84/scripts/flash-device-e2e.sh#L993-L1013).
Both jobs selected `linux/arm64` from the production index below, installed
`BOOTAA64.EFI` and wrote the board-specific Rockchip loader. The runner
staged CI-signed EFI files. The owner signed them on the board at first boot.
See [the production flash settings](TECHNICAL_PREVIEW.md#arm64-production-from-rock1).

**Docker on an ARM64 Linux host.** Both boards still need the flasher's
U-Boot installation and readback at sector 64.

```sh
(
  set -eu
  ROOT=/mnt/yubios-sd-target
  IMAGE=docker.io/0mniteck/yubios@sha256:359d3cccc997e798ae06956d633d37cc1206168db6864e6ef81820fd47cd7d32
  test "$(uname -m)" = aarch64 || { echo "Requires an aarch64 host" >&2; exit 1; }
  mountpoint "$ROOT" && mountpoint "$ROOT/boot" || exit 1

  docker run --rm --privileged --pid=host --ipc=host \
    --platform linux/arm64 --security-opt label=type:unconfined_t \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers \
    --mount "type=bind,src=$ROOT,dst=/target" \
    "$IMAGE" bootc install to-filesystem \
      --source-imgref="registry:${IMAGE}" \
      --target-imgref="docker.io/0mniteck/yubios:latest" \
      --composefs-backend --disable-selinux --bootloader=systemd \
      --root-mount-spec="" --skip-finalize /target
)
```

The Docker commands leave the target mounted. The full flash workflow handles
[post-install setup and verification](https://github.com/yubi-OS/yubiOS/blob/fe3a528f8a286aa8ec582d46ecdf4cdb82f0ac84/scripts/flash-device-e2e.sh#L1015-L1184)
before the media is ready to boot. For later updates, use the
[attended upgrade procedure](docs/USAGE.md#day-2-bootc-upgrades)
on the enrolled machine.

## Build from source with Bake

The supported local build host is Ubuntu 26.04. Install the distro Docker
engine, enable it, and grant your user access to its socket:

```sh
sudo apt-get update
sudo apt-get install -y docker.io git
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Membership in the `docker` group is root-equivalent. Sign out and back in once
after changing group membership. From the repository root, run the local
CI-parity entrypoint. With no mode it follows the complete non-`ci_fork` image
set in `ci.yml`: all firmware boards, production, TEST-only dev, and the native
mkosi installer:

```sh
./scripts/build-local-images.sh
```

The complete build compiles the pinned EDK2/StandaloneMM, OP-TEE/fTPM, TF-A,
and U-Boot firmware sources; runs the QEMU fTPM checks; builds and verifies the
SoftHSM PKCS#11-signed mkosi UKI and disk payload; and runs the production/dev
Bake smoke tests. It is resource intensive. Use `images` for the original,
shorter production + dev pair or select one path:

```sh
./scripts/build-local-images.sh images
./scripts/build-local-images.sh production
./scripts/build-local-images.sh dev
./scripts/build-local-images.sh installer
./scripts/build-local-images.sh firmware
./scripts/build-local-images.sh firmware-qemu-arm64
./scripts/build-local-images.sh firmware-rockpro64-rk3399
ROCKCHIP_TPL=/path/to/real/rk3588-ddr-tpl.bin \
  ./scripts/build-local-images.sh firmware-rock5b-rk3588
LOCAL_TAG=review ./scripts/build-local-images.sh production
./scripts/build-local-images.sh repro-production
./scripts/build-local-images.sh repro-dev
```

Every mode launches the [PINNED.md](PINNED.md) DHI image as a privileged outer
container, installs the SHA-512-verified Docker 29.9.3 rootless extras and
Buildx 0.39.0 used by CI, starts a rootless Docker-in-Docker daemon, and selects
the policy-bound `hardened` builder. Source refs used by the artifact paths are
also pinned in `PINNED.md`. The entrypoint never logs in or pushes; it transfers
only the selected local tags into the host Docker daemon.

The `repro-production` and `repro-dev` modes are proof runs rather than image
loads. Each performs two no-cache builds with separate digest-pinned BuildKit
daemons, exports canonical OCI layouts, and requires their manifest, config,
and layer bytes to match. It also asserts that OCI config/history timestamps
equal the source commit epoch. Successful JSON reports are written to
`repro-evidence/`; the ARM64 CI lanes run the same gate and retain their reports.
The firmware workflow separately rebuilds StandaloneMM and all three board
paths on a second clean ARM64 lane, compares their unsigned components, and
retains board-scoped JSON evidence. The installer workflow likewise rebuilds
the ARM64 mkosi image from a clean job, removes the regenerable `ldconfig`
auxiliary cache, and compares a canonical unsigned root-filesystem record plus
the initrd and package manifest. The random SoftHSM certificate, root-resident
signed systemd-boot binary, signed UKI, ESP, Btrfs block serialization, and
full-disk wrapper are recorded as separate envelopes. See [the
reproducibility contract](refs/reproducible-builds-2026-07-22.md) for the
installer/TF-A signing, package-snapshot, and RK3588 TPL boundaries.

| Mode | Default host-loaded tags |
|---|---|
| `production` | `yubios:local` |
| `dev` | `yubios:local-dev` |
| `installer` | `yubios:local-installer` |
| `firmware` | `yubios:local-firmware-qemu-arm64`, `yubios:local-firmware-rockpro64-rk3399`, `yubios:local-firmware-rock5b-rk3588` |

`LOCAL_TAG=review` replaces the `local` portion of each name. Firmware builds
always produce ARM64 payload images, using cross-compilation on an amd64 host.
The RK3588 path needs a real external DDR/TPL blob for a bootable
`u-boot-rockchip.bin`. Without `ROCKCHIP_TPL`, it mirrors the CI gate by
packaging the built source-derived pieces and `RK-TPL-REQUIRED.txt`; do not
flash that incomplete ROCK 5B tag. The TPL is copied into the disposable build
container and removed with its temporary output directory.

Local Bake tags live in the host Docker daemon. The [flash workflow](.github/workflows/ci_flash-device-e2e.yml)
resolves a published OCI image into the runner's Podman store. A local build
alone does not populate that store.

Every approved base image and GitHub Action SHA lives in [PINNED.md](PINNED.md). That file is the single source of truth for pins.

| Registry | `docker.io/0mniteck/yubios` |
|---|---|
| Production tags | `latest` plus immutable commit tags |
| Test tags | `dev`, `dev-<sha>` for swu2f TEST-only images |
| Local build tags | `yubios:local`, `yubios:local-dev`, `yubios:local-installer`, and board-scoped `yubios:local-firmware-*` |
| Artifact tags | `installer`, `firmware` and per-commit variants |
| Platforms | `linux/amd64`, `linux/arm64` |
| Supply chain | SLSA build provenance + SBOM attestations |

## Enrollment wizard

On first boot `yubiOS-enroll.service` runs on tty1 and walks through:

1. Secure Boot enrollment and EFI signing through PIV slot `9a`.
2. LUKS2 disk encryption through FIDO2 hmac-secret.
3. A FIDO2-bound encrypted home with `systemd-homed`.
4. SSH resident key generation through `ed25519-sk`.
5. Login and sudo registration through `pam_u2f`.

For the owner-key path, finish all five steps and wait for `SB_RESIGN_OK` and
`ENROLL_COMPLETE` before rebooting. On x86_64, [verify the new boot](docs/INSTALL.md#5-first-boot-and-enrollment)
before enrolling a backup key.

See [ONBOARDING.md](docs/ONBOARDING.md) and the full operational lifecycle guide in **[PLAYBOOK.md](docs/PLAYBOOK.md)** (final RK3588 Technical Preview asciicast — Radxa ROCK 5B, `fvf37`, 256 GB SD full attended 5-step enrollment + enforcing UEFI Secure Boot + signed `/etc/ima/ima-policy` via `yubios-ima-mokvar-aa64.efi` + instant FIDO2 `systemd-homed` / GDM login: **[https://asciinema.org/a/Dkrz2ygBlVlRFF8W](https://asciinema.org/a/Dkrz2ygBlVlRFF8W)**; Path 1 `PK_null.auth` enrollment & Secure Boot reboot asciicast: [https://asciinema.org/a/aOcdiuog37NJ9vyv](https://asciinema.org/a/aOcdiuog37NJ9vyv), raw log: [`refs/logs/fvf23_yubiOS_enroll_rk3588.new`](refs/logs/fvf23_yubiOS_enroll_rk3588.new); prior captures: [https://asciinema.org/a/y9sHQPQTIbTWNIyr](https://asciinema.org/a/y9sHQPQTIbTWNIyr), [`refs/logs/fvf13-224bf224.new`](refs/logs/fvf13-224bf224.new)).

## Repo layout

```text
yubiOS/
├── .github/
│   ├── workflows/                  # CI, refresh, publish, firmware, VM/e2e, Lean, and integration lanes
│   ├── patches/                    # pinned CI-only compatibility patches
│   └── ISSUE_TEMPLATE/             # bug and feature intake templates
├── cosign/                         # cosign signing config + keypair for SLSA provenance / SBOM attestations
├── docs/                           # ADR, SPEC, MISSION, threat model, planning surfaces, and self-doc corpora
├── papers/                         # research papers (TeX + PDF), charts, data, Lean proofs, and render scripts
├── playbooks/                      # operational CI/CD runbooks (dispatch, signing, VM e2e, drift recovery)
├── refs/                           # dated research notes, planning cycles, implementation specs
├── scripts/                        # local CI-parity image build entrypoints + validation and drift tooling
├── skills/                         # agent skill corpus (SKILL.md source of truth, 121 skills)
├── tests/                          # unit, VM, PKCS#11, FIDO2, UKI, and policy verification tests
├── tools/                          # corpus tooling (auditor, point-map, spectral, skill-check, phonon, ...)
├── usr/lib/                        # OS overlay: bootc, systemd, udev, and yubiOS scripts (chipsec, sshd, uki)
├── Containerfile                   # production bootc image definition
├── Containerfile.dev               # TEST-only swu2f/dev image definition
├── Containerfile.uki               # UKI bake target image definition
├── Makefile                        # developer entrypoints
├── mkosi.conf                      # primary mkosi build definition
├── mkosi.conf.d/                   # desktop, minimal, Surface, Chipsec, and test profiles
├── mkosi.extra/ + mkosi.finalize   # injected overlays and finalize hook
├── yubiOS-bake.hcl                 # non-fork Docker build graph, tags, outputs, and policy wiring
├── yubiOS.rego                     # Docker Build Policy gate for pins and registries
├── renovate.json                   # pinned digest tracking automation
├── AGENTS.md                       # repository guidance for coding agents
├── README.md                       # project overview, install, and source map
├── PINNED.md                       # approved refs and digests
└── LICENSE                         # LGPL-2.1 project license
```

## Requirements

| Component | Minimum |
|---|---|
| U2F/HSM firmware | 5.2.3 for ed25519-sk |
| systemd | 261 for current measured-boot gates and v261 research targets |
| OpenSSH | 8.2 for FIDO2 key types |
| pam-u2f | 1.3.1 for CVE-2025-23013 fix |
| Platform | [Primary Beta targets](docs/BETA.md#supported-hardware-tiers-for-beta1) include ROCK 5B, RockPro64 and x86_64 UEFI in Setup Mode |

```mermaid
graph TD
    BASE["quay.io/fedora/fedora-bootc:45\n@sha256 (pinned base — ADR-015)\ndigest in PINNED.md"]
    CF["Containerfile + yubiOS-bake.hcl\nrootless docker buildx bake\nyubiOS.rego strict policy"]
    MKOSI["mkosi --profile yubios\nUKI + dm-verity, signed via\nU2F/HSM PIV slot 9a (PKCS#11)"]
    OCI["multi-arch OCI image\nlinux/amd64 + linux/arm64"]
    CI["yubiOS-ci.yml or ci_dev_image.yml\nmerge manifest and verify attestations"]
    REG["docker.io/0mniteck/yubios\n:latest or :dev + commit tags"]
    INSTALL["bootc install to-filesystem\nPodman storage → /target"]
    UPGRADE["yubiOS-upgrade\nattended re-sign and reboot"]
    BCVK["bcvk\nephemeral VM / native-to-disk\n(test loop, USB U2F/HSM passthrough)"]
    ENROLL["first boot\nyubiOS-enroll.service\nU2F/HSM tap"]
    PIV["PIV slot 9a (CCID)\nSecure Boot signing\n(systemd-sbsign / PKCS#11)"]
    FIDO["FIDO2 (hidraw)\nLUKS2 disk unlock\nSSH ed25519-sk, pam-u2f"]
    HOMED["systemd-homed\nLUKS2 /home\nSLOT 0 FIDO2 unlock\nSLOT 1 recovery key"]

    BASE --> CF
    BASE --> MKOSI
    CF --> OCI
    MKOSI --> OCI
    OCI --> CI
    CI -->|docker push| REG
    REG -->|pull| INSTALL
    REG -->|pull| UPGRADE
    REG -->|pull| BCVK
    INSTALL --> ENROLL
    ENROLL --> PIV
    ENROLL --> FIDO
    ENROLL --> HOMED

    style REG fill:#ff1493,color:#fff
    style ENROLL fill:#ff1493,color:#fff
    style PIV fill:#0d6e0d,color:#fff
    style FIDO fill:#0d6e0d,color:#fff
    style HOMED fill:#0d6e0d,color:#fff
    style CI fill:#8b4513,color:#fff
```

All decisions are recorded in [ADR.md](docs/ADR.md), with source-backed research in [refs/](refs/).

<sub>YubiKey® is a trademark of Yubico AB.</sub>
