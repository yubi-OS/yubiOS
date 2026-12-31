# yubi-OS/yubiOS — CI Architecture Map

> Regenerated 2026-11-24 from main `8157d4e6226a6551bd2c928beba4d328b3ad6cf2`
> (tree `8157d4e6`, HEAD committed 2026-11-24T05:04:56Z). Modeled on
> [ENDPOINTS.md](ENDPOINTS.md): every YAML automation surface in the repo is
> inventoried, grouped into capability domains, and cross-checked against the live
> tracker. The `.yml` files are the source of truth; this document is the
> architectural reference. [ci-launchpad](https://ci-launchpad-55qejzzz.sauna.new/)
> (Sauna app, updated 2026-11-24) tracks every `.yml` file in the repo live via
> a git-tree census, mirrors all 15 `ci.yml` group choices, and reads every
> workflow's `workflow_dispatch` inputs live from GitHub at dispatch time.
> [PINNED.md](../PINNED.md) remains the source of truth for approved action SHAs
> and image digests; `yubiOS-bake.hcl` remains the source of truth for every
> Docker build in the non-`ci_fork*` chain.
>
> Lineage: previous full regeneration 2026-10-06 (header recorded main
> `e46a3cb8`; doc commit `7a94974`), followed by the YubiKey → U2F/HSM
> terminology pass at `be89bf0` (2026-11-19). This pass is a full content
> regeneration against `8157d4e6`.
>
> Amended 2026-12-09: `ci_firmware-rk.yml` `early_debug_console` input
> (firmware lane, ARM64/RK diagram, and Census delta table).
>
> Amended 2026-12-17: `ci_mkosi-installer.yml` `board-images` gains the
> x86_64-uefi SetupMode=1 OVMF + swtpm first-boot check (3 steps, OMN-213 +
> OMN-209 x86_64 leg; script `tests/vm/test-x86_64-selfservice-boot-ci.sh`).
>
> Amended 2026-12-20 (ADR-038 Wave 3, OMN-46 / OMN-212): `ci_firmware-rk.yml`
> gains the `rollback_otp_fuse_unlock` input (default false), applies
> `firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch` (sha256-pinned,
> Rockchip boards), runs `yubios_rollback check` after the `YUBIOS_TPM_OK`
> marker, and asserts the rollback PTA in conf.h and `nm` (firmware lane,
> ARM64/RK diagram, per-file entry).
>
> Amended 2026-12-30. The census, router, trigger policy and workflow inventory
> reflect the dispatch changes below. The ci-launchpad comparison records its
> November snapshot and has not been repeated for this revision.

## Census

| Measure | Count |
|---|---|
| `.yml` files in the repo | 46 |
| GitHub Actions workflows (`.github/workflows/*.yml`) | 45 |
| Non-workflow YAML (`.github/FUNDING.yml`) | 1 |
| Workflows with `workflow_dispatch` | 45 |
| Dispatch only | 34 |
| Also scheduled (`schedule`) | 10 |
| Push-triggered workflows | 0 |
| Pull-request-triggered workflows | 0 |
| Workflows without a trigger | 0 |
| `workflow_call`-callable workflows | 1 (`ci_test_sealed-uki-vm.yml`) |
| Total declared jobs across all workflows | 117 |
| ci.yml `group` choice options | 15 (`none` + 8 canonical stage groups + 5 subset/alias groups + `all`) |
| Canonical execution stages | 7 (`docker` → `fetches` → `tests` + `forks` → `builds` → `vms` → `misc` → `flash`) |
| Workflows in the ci.yml group taxonomy | 44 |
| Workflows outside ci.yml's own group lists | 1 (`ci.yml` itself) |
| ci.yml `all` group size (independent dispatches) | 44 |
| ci.yml `PUSH_WORKFLOWS` (honor `Docker_push`) | 5 (`ci_firmware-rk.yml`, `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_assured_image.yml`, `ci_mkosi-installer.yml`) |
| Workflows declaring the legacy `ci_callback` input | 23 (all have a `ci-callback` job) |
| Largest workflow file | `ci_firmware-rk.yml` (106,733 B) |
| Second-largest workflow file | `ci_test-vgpu-vm.yml` (77,650 B) |

This revision restores two standalone composefs checks and consolidates
the five recovered numerical studies, occupancy and ontology into the two
Lean workflows. The ten scheduled workflows and one reusable workflow
also accept dispatch. The remaining 34 workflows accept dispatch only.

**Historical delta from 2026-10-06 to 2026-11-24 (40 → 44 `.yml`, 39 → 43 workflows, 87 → 101 jobs)**

| Change | Workflows |
|---|---|
| Added (8) | `autoinstall-verify.yml`, `ci_assured_image.yml`, `ci_docker-purge.yml`, `ci_docker-repos-ensure.yml`, `ci_flash-device-e2e.yml`, `ci_fork_gnome-control-center.yml`, `ci_test-uki-local-oci-vm.yml`, `ci_test_uki-composefs-matrix.yml` |
| Removed (4) | `phonon-followups.yml`, `zernike-caustics.yml`, `zernike-lens.yml`, `zernike-spectrum.yml` — their runs were folded into the then 5-job `lean-check.yml` / `lean-run.yml` twins (lean-run's header lists Zernike caustics, Zernike Gap D lens, and Phonon bridge follow-ups in its measurement suite) |
| Re-shaped | `ci.yml` (10 → 15 group choices, 7-stage canonical sequence, `all` 38 → 42, `PUSH_WORKFLOWS` 4 → 5); `ci_firmware-rk.yml` (new `burn_otp_fuses` input, PineTab2 RK3566 board, StMM arm64-only); `lean-check.yml` / `lean-run.yml` (3 / 2 → 5 jobs each, unscoped `pull_request`); `ci_mkosi-installer.yml` (also bakes `yubios-uki`) |
| 2026-12-09 amendment | `ci_firmware-rk.yml` (new boolean `early_debug_console` input, `default: false` -> `CFG_EARLY_CONSOLE=n` in both Rockchip OP-TEE builds, recorded as `optee_early_console=` in `firmware-manifest.txt`; inputs 13 → 14 of 25, external 3 → 4) |
| Runner fleet | every hosted job moved from `ubuntu-24.04` / `ubuntu-latest` to `ubuntu-26.04` / `ubuntu-26.04-arm` (0 references to the old labels remain); self-hosted selectors are `["self-hosted","Linux","ARM64","KVM"]` (rock1) and, new for the flash lane, `["self-hosted","Linux","X64","KVM"]` |

Job-count arithmetic: 87 (2026-10-06) − 4 (removed research runners) + 13
(new workflows: 1 + 4 + 1 + 1 + 1 + 2 + 2 + 1) + 5 (lean-check +2, lean-run +3)
= 101.

History: the 2026-10-06 pass superseded the 2026-09-18 drift-check addendum (which
flagged the map's counts vs the 39-workflow census and deferred the content pass)
and the 2026-10-05 map (main `a8959116`), adding the `audits` and `research`
choices and correcting the PR-trigger count from 7 to 6. This 2026-11-24 pass
supersedes the 2026-10-06 map in turn. The prior `group-routing-redesign`
(PR #145) history (no-chain model, no callback contract) is preserved below in
condensed form.

## Capability Map

`ci.yml`'s `group` choice now carries 15 values: `none`, the eight **canonical
stage groups** that partition the 44 dispatchable workflows in execution order
(`docker`, `fetches`, `tests`, `forks`, `builds`, `vms`, `misc`, `flash`), five
**subset/alias groups** kept for targeted re-runs and back-compat (`firmware`,
`ci-builders`, `vm-tests`, `audits`, `research`), and `all` (the union, 44
dispatches). Every one of the 44 non-orchestrator workflows is in exactly one
canonical stage group, so every workflow in this tree is orchestrator-reachable.
Domain membership below is by dispatch contract and blast radius, not filename
convention alone.

| Domain | Stage group | Subset group(s) | Workflows | Publishes |
|---|---|---|---|---|
| Orchestrator | — | — | `ci.yml` | nothing (fans out dispatches) |
| Docker Hub registry hygiene | `docker` | `audits` | `ci_docker-purge.yml`, `ci_docker-repos-ensure.yml` | registry-side repo/description state; tag deletion only on explicit `mode=purge` |
| Fetches (pin refresh) | `fetches` | — | `fetch-dhi-manifest.yml`, `fetch-fedora-bootc-manifest.yml`, `fetch-released-tag-ref.yml` | commits to `PINNED.md` on drift |
| Pre-image tests | `tests` | — | `ci_test_rootless-docker.yml`, `ci_test_pq_tls_verify.yml`, `ci_test-fedora-bootc-arm64-pull.yml`, `composefs-diag.yml`, `composefs-matrix.yml` | diagnostic artifacts only |
| Fork component CI | `forks` | — | 9 × `ci_fork_*.yml` (incl. new `ci_fork_gnome-control-center.yml`) | build/lint/test artifacts; gnome-control-center can publish RPM releases on opt-in |
| Image builders | `builds` | `ci-builders` | `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_assured_image.yml`, `ci_mkosi-installer.yml`, `ci_build-test-fixtures.yml` | production, dev, assured, installer + UKI OCI, fixture image tags |
| Firmware lane | `builds` | `firmware` | `ci_firmware-rk.yml` | firmware OCI (board-scoped) |
| VM e2e + image-level verification | `vms` | `vm-tests` (alias) | `ci_test-vm.yml`, `ci_test-vgpu-vm.yml`, `ci_test_sealed-uki-vm.yml`, `ci_test-ftpm-tpm0.yml`, `ci_test-bootc-lifecycle.yml`, `ci_test-sysext-portable.yml`, `ci_test_bootc-filesystem.yml`, `ci_test-uki-local-oci-vm.yml`, `ci_test_uki-composefs-matrix.yml` | nothing (evidence only) |
| Governance + drift guards | `misc` | `audits` | `ci_token-audit.yml`, `ci_input-shape.yml`, `ci_dispatch-reachability.yml`, `ci_fork-drift-detect.yml`, `ci_package-floor.yml`, `autoinstall-verify.yml` | issues/exit codes on drift |
| Diagnostics | `misc` | — | `diag_sign-matrix.yml` | nothing (evidence only) |
| Research CI | `misc` | `research` | `lean-check.yml`, `lean-run.yml` | papers and tools evidence |
| Hardware flash lane | `flash` | — | `ci_flash-device-e2e.yml` | physical SD/USB media + boot logs artifact |
| Non-workflow | — | — | `.github/FUNDING.yml` | GitHub Sponsors config |

The 44 child workflows and `ci.yml` account for all 45 workflows. The repository also contains `.github/FUNDING.yml`.

### Orchestrator (`ci.yml`)

Single `group:` choice input with 15 options, in file order: `none / docker /
fetches / tests / forks / builds / vms / misc / flash / firmware / ci-builders /
vm-tests / audits / research / all`, plus `reason`, `target_ref`, `Docker_push`
(4 inputs, 1 job `dispatch`, `ubuntu-26.04`, `permissions: contents: read,
actions: write`). When dispatched it fires one independent `workflow_dispatch`
per workflow in the chosen group's `WORKFLOWS` array, then exits. There is no
state machine, no callback handoff, no chain: every workflow in a group runs
standalone from its own dispatch call.

The `all` array dispatches the following groups in order. **This includes physical flashing.**

| # | Stage group | Size | Members (dispatch order) |
|---|---|---|---|
| 1 | `docker` | 2 | `ci_docker-purge.yml`, `ci_docker-repos-ensure.yml` |
| 2 | `fetches` | 3 | `fetch-dhi-manifest.yml`, `fetch-fedora-bootc-manifest.yml`, `fetch-released-tag-ref.yml` |
| 3a | `tests` | 5 | `ci_test_rootless-docker.yml`, `ci_test_pq_tls_verify.yml`, `ci_test-fedora-bootc-arm64-pull.yml`, `composefs-diag.yml`, `composefs-matrix.yml` |
| 3b | `forks` | 9 | `ci_fork_mkosi.yml`, `ci_fork_bcvk.yml`, `ci_fork_arm-trusted-firmware.yml`, `ci_fork_optee-os.yml`, `ci_fork_ms-tpm-20-ref.yml`, `ci_fork_optee-ftpm.yml`, `ci_fork_u-boot.yml`, `ci_fork_edk2.yml`, `ci_fork_gnome-control-center.yml` |
| 4 | `builds` | 6 | `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_assured_image.yml`, `ci_mkosi-installer.yml`, `ci_firmware-rk.yml`, `ci_build-test-fixtures.yml` |
| 5 | `vms` | 9 | `ci_test-vm.yml`, `ci_test-vgpu-vm.yml`, `ci_test_sealed-uki-vm.yml`, `ci_test-ftpm-tpm0.yml`, `ci_test-bootc-lifecycle.yml`, `ci_test-sysext-portable.yml`, `ci_test_bootc-filesystem.yml`, `ci_test-uki-local-oci-vm.yml`, `ci_test_uki-composefs-matrix.yml` |
| 6 | `misc` | 9 | `ci_token-audit.yml`, `ci_input-shape.yml`, `ci_dispatch-reachability.yml`, `ci_fork-drift-detect.yml`, `ci_package-floor.yml`, `autoinstall-verify.yml`, `diag_sign-matrix.yml`, `lean-check.yml`, `lean-run.yml` |
| 7 | `flash` | 1 | `ci_flash-device-e2e.yml` |
| — | `all` | 44 | stages 1–7 in order (2 + 3 + 5 + 9 + 6 + 9 + 9 + 1) |

Subset/alias groups (dispatch-only shortcuts; no member is unique to them):

| Group | Size | Members | `PUSH_WORKFLOWS` in that branch |
|---|---|---|---|
| `firmware` | 1 | `ci_firmware-rk.yml` | `ci_firmware-rk.yml` |
| `ci-builders` | 5 | `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_assured_image.yml`, `ci_mkosi-installer.yml`, `ci_build-test-fixtures.yml` | the first four |
| `vm-tests` | 9 | identical to `vms` (shared `vms\|vm-tests)` case arm) | — |
| `audits` | 8 | `ci_token-audit.yml`, `ci_input-shape.yml`, `ci_dispatch-reachability.yml`, `ci_fork-drift-detect.yml`, `ci_package-floor.yml`, `ci_docker-purge.yml`, `ci_docker-repos-ensure.yml`, `autoinstall-verify.yml` | — |
| `research` | 2 | `lean-check.yml`, `lean-run.yml` | — |

`Docker_push` handling: the dispatch loop sends `{Docker_push: <bool>}` only to
workflows in the active branch's `PUSH_WORKFLOWS` array and `{}` to everything
else. The `builds` and `all` branches list all five pushers
(`ci_firmware-rk.yml`, `yubiOS-ci.yml`, `ci_dev_image.yml`,
`ci_assured_image.yml`, `ci_mkosi-installer.yml`); `ci-builders` lists the four
image pushers; `firmware` lists only itself.

2026-11 re-sequencing: the earlier domain-only taxonomy (10 choices, `all` = 38)
was re-cut into the 7-stage canonical sequence. Relative to 2026-10-06:
`bootc-filesystem`, `bootc-lifecycle`, `sysext-portable`, and `ftpm-tpm0` moved
from `tests` to `vms`; `diag_sign-matrix` moved from `tests` to `misc`; the
`audits` guards and the `research` lean pair now ride in the `misc` stage (their
old groups survive as subset groups); `ci_firmware-rk.yml` joined the `builds`
stage; and four new stage groups (`docker`, `builds`, `vms`, `misc`) plus `flash`
were added.

2026-10-06 (history): the `audits` (5 governance guards) and `research` (6
research workflows) group choices were added to ci.yml (commit `e46a3cb8`),
promoting what the ci-launchpad app had tracked as hand-maintained taxonomy rows
into real orchestrator dispatch targets. The same commit added `lean-run.yml` and
`phonon-followups.yml` to `research` and `all`, clearing the dispatch-reachability
orphans those two workflows had in the `all` union.

Key invariants:
- No chain: a group dispatch does not sequence its members; each runs
  independently. The 7-stage order is the dispatch order and the recommended
  operator order, not an enforced dependency.
- `Docker_push` is honored only by the five `PUSH_WORKFLOWS`
  (`ci_build-test-fixtures` push is controlled by its own `push` input, not
  `Docker_push`).
- Re-running means re-dispatching (same group, or the workflow directly).
- The `all` group's `WORKFLOWS` array equals the concatenation of the eight
  stage arrays (44 unique entries). `ci_dispatch-reachability.yml` checks
  coverage on Mondays and on demand.

Composes with:
- ci-launchpad (the Sauna app fires the same `workflow_dispatch` calls with the
  full input schema visible, mirrors all 15 group choices, and tracks every
  `.yml` file in the repo).
- Every group member (independent dispatch targets).

### Image builders (production / dev / assured / installer / fixtures)

Five OCI builders (the `ci-builders` subset of the `builds` stage), four of them
Bake-driven from `yubiOS-bake.hcl`:

- `yubiOS-ci.yml` — production image (8 jobs: shellcheck, hadolint, unit-tests,
  mkosi config validation, build, merge-manifest, verify-attest, legacy
  ci-callback). Bake `yubios-ci` then `yubios`. Publishes per-arch tags then a
  `<sha>`/`latest` multi-arch index.
- `ci_dev_image.yml` — TEST-only image with software FIDO2 (swu2f, ADR-026).
  Bake `yubios-dev-ci` then `yubios-dev`. Publishes `dev-<sha>`/`dev`.
- `ci_assured_image.yml` builds the assured cloud node image (vTPM + StrongBox
  Pair Quorum) from `Containerfile.assured`. On dispatch, the read-only
  `attestation-tests` job runs `tests/unit/test_yubios_attest.py` with simulated
  devices and real Unix sockets. The build depends on that job. The four
  image jobs are `build` (amd64 + arm64 matrix), `merge-manifest`,
  `verify-attest` and the legacy `ci-callback`. Bake
  `yubios-assured-ci` (build + two-clean-build arm64 equality proof) then
  `yubios-assured`; publishes `0mniteck/yubios:assured-<sha>` and the floating
  `assured` tag, with a manifest-tag guard that refuses any non-`assured` tag.
  Publication requires a dispatch with `Docker_push=true`.
  Its `Docker_push` input is `required: true` (same as `ci_dev_image.yml`).
- `ci_mkosi-installer.yml` — mkosi disk image + signed-UKI verification +
  ARM64 reproducibility proof (amd64 + arm64 primary + arm64-repro rebuild) +
  installer artifact. Bake `installer` and, new since 2026-10-06, `yubios-uki`
  (`uki-<sha>-<arch>` tags). Publishes `installer[-sha]`. Both per-arch tags
  (`installer-<sha>-<arch>`, `uki-<sha>-<arch>`) are pushed by this workflow's
  own `installer-publish` job, only on `workflow_dispatch` with
  `Docker_push=true`; `yubiOS-ci.yml` never pushes them. The mkosi tools tree
  uses Debian `unstable` (`--tools-tree-release unstable`, Stage 1B) because
  `dnf` left Debian `testing`. `board-matrix` + `board-images` (OMN-213,
  ADR-036) build owner-setup-mode flashable media from `:latest`, and
  `release-assets` signs and attaches them when `release_tag` is set. On the
  `x86_64-uefi` leg, `board-images` then boots a writable copy of the shipped
  `.img.zst` on the same runner (QEMU q35, `OVMF_CODE_4M.secboot.fd` with a
  fresh blank `OVMF_VARS_4M.fd` so SetupMode=1/SecureBoot=0, swtpm, USB stick)
  and requires `[yubiOS] SELF_SERVICE_X86_BOOT_OK` from an SMBIOS-credential
  probe: no ESP key material, production channel (no `.dev-image`, `swu2f` or
  autologin), composefs root on `LABEL=yubiOS-root`, and the first-boot
  enrollment wizard started (`tests/vm/test-x86_64-selfservice-boot-ci.sh`).
- `ci_build-test-fixtures.yml` — builds and optionally pushes the test-fixture
  image tags consumed by other workflows (`tag` default `v1`, immutable by
  convention; `push` input defaults true on dispatch; 15-min timeout). Not a
  Bake target and not a `Docker_push` honoring workflow.

Key invariants:
- Every Bake build passes the `yubiOS.rego` OPA policy (`reset=true, strict=true`)
  on the user-scoped `hardened` builder over the rootless Docker socket.
- Reproducibility: production, dev, assured, and installer each build their
  subject twice in clean ARM64 jobs and compare canonical bytes; signed
  envelopes (installer signatures, QEMU's random TF-A signing envelope,
  external-TPL-dependent RK3588 final image) are recorded but excluded from byte
  equality.
- Publication is two-stage for prod/dev/assured (per-arch tags, then
  `imagetools` multi-arch index) and direct registry-export for
  firmware/installer.

Composes with:
- Bake `_policy` / `_source-metadata` / `_image-export` / `_yubios-base` hidden targets.
- `fetch-*` workflows (consume the digests `PINNED.md` pins).
- `ci_docker-repos-ensure.yml` (declares the Docker Hub repos the builders push to).

### Firmware lane (`ci_firmware-rk.yml`)

The orchestrated ARM64/RK firmware integration: StandaloneMM RPMB build
(arm64 primary + arm64-repro rebuild, both on `ubuntu-26.04-arm`; the amd64 leg
was dropped since 2026-10-06), OP-TEE/fTPM/TF-A/U-Boot board builds (QEMU,
RK3399 RockPro64, **RK3566 PineTab2 (new)**, RK3588 ROCK 5B — 8 matrix legs:
4 boards × primary/repro), a blocking unsigned-component equality proof across
the 4 boards before QEMU, QEMU fTPM e2e asserts, then optional board-scoped
publication through the Bake `firmware` target. 81,659 B, 6 jobs, 14 inputs
(4 external: `reason`, `Docker_push`, `burn_otp_fuses`, and the 2026-12-09
`early_debug_console`; 10 internal `ci_*`) — the largest workflow in the repo.
As of 2026-12-20 the file is 105,208 B with 20 dispatch inputs (the ceremony inputs
`ftpm_nv`, `rpmb_write_key_cid`, `huk_otp_ceremony`, `rollback_otp_target`,
`rollback_otp_commit` and `rollback_otp_fuse_unlock` sit beside the four above;
GitHub allows 25).

Key invariants:
- Blocking comparison of intended unsigned components (per-board 30-day JSON
  evidence) runs before QEMU executes.
- The RK3588 TPL publish gate (`rk_tpl_gate` step) refuses publication when the
  external TPL dependency is unresolved (OMN-56).
- `burn_otp_fuses` (boolean, default false) disables OP-TEE
  `CFG_RK_SECURE_BOOT_SIMULATION` so the build can burn OTP fuses on hardware —
  IRREVERSIBLE; keep false except on a sacrificial board. It is never set by
  `ci.yml` (the orchestrator sends only `Docker_push`).
- `burn_otp_fuses` text (2026-12-20): since `optee_os@632e997f` rk3588 never fuses
  a blank OTP HUK outside `huk_otp_ceremony` (`otp_huk_autofuse=no`); only
  rk3566/rk3568 builds keep `otp_huk_autofuse=yes`.
- `rollback_otp_fuse_unlock` (boolean, default false, added 2026-12-20, ADR-038
  Wave 3) builds rk3588 OP-TEE with `CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK=y`, so the
  rollback PTA accepts `FUSE_ARM`/`FUSE_COMMIT` from an attended TTY operator
  (`yubiOS-rollback-counter advance --confirm-otp-fuse`). Nothing is fused by
  the build or on boot. It marks the run ceremony-only (1-day artifacts, no
  publish, no push) and is ignored on other flavors.
- rk3399 OP-TEE builds pass `CFG_YUBIOS_RK3399_SEFUSE_PTA=y` and
  `CFG_YUBIOS_RK3399_ROLLBACK_RPMB=y`; both OP-TEE builds pass
  `CFG_YUBIOS_FW_SVN=0`. The conf.h guard requires `CFG_YUBIOS_RK_ROLLBACK 1`,
  `CFG_YUBIOS_ROLLBACK_PTA 1` and a `yubios_rollback` text symbol in `tee.elf` (`nm`)
  on rk3588, and refuses `CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK 1` outside its build. On
  rk3399 it requires the SeFuse ABI header at `OPTEE_OS_REF`
  (`54fbb77d`, `yubi-OS/optee_os#3`), `CFG_YUBIOS_RK3399_SEFUSE_PTA 1`,
  `CFG_YUBIOS_RK3399_ROLLBACK_RPMB 1`, `CFG_YUBIOS_ROLLBACK_PTA 1`, a SeFuse and a
  `yubios_rollback` text symbol, and both PTA name strings; any miss fails the build.
- U-Boot: `Apply pinned yubios_rollback PTA check patch` applies
  `firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch` (`UBOOT_ROLLBACK_PATCH_SHA256`,
  `git apply --check` then `git am`) on every Rockchip board. The Rockchip fragment adds
  `CONFIG_CMD_YUBIOS_ROLLBACK=y` and `CONFIG_YUBIOS_FW_SVN=0`, and the bootcommand runs
  `yubios_rollback check; ` right after `echo YUBIOS_TPM_OK; ` (the QEMU bootcommand
  is unchanged). The build asserts both symbols, the bootcommand, `do_yubios_rollback`
  in `nm u-boot` and the `YUBIOS_ROLLBACK_OK` string in `u-boot.bin`. The manifest
  records `rollback_otp_fuse_unlock=`, `fw_svn=` and `uboot_rollback_patch_sha256=`.
- `early_debug_console` (boolean, default false, added 2026-12-09) maps
  `true` -> `OPTEE_EARLY_CONSOLE=y` and `false` -> `OPTEE_EARLY_CONSOLE=n`, then
  passes `CFG_EARLY_CONSOLE="${OPTEE_EARLY_CONSOLE:-n}"` to both Rockchip OP-TEE
  builds (`ta_dev_kit` and the `BL32` rebuild) and records
  `optee_early_console=` in `firmware-manifest.txt`. Default dispatches,
  including every `ci.yml` orchestrator run, disable the OP-TEE early UART2
  debug console on `rk3588`, `rk3399`, and `rk3568`; use
  `-f early_debug_console=true` for bring-up diagnostics. Local builds use
  `YUBIOS_OPTEE_EARLY_CONSOLE=y` (default `n`).
- Board-scoped tags `0mniteck/yubios:firmware-${BOARD}` from the 4-board
  publish matrix (`firmware-qemu-arm64`, `firmware-rock5b-rk3588`,
  `firmware-rockpro64-rk3399`, `firmware-pinetab2-rk3566`); the QEMU board
  keeps the compatibility `firmware` tags.

Composes with:
- The 9 fork workflows (component artifacts feed stitching, conceptually; the
  fork workflows validate pinned forks but do not stitch).
- `ci_test-ftpm-tpm0.yml` and the VM lane (consume `firmware-qemu-arm64`).
- `ci_flash-device-e2e.yml` (writes Rockchip loaders + the yubiOS image to
  physical media for the same boards).

### Pre-image test chain (`tests` group)

These five workflows validate build inputs and inspect filesystem digests.

- `ci_test_rootless-docker.yml` — rootless daemon + hardened Buildx builder
  across step boundaries (amd64/arm64 in the pinned DHI container); 4-step job
  plus legacy ci-callback.
- `ci_test_pq_tls_verify.yml` — PQ hybrid TLS drift check (ADR-025),
  non-blocking, cacheonly Bake target `pq-tls-verify`.
- `ci_test-fedora-bootc-arm64-pull.yml` — arm64 pull integrity of the pinned
  fedora-bootc index digest (OMN-139); 15-min timeout.
- `composefs-diag.yml` compares the rootfs stage with the normalized and
  final trees. It uploads the local Bake export and manifest differences.
- `composefs-matrix.yml` evaluates a digest-pinned ARM64 image with Podman
  and uploads the baseline, per-variant results and summary.

Both composefs workflows use `ubuntu-26.04-arm`.

Key invariants:
- All five are `workflow_dispatch`-only.
- Evidence-only: none publish artifacts to a registry.

### VM e2e lane (`vms` stage / `vm-tests` group)

Nine workflows run VM and image-level end-to-end verification (`vm-tests` is now
an alias of `vms`, sharing one case arm in ci.yml):

- `ci_test-vm.yml` and `ci_test-vgpu-vm.yml` (77,650 B — the second largest
  file) run the bcvk-based VM e2e: bcvk built at pinned source, hard `/dev/kvm`
  gate, yubiOS image pulled into Podman storage, mandatory
  CTAP2/LUKS2/homed/ed25519-sk assertions; the arm64 leg (`primary: true`) runs
  on `["self-hosted","Linux","ARM64","KVM"]` (rock1), amd64 on `ubuntu-26.04`.
  The vGPU variant adds the vGPU/virtio CI legs (and defaults
  `ftpm_linux_payload: true`); both carry the DESTRUCTIVE `hw_device` input
  (spare block device on rock1, wipes it), `hw_image`, `firmware_image`, and the
  real-U2F guard input `allow_real_u2f` (`ALLOW_REAL_U2F=1` required on rock1
  because a physical U2F/HSM is attached; PR #144 refuses to silently run
  passless tests there).
- `ci_test_sealed-uki-vm.yml` — sealed-UKI Secure Boot VM e2e (PR #155 green at
  V83); the only `workflow_call`-callable workflow in the repo (3 jobs incl.
  negative tamper tests; 30/60/60-min timeouts) and also directly dispatchable.
  Since Stage 1B both arches prove Secure Boot with a positive/foreign-db
  differential, so quiet production UKIs (`splash quiet`, no `console=`) are
  judged by execution and refusal markers, not by console text.
- `ci_test-ftpm-tpm0.yml` — fTPM `/dev/tpm0` guest verify against the published
  QEMU ARM64 firmware (OMN-96); Stage B (in-guest Linux payload) opt-in via
  `ftpm_linux_payload`; 10-min timeout. Moved here from `tests`.
- `ci_test-bootc-lifecycle.yml` — bootc upgrade/rollback + homed migration
  (OMN-156); VM legs optional on rock1 via `run_vm_legs` (45/30-min timeouts).
  Moved here from `tests`.
  ADR-039 boot counting is unit-tested hermetically in
  `tests/unit/test-bootcount-ab-fallback.bats` (`bootcount-finalize.sh`,
  `boot-health.sh`, units, preset, `panic=10`, watchdog drop-in) and in the
  `loader/entries.staged/` and `+N` cases of `test-enroll-backup-and-upgrade.bats`
  and `test-uki-sync-and-sign.bats` (local OCI repository GC).
- `ci_test-sysext-portable.yml` — sysext attach/detach + portable-service
  activation (OMN-156); same optional VM-legs shape (30/30-min). Moved here from
  `tests`.
- `ci_test_bootc-filesystem.yml` — bootc install-to-filesystem on a disposable
  GPT disk: strict fs-verity composefs proof, EROFS metadata validation,
  Type2 UKI BLSConfig classification; the only `root=` allowed in the UKI
  `.cmdline` is kargs.d's `root=LABEL=yubiOS-root`, checked against the target
  partition label (Stage 1B; 9 steps, 60-min timeout).
  Moved here from `tests`.
- `ci_test-uki-local-oci-vm.yml` — **new**: ADR-034 / OMN-191 end-to-end.
  `lint-and-unit` (shellcheck, `bash -n`, Bats `test-uki-sync-and-sign.bats` +
  `test-enroll-sb.bats`, `assert-dispatch-reachable.py` in the pinned DHI
  container) then `vm-uki-local-oci-e2e` (12 steps; arm64 primary on rock1,
  amd64 on hosted): boots the dev image in a bcvk ephemeral VM with
  `--swtpm --swu2f`, mounts a real 3-way OverlayFS on `/usr`, and runs
  `tests/vm/test-uki-local-oci-ci.sh` (real ukify + systemd-sbsign + sbverify,
  local composefs OCI Image Layout repo `/var/lib/yubiOS/oci`,
  `95-yubios-uki-resign.install`, `enroll-sb.sh` resign, negative fail-closed
  check). Inputs: `image`, `allow_real_u2f` (default **true** here); declares
  `ci_callback`/`ci_chain_ref`/`ci_reason` and includes a `ci-callback` job.
- `ci_test_uki-composefs-matrix.yml` — **new**: 10-path UKI + sealed composefs
  reproducibility matrix (V1–V10: 68-layer `FROM fedora-bootc` variants with
  ostree stripping / SDE=0 / timestamp rewriting, the upstream bootc
  split-kernel-and-rootfs pattern, 2- and 3-layer squashed bases, and a
  single-layer `FROM scratch` control) on `ubuntu-26.04-arm`, 25-min timeout,
  `fail-fast: false`, pinned `BUILDKIT_IMAGE` (v0.35.0) and
  `FEDORA_BOOTC_IMAGE` (45.20261127.0). Single `reason` input.

Key invariants:
- The `hw_device` input is destructive and opt-in only; it never runs on push.
- The VM lane intentionally stays outside Bake (bcvk reads Podman's local store).
- ARM64 DirectBoot delivers the public root key via the systemd kernel
  command-line `tmpfiles.extra` credential path.
- Hosted amd64 legs loud-skip KVM-only assertions with ADR-023 rationale.

### Fetches (pin refresh) (`fetches` group)

Three workflows that keep `PINNED.md` honest: `fetch-dhi-manifest.yml` (DHI
Debian base digests), `fetch-fedora-bootc-manifest.yml` (fedora-bootc index
digest), `fetch-released-tag-ref.yml` (fork/upstream release mappings, peeled
commits verified from each fork; now also covers the gnome-control-center fork).
All three commit pin updates on drift. They run on Mondays and Thursdays
at 09:00 UTC (Fedora), 09:15 (DHI) and 09:30 (release refs). Dispatch
individually or via `fetches` to run them on demand.

`scripts/refresh-dhi-pins.py` updates only the three active Debian pin rows
and matching DHI image references in tracked workflow YAML, top-level
Containerfiles, `scripts/build-local-images.sh` and `yubiOS-bake.hcl`. It
stages only changed consumers and pin rows. Archived evidence and research
fixtures can contain the same image strings and remain unchanged.

### Fork component CI (`forks` group)

Nine `ci_fork_*.yml` workflows build/lint/test the yubi-OS forks at immutable
release or approved release-descendant commits pinned by
`fetch-released-tag-ref.yml`: mkosi (validate-profile/shellcheck/ruff), bcvk
(unit-tests/clippy), TF-A, OP-TEE OS, ms-tpm-20-ref, optee_ftpm, U-Boot, edk2
(StandaloneMM), and — new — **gnome-control-center**: multi-arch Fedora 45 RPMs
(x86_64 on `ubuntu-26.04` + aarch64 on `ubuntu-26.04-arm`, 45-min timeout)
carrying the native yubiOS System Trust panel (`CcSystemTrustPanel`), built
inside the digest-pinned Fedora 45 bootc base at a pinned `yubios`-branch commit
(51.2.1 descendant), verifying panel registration + desktop/icon assets.
Inputs `reason`, `publish_release` (default false) and `release_tag` (default
`v51.2.1-yubios.2`) let a dispatch publish the RPMs to
`yubi-OS/gnome-control-center` Releases. All nine workflows are dispatch-only.
Use `forks` for component validation and `ci_firmware-rk.yml` for assembly.

### Governance + drift guards (`audits` group)

Eight registry/CI-surface guard workflows form the `audits` subset group; six
of them ride in the `misc` stage and the two Docker Hub workflows ride in the
`docker` stage:

| Workflow | Stage | Cron (UTC) | What it guards |
|---|---|---|---|
| `ci_input-shape.yml` | misc | `0 9 * * 1` (Mon 09:00) | workflow_dispatch input shapes (OMN-158) |
| `ci_token-audit.yml` | misc | `0 9 * * 1` (Mon 09:00) | workflow token scopes (OMN-161) |
| `ci_dispatch-reachability.yml` | misc | `0 9 * * 1` (Mon 09:00) | workflow_dispatch→group reachability (OMN-159) |
| `ci_package-floor.yml` | misc | `0 6 * * *` (daily) | package version floors against the dev image (OMN-62) |
| `ci_fork-drift-detect.yml` | misc | `0 6 * * *` (daily) | fork/upstream drift beyond a commit threshold (OMN-160) |
| `autoinstall-verify.yml` | misc | — | **new**: schema-checks an autoinstall `user-data` seed (default `0mniteck/U-Boot` @ `Docker`, `Deploy/ubuntu/user-data`) with the canonical/subiquity parser at `subiquity_ref` |
| `ci_docker-purge.yml` | docker | — | **new**: Docker Hub tag/manifest history for `0mniteck/*`; default `mode=report` (dry-run listing), deletion only with explicit `mode=purge`; repositories are never deleted |
| `ci_docker-repos-ensure.yml` | docker | — | **new**: creates missing Docker Hub repos and re-PATCHes drifted descriptions from `.github/docker-repos.json`; never deletes |

The input-shape / token-audit / dispatch-reachability trio accept a `fail_on`
choice (default `ERROR`); `ci_fork-drift-detect` takes `threshold_commits`
(default 10) + `apply`; `ci_package-floor` takes `target_image`. All are designed
to file issues or exit non-zero on drift. The three workflow checks have
five-minute timeouts. Dispatch them directly to review workflow changes
before the next scheduled run.

### Research CI (`research` group)

**For one complete pass, dispatch either `lean-check.yml` or `lean-run.yml`
directly.** Each entry point declares the same nine jobs. Selecting `research`,
`misc` or `all` in `ci.yml` dispatches both entry points and runs the suite
twice for a total of 54 jobs.

| Job | Coverage | Jobs after matrix expansion |
|---|---|---:|
| `check` | Lean 4.35.0 proofs, including `check_occupancy.sh`, kernel replay and axiom checks | 1 |
| `verify-measurements` | Measurement checks, phonon follow-ups 1–5 and 5b, occupancy replays, multimodal study, ontology views, nulls and atlas | 1 |
| `verify-tools` | Tool self-tests | 1 |
| `run-real-corpus` | Real corpus and committed fixtures | 1 |
| `run-real-statements` | Documentation sentences and all pinned Lean theorem statements, with structural controls | 1 |
| `research-measurements` | Spectral defocus, Gap D amplitude, budget, selection-adjusted real-corpus and 15-seed runs, and loxodromic navigation | 6 |
| `rbf-field` | Reciprocal and curve replay on the [passing research snapshot](https://github.com/yubi-OS/yubiOS/actions/runs/50998965616) recorded in `PINNED.md` | 14 |
| `rbf-research` | Question index, reader tests, formation, transport, reconstruction including T5, symmetry and decision audits at the dispatched revision | 1 |
| `ssm-replay` | Q47–Q65e public tests, evidence and validation panels at the dispatched revision | 1 |
| **One Lean dispatch** | **9 declared jobs** | **27** |

The [research checks](../.github/lean/rbf-research.sh) run alongside the
frozen replay. [The asset loader](../tools/rbf-field/replay_assets.py)
restores missing inputs from its pinned source commit and verifies them
against [ASSETS.sha256](../papers/data/rbf-field/ASSETS.sha256). The job
checks eight study manifests, runs the reader and model tests, recomputes
the penalty comparison and checks the decision ledgers. The historical
[integration report](https://github.com/yubi-OS/yubiOS/blob/524030905366022a312ae6bf6a5566d8b233dcb6/papers/data/rbf-field/integration/REPORT.md)
and its [standalone workflow](https://github.com/yubi-OS/yubiOS/blob/524030905366022a312ae6bf6a5566d8b233dcb6/.github/workflows/rbf-field-replay.yml)
remain available at the last research revision before the merge.

The [SSM checks](../.github/lean/rbf-later.sh) run the public test modules
and reject skips and missing coverage. They check the Q47–48 audits and Q49–58
counts and decisions. They also rebuild Q54–56 scores from public rows,
the Q56v scorecard, Q56v–57 ledgers, Q58 challenge and Q58v design and
controls. Q56v uses the published rankings because its original seal
records an earlier revision of `ssm.py`.
The Q59–65e replays include the Q65c
confirmation and final panels and Q65d confirmation, recovery and validation.
A green job means the public evidence reproduced the recorded outcomes,
including negative results. Some checks can verify only aggregates and
fingerprints because the underlying observations are private.

Q61, Q62, Q64, Q65 and Q65b fit source models during public replay.
The [profile selector](../tools/rbf-field/refit_profiles.py) reads NumPy's
active float64 exponential kernel before fitting. AVX-512 uses OpenBLAS
SkylakeX and the original weight hashes. AVX2 uses OpenBLAS Haswell and
[seven separately pinned weight hashes](../tools/rbf-field/refit_profiles.json).
An unsupported kernel, a changed archived record or any unexpected weight
digest fails the job. The job never retries a mismatch under another profile.

On the same machine with NumPy 2.3.5 and one BLAS thread, the largest absolute
coefficient difference between these paths was 7.55 × 10⁻¹⁵ for the original
Q61 detector and 1.46 × 10⁻¹² across all seven fits. CI requires exact hashes
and identical cuts, predictions, scores and gate decisions. Q61 and Q62
compare refits separately from their archived audit chains. For readers
with fixed paths in Q64–Q65b, AVX2 stages four design references in a
temporary copy. The original checkout and fingerprinted readers stay
unchanged. To exercise the AVX2 path on an
AVX-512 runner with the research dependencies installed, run
`NPY_DISABLE_CPU_FEATURES=AVX512F bash .github/lean/rbf-later.sh`.

The [Gap D decision](../papers/data/gapD/README.md#real-corpus-acceptance-in-ci)
requires a real gain above +2 and above every one of 20 equally optimized
controls, with one-sided rank probability at most 0.05. A tie fails.
The measurement job installs NumPy, SciPy and Matplotlib together on Python
3.12. The statement classifier checks syntax and structural controls.
The Lean kernel job checks the proofs.

The measurement matrix runs [measurements.sh](../.github/lean/measurements.sh)
on the dispatched revision. The RBF matrix runs
[rbf-field.sh](../.github/lean/rbf-field.sh) against the frozen checkout.
Each variant has its own time limit. A failure in one variant leaves the other
variants running. The matrices preserve the work of `atomicity-stability.yml`,
`gapd-followups.yml`, `gapd-rerun.yml`, `lox-nav.yml` and
`rbf-field-replay.yml`. These five workflows, `lean-occupancy.yml` and
`ontology-field.yml` no longer have separate dispatches.

### Hardware flash lane (`flash` group)

`ci_flash-device-e2e.yml` runs the seventh and final stage. Its single job
has a 180-minute timeout and read-only access to contents and actions.
A flash reclaims the workspace, checks out the repo, runs
`scripts/flash-device-e2e.sh` and uploads any
`/tmp/yubios-flash-e2e-logs/*.log` files for 14 days. Only the flash step
receives `secrets.DOCKER`. A preflight-only dispatch runs checkout and the
no-media probe.

`workflow_dispatch` inputs (9, none internal)

| Input | Type | Required | Default | Options / notes |
|---|---|---|---|---|
| `SIGNKEY` | choice | yes | `test` | `test` \| `production` — test = touch `never`, unattended CI; production = touch `cached`, owner key |
| `board` | choice | yes | `rock5b-rk3588` | `rock5b-rk3588` \| `pinetab2-rk3566` \| `rockpro64-rk3399` \| `x86_64-uefi` — Rockchip boards get U-Boot written at sector 64; `x86_64-uefi` gets a standard UEFI GPT + `BOOTX64.EFI` |
| `amd64_on_rock1` | boolean | yes | `true` | Use rock1 for x86_64 media. Set to `false` for a native X64 runner. |
| `preflight_only` | boolean | yes | `false` | Verify the AMD64 target and cached installer on rock1 without touching removable media. |
| `sd_device` | string | yes | `/dev/mmcblk1` | removable target on the runner host; guarded against `/`, `/boot`, `/mnt/extended`, `mmcblk0`, `nvme0n1` |
| `image` | string | no | `docker.io/0mniteck/yubios:dev` | yubiOS bootc OCI image ref to install |
| `sign_with_u2f_hsm` | boolean | no | `false` | optional flash-time re-signing with the attached U2F/HSM (default uses the CI-signed PK/PK_null/KEK/db.auth, systemd-boot and UKI from the image) |
| `piv_touch_policy` | choice | no | `auto` | `auto` \| `cached` \| `never` \| `always` — U2F/HSM PIV slot 9a touch override; `auto` follows `SIGNKEY` |
| `run_post_install_vm_boot` | boolean | no | `false` | optional post-install VM boot check (first-boot Secure Boot enrollment needs board StMM/OP-TEE or UEFI SetupMode=1) |

| Board | Self-hosted Linux KVM runner | Downloads |
|---|---|---|
| `x86_64-uefi` (alias `amd64-uefi`), default | ARM64 rock1 | Only the selected AMD64 OS |
| `x86_64-uefi`, `amd64_on_rock1=false` | X64 | Only the selected AMD64 OS |
| `rock5b-rk3588`, `pinetab2-rk3566`, `rockpro64-rk3399` | ARM64 | ARM64 OS and firmware for the selected board |

**Provisioning rock1 for x86_64 flashes.** The privileged installer runs
natively from the cached ARM64 digest in [PINNED.md](../PINNED.md).
The probe checks both image identities, runs the target through binfmt
and requires matching `bootc --version` output. Only the AMD64 digest
provides the OS, signed boot files and certificates. An absent or incompatible
helper stops the job before media access.

[Run 109](https://github.com/yubi-OS/yubiOS/actions/runs/52800022498)
already used the pinned installer. On a fresh runner or after cache eviction,
provision that digest once outside flash CI. Confirm the rootful Podman
store at `/var/lib/containers` is on `/mnt/extended`, with sufficient free
space and no active jobs. From the repository root on rock1 run the following
in Bash. The local tag protects the cache from dangling-image cleanup.
An all-images prune, such as the VM jobs' `podman image prune -af` on a
cache miss, can still remove it. Repeat provisioning if the preflight
reports a missing installer. The workflow always uses the digest.

```bash
(
  set -eu
  digest="$(awk -F '`' '/\(rock1 local ARM64 installer\)/ {print $4}' PINNED.md)"
  [[ $digest =~ ^sha256:[0-9a-f]{64}$ ]]
  ref="docker.io/0mniteck/yubios@$digest"
  sudo podman pull --arch arm64 --policy missing "$ref"
  sudo podman tag "$ref" localhost/yubios-rock1-installer:cached
)
```

Run `preflight_only=true` with `board=x86_64-uefi` before a new installation.
When updating bootc, verify a compatible native image, update the pin and
refresh the runner cache separately.

Key invariants:
- Destructive by design (it writes the target block device); dispatch-only, never
  on push/PR/cron. When fired from `ci.yml` (`flash` or `all`) it receives `{}`
  and runs with its defaults (`SIGNKEY=test`, `board=rock5b-rk3588`,
  `/dev/mmcblk1`).
- Not a `Docker_push` workflow; it consumes images, never publishes them.

### Non-workflow YAML

`.github/FUNDING.yml` (26 B, blob `89b039d5`) — GitHub Sponsors configuration,
not an automation. Listed in the census because the tracker covers every `.yml`
in the repo and must be able to say so honestly.

## Architecture Diagrams

```mermaid
flowchart TD
    op["operator / ci-launchpad"] --> ci["ci.yml workflow_dispatch\ngroup: single choice input (15 options)"]
    ci --> g0["none → no dispatch"]
    ci --> s1["docker → 2\n(docker-purge, docker-repos-ensure)"]
    ci --> s2["fetches → 3 fetch workflows"]
    ci --> s3["tests → 5\n(rootless, pq-tls, fedora-pull, two composefs checks)"]
    ci --> s3b["forks → 9 ci_fork_*\n(+ gnome-control-center)"]
    ci --> s4["builds → 6\n(yubiOS-ci, dev, assured, mkosi-installer,\nfirmware-rk, build-test-fixtures)"]
    ci --> s5["vms / vm-tests → 9\n(test-vm, vgpu-vm, sealed-uki-vm, ftpm-tpm0,\nbootc-lifecycle, sysext, bootc-fs,\nuki-local-oci-vm, uki-composefs-matrix)"]
    ci --> s6["misc → 9\n(5 guards, autoinstall-verify, diag_sign-matrix, both Lean workflows)"]
    ci --> s7["flash → ci_flash-device-e2e"]
    ci --> a1["firmware → ci_firmware-rk"]
    ci --> a2["ci-builders → 5 image builders"]
    ci --> a3["audits → 8 guards\n(5 governance + 2 docker + autoinstall)"]
    ci --> a4["research → 2\n(lean-check and lean-run, one full pass each)"]
    ci --> gall["all → 44 independent dispatches"]
```

```mermaid
flowchart LR
    st1["1 docker (2)"] --> st2["2 fetches (3)"]
    st2 --> st3a["3 tests (5)"]
    st2 --> st3b["3 forks (9)"]
    st3a --> st4["4 builds (6)"]
    st3b --> st4
    st4 --> st5["5 vms (9)"]
    st5 --> st6["6 misc (9)"]
    st6 --> st7["7 flash (1)"]
    st7 --> sum["all = 44\n(dispatch order, not enforced dependencies)"]
```

```mermaid
flowchart TD
    subgraph guards["Governance cadence (UTC)"]
        mon9["Mon 09:00\ninput-shape · token-audit · dispatch-reachability"]
        daily6["Daily 06:00\npackage-floor · fork-drift-detect"]
        mon6["Mon 06:00\nbootc-lifecycle · sysext-portable"]
    end
    subgraph fetch["Pin refreshes on Mondays and Thursdays (UTC)"]
        fed["09:00 Fedora"]
        deb["09:15 Debian"]
        rel["09:30 release refs"]
    end
```

```mermaid
flowchart TD
    policy["_policy\nyubiOS.rego (reset + strict)"]
    metadata["_source-metadata"]
    exporter["_image-export"]
    base["_yubios-base\nContainerfile"]
    prod["yubios (production)"]
    dev["yubios-dev (TEST)"]
    assured["yubios-assured\n(Containerfile.assured)"]
    inst["installer"]
    uki["yubios-uki"]
    fw["firmware"]
    pq["pq-tls-verify (cacheonly)"]
    policy --> base
    metadata --> base
    base --> prod
    exporter --> prod
    base --> dev
    exporter --> dev
    policy --> assured
    exporter --> assured
    policy --> inst
    exporter --> inst
    policy --> uki
    exporter --> uki
    policy --> fw
    exporter --> fw
    policy --> diag["composefs-diag (local export)"]
    base --> diag
    base --> rootfs["_composefs-rootfs"] --> diag
    policy --> pq
```

```mermaid
flowchart TD
    disp["ci_flash-device-e2e.yml\nworkflow_dispatch (9 inputs)"]
    board{"board"}
    x64["runs-on: self-hosted Linux X64 KVM\nx86_64-uefi / amd64-uefi\n(no runner registered 2026-12-16)"]
    sealed["hosted x86_64 alternative:\nci_test_sealed-uki-vm.yml amd64 leg\nubuntu-26.04 QEMU q35 + OVMF secboot"]
    x64 -. "no X64 KVM runner" .-> sealed
    arm["runs-on: self-hosted Linux ARM64 KVM (rock1)\nrock5b-rk3588 · pinetab2-rk3566 · rockpro64-rk3399"]
    script["scripts/flash-device-e2e.sh\nFLASH_SIGNKEY · FLASH_BOARD · FLASH_SD_DEVICE\nFLASH_OS_IMAGE · FLASH_SIGN_WITH_U2F_HSM\nFLASH_PIV_TOUCH_POLICY · FLASH_RUN_POST_VM"]
    uefi["UEFI GPT + BOOTX64.EFI\nsigned UKI + bootc"]
    rk["U-Boot at sector 64\nsigned UKI + bootc"]
    vmboot["optional post-install VM boot"]
    logs["artifact flash-device-e2e-logs\n(14 days)"]
    disp --> board
    board -- "x86_64-uefi, native" --> x64 --> script
    board -- "x86_64-uefi, default" --> arm
    board -- "Rockchip ARM64" --> arm --> script
    script --> mode{"preflight_only"}
    mode -- "yes" --> probe["AMD64 probe, no media access"]
    mode -- "no, x86_64" --> uefi
    mode -- "no, ARM64" --> rk
    script --> vmboot
    script --> logs
```

### Diagrams carried from the pre-regeneration map

The diagrams below are carried from the pre-regeneration CI_MAP (2026-07-29
shape, drifted-note 2026-09-18, re-synced 2026-10-06). Group lists in the
dispatch router and the trigger-policy diagram are updated to the 2026-12-30
15-option taxonomy; the firmware, lane, fork-chain, and artifact diagrams are
updated to the 2026-11-24 workflow set; the callback-contract diagram is
historical: PR #145 removed the callback chain, so that diagram describes a
contract that no longer fires.

**Top-level dispatch router (group choice fan-out)**

```mermaid
flowchart TD
    start["ci.yml dispatch step"]
    pick{"group: choice"}
    none_path["none\nno dispatch"]
    docker_path["docker\n[docker-purge, docker-repos-ensure]\n(2 independent dispatches)"]
    fetches_path["fetches\n[dhi, fedora-bootc, released-tag]\n(3 independent dispatches)"]
    tests_path["tests\n[rootless-docker, pq-tls-verify, fedora-pull,\ncomposefs-diag, composefs-matrix]\n(5 independent dispatches)"]
    forks_path["forks\n[9 ci_fork_*]\n(9 independent dispatches)"]
    builds_path["builds\n[yubiOS-ci, ci_dev_image, ci_assured_image,\nci_mkosi-installer, ci_firmware-rk,\nci_build-test-fixtures]\n(6 independent dispatches; 5 get Docker_push)"]
    vms_path["vms | vm-tests\n[test-vm, vgpu-vm, sealed-uki-vm, ftpm-tpm0,\nbootc-lifecycle, sysext-portable, bootc-filesystem,\nuki-local-oci-vm, uki-composefs-matrix]\n(9 independent dispatches)"]
    misc_path["misc\n[5 governance checks, autoinstall-verify,\ndiag_sign-matrix, lean-check, lean-run]\n(9 independent dispatches)"]
    flash_path["flash\n[ci_flash-device-e2e]\n(1 independent dispatch)"]
    firmware_path["firmware\n[ci_firmware-rk]\n(1 independent dispatch)"]
    ci_builders_path["ci-builders\n[yubiOS-ci, ci_dev_image, ci_assured_image,\nci_mkosi-installer, ci_build-test-fixtures]\n(5 independent dispatches)"]
    audits_path["audits\n[token-audit, input-shape, dispatch-reachability,\nfork-drift-detect, package-floor, docker-purge,\ndocker-repos-ensure, autoinstall-verify]\n(8 independent dispatches)"]
    research_path["research\n[lean-check, lean-run]\n(2 independent dispatches)"]
    all_path["all\nstages 1-7 concatenated\n(44 independent dispatches)"]
    done["exit"]

    start --> pick
    pick -- "none" --> none_path --> done
    pick -- "docker" --> docker_path --> done
    pick -- "fetches" --> fetches_path --> done
    pick -- "tests" --> tests_path --> done
    pick -- "forks" --> forks_path --> done
    pick -- "builds" --> builds_path --> done
    pick -- "vms / vm-tests" --> vms_path --> done
    pick -- "misc" --> misc_path --> done
    pick -- "flash" --> flash_path --> done
    pick -- "firmware" --> firmware_path --> done
    pick -- "ci-builders" --> ci_builders_path --> done
    pick -- "audits" --> audits_path --> done
    pick -- "research" --> research_path --> done
    pick -- "all" --> all_path --> done
```

**Canonical Docker Bake graph**

```mermaid
flowchart TD
    policy["_policy\nyubiOS.rego\nreset + strict"]
    metadata["_source-metadata\nsource + revision labels"]
    exporter["_image-export\nDocker or registry"]
    base["_yubios-base\nContainerfile"]
    prod["yubios"]
    prod_smoke["yubios-smoke\ncacheonly"]
    dev["yubios-dev"]
    dev_smoke["yubios-dev-smoke\ncacheonly"]
    assured["yubios-assured\n(group yubios-assured-ci)"]
    artifacts["firmware\ninstaller\nyubios-uki"]
    pq["pq-tls-verify\nno-cache + cacheonly"]

    policy --> base
    metadata --> base
    base --> prod
    exporter --> prod
    base -. "target context" .-> prod_smoke
    policy --> prod_smoke
    base -. "target context" .-> dev
    policy --> dev
    metadata --> dev
    exporter --> dev
    dev -. "target context" .-> dev_smoke
    policy --> dev_smoke
    policy --> assured
    metadata --> assured
    exporter --> assured
    policy --> artifacts
    metadata --> artifacts
    exporter --> artifacts
    policy --> pq
```

**ARM64/RK firmware integration**

```mermaid
flowchart TD
    wf["ci_firmware-rk.yml\ninputs: reason, Docker_push, burn_otp_fuses,\nearly_debug_console, ceremony inputs\n(incl. the fuse-arm build input)"]
    refs["Pinned env refs\nTF-A\nOP-TEE OS\noptee_ftpm\nU-Boot\nEDK2\nEDK2 platforms\nms-tpm-20-ref\nmbedTLS"]
    stmm["DHI job: stmm\narm64 primary + arm64-repro rebuild\n(ubuntu-26.04-arm)\ndeterministic EDK2 stack cookies\nbuild StandaloneMM RPMB"]
    stmm_out["artifacts\nBL32_AP_MM-arm64\nBL32_AP_MM-arm64-repro"]
    optee["DHI job: optee_fip\nprimary + repro arm64 × 4 boards\nU-Boot + OP-TEE/fTPM + TF-A\nQEMU, RK3399, RK3566, RK3588"]
    optee_out["board artifacts\nfip-flash-board-suffix\nBL32 + OP-TEE + U-Boot + TF-A"]
    proof["job: firmware-reproducibility\nmatrix: qemu-arm64, rockpro64-rk3399,\npinetab2-rk3566, rock5b-rk3588\ncompare intended unsigned bytes\nrecord QEMU signing boundary\nrecord RK3588 TPL boundary"]
    evidence["30-day JSON evidence\none ARM64 report per board"]
    qemu["DHI job: qemu\nuser-scoped hardened builder\ndownload fip-flash\nassemble flash.bin if needed\nboot qemu-system-aarch64"]
    asserts["QEMU asserts\nfTPM Early TA loads\nTPM self-test marker\nno known failure signatures\nStMM SP loaded"]
    publish["job: firmware-publish in DHI container\ncheckout + user-scoped hardened builder\nmatrix: qemu-arm64, rock5b-rk3588,\nrockpro64-rk3399, pinetab2-rk3566\nif workflow_dispatch + Docker_push=true\nrk_tpl_gate on RK3588"]
    fw_payload["/firmware payload\nboard MANIFEST.txt\nfip.bin flash.bin bl1.bin\nBL32_AP_MM.fd u-boot.bin tee bins"]
    bake["Bake target: firmware\nstrict yubiOS.rego policy\nregistry exporter"]
    fw_registry["Docker Hub outputs\nfirmware[-sha] for QEMU compatibility\nfirmware-qemu-arm64[-sha]\nfirmware-rock5b-rk3588[-sha]\nfirmware-rockpro64-rk3399[-sha]\nfirmware-pinetab2-rk3566[-sha]"]
    cb["legacy ci-callback job\n(only if ci_callback=true)"]

    wf --> refs
    refs --> stmm --> stmm_out --> optee --> optee_out --> proof --> evidence
    proof --> qemu --> asserts --> publish --> fw_payload --> bake --> fw_registry
    stmm --> cb
    optee --> cb
    proof --> cb
    qemu --> cb
    publish --> cb
```

**TEST / production / dev / assured / installer / final VM / flash lanes**

```mermaid
flowchart TD
    prod_wf["yubiOS-ci.yml\nnative amd64 + arm64"]
    prod_bake["Bake: yubios-ci / yubios\nbuild + smoke"]
    prod_out["per-arch sha-arch\nimagetools -> sha + latest"]
    dev_wf["ci_dev_image.yml\nTEST-only swu2f/passless"]
    dev_bake["Bake: yubios-dev-ci / yubios-dev\nproduction target context + smoke"]
    dev_out["per-arch dev-sha-arch\nimagetools -> dev-sha + dev"]
    assured_wf["ci_assured_image.yml\nvTPM + StrongBox Pair Quorum"]
    assured_bake["Bake: yubios-assured-ci / yubios-assured"]
    assured_out["imagetools -> assured-sha + assured\n(non-assured tag guard)"]
    vm["ci_test-vm.yml\nfinal sudo Podman + bcvk VM e2e\nARM64 DirectBoot credential"]
    vm_out["VM boot + mandatory CTAP2 hmac-secret\nLUKS2, homed, pam-u2f, ed25519-sk"]
    ukivm["ci_test-uki-local-oci-vm.yml\nADR-034 UKI re-sign + local composefs OCI"]
    installer["ci_mkosi-installer.yml DHI build job\namd64 + primary/rebuild arm64\nmkosi + SoftHSM PKCS#11 signing"]
    installer_proof["installer-reproducibility\ncompare canonical root tree + initrd + manifest\nrecord signed/Btrfs envelopes"]
    installer_evidence["30-day ARM64 JSON evidence"]
    installer_payload["prepared installer payload\nworkflow artifact handoff"]
    installer_bake["DHI publish job\nuser-scoped hardened builder\nBake: installer + yubios-uki + registry exporter"]
    installer_out["installer\ninstaller-sha\nuki-sha-arch"]
    flash["ci_flash-device-e2e.yml\nSD/USB/UEFI media provisioning"]
    rootless["ci_test_rootless-docker.yml\nrootless daemon + hardened builder"]
    bootc["ci_test_bootc-filesystem.yml\nstrict composefs + unsealed BLS"]
    pq["ci_test_pq_tls_verify.yml"]
    pq_bake["Bake: pq-tls-verify\nno-cache + cacheonly"]
    pq_out["non-blocking PQ TLS result"]
    matrix["ci_test_uki-composefs-matrix.yml\n10-path reproducibility matrix"]

    prod_wf --> prod_bake --> prod_out
    assured_wf --> assured_bake --> assured_out
    dev_wf --> dev_bake --> dev_out --> installer --> installer_proof --> installer_evidence
    installer_proof --> installer_payload --> installer_bake --> installer_out --> vm --> vm_out
    dev_out --> ukivm
    dev_out --> flash
    rootless --> bootc --> pq --> pq_bake --> pq_out
    matrix --> pq_out
```

**Optional fork component CI chain**

```mermaid
flowchart TD
    start["ci.yml forks stage after fork release-ref refresh"]
    mkosi["ci_fork_mkosi.yml"]
    bcvk["ci_fork_bcvk.yml"]
    tfa["ci_fork_arm-trusted-firmware.yml"]
    optee["ci_fork_optee-os.yml"]
    ms["ci_fork_ms-tpm-20-ref.yml"]
    ftpm["ci_fork_optee-ftpm.yml"]
    uboot["ci_fork_u-boot.yml"]
    edk2["ci_fork_edk2.yml"]
    gcc["ci_fork_gnome-control-center.yml\nFedora 45 RPMs + System Trust panel"]
    builds["builds stage\n(ci_firmware-rk.yml stitches firmware)"]

    start --> mkosi --> bcvk --> tfa --> optee --> ms --> ftpm --> uboot --> edk2 --> gcc --> builds
```

**Trigger policy (post-PR-#145)**

```mermaid
flowchart TD
    manual["operator dispatches ci.yml"]
    pick{"group: choice\nnone / docker / fetches / tests / forks / builds\nvms / misc / flash / firmware / ci-builders\nvm-tests / audits / research / all"}
    dispatch["ci.yml fires one workflow_dispatch per workflow\nin the chosen group, then exits\n(no chain, no callback)"]
    sibling["44 sibling workflows\nworkflow_dispatch target\n(no callback to ci.yml)"]
    none_path["none: no-op, dispatch acknowledged"]

    manual --> pick
    pick -- "none" --> none_path
    pick -- "any group" --> dispatch --> sibling
```

**Artifact and registry output map**

```mermaid
flowchart TD
    source["Source files\nprepared firmware/installer payloads"]
    pins["PINNED.md digests and action SHAs"]
    policy["yubiOS.rego\nstrict inherited target.policy"]
    bake["yubiOS-bake.hcl\ntargets, tags, platforms, labels, outputs"]
    prod["Production OCI\nsha-arch -> sha + latest"]
    dev["TEST-only OCI\ndev-sha-arch -> dev-sha + dev"]
    assured["Assured cloud node OCI\nassured-sha + assured"]
    firmware["Firmware OCI\nfirmware[-sha]\nfirmware-board[-sha]"]
    installer["Installer OCI\ninstaller[-sha]"]
    uki["UKI OCI\nuki-sha-arch"]
    pq["PQ TLS verification\ncacheonly result"]
    vm["Host/Podman/KVM evidence"]
    install["Disposable-disk bootc evidence\nexternal mounts + no root="]
    rootless["Rootless Docker evidence\ndaemon + hardened builder"]
    media["Physical SD/USB/UEFI media\nflash-device-e2e-logs artifact"]
    rpms["gnome-control-center RPMs\n(opt-in GitHub Release)"]
    hub["Docker Hub repo state\ndocker-repos-ensure / docker-purge reports"]
    ci_logs["CI outputs\nartifacts, step summaries,\nexplicit skips, legacy callback states"]

    source --> bake
    pins --> bake
    policy --> bake
    bake --> prod
    bake --> dev
    bake --> assured
    bake --> firmware
    bake --> installer
    bake --> uki
    bake --> pq
    source --> vm
    prod --> ci_logs
    dev --> ci_logs
    assured --> ci_logs
    firmware --> ci_logs
    installer --> ci_logs
    uki --> ci_logs
    pq --> ci_logs
    vm --> ci_logs
    install --> ci_logs
    rootless --> ci_logs
    dev --> media --> ci_logs
    rpms --> ci_logs
    hub --> ci_logs
```

**Callback contract (historical, pre-PR-#145)**

```mermaid
sequenceDiagram
    participant C as ci.yml
    participant W as child workflow
    participant J as jobs in child workflow

    C->>W: workflow_dispatch(ref, inputs, ci_callback=true)
    W->>J: run declared jobs and matrices
    J-->>W: needs JSON with job results
    W->>W: reduce needs to success or failure
    W->>C: workflow_dispatch(state, completed_conclusion, original inputs)
    C->>C: stop on non-success, else dispatch next workflow
```

## Canonical Docker Bake Graph

`yubiOS-bake.hcl` owns every Docker build in the non-fork chain. Four hidden
targets provide the shared contract: `_policy` (exactly one `yubiOS.rego` with
`reset=true, strict=true`), `_source-metadata` (source/revision OCI labels),
`_image-export` (Docker output with provenance and manifest-list mode disabled
when `PUSH=false`; registry output with both retained when `PUSH=true`), and
`_yubios-base` (the pinned production Containerfile build). The design
rationale lives in [the Bake consolidation note](../refs/docker-bake-consolidation-2026-07-17.md).
The following targets are invoked from the workflow files.

| Workflow | CI target/group | Explicit publication target |
|---|---|---|
| `yubiOS-ci.yml` | `yubios-ci` (`yubios` + `yubios-smoke`) | `yubios` |
| `ci_dev_image.yml` | `yubios-dev-ci` (`yubios-dev` + `yubios-dev-smoke`) | `yubios-dev` |
| `ci_assured_image.yml` | `yubios-assured-ci` | `yubios-assured` |
| `ci_firmware-rk.yml` | none unless publication requested | `firmware` |
| `ci_mkosi-installer.yml` | DHI-contained mkosi validation + ARM64 comparison | `installer`, `yubios-uki` |
| `ci_test_pq_tls_verify.yml` | `pq-tls-verify` | none (cacheonly) |
| `composefs-diag.yml` | `composefs-diag` (production and rootfs contexts) | none (local export) |

Publication shape: prod/dev/assured publish per-arch tags through Bake then
assemble the multi-arch index with `imagetools`; firmware/installer/UKI publish
directly with the registry exporter from privileged DHI container jobs on
user-scoped `hardened` builders.

## Full .yml Inventory

The 2026-12-30 inventory covers 46 `.yml` files, including 45 workflows and
one funding configuration. External inputs exclude `ci_*` inputs. The
117 declared jobs are counted before matrix expansion. Blob IDs and file
sizes describe this snapshot and can change during a pin refresh.

| File | Workflow name | Kind | Triggers | ext inputs | jobs | blob |
|---|---|---|---|---|---|---|
| `.github/workflows/autoinstall-verify.yml` | autoinstall-verify | workflow | workflow_dispatch | 4 | 1 | `436aa6cb` |
| `.github/workflows/ci.yml` | CI | workflow | workflow_dispatch | 4 | 1 | `3bdcb169` |
| `.github/workflows/ci_assured_image.yml` | yubiOS assured cloud node image (vTPM + StrongBox Pair Quorum) | workflow | workflow_dispatch | 1 | 5 | `d5c8fe6f` |
| `.github/workflows/ci_build-test-fixtures.yml` | ci_build-test-fixtures | workflow | workflow_dispatch | 2 | 1 | `c1276866` |
| `.github/workflows/ci_dev_image.yml` | yubiOS dev/test image (swu2f, ADR-026) | workflow | workflow_dispatch | 2 | 4 | `4e64c06f` |
| `.github/workflows/ci_dispatch-reachability.yml` | ci_dispatch-reachability | workflow | workflow_dispatch + schedule | 1 | 1 | `8018235b` |
| `.github/workflows/ci_docker-purge.yml` | docker-purge | workflow | workflow_dispatch | 3 | 1 | `fbccedce` |
| `.github/workflows/ci_docker-repos-ensure.yml` | docker-repos-ensure | workflow | workflow_dispatch | 1 | 1 | `74b522a0` |
| `.github/workflows/ci_firmware-rk.yml` | yubiOS RK firmware | workflow | workflow_dispatch | 10 | 6 | `ebe67816` |
| `.github/workflows/ci_flash-device-e2e.yml` | yubiOS Direct-to-SD Flash & Boot Verification | workflow | workflow_dispatch | 9 | 1 | `e202d673` |
| `.github/workflows/ci_fork-drift-detect.yml` | ci_fork-drift-detect | workflow | workflow_dispatch + schedule | 2 | 1 | `e038668e` |
| `.github/workflows/ci_fork_arm-trusted-firmware.yml` | ci_fork_arm-trusted-firmware | workflow | workflow_dispatch | 1 | 2 | `8ee9fb81` |
| `.github/workflows/ci_fork_bcvk.yml` | ci_fork_bcvk | workflow | workflow_dispatch | 1 | 3 | `1fe68a34` |
| `.github/workflows/ci_fork_edk2.yml` | ci_fork_edk2 | workflow | workflow_dispatch | 1 | 2 | `cb087e85` |
| `.github/workflows/ci_fork_gnome-control-center.yml` | ci_fork_gnome-control-center | workflow | workflow_dispatch | 3 | 3 | `1a598cfd` |
| `.github/workflows/ci_fork_mkosi.yml` | ci_fork_mkosi | workflow | workflow_dispatch | 1 | 4 | `ac575dd2` |
| `.github/workflows/ci_fork_ms-tpm-20-ref.yml` | ci_fork_ms-tpm-20-ref | workflow | workflow_dispatch | 1 | 2 | `8e375da7` |
| `.github/workflows/ci_fork_optee-ftpm.yml` | ci_fork_optee_ftpm | workflow | workflow_dispatch | 1 | 2 | `53cbf68f` |
| `.github/workflows/ci_fork_optee-os.yml` | ci_fork_optee_os | workflow | workflow_dispatch | 1 | 2 | `a778b593` |
| `.github/workflows/ci_fork_u-boot.yml` | ci_fork_u-boot | workflow | workflow_dispatch | 1 | 2 | `9501e2eb` |
| `.github/workflows/ci_input-shape.yml` | ci_input-shape | workflow | workflow_dispatch + schedule | 1 | 1 | `70324f68` |
| `.github/workflows/ci_mkosi-installer.yml` | yubiOS mkosi-installer | workflow | workflow_dispatch | 4 | 9 | `93690a35` |
| `.github/workflows/ci_package-floor.yml` | ci_package-floor | workflow | workflow_dispatch + schedule | 1 | 1 | `d62d3dbb` |
| `.github/workflows/ci_test-bootc-lifecycle.yml` | ci_test-bootc-lifecycle | workflow | workflow_dispatch + schedule | 4 | 2 | `3b15c075` |
| `.github/workflows/ci_test-fedora-bootc-arm64-pull.yml` | yubiOS fedora-bootc arm64 pull integrity (OMN-139) | workflow | workflow_dispatch | 1 | 1 | `75235181` |
| `.github/workflows/ci_test-ftpm-tpm0.yml` | yubiOS fTPM /dev/tpm0 guest verify (OMN-96) | workflow | workflow_dispatch | 3 | 1 | `6c47cd49` |
| `.github/workflows/ci_test-sysext-portable.yml` | ci_test-sysext-portable | workflow | workflow_dispatch + schedule | 5 | 2 | `31cc37c4` |
| `.github/workflows/ci_test-uki-local-oci-vm.yml` | yubiOS UKI Re-Sign & Local Composefs OCI VM e2e (ADR-034, swu2f) | workflow | workflow_dispatch | 3 | 3 | `5b562f9d` |
| `.github/workflows/ci_test-vgpu-vm.yml` | yubiOS vGPU VM e2e (tests/vm) | workflow | workflow_dispatch | 6 | 3 | `8b9f928d` |
| `.github/workflows/ci_test-vm.yml` | yubiOS VM e2e (tests/vm) | workflow | workflow_dispatch | 6 | 3 | `69c03dce` |
| `.github/workflows/ci_test_bootc-filesystem.yml` | TEST - bootc to-filesystem install e2e | workflow | workflow_dispatch | 1 | 2 | `172d926d` |
| `.github/workflows/ci_test_pq_tls_verify.yml` | TEST - PQ hybrid TLS verification (ADR-025) | workflow | workflow_dispatch | 0 | 2 | `41ee698f` |
| `.github/workflows/ci_test_rootless-docker.yml` | TEST - Rootless Docker bootstrap validation | workflow | workflow_dispatch | 0 | 2 | `e4863ed5` |
| `.github/workflows/ci_test_sealed-uki-vm.yml` | TEST - sealed UKI Secure Boot VM e2e | workflow | workflow_dispatch + workflow_call | 1 | 3 | `5889a338` |
| `.github/workflows/ci_test_uki-composefs-matrix.yml` | TEST - UKI & Sealed Composefs Reproducibility Matrix (10 Paths) | workflow | workflow_dispatch | 1 | 1 | `dc2861e2` |
| `.github/workflows/ci_token-audit.yml` | ci_token-audit | workflow | workflow_dispatch + schedule | 1 | 1 | `321dbf98` |
| `.github/workflows/composefs-diag.yml` | composefs-diag | workflow | workflow_dispatch | 0 | 1 | `0d0c6fa1` |
| `.github/workflows/composefs-matrix.yml` | TEST - composefs digest matrix | workflow | workflow_dispatch | 4 | 1 | `40ce46fb` |
| `.github/workflows/diag_sign-matrix.yml` | DIAG - UKI signing matrix (10 variants) | workflow | workflow_dispatch | 0 | 1 | `7109c30a` |
| `.github/workflows/fetch-dhi-manifest.yml` | fetch-dhi-manifest | workflow | workflow_dispatch + schedule | 1 | 2 | `f049c7bf` |
| `.github/workflows/fetch-fedora-bootc-manifest.yml` | fetch-fedora-bootc-manifest | workflow | workflow_dispatch + schedule | 1 | 2 | `7f5a90f3` |
| `.github/workflows/fetch-released-tag-ref.yml` | fetch-released-tag-ref | workflow | workflow_dispatch + schedule | 1 | 2 | `d40690f5` |
| `.github/workflows/lean-check.yml` | lean-check | workflow | workflow_dispatch | 1 | 9 | `55e49873` |
| `.github/workflows/lean-run.yml` | lean-run | workflow | workflow_dispatch | 1 | 9 | `a8201f2d` |
| `.github/workflows/yubiOS-ci.yml` | yubiOS CI | workflow | workflow_dispatch | 2 | 8 | `9ad97411` |
| `.github/FUNDING.yml` | (n/a) | non-workflow | non-workflow YAML | 0 | 0 | `89b039d5` |

Per-file job trees include step counts and declared timeouts.

#### `.github/workflows/autoinstall-verify.yml` — autoinstall-verify

Triggers: workflow_dispatch. Jobs (1): `validate` (1 step). Runner(s): ubuntu-26.04. Blob `436aa6cb`, 4,885 B.

#### `.github/workflows/ci.yml` — CI

Triggers: workflow_dispatch. Jobs (1): `dispatch` (1 step). Runner(s): ubuntu-26.04. Blob `3bdcb169`, 7,094 B.

#### `.github/workflows/ci_assured_image.yml` — yubiOS assured cloud node image (vTPM + StrongBox Pair Quorum)

Triggers: workflow_dispatch. Jobs (5): `attestation-tests` (2 steps, 5 min), `build` (10 steps), `merge-manifest` (9 steps), `verify-attest` (4 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04, ${{ matrix.runner }}. Blob `d5c8fe6f`, 29,833 B.

#### `.github/workflows/ci_build-test-fixtures.yml` — ci_build-test-fixtures

Triggers: workflow_dispatch. Jobs (1): `build-fixtures` (3 steps, 15 min). Runner(s): ubuntu-26.04. Blob `c1276866`, 1,840 B.

#### `.github/workflows/ci_dev_image.yml` — yubiOS dev/test image (swu2f, ADR-026)

Triggers: workflow_dispatch. Jobs (4): `build` (10 steps), `merge-manifest` (9 steps), `verify-attest` (4 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `4e64c06f`, 30,342 B.

#### `.github/workflows/ci_dispatch-reachability.yml` — ci_dispatch-reachability

Triggers: workflow_dispatch · schedule. Jobs (1): `assert` (5 steps, 5 min). Runner(s): ubuntu-26.04. Blob `8018235b`, 1,475 B.

#### `.github/workflows/ci_docker-purge.yml` — docker-purge

Triggers: workflow_dispatch. Jobs (1): `purge` (1 step). Runner(s): ubuntu-26.04. Blob `fbccedce`, 6,292 B.

#### `.github/workflows/ci_docker-repos-ensure.yml` — docker-repos-ensure

Triggers: workflow_dispatch. Jobs (1): `ensure` (2 steps). Runner(s): ubuntu-26.04. Blob `74b522a0`, 4,266 B.

#### `.github/workflows/ci_firmware-rk.yml` — yubiOS RK firmware

Triggers: workflow_dispatch. Jobs (6): `stmm` (11 steps), `optee_fip` (25 steps), `firmware-reproducibility` (10 steps), `qemu` (10 steps), `firmware-publish` (11 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `ebe67816`, 106,733 B.

#### `.github/workflows/ci_flash-device-e2e.yml` — yubiOS Direct-to-SD Flash & Boot Verification

Triggers: workflow_dispatch. Jobs (1): `flash-device-e2e` (5 steps, 180 min). Runner(s): ${{ (inputs.board == 'x86_64-uefi' || inputs.board == 'amd64-uefi') && !inputs.amd64_on_rock1 && fromJSON('["self-hosted", "Linux", "X64", "KVM"]') || fromJSON('["self-hosted", "Linux", "ARM64", "KVM"]') }}. Blob `e202d673`, 4,732 B.

#### `.github/workflows/ci_fork-drift-detect.yml` — ci_fork-drift-detect

Triggers: workflow_dispatch · schedule. Jobs (1): `detect` (6 steps, 10 min). Runner(s): ubuntu-26.04. Blob `e038668e`, 2,262 B.

#### `.github/workflows/ci_fork_arm-trusted-firmware.yml` — ci_fork_arm-trusted-firmware

Triggers: workflow_dispatch. Jobs (2): `build-tfa` (8 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `8ee9fb81`, 10,997 B.

#### `.github/workflows/ci_fork_bcvk.yml` — ci_fork_bcvk

Triggers: workflow_dispatch. Jobs (3): `unit-tests` (5 steps), `clippy` (3 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `1fe68a34`, 7,892 B.

#### `.github/workflows/ci_fork_edk2.yml` — ci_fork_edk2

Triggers: workflow_dispatch. Jobs (2): `build-standalonemm` (6 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `cb087e85`, 8,052 B.

#### `.github/workflows/ci_fork_gnome-control-center.yml` — ci_fork_gnome-control-center

Triggers: workflow_dispatch. Jobs (3): `build-rpm` (4 steps, 45 min), `publish-release` (5 steps, 15 min), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `1a598cfd`, 12,134 B.

#### `.github/workflows/ci_fork_mkosi.yml` — ci_fork_mkosi

Triggers: workflow_dispatch. Jobs (4): `validate-profile` (4 steps), `shellcheck` (3 steps), `ruff` (4 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04. Blob `ac575dd2`, 6,827 B.

#### `.github/workflows/ci_fork_ms-tpm-20-ref.yml` — ci_fork_ms-tpm-20-ref

Triggers: workflow_dispatch. Jobs (2): `build-ms-tpm-20-ref` (6 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `8e375da7`, 9,960 B.

#### `.github/workflows/ci_fork_optee-ftpm.yml` — ci_fork_optee_ftpm

Triggers: workflow_dispatch. Jobs (2): `build-ftpm-ta` (6 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `53cbf68f`, 9,936 B.

#### `.github/workflows/ci_fork_optee-os.yml` — ci_fork_optee_os

Triggers: workflow_dispatch. Jobs (2): `build-optee` (4 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `a778b593`, 7,941 B.

#### `.github/workflows/ci_fork_u-boot.yml` — ci_fork_u-boot

Triggers: workflow_dispatch. Jobs (2): `build-uboot` (7 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `9501e2eb`, 9,813 B.

#### `.github/workflows/ci_input-shape.yml` — ci_input-shape

Triggers: workflow_dispatch · schedule. Jobs (1): `validate` (5 steps, 5 min). Runner(s): ubuntu-26.04. Blob `70324f68`, 1,395 B.

#### `.github/workflows/ci_mkosi-installer.yml` — yubiOS mkosi-installer

Triggers: workflow_dispatch. Jobs (9): `build` (14 steps), `installer-reproducibility` (8 steps), `installer-publish` (10 steps), `merge-manifest` (8 steps), `verify-attest` (4 steps), `board-matrix` (1 step), `board-images` (8 steps, 150 min), `release-assets` (6 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `93690a35`, 63,336 B.

#### `.github/workflows/ci_package-floor.yml` — ci_package-floor

Triggers: workflow_dispatch · schedule. Jobs (1): `verify-floor` (4 steps, 15 min). Runner(s): ubuntu-26.04. Blob `d62d3dbb`, 1,234 B.

#### `.github/workflows/ci_test-bootc-lifecycle.yml` — ci_test-bootc-lifecycle

Triggers: workflow_dispatch · schedule. Jobs (2): `test-upgrade` (5 steps, 45 min), `test-homed-migrate` (5 steps, 30 min). Runner(s): ${{ inputs.run_vm_legs == true && fromJSON('["self-hosted","Linux","ARM64","KVM"]') || 'ubuntu-26.04' }}. Blob `3b15c075`, 8,345 B.

#### `.github/workflows/ci_test-fedora-bootc-arm64-pull.yml` — yubiOS fedora-bootc arm64 pull integrity (OMN-139)

Triggers: workflow_dispatch. Jobs (1): `pull-arm64-integrity` (4 steps, 15 min). Runner(s): ubuntu-26.04. Blob `75235181`, 6,861 B.

#### `.github/workflows/ci_test-ftpm-tpm0.yml` — yubiOS fTPM /dev/tpm0 guest verify (OMN-96)

Triggers: workflow_dispatch. Jobs (1): `ftpm-tpm0-verify` (8 steps, 10 min). Runner(s): ${{ matrix.runner }}. Blob `6c47cd49`, 8,869 B.

#### `.github/workflows/ci_test-sysext-portable.yml` — ci_test-sysext-portable

Triggers: workflow_dispatch · schedule. Jobs (2): `test-sysext` (5 steps, 30 min), `test-portable` (5 steps, 30 min). Runner(s): ${{ inputs.run_vm_legs == true && fromJSON('["self-hosted","Linux","ARM64","KVM"]') || 'ubuntu-26.04' }}. Blob `31cc37c4`, 8,567 B.

#### `.github/workflows/ci_test-uki-local-oci-vm.yml` — yubiOS UKI Re-Sign & Local Composefs OCI VM e2e (ADR-034, swu2f)

Triggers: workflow_dispatch. Jobs (3): `lint-and-unit` (2 steps), `vm-uki-local-oci-e2e` (12 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04, ${{ matrix.runner }}. Blob `5b562f9d`, 18,395 B.

#### `.github/workflows/ci_test-vgpu-vm.yml` — yubiOS vGPU VM e2e (tests/vm)

Triggers: workflow_dispatch. Jobs (3): `lint-vm-scripts` (3 steps), `vgpu-vm-e2e` (32 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04, ${{ matrix.runner }}. Blob `8b9f928d`, 77,650 B.

#### `.github/workflows/ci_test-vm.yml` — yubiOS VM e2e (tests/vm)

Triggers: workflow_dispatch. Jobs (3): `lint-vm-scripts` (3 steps), `vm-e2e` (24 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04, ${{ matrix.runner }}. Blob `69c03dce`, 60,108 B.

#### `.github/workflows/ci_test_bootc-filesystem.yml` — TEST - bootc to-filesystem install e2e

Triggers: workflow_dispatch. Jobs (2): `install-to-filesystem` (9 steps, 60 min), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `172d926d`, 19,198 B.

#### `.github/workflows/ci_test_pq_tls_verify.yml` — TEST - PQ hybrid TLS verification (ADR-025)

Triggers: workflow_dispatch. Jobs (2): `pq-tls-verify` (5 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04. Blob `41ee698f`, 10,951 B.

#### `.github/workflows/ci_test_rootless-docker.yml` — TEST - Rootless Docker bootstrap validation

Triggers: workflow_dispatch. Jobs (2): `rootless-docker` (4 steps), `ci-callback` (1 step). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `e4863ed5`, 17,159 B.

#### `.github/workflows/ci_test_sealed-uki-vm.yml` — TEST - sealed UKI Secure Boot VM e2e

Triggers: workflow_dispatch · workflow_call. Jobs (3): `build-and-verify-uki` (9 steps, 30 min), `boot-secure-vm` (4 steps, 60 min), `negative-tamper-tests` (5 steps, 60 min). Runner(s): ${{ matrix.runner }}, ubuntu-26.04. Blob `5889a338`, 54,394 B.

#### `.github/workflows/ci_test_uki-composefs-matrix.yml` — TEST - UKI & Sealed Composefs Reproducibility Matrix (10 Paths)

Triggers: workflow_dispatch. Jobs (1): `uki-composefs-matrix` (3 steps, 25 min). Runner(s): ubuntu-26.04-arm. Blob `dc2861e2`, 20,828 B.

#### `.github/workflows/ci_token-audit.yml` — ci_token-audit

Triggers: workflow_dispatch · schedule. Jobs (1): `audit` (5 steps, 5 min). Runner(s): ubuntu-26.04. Blob `321dbf98`, 1,486 B.

#### `.github/workflows/composefs-diag.yml` — composefs-diag

Triggers: workflow_dispatch. Jobs (1): `diag` (6 steps, 240 min). Runner(s): ubuntu-26.04-arm. Blob `0d0c6fa1`, 2,847 B.

#### `.github/workflows/composefs-matrix.yml` — TEST - composefs digest matrix

Triggers: workflow_dispatch. Jobs (1): `matrix` (4 steps, 90 min). Runner(s): ubuntu-26.04-arm. Blob `40ce46fb`, 1,926 B.

#### `.github/workflows/diag_sign-matrix.yml` — DIAG - UKI signing matrix (10 variants)

Triggers: workflow_dispatch. Jobs (1): `sign-variant` (4 steps, 15 min). Runner(s): ubuntu-26.04. Blob `7109c30a`, 6,959 B.

#### `.github/workflows/fetch-dhi-manifest.yml` — fetch-dhi-manifest

Triggers: workflow_dispatch · schedule. Jobs (2): `fetch` (2 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04. Blob `f049c7bf`, 10,259 B.

#### `.github/workflows/fetch-fedora-bootc-manifest.yml` — fetch-fedora-bootc-manifest

Triggers: workflow_dispatch · schedule. Jobs (2): `fetch` (6 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04. Blob `7f5a90f3`, 25,312 B.

#### `.github/workflows/fetch-released-tag-ref.yml` — fetch-released-tag-ref

Triggers: workflow_dispatch · schedule. Jobs (2): `fetch-release-refs` (2 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04. Blob `d40690f5`, 15,762 B.

#### `.github/workflows/lean-check.yml` — lean-check

Triggers: workflow_dispatch. Jobs (9): `check` (31 steps, 70 min), `verify-measurements` (13 steps, 90 min), `verify-tools` (29 steps, 45 min), `run-real-corpus` (21 steps, 60 min), `run-real-statements` (3 steps, 10 min), `research-measurements` (4 steps, 6 variants, 40–60 min), `rbf-field` (8 steps, 14 variants, 10–30 min), `rbf-research` (6 steps, 20 min), `ssm-replay` (5 steps, 60 min). Runner(s): ubuntu-26.04. Blob `55e49873`, 49,539 B.

#### `.github/workflows/lean-run.yml` — lean-run

Triggers: workflow_dispatch. Jobs (9): `check` (31 steps, 70 min), `verify-measurements` (13 steps, 90 min), `verify-tools` (29 steps, 45 min), `run-real-corpus` (21 steps, 60 min), `run-real-statements` (3 steps, 10 min), `research-measurements` (4 steps, 6 variants, 40–60 min), `rbf-field` (8 steps, 14 variants, 10–30 min), `rbf-research` (6 steps, 20 min), `ssm-replay` (5 steps, 60 min). Runner(s): ubuntu-26.04. Blob `a8201f2d`, 49,540 B.

#### `.github/workflows/yubiOS-ci.yml` — yubiOS CI

Triggers: workflow_dispatch. Jobs (8): `shellcheck` (2 steps), `hadolint` (2 steps), `unit-tests` (6 steps), `mkosi` (3 steps), `build` (10 steps), `merge-manifest` (8 steps), `verify-attest` (4 steps), `ci-callback` (1 step). Runner(s): ubuntu-26.04, ${{ matrix.runner }}. Blob `9ad97411`, 32,684 B.

#### `.github/FUNDING.yml`

Triggers: non-workflow YAML. Jobs (0): (no jobs — declarative only). Runner(s): —. Blob `89b039d5`, 26 B.

## Documented vs Code (ci-launchpad cross-check)

The following comparison records the 2026-11-24 ci-launchpad snapshot at
`8157d4e6`. Its group counts are historical. Use the current `ci.yml`
for membership of `tests`, `misc`, `research` and `all`.

**1. Group + push parity (`src/handler.ts`).**

| ci.yml construct | ci-launchpad source | Parity |
|---|---|---|
| 15 `group` options | `ORCH_GROUPS` set + `WORKFLOW_INPUTS` offline fallback `options` | exact (same 15 values, same order) |
| 8 canonical stage arrays (`docker`, `fetches`, `tests`, `forks`, `builds`, `vms`, `misc`, `flash`) | `GROUPS` | exact membership and order (2 / 3 / 3 / 9 / 6 / 9 / 9 / 1) |
| `all` array (42) | `GROUPS.all` = ordered de-duplicated union of the 8 stage arrays | exact (42, same order) |
| subset/alias arrays (`firmware`, `ci-builders`, `vm-tests`, `audits`, `research`) | `GROUP_WORKFLOWS` (`vm-tests` = `[...GROUPS.vms]`) | exact (1 / 5 / 9 / 8 / 2) |
| `none` | `GROUPS.none = []` | exact |
| `PUSH_WORKFLOWS` (5) | `PUSH_WORKFLOWS` set: `ci_firmware-rk.yml`, `yubiOS-ci.yml`, `ci_dev_image.yml`, `ci_assured_image.yml`, `ci_mkosi-installer.yml` | exact; `/api/groups` and `/api/workflow-inputs` expose it as `pushWorkflows` |

`POST /api/dispatch` rejects any group outside `ORCH_GROUPS` with the list ci.yml
accepts, so the app can no longer offer a choice the orchestrator would reject
(or miss one it accepts).

**2. Live GitHub input fetching.** `GET /api/workflow-file-schema/:file`,
`GET /api/workflow-inputs` (ci.yml's own schema), and
`POST /api/dispatch-workflow` all call `getWorkflowSchema()`, which fetches the
workflow YAML live from `GET /repos/yubi-OS/yubiOS/contents/.github/workflows/<file>?ref=<ref>`
(raw media type, optional `?ref=`, default `main`) on every request. The two GET
routes answer with `Cache-Control: no-store`; the POST validates the payload
against the schema parsed from that same live fetch at the dispatch `ref`. The
`workflow_schemas` table is written only for `main`-ref fetches and read only as
an offline fallback when GitHub is unreachable (cached rows carry `rawYaml` and
are re-parsed with the current parser). This replaces the 1-hour schema TTL
described in earlier app notes.

**3. Indentation-aware `workflow_dispatch.inputs` parser.** `parseWorkflowInputs()`
tracks the indent of `on:`, `workflow_dispatch:` (block or inline `{}` form),
`inputs:`, each input name, and each sub-key, and accepts `options:` list items
at any indent ≥ the sub-key indent — both the 8-space style (`- none` level with
`options:`, as in `ci.yml`, `ci_docker-purge.yml`) and the 10-space style
(`- test` nested under `options:`). That fixes the choice inputs of
`ci_flash-device-e2e.yml` (`SIGNKEY`, `board`, `piv_touch_policy`) as well as
the `fail_on` choices of `ci_input-shape.yml`, `ci_token-audit.yml`, and
`ci_dispatch-reachability.yml`. Inline `[a, b]` option lists, block-scalar
descriptions (`|`, `>`), boolean defaults, and empty choice defaults (first
option) are normalized post-parse. Internal inputs are then flagged by
`isInternalInput()` *after* parsing: an exact match in `INTERNAL_INPUTS`
(`ci_callback`, `ci_chain_ref`, `ci_reason`, `ci_Docker_push`,
`ci_Dev_Docker_push`, `ci_Firmware_Docker_push`, `ci_Installer_Docker_push`,
`ci_fork_run`, `ci_test_run`, `ci_vm_image`) or any `ci_*` input whose
description starts with `Internal:`. Flagged inputs are dropped from the UI
schema and never user-settable; the workflow's declared defaults apply.

**4. Direct workflow trigger (`src/client.tsx`).** The top panel now has a
workflow selector (`ci.yml` plus every tracked workflow, `ci.yml` first, from
`/api/workflow-inputs` `workflows`) and a `⚡ flash CI (ci_flash-device-e2e.yml)`
shortcut button; choosing a non-orchestrator workflow swaps the ci.yml form for
that workflow's live input form and dispatches through
`/api/dispatch-workflow`. In ci.yml mode, selecting a single-workflow group
(`flash` → `ci_flash-device-e2e.yml`, `firmware` → `ci_firmware-rk.yml`)
auto-loads that workflow's live inputs beneath the group form so it can be fired
directly with non-default inputs (e.g. a specific `board` / `SIGNKEY`). Every
tracked row carries a `▶ trigger` button that expands a per-workflow form; row
expansion state is keyed by `${group}:${file}` (and `other:${file}` for
census-adopted workflows outside the groups), so a workflow that appears in
several displayed groups (its stage group and `all`) expands independently in
each. Direct dispatches are
audit-logged with `workflowFile` set to the file and, when a `board` input is
present, a default reason of `board=<board> SIGNKEY=<SIGNKEY>`.

History — the 2026-10-06 re-sync: what was a hand-maintained 27-file taxonomy
with 12 stragglers on 2026-10-05 became the real group input. The straggler
assignments were promoted into real ci.yml groups by commit `e46a3cb8`, and the
app taxonomy was re-synced in the same pass (deploy `c1c70026`): `audits` and
`research` became orchestrator dispatch targets, `fork-drift-detect` moved from
the app's interim `fetches` assignment into ci.yml's real `audits` group, and
the app's group-choice list, dispatch gating, and per-workflow group labels were
regenerated from the live ci.yml source (including the inline-brace parser fix
for `diag_sign-matrix.yml`'s inputless `workflow_dispatch: {}`).

2026-10-05 straggler assignments (historical record; live groups updated to
2026-11-24):

| Straggler | 2026-10-05 app group | ci.yml group (2026-10-06) | ci.yml groups (2026-11-24) |
|---|---|---|---|
| `ci_input-shape.yml` | tests | audits | misc + audits |
| `ci_token-audit.yml` | tests | audits | misc + audits |
| `ci_dispatch-reachability.yml` | tests | audits | misc + audits |
| `ci_package-floor.yml` | tests | audits | misc + audits |
| `ci_fork-drift-detect.yml` | fetches | audits | misc + audits |
| `ci_build-test-fixtures.yml` | ci-builders | ci-builders | builds + ci-builders |
| `lean-check.yml` | research | research | misc + research |
| `lean-run.yml` | research (display-only) | research (real, since e46a3cb8) | misc + research |
| `phonon-followups.yml` | research (display-only) | research (real, since e46a3cb8) | removed from main (folded into lean-run) |
| `zernike-lens.yml` | research (display-only) | research (real, since e46a3cb8) | removed from main (folded into lean-run) |
| `zernike-caustics.yml` | research (display-only) | research (real, since e46a3cb8) | removed from main (folded into lean-run) |
| `zernike-spectrum.yml` | research (display-only) | research (real, since e46a3cb8) | removed from main (folded into lean-run) |

Census tracking (since 2026-10-05, unchanged): the app derives its workflow set
from a full-repo git-tree census (one
`GET /repos/yubi-OS/yubiOS/git/trees/main?recursive=1` call filtered to `*.yml`,
≤6 h TTL) and auto-adopts every `.github/workflows/*.yml` it finds into run
tracking, so the doc/app gap class can no longer occur silently — a new workflow
file becomes tracked on the next status poll after it lands on main. Non-workflow
YAML (`.github/FUNDING.yml`) is inventoried in the app's `/api/yml-inventory`
endpoint (with kind, path, and blob sha) but not run-tracked, since it has no
Actions surface.

Cross-check at regeneration time (2026-11-24, `8157d4e6`):

| Measure | Count |
|---|---|
| `.yml` files in repo census | 44 |
| Workflows run-tracked by ci-launchpad | 43 |
| Non-workflow YAML inventoried (not run-tracked) | 1 |
| ci.yml group choices mirrored by the app | 15 / 15 |
| `PUSH_WORKFLOWS` mirrored by the app | 5 / 5 |
| Files in the app's group taxonomy | 43 (42 dispatchable stage-group members + ci.yml) |
| Files reachable via taxonomy + auto-adoption | 43 |
| Workflows whose dispatch schema the app reads live from GitHub | 43 (all) |
| Doc-only entries (documented, not on main) | 0 (the 4 removed research runners are marked historical) |
| Code-only entries (on main, undocumented here) | 0 |

Known issues and drift findings (documented, not fixed in this pass):

- RESOLVED (still true): the 2026-10-05 `ci_test_pq_tsl_verify.yml` typo in the
  `all` group is gone — no `pq_tsl` string remains anywhere in the 44 `.yml`
  files at `8157d4e6`, and `app.md` was refreshed in the 2026-11-24 pass to
  match the 42-workflow `all` union and live schema fetching.
- `client.tsx` `GROUP_LABELS` covers the 10 display groups (`none` + 8 stages +
  `all`); the 5 subset/alias groups are dispatch choices only and are not
  rendered as separate row sections (their members already appear under their
  stage group).
- The five publication targets are listed in `PUSH_WORKFLOWS`. They are
  independent of GitHub's `push` trigger.
- `ci_docker-purge.yml` / `ci_docker-repos-ensure.yml` header comments say they
  are "intentionally NOT in the `all` group", but ci.yml's `all` array (and the
  `docker` stage) dispatches both. The `all` dispatch sends `{}`, so purge runs
  in its default `mode=report` (dry-run) and cannot delete tags; repos-ensure
  only creates/patches. Safe today, but the comments are stale.
- All 23 workflows with the legacy `ci_callback` input have a `ci-callback`
  job. The dispatcher leaves that input at its default of `false`.
- Carried from 2026-10-06, not re-verified in this pass: the full CI-path
  dispatch test (recorded out-of-repo in the Sauna workspace at
  `session/ci-test/ci-path-test-report-2026-10-06.md`) found several fork
  workflows failing at their dependencies-install steps and some builder
  workflows failing during build stages; the dispatch plumbing itself was
  verified reachable.

## Trigger policy

All 45 workflows accept `workflow_dispatch`. The router `ci.yml` dispatches
up to 44 children. No workflow runs on a push, pull request or merge.
For a proposed change, dispatch the relevant checks against its branch.
The `Docker_push` input controls publication only.

| Trigger combination | Workflows |
|---|---:|
| Dispatch only | 34 |
| Dispatch and schedule | 10 |
| Dispatch and `workflow_call` (`ci_test_sealed-uki-vm.yml`) | 1 |
| **Total** | **45** |

| Time (UTC) | Scheduled workflows |
|---|---|
| Daily 06:00 | `ci_package-floor.yml`, `ci_fork-drift-detect.yml` |
| Monday 06:00 | `ci_test-bootc-lifecycle.yml`, `ci_test-sysext-portable.yml` |
| Monday 09:00 | `ci_input-shape.yml`, `ci_token-audit.yml`, `ci_dispatch-reachability.yml` |
| Monday and Thursday 09:00 | `fetch-fedora-bootc-manifest.yml` |
| Monday and Thursday 09:15 | `fetch-dhi-manifest.yml` |
| Monday and Thursday 09:30 | `fetch-released-tag-ref.yml` |

**The default `none` dispatches nothing.** The `flash` and `all` groups
dispatch `ci_flash-device-e2e.yml` with its defaults, including a write to
`/dev/mmcblk1`. To check the runner without flashing media, dispatch that
workflow directly with `preflight_only=true`.

## Drift discipline

Regenerate the census and inventory from the workflow files when the set
changes. Check the dispatch lists in `ci.yml` and run
`python3 scripts/assert-dispatch-reachable.py --repo-root .` to verify coverage.
Record count changes below.

- 2026-12-30. Two restored composefs checks replace two standalone
  occupancy and ontology workflows in the count. Both Lean entry points
  now cover those studies and the five recovered numerical workflows.
  The repository has 45 workflows, including 34 that run only on dispatch.
  Push and PR triggers fell from 4 and 12 to zero. The ten scheduled workflows
  and one reusable workflow remain in place.

- 2026-12-17: `ci_mkosi-installer.yml` `board-images` 5 -> 8 steps (x86_64-uefi
  SetupMode=1 boot check: install QEMU/OVMF/swtpm, boot, upload evidence); job
  count (9), file count (44) and workflow count (43) unchanged; blob
  `74934f45` -> `58f347d4`, 60,922 -> 63,336 B.
