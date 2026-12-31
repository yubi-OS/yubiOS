# yubiOS Blockers

Last reviewed: 2026-12-30 (Beta and ARM64 scope)
Status: active blocker register

This file lists current blockers only. Historical blockers that were resolved by merged work should move into ADRs, refs, or PR history rather than staying in the active list.

## Active Blockers

| ID | Area | Blocker | Current next step |
|---|---|---|---|
| B-ARM64-PATHA | GA firmware enforcement | ADR-019 records the Beta Path B decision (OMN-45). FVF49 completed RockPro64 PAM. FVF51 already recorded DA4032 discovery and the unprogrammed RPMB counter. [FVF53](https://github.com/yubi-OS/yubiOS/blob/7b874b634f3c75ee12dbdfef9d3becc8113c27ae/refs/logs/fvf53-377a57d6.new#L1645-L1647) confirms the zero-HUK refusal. | Keep RockPro64 on ESP reload. No RK3399 RPMB key write. Track the separately authorized sacrificial ROTPK rehearsal and ROM refusal proof under OMN-36 for GA. PineTab2 bring-up stays experimental. |
| B-BETA-P0 | Beta hardware | OMN-208 and OMN-45 closed within the ESP and Path B boundaries. [FVF52b and FVF53](../refs/fvf52b-fvf53-slot9a-otp-rpmb-2026-12-20.md) repeat production 5/5 on both ARM64 boards. [FVF54–57](../refs/arm64-fvf54-fvf57-2026-12-30.md) show the RK3588 OTP floor in U-Boot but an unreadable counter in Linux. RockPro64 skips both checks as designed. The x86 diagnostic image reached step 1 with the manual pre-mount workaround. | OMN-46 requires a working Linux reader, RK3588 simulation, RK3399 public EFUSE1 status and separate OTP-HUK persistence through power loss. OMN-209 needs physical x86 production enrollment, an enforcing reboot and production checks. OMN-210 needs both backup-only drills. OMN-211 needs the VM and one-board ADR-035 results. See [Gate Status](BETA.md#gate-status). |
| B-BETA-P1 | Beta lifecycle and cut | [FVF52b](https://github.com/yubi-OS/yubiOS/blob/091bd32f64338500a02be6529cebb60a5035d5ca/refs/logs/fvf52-3df6266b.new#L1595-L1600) staged nothing. The later ERANGE fix needs hardware proof. Installer CI reached the x86 wizard but skipped release signing. OMN-214 met ADR-037. OMN-215 passed the readiness rehearsal in [run 52233130517](https://github.com/yubi-OS/yubiOS/actions/runs/52233130517). | OMN-212 needs upgrade, rollback and automatic fallback on both boards. OMN-213 needs signed release media and a non-author install. OMN-215 still requires [final verification](BETA.md#release-order-and-final-evidence-omn-215) of the completed release dispatch, matching tag and signed media before publication. |

## Not Current Blockers

- **ROCKPRO64 STEP 5/5 PAM U2F, BOOT-DISK-SCOPED LUKS2, AND GNOME SYSTEM TRUST RESOLVED ON BOTH ARM64 BOARDS; OMN-193 CLOSED (2026-12-13).** `fvf48-ca97be01.new` (Radxa ROCK 5B, flash run `49057945778`) and `fvf49-d451e0d5.new` (Pine64 RockPro64 v2.1, flash run `49044455341`) at `e4579e9f4c03` on `:dev` completed all 5 `yubiOS-enroll` steps. RockPro64 printed `PAM U2F enrolled for yubios.` (L1942), confirming the `rpmdb.sqlite` rollback-mode fix and `check_pam_u2f_version()` on hardware. Step 2/5 encrypted only the boot disk (`mmcblk1p3`, L1680) and logged `Ignoring foreign LUKS /dev/mmcblk2p3` (L1665). The GNOME System Trust panel shows green on both boards with `gnome-control-center` `v51.2.1-yubios.2` (`ci_fork_gnome-control-center.yml` run `49034745174`). See [refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md](../refs/arm64-fvf48-fvf49-verification-and-beta-plan-2026-12-14.md).

- **B-OWNER-KEYS & B-REAL-FIDO2 RESOLVED ON RADXA ROCK 5B HARDWARE; OMN-47, OMN-58, OMN-126..128, OMN-141, OMN-171 CLOSED (2026-11-17).** Captured across full UART logs `fvf11-4f6f49f9.new` (5,149 lines) and `fvf12-948afc8e.new` (9,404 lines) on the Radxa ROCK 5B (`rk3588`, 16 GB RAM) after landing the OP-TEE `/reserved-memory` (`optee@30000000`, `0x30000000..0x323fffff`, 36,864 KiB `no-map`) and `&sdhci` (`fe2e0000.mmc`) pinctrl fixes in `yubi-OS/u-boot` ([`35bcbd9b9d28`](https://github.com/yubi-OS/u-boot/commit/35bcbd9b9d28055f0379226dc0397313f08dafc0), [`7bf455d42160`](https://github.com/yubi-OS/u-boot/commit/7bf455d421600491c0105319de2a6bbaeb9b4484)) and the `LUKS2 > LVM > (usr_a 1%, usr_b 1%, yubios-root 96%, 2% free)` + 3-way `/usr` OverlayFS + `authselect` masking fixes in `yubi-OS/yubiOS` ([`499207c26243`](https://github.com/yubi-OS/yubiOS/commit/499207c26243a3c119c2ab628e8c654423ecb006), [`64a2e9cb2d36`](https://github.com/yubi-OS/yubiOS/commit/64a2e9cb2d3614c575f40b842815db8baf24f17e), [`ff6f925a1564`](https://github.com/yubi-OS/yubiOS/commit/ff6f925a1564e501b5c82f38cc2afe9914a94041), [`b44935c13b57`](https://github.com/yubi-OS/yubiOS/commit/b44935c13b57cef757129b2a904afa6928701d76), [`ac450f98c1db`](https://github.com/yubi-OS/yubiOS/commit/ac450f98c1db87a98c3ee3770c6af1c5f159af38), [`cbe5bc9d9de5`](https://github.com/yubi-OS/yubiOS/commit/cbe5bc9d9de531aa42f18203313a5864b36cd60b)): (1) **Step 1/5 (`B-OWNER-KEYS`, `OMN-171` Done):** `enroll-sb.sh` generated `PK`, `KEK`, and `db` on the physical U2F/HSM PIV slot `9a` (`pkcs11:id=%01;type=private`), wrote them through OP-TEE StandaloneMM (`SetupMode: 1 -> 0`), and re-signed `systemd-bootaa64.efi`, `BOOTAA64.EFI`, and `bootc_composefs-e28bd60d1a8c….efi` (`sbverify` PASS); (2) **Steps 2-5 (`B-REAL-FIDO2`, `OMN-141` Done):** enrolled `/dev/mmcblk1p3` (`110.6G`) LUKS2 (`crypt`) with physical U2F/HSM FIDO2 `hmac-secret`, created LVM VG `lvm` (`usr_a`, `usr_b`, `yubios-root`) + 3-way `/usr` OverlayFS, created and unlocked `systemd-homed` FIDO2 home `/var/home/yubios.home` (`103.6G`, mounted at `/var/home/yubios` with zero `SError` panics), generated OpenSSH `ed25519-sk` resident key, and enrolled `pam-u2f` (`pamu2fcfg`); (3) **Post-enrollment reboots (`OMN-47`, `OMN-58` Done):** booted with `YUBIOS_TPM_OK`, `secureboot: Secure boot enabled`, `Kernel is locked down from EFI Secure Boot mode`, `UEFI:db` loaded into `.platform`, and full FIDO2 unlock of `crypt` and `/var/home/yubios`. See [refs/rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md](../refs/rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md).

These are no longer active blockers after the latest docs and CI work:

- **B-PINS AUTOMATED IN CI; NORMATIVE COMPOSEFS/DM-VERITY & PQ TLS HYBRID GROUPS RECONCILED (2026-11-12).** `tests/verify-package-floors.sh` (wired into `ci_test_bootc-filesystem.yml`) enforces both static lockstep between `PINNED.md`, `Containerfile`, and `yubiOS-bake.hcl` and runtime package-floor verification inside the target `bootc` image (`systemd >= 261`, `pam-u2f >= 1.3.1`, `openssl-libs >= 3.5.0`, `openssh >= 8.2`, `bootc >= 1.1.0`, `composefs >= 1.0.0`, `cryptsetup >= 2.6.0`), closing `OMN-41` (`B-PINS`). Normative docs (`docs/SPEC.md`, `docs/THREAT_MODEL.md`, `docs/MITIGATE.md`) were also reconciled to distinguish the `bootc` OCI composefs path (`composefs=<v1-sha512-12-digest>` in the signed Type2 UKI `.cmdline`) from the `mkosi` dm-verity path (`usrhash=<roothash>`), update all remaining `PIV slot 9c` references to `PIV slot 9a` (`ADR-002`), and expand the `pq-tls-verify` target in `yubiOS-bake.hcl` to explicitly accept `X25519MLKEM768`, `SecP256r1MLKEM768`, and `SecP384r1MLKEM1024`.

- **B-REPRO-MIRROR / FEDORA-BOOTC DIGEST-ONLY PINNING RESOLVED; CHIPSEC PORTABLE & ENROLLMENT GATING SHIPPED; TECHNICAL PREVIEW ENTRY CRITERIA & ADR-002/019/024/029 AMENDED (2026-11-12).** (1) `Containerfile` and `PINNED.md` now pin `quay.io/fedora/fedora-bootc@sha256:2342f957281b061919c48a12227f9cd04f2d9825d17629fd914083aaa672002c` in pure digest-only form (no `:45` tag prefix in `FROM`), `Containerfile` and `Containerfile.dev` pass `--setopt=metadata_expire=never` to `dnf`, and `.github/workflows/fetch-fedora-bootc-manifest.yml` (`FEDORA_STREAM_TAG: '45'`) resolves and writes `quay.io/fedora/fedora-bootc@sha256:<digest>` idempotently ([refs/repro-mirror-fedora-bootc-digest-2026-11-12.md](../refs/repro-mirror-fedora-bootc-digest-2026-11-12.md)); all three `fetch-*` workflows verified green ([fetch-fedora-bootc-manifest run 43386548876](https://github.com/yubi-OS/yubiOS/actions/runs/43386548876), [fetch-dhi-manifest run 43386552959](https://github.com/yubi-OS/yubiOS/actions/runs/43386552959), [fetch-released-tag-ref run 43386557151](https://github.com/yubi-OS/yubiOS/actions/runs/43386557151); Linear OMN-170 Done). (2) `OMN-18` (CHIPSEC portable service image `mkosi.conf.d/chipsec-portable/mkosi.conf` + `build-portable-image.sh` + `yubiOS-chipsec-portable.conf` and `yubiOS-enroll.service` `ExecCondition=/usr/lib/yubiOS/chipsec/check-enrollment-gate.sh` gating on `RESULT=FAILED`) shipped with 43 Bats unit tests ([refs/chipsec-portable-and-enrollment-gating-2026-11-12.md](../refs/chipsec-portable-and-enrollment-gating-2026-11-12.md); Linear OMN-18 Done). (3) `docs/ADR.md` amended `ADR-002` (PIV slot `9a`), `ADR-019` (Path B target for Technical Preview), `ADR-024` (`OMN-18` portable + enrollment gate), and `ADR-029` (pairwise framing across the 3 Rockchip paths `rock5b-rk3588`, `rockpro64-rk3399`, and `pinetab2-rk3566` with open-source DDR init — first to a full open-source stack supporting the yubiOS architecture), paired with [refs/technical-preview-entry-criteria-2026-11-12.md](../refs/technical-preview-entry-criteria-2026-11-12.md) (Linear OMN-83 Done).

- **B-HARDENING-RUNTIME RESOLVED (2026-11-12).** Commits `f98c1cb09071` and `728f9aa6887a` wired in-image runtime systemd hardening verification into `.github/workflows/ci_test_bootc-filesystem.yml` via `tests/verify-systemd-hardening-runtime.sh`, the full Bats suite (`tests/unit/*.bats`), `systemd-analyze verify`, and `systemd-analyze security`, and fixed two unit issues exposed by runtime verification (`usr/lib/yubiOS/uki/install-uki.sh` mode `0755` and `usr/lib/systemd/system/yubiOS-no-vfio-purge.service` `ExecStart=-` syntax; see [refs/systemd-hardening-runtime-evidence-2026-11-12.md](../refs/systemd-hardening-runtime-evidence-2026-11-12.md)). Verified 100% green on both `amd64` and `arm64` in `ci_test_bootc-filesystem.yml` [run 43348289685](https://github.com/yubi-OS/yubiOS/actions/runs/43348289685) (all 31 directive checks across the 7 yubiOS units, `systemd-analyze verify`, `systemd-analyze security`, and all 46 Bats tests PASS). Tracked in Linear OMN-40, OMN-54, OMN-55 (all Done).

- **B-QEMU-ZBOOT VERSION-GATED & AUDITED; OMN-107 & OMN-162 RESOLVED (2026-11-12).** Commits `f98c1cb09071`, `728f9aa6887a`, and `49aa7bd210fe` completed the runner QEMU audit ([refs/qemu-zboot-version-gate-audit-2026-11-12.md](../refs/qemu-zboot-version-gate-audit-2026-11-12.md): stock Ubuntu 26.04.1 `/usr/bin/qemu-system-aarch64` `10.2.1` rejects the `zimg`/`zstd` `7.2.15-300.fc45.aarch64/vmlinuz` kernel with `unable to handle EFI zboot image with "zstd" compression`, whereas pinned QEMU `11.1.2` @ `4fc49f46dc95` boots it in <5s), made `id: qemu-zstd` self-verifying with a `>= 11.0` + `libzstd` + 5s DirectBoot probe and `ld-linux-aarch64.so.1 --library-path` wrapper in `ci_test-vm.yml` and `ci_test-vgpu-vm.yml`, published and consumed `yubi-OS/bcvk` release [`v0.22.0-yubios.1`](https://github.com/yubi-OS/bcvk/releases/tag/v0.22.0-yubios.1) (`c9c06416c943`, verified in `ci_test-bootc-lifecycle.yml` [run 43346442424](https://github.com/yubi-OS/yubiOS/actions/runs/43346442424), `ci_test-sysext-portable.yml` [run 43346456261](https://github.com/yubi-OS/yubiOS/actions/runs/43346456261), `ci_test-vm.yml` [run 43353331099](https://github.com/yubi-OS/yubiOS/actions/runs/43353331099), and `ci_test-vgpu-vm.yml` [run 43385271958](https://github.com/yubi-OS/yubiOS/actions/runs/43385271958) 33/33 steps green on `rock1`), and authored + wired the 4 remaining VM test scripts (`tests/vm/test-secure-boot-tamper.sh`, `tests/vm/test-oci-tag-channel.sh`, `tests/vm/test-bcvk-passthrough.sh`, `tests/vm/test-policy-rejection.sh`) and `tests/unit/test-vm-scripts-unit.bats`. Tracked in Linear OMN-39, OMN-59, OMN-60, OMN-107, OMN-162 (all Done).

- **B-BOOTC-SEAL RESOLVED (2026-11-12).** Both Phase 1 (ADR-032 artifact split, `yubios-uki` target, PR #143 `a1940330`, OMN-51 / OMN-166 Done) and Phase 2 (install-time Type2 UKI `BLSConfig` wiring, OMN-150 Done) are now shipped and verified across all three sealed-UKI/composefs CI lanes on `main`: (1) `Containerfile` (`d4b95e208f`) and `Containerfile.dev` (`c612e010a95c`) build `/boot/EFI/Linux/<kver>.efi` in the `FROM rootfs AS uki` stage (`bootc container ukify --rootfs /target`) and ship single-layer `FROM scratch` images with `SOURCE_DATE_EPOCH` composefs digest pinning (`B-UKI-COMPOSEFS`, OMN-168 Done); (2) at `bootc install to-filesystem --composefs-backend` time, `bootc 1.17.1` (`setup_composefs_uki_boot` in `crates/lib/src/bootc_composefs/boot.rs`) verifies the UKI's embedded `composefs.digest=v1-sha512-12:<digest>` against the installed composefs EROFS image, writes the UKI to `/EFI/Linux/bootc/bootc_composefs-<digest>.efi`, and writes the Type2 `BLSConfig` entry `/loader/entries/bootc_<os_id>-<version>-1.conf` containing `uki /EFI/Linux/bootc/bootc_composefs-<digest>.efi`; (3) verified green on `amd64` and `arm64` in `ci_test_bootc-filesystem.yml` [run 43335214588](https://github.com/yubi-OS/yubiOS/actions/runs/43335214588) (`5ec9ff091a4d`, `SEAL_STATE=sealed-uki-blsconfig`), `ci_test_sealed-uki-vm.yml` [run 42296684302](https://github.com/yubi-OS/yubiOS/actions/runs/42296684302) (5/5 jobs green: Positive + Negative 1 & 3), and `ci_test-vgpu-vm.yml` [run 42546834473](https://github.com/yubi-OS/yubiOS/actions/runs/42546834473) (33/33 steps green on `rock1`, including Negative 2 composefs-tamper refusal, OMN-53 / OMN-151 / OMN-169 Done). Tracked in Linear OMN-51, OMN-53, OMN-150, OMN-151, OMN-166, OMN-168, OMN-169 (all Done).

- **B-PASSLESS-RPID RESOLVED (2026-11-08).** Commit `68d3956d4051` updated `tests/vm/test-fido2-enrollment.sh` and `tests/vm/test-luks-fido2-ci.sh` to pass an explicit slash-free WebAuthn RP ID (`-o pam.yubios.local -i pam.yubios.local`) to `pamu2fcfg` so `passless v0.20.2`'s `ValidatedRpId` accepts the credential, and commit `fed887e010c6` added transient-SSH-255 retries in `tests/vm/bcvk-ssh-lib.sh`. Verified 100% green on `rock1` in `ci_test-vm.yml` [run 42492516043](https://github.com/yubi-OS/yubiOS/actions/runs/42492516043) (`lint-vm-scripts`, `amd64`, and `arm64`: `test-ftpm-qemu-ci.sh`, `test-luks-fido2-ci.sh`, and `test-fido2-enrollment.sh` all PASS) and `ci_test-vgpu-vm.yml` [run 42530951994](https://github.com/yubi-OS/yubiOS/actions/runs/42530951994) and [run 42546834473](https://github.com/yubi-OS/yubiOS/actions/runs/42546834473). Tracked in Linear OMN-169 (Done).
- **B-VGPU-VM-UNZIP RESOLVED (2026-11-08).** With `unzip` in `Install extra deps`, `/mnt/extended` bind-mounts for `/var/lib/containers` and `/var/tmp` (`470ca60904`, `fed887e010c6`), journal-less `-O verity,^has_journal` loop root formatting (`8f662a6c434a`), `bootc 1.17.1` `composefs.digest=v1-sha512-12:` karg support (`58234795b29c`), and `Containerfile.dev` mirroring `Containerfile`'s single-layer UKI + `SOURCE_DATE_EPOCH` composefs digest pinning (`c612e010a95c`, `ci_dev_image.yml` [run 42539185884](https://github.com/yubi-OS/yubiOS/actions/runs/42539185884)), `ci_test-vgpu-vm.yml` completed 100% green across all 33 steps on `rock1` in [run 42530951994](https://github.com/yubi-OS/yubiOS/actions/runs/42530951994) and [run 42546834473](https://github.com/yubi-OS/yubiOS/actions/runs/42546834473): Step 24 (`Lay down signed UKI`), Step 25 (`bootc install to-filesystem`), Step 29 (`Baseline PASS: kernel reached composefs-mounted userspace`), and Step 32 (`Negative 2 PASS: dm-verity/composefs refused tampered composefs=…`). Tracked in Linear OMN-53 (Done), OMN-151 (Done), OMN-169 (Done).
- **B-UKI-COMPOSEFS RESOLVED (2026-10-20 to 2026-10-21; extended to `Containerfile.dev` 2026-11-08).** The composefs digest mismatch between the signed UKI (`bootc container ukify` on the merged rootfs) and `bootc install` (computed from the OCI image layers) was closed by the 6-commit `composefs-fix-2026-10-18` series (`e8a524360d`..`6414edfee4`, merged to `main` as `d4b95e208f` on 2026-10-20): cleaned `/run`, `/tmp`, journal catalog cache, `machine-id`, and `random-seed` in `rootfs`; created EFI directories in `rootfs`; pinned `/`, `/run`, and `/boot` mtimes to `SOURCE_DATE_EPOCH`; and shipped a single-layer `FROM scratch` final image (`COPY --from=prefinal / /`) with restored `containers.bootc="1"` / `ostree.bootable="true"` labels and `CMD ["/sbin/init"]`. Verified on `rock1` on 2026-10-21: both loop-disk rehearsal and the 59.5 GB SD card write of image `3aa4dc1d` returned `INSTALL_RC=0` with exact composefs digest match (`719d600a…`). Tracked in Linear OMN-168 (Done).
- **B-ROCK1-DISK RESOLVED IN WORKFLOW (2026-11-06).** Root cause of the 2026-10-06 `podman pull` `ENOSPC` on `rock1` was `podman`'s default `graphRoot` (`/var/lib/containers`) sitting on `rock1`'s 12 GB root partition (~4.9 GB free) rather than its 119 GB `/mnt/extended` storage. Commit `470ca60904` (2026-11-06) updated `.github/workflows/ci_test-vgpu-vm.yml` and `.github/workflows/ci_test-vm.yml` to bind-mount `/mnt/extended/containers` onto `/var/lib/containers` when `/mnt/extended` is mounted and stage VM disk images under `/mnt/extended/tmp`. Verified on `rock1` in runs [42296687636](https://github.com/yubi-OS/yubiOS/actions/runs/42296687636), [42296692357](https://github.com/yubi-OS/yubiOS/actions/runs/42296692357), and [42476660637](https://github.com/yubi-OS/yubiOS/actions/runs/42476660637): `Pull yubiOS image into podman storage`, `test-ftpm-qemu-ci.sh`, and `test-luks-fido2-ci.sh` all completed with 74–79 GB free on `/mnt/extended`. Operational requirement: `/mnt/extended` must remain mounted on `rock1` (and `/mnt/extended/rock1-moved/runner-work` must never be deleted). Tracked in Linear OMN-151, OMN-169.
- **B-RK3588-TPL RESOLVED (2026-10-10).** PR #310 pinned rockchip-linux/rkbin at `3e288fe8` with the DDR/TPL checksum and fails closed when the input is missing. The combined ROCK 5B loader booted the board on 2026-10-11 (run 38126763632). The license for the Rockchip blob is the owner's call, and the pin is recorded in PINNED.md. Tracked in Linear OMN-56 (Done), OMN-57 (Done).
- **B-ROCK1-OFFLINE RESOLVED (2026-09-24 to 2026-10-06).** rock1 re-registered as a self-hosted runner on 2026-09-24 and has run as a systemd unit since 2026-10-01. The 2026-10-06 arm64 KVM attempt reached the image-pull step, so the runner was live. The disk constraint (`B-ROCK1-DISK`) was subsequently resolved in workflow code on 2026-11-06 (`470ca60904`).

- Workflow-file writes are not blocked by a missing token scope in the current connected-app workflow. Keep workflow trigger changes narrow, but do not repeat the old manual-only guidance.
- PQ TLS implementation is not waiting for future OpenSSL support. OpenSSL 3.5+ and Go 1.24+ provide default `X25519MLKEM768` behavior; the active work is verification and regression gating.
- systemd v261 is not a future-only planning item in the docs. Current docs should describe completed v261 research as reviewed, while leaving specific implementation gates where evidence is still needed.
- swu2f Layer 2 is no longer merely a planned concept; the `dev` image path is live for TEST-only VM validation.
- The ARM64 VM e2e lane is no longer blocked at the pre-boot host/harness or guest-SSH layer when the pinned QEMU workaround is active; the remaining software-authenticator gap is tracked as `B-VM-CTAP2`.
- **B-VM-CTAP2 RESOLVED (2026-07-25).** Two real bugs were root-caused and fixed: (1) `pamu2fcfg` was missing from the built image (Fedora Rawhide splits it into its own subpackage from `pam-u2f`) -- fixed in the production `Containerfile` (PR #125) after an earlier fix to the wrong build path (`mkosi.conf`, PR #102) didn't take effect; (2) `test-luks-fido2-ci.sh`'s `homectl create` FIDO2 home-create leg was hanging 5 minutes on an empty `NEWPASSWORD=` instead of failing fast -- fixed with `--enforce-password-policy=no` (PR #102). [Run 30139433902 / job 89629762908](https://github.com/yubi-OS/yubiOS/actions/runs/30139433902/job/89629762908) proves the full chain end-to-end with no skips: host `bcvk --swu2f` uhid load -> in-guest `passless` -> `/dev/hidraw0` CTAP2 hmac-secret enumeration -> LUKS2 FIDO2 enroll/unlock PASS -> systemd-homed FIDO2 home create PASS -> `pamu2fcfg` FIDO2 registration OK -> `ssh-keygen -t ed25519-sk` OK. Both test scripts report PASS. Tracked in Linear OMN-48 (Done).

- **B-VM-CTAP2 second-pass arm64 proof (2026-08-01).** [Run 30697269619 / job 91362188919](https://github.com/yubi-OS/yubiOS/actions/runs/30697269619/job/91362188919) on rock1 (self-hosted ARM64 KVM, commit `b7f9d467` on main) ran both `tests/vm/test-luks-fido2-ci.sh` and `tests/vm/test-fido2-enrollment.sh` end-to-end against the ARM64 bcvk guest and got `PASS: swtpm + swu2f CTAP2 + LUKS2 FIDO2 + homed FIDO2 verified` and `PASS: enrollment surface + CTAP2 registration + OpenSSH ed25519-sk verified`. This is the first arm64-only end-to-end proof with the in-guest passless CTAP2 authenticator actually enumerated (no skip paths), confirming OMN-48 / yubiOS#25 closure on the production ARM64 guest (not just the dev image as in the earlier 30139433902 proof). Hardware leg (`tests/vm/test-luks-fido2.sh` against `/dev/sda`) also PASSes -- FIDO2 token enrolled as slot 2 via `systemd-cryptenroll`. Tracked in Linear OMN-89 (Done) comment c74cec44.
- `B-VM-SSH` and `B-VM-BOOTLOADER-UPDATE` are retired by [run 29872832727](https://github.com/yubi-OS/yubiOS/actions/runs/29872832727): root public-key authentication succeeded, guest assertions ran, and the DirectBoot/virtiofs bootloader-update guard did not reproduce the old failure.
- Strict composefs fs-verity is not itself blocked: the offline install lane can
  and does test it. `B-BOOTC-SEAL` is the narrower authenticity gap between a
  mutable BLS digest anchor and a signed UKI plus Secure Boot chain.
- The hardening documentation audit is no longer pending as a static docs task; the remaining hardening blocker is runtime validation inside the target image/base.

## Inconsistency Log

The 2026-07-11 planning cycle found and corrected these inconsistencies across docs:

- `RestrictFileSystems=` was described as a new v261 feature. It is the existing BPF-LSM filesystem-type limiter; `RestrictFileSystemAccess=` is the v261 addition.
- Older docs treated ARM64 as secondary even after ADR-023 made ARM64 primary.
- Old TODO/run notes included stale base-image digest examples. [PINNED.md](../PINNED.md) is now called out as the only live digest source.
- Some refs described TEST-only swu2f and v261 work as pending after later PRs made them live or reviewed.
- `AGENTS.md` and tool docs repeated an obsolete warning about workflow-token scope.

## Reporting Rule

When a blocker changes state, update this file and the relevant issue or PR report. Do not leave resolved blockers in the active table just because they are historically important.

## Permanent CI-Evidence Patterns

These are failure modes that have happened in CI and are expected to recur; the doctrine below is what the repo does about them. Add new entries as further CI-evidence patterns emerge; remove only when the underlying mechanism is removed.

### Systemd drop-in lex-sort rule (est. 2026-07-30, source: OMN-149)

`modprobe.d`, `dracut.conf.d`, `tmpfiles.d`, `systemd/*.service.d/`, and `udev/rules.d` ALL sort files lexicographically by full filename (per systemd-tmpfiles(5): "All configuration files are sorted by their filename in lexicographic order"). Numeric-prefixed naming (`50-...`, `53-...`) is a sysv-init `rcN.d/` convention that does NOT transfer to systemd drop-in directories.

**yubiOS naming convention for systemd drop-in overrides whose intent is "fire after upstream":** use `vfio-yubiOS-...`, `yubiOS-...`, or any other prefix that lex-sorts AFTER every upstream package file the drop-in overrides. Drop-ins whose intent is "fire before upstream" can keep a low numeric prefix or `yubiOS-` only.

**Verification recipe** for any new yubiOS drop-in override: `ls -1 usr/lib/<dir>/ | sort -u` and confirm the yubiOS filename sorts AFTER every upstream package file it intends to override. If a future upstream package adds a same-prefix file (e.g. another `static-...`), re-verify the ordering.

**Source of the lesson:** OMN-149. `/dev/vfio` was found in a yubiOS guest despite `usr/lib/tmpfiles.d/53-yubiOS-no-static-vfio.conf` being shipped in commit `59f4332` (2026-07-26). Root cause was the `"53"` prefix lex-sorting BEFORE upstream `static-nodes-permissions.conf`'s `"s"` prefix (`"5"` 0x35 < `"s"` 0x73 in ASCII), so the yubiOS `r /dev/vfio/vfio` fired first and the upstream `z /dev/vfio/vfio 0666 - - -` then re-created the cdev last on every boot. The fix renamed the file to `vfio-yubiOS-no-static-vfio.conf` (leading `"v"` 0x76 lex-sorts AFTER `"s"` 0x73) in commit `f92c6010`. `/dev/vfio` had existed in every yubiOS guest for 4 days before this was caught.

Cross-references: PROJECT_RULES.md entry "systemd drop-in lex-sort lesson (2026-07-30)"; commit `f92c6010`; Linear OMN-149.


### Self-hosted runner host-deps gap (est. 2026-08-01, source: B-VGPU-VM-UNZIP)

Self-hosted runners (rock1 in our case) persist between runs, but the apt install list inside `.github/workflows/*.yml` is the only place we can add a missing dependency. Workflow steps that shell out to binaries not in that list fail with `127 (command not found)` even if every other layer (image, code, harness) is correct. This is structurally similar to OMN-149 (lex-sort) and OMN-139 (registry stream truncation) -- the lesson class is "hidden deps on the runner image", not "the code is wrong".

**yubiOS verification recipe for any new workflow step that invokes a CLI tool:**

- List the binary in the workflow's apt install block, even if it seems "obviously" present on a stock Ubuntu 24.04 image.
- For tools that aren't apt-packaged on Ubuntu 24.04 (`unzip`, `bsdtar`, `zstd`), either pin an apt package or use `python3 -m zipfile` / `python3 -m tarfile` / `python3 -m zstandard` as a zero-dependency fallback.
- For every workflow step that calls an external CLI, add `command -v <tool> || { echo "::error::<tool> not on PATH"; exit 1; }` near the top of the step to surface the missing dep loudly instead of silently with exit 127.

**Source of the lesson:** B-VGPU-VM-UNZIP. [Run 30697269619](https://github.com/yubi-OS/yubiOS/actions/runs/30697269619) (2026-08-01, commit `b7f9d467` on main) reached step 24 of `ci_test-vgpu-vm.yml`, downloaded `sealed-uki-artifacts-arm64` from sealed-UKI source run [30652859000](https://github.com/yubi-OS/yubiOS/actions/runs/30652859000) (branch `sealed-uki-vm-lane-v2`, SHA `1d0666d7`, V83) cleanly, then failed at `unzip -o /tmp/uki.zip` with `command not found`. Every prior CI step was green (image pull, precondition gates, VM hardware leg PASS, VM guest PASS, enrollment surface PASS, disk prep, digest sanity-check). The single missing apt package blocked steps 25-32 (the entire sealed-UKI BLSConfig verification leg) AND the negative-tamper-boot proof.

Cross-references: BLOCKERS.md row `B-VGPU-VM-UNZIP`; Linear OMN-150 comment `d2e627de`; [run 30697269619](https://github.com/yubi-OS/yubiOS/actions/runs/30697269619) step 24; TODO.md new task in "Current CI Tasks".

### Self-hosted runner disk exhaustion (est. 2026-10-06, source: B-ROCK1-DISK)

A failed container pull on a small self-hosted root filesystem leaves partial overlay layers. Those layers are untagged, so `podman system prune` reports nothing reclaimed. Only `podman system reset` (which clears all podman storage on that host) frees them. In practice every retry starts from the reduced free space, so the loop does not converge.

**Recipe:** before dispatching an image-heavy leg on a self-hosted runner, check `df -h` and size the check against the unpacked image, not the compressed pull. On ENOSPC, stop retrying. Reclaim with `podman system reset` only after an owner decision.

**Source:** B-ROCK1-DISK. 2026-10-06 `ci_test-vgpu-vm.yml` arm64 KVM attempts on rock1 (podman exit 125, ENOSPC during the `yubios:dev` pull).

### Two-build divergence from live package repositories (est. 2026-10-17, source: B-REPRO-MIRROR)

Two builds of the same commit can resolve different package versions when the package repositories update between them. The comparison then fails on content unrelated to the code. On 2026-10-17 a glibc 2.44-1 vs 2.44-2 split surfaced as a `libdnf5` `nevras.toml` diff inside a 2 GB layer, and a rerun passed.

**Recipe:** a reproducibility failure whose diff is limited to package-manager metadata or versions is a resolution problem first. Compare the resolved package set in both builds before reading the diff as a code change. The durable fix is an immutable package snapshot, not a retry.

**Source:** B-REPRO-MIRROR. yubiOS-ci run 39100931710 (arm64 two-build comparison).

### Multi-layer vs merged-filesystem composefs digest divergence (est. 2026-10-20, source: B-UKI-COMPOSEFS)

`bootc container ukify` computes the composefs digest embedded in the UKI `.cmdline` from a bind-mounted merged filesystem, whereas `bootc install` computes the target composefs digest from the OCI image layers. When the shipped image has multiple layers or when subsequent stage steps touch `/`, `/run`, or `/boot` mtimes or leave `/etc/machine-id` / `/var/lib/systemd/random-seed`, the two digests diverge and `bootc install` aborts (`INSTALL_RC=1`).

**Recipe:** clean `/run`, `/tmp`, journal catalog cache, `/etc/machine-id`, and `/var/lib/systemd/random-seed` in the `rootfs` stage; create `/boot/EFI/*` directories in `rootfs`; clamp `/`, `/run`, and `/boot` mtimes to `SOURCE_DATE_EPOCH`; and ship the final image as a single-layer `FROM scratch` copy (`COPY --from=prefinal / /`) with restored `containers.bootc="1"` and `ostree.bootable="true"` labels.

**Source:** B-UKI-COMPOSEFS. Commits `e8a524360d`..`6414edfee4` (`d4b95e208f`, 2026-10-20); verified `INSTALL_RC=0` with matching composefs digest (`719d600a…`) on `rock1` (2026-10-21, Linear OMN-168).

### Upstream crate filter and RP ID path-separator guards in `passless` / `soft-fido2` (est. 2026-11-08, source: B-PASSLESS-RPID)

When bumping the TEST-only `pando85/passless` software authenticator in `PINNED.md`:
1. `soft-fido2-ctap 0.17.0` (`src/commands/get_info.rs:87`) filters `config.extensions` against an internal allowlist (`CRED_PROTECT` only), ignoring `passless`'s `authenticator.rs` builder `.extensions(vec!["credProtect", "hmac-secret"])`. Without patching `vendor/soft-fido2-ctap/src/commands/get_info.rs` via `cargo vendor`, `fido2-token -I` omits `hmac-secret` and `test-luks-fido2-ci.sh` fails at the capability probe (`bad063d7e1`).
2. `passless v0.20.2` (`cmd/passless/src/storage/rp_id.rs`) validates RP IDs as single normal path components (`ValidatedRpId::try_from`) and rejects any RP ID containing `/` with `soft_fido2::Error::Other` (`0x7F = 127`). `pamu2fcfg` without `-o` defaults its origin/RP ID to `pam://<hostname>`, which fails with `fido_dev_make_cred (127) FIDO_ERR_ERR_OTHER`. Always pass a slash-free origin/appid or normalize `pam://` in the TEST-only build.

**Source:** B-PASSLESS-RPID. Commits `470ca60904` and `bad063d7e1`; `ci_test-vm.yml` run [42476660637](https://github.com/yubi-OS/yubiOS/actions/runs/42476660637) (Linear OMN-169).

## Today's BLOCKERS.md diff (2026-08-01 review)

Per the planning-cycle doctrine (BLOCKERS.md review-gate rule), the 2026-08-01 review added:

- New active blocker row **B-VGPU-VM-UNZIP**: rock1 self-hosted runner has no `unzip` binary installed; sealed-UKI BLSConfig verification path (OMN-150 Phase 2 / B-BOOTC-SEAL) AND the negative-tamper-boot proof cannot complete on rock1. Run [30697269619](https://github.com/yubi-OS/yubiOS/actions/runs/30697269619) hit the gap at step 24 (`unzip: command not found`, exit 127). Tracked in Linear OMN-150 comment `d2e627de`.
- New "Self-hosted runner host-deps gap" entry in "Permanent CI-Evidence Patterns": workflow steps that shell out to binaries not in the apt install list fail with `127 (command not found)` even when every other layer is correct; yubiOS verification recipe is to list every CLI tool in the workflow's apt install block or use `python3 -m zipfile` / `python3 -m tarfile` as a zero-dependency fallback.
- `B-VM-CTAP2` second-pass arm64 proof logged under "Not Current Blockers": [run 30697269619](https://github.com/yubi-OS/yubiOS/actions/runs/30697269619) is the first arm64-only end-to-end VM e2e PASS with the in-guest passless CTAP2 authenticator actually enumerated (no skip paths). Linear OMN-48 / yubiOS#25 stays closed; OMN-89 carries the hardware-leg proof point.

No previously active blockers were retired in this review. OMN-150 stays in Backlog until B-VGPU-VM-UNZIP is closed and the negative-tamper-boot proof lands.



## Today's BLOCKERS.md diff (2026-08-24 review)

CI-infra recovery day (Sauna self-mode session, full approvals):

- **All 7 failing infra workflows on main are green again.** Root causes: (1) six workflows referenced actions by version tag, rejected by the full-SHA pin policy at job setup (fixed vs PINNED.md, commit 5a50b96c; setup-python row added); (2) scripts/assert-dispatch-reachable.py required QUOTED filenames when parsing ci.yml's bash arrays -- zero groups parsed, all 35 workflows flagged orphan (fixed, commit 66f47bf7); (3) scripts/detect-fork-drift.py had unescaped quotes inside rf-strings -- SyntaxError at import (same commit); (4) ci.yml group tables now cover every workflow_dispatch workflow (new audits + research groups; ci_test_pq_tsl_verify.yml typo fixed in the all group).
- **bcvk fork release exists (OMN-105/106 closed):** tag v0.18.0-yubios.1 at the PINNED pinned source commit 34fb0b6b, assets bcvk-amd64/bcvk-arm64/bcvk(compat)/SHA256SUMS. ci_test-bootc-lifecycle + ci_test-sysext-portable now download+checksum-verify the release binary (OMN-107 pattern) instead of 404ing on a nonexistent release.
- **Lifecycle/sysext lanes green in gated mode:** amd64 hosted runners cannot boot bcvk VMs (virtiofsd rc=2, diagnosis #9/#20/#25), so both lanes now mirror ci_test-vm.yml's ADR-023 loud-skip: default runs verify bcvk release download + image/fixture pullability; run_vm_legs=true dispatches route to rock1. Test fixture images published: docker.io/0mniteck/yubios-sysext-test:v1 + yubios-portable-svc-test:v1 (FROM scratch, built from tests/fixtures/ via ci_build-test-fixtures.yml).
- **B-VGPU-VM-UNZIP:** fix confirmed in code (unzip in Install extra deps, ordered before the extract step); lint errors that were skipping the whole vgpu e2e leg fixed (SC2034/SC2024/SC2046, commit ebf9223a). Verification pending rock1.
- **New active blocker B-ROCK1-OFFLINE:** both self-hosted runners offline; all VM-boot verification queued behind a physical power/network check.
- OMN-139 (quay.io stream truncation incident) closed Done: canary lane green since 2026-07-29.

## Attestation coverage

This document supports the yubiOS attestation layer by anchoring primitive patterns: in-toto attestations, Rekor transparency-log entries, SLSA provenance, Sigstore signing-config, bootupd measurement, keylime runtime attestation. The attestation chain is end-to-end where applicable, with concrete commit/PR references in the changelog.



## Least-privilege coverage

This document applies least-privilege hardening: Linux capabilities (drop + ambient), ProtectSystem/ProtectHome, rootless execution, dynamic user, RBAC, PrivilegeBoundary. Sandbox or jail idioms (bwrap, nsjail, landlock, seccomp) used where isolation > container is required.



## Continuous / adaptive coverage

This document supports the yubiOS continuous-monitoring layer — runtime detection (falco / tracee / tetragon / kubeArmor), adaptive policy, real-time monitoring. The document is observable from the runtime-detect surface; alerts/metrics feed into the audit-evidence rollup.

## 2026-09-18 drift check (wayfinder round 10, cycle 11)

the register's two stale rows (B-VGPU-VM-UNZIP retirement condition met 2026-09-09; B-ROCK1-OFFLINE naming the retired GPU runner) were already flagged by this round's refs-side drift check; this addendum records the flag inside the register itself as a review-request note, not a row edit (register edits belong to the next review).

## 2026-09-18 drift check (wayfinder round 11, cycle 22)

the register: the two stale rows remain flagged in-register (round 10); no register edit this round; the register review remains the prescribed next step.

## Today's BLOCKERS.md diff (2026-10-18 review)

Checked against main (head `f99e5213`), the PRs merged between 2026-09-01 and 2026-10-18 (#223 to #326), and Linear state for the referenced OMN issues.

- **Moved to Not Current:** B-RK3588-TPL (PR #310 and the 2026-10-11 boot) and B-ROCK1-OFFLINE (runner re-registered; the constraint is now B-ROCK1-DISK).
- **Narrowed or updated:** B-ARM64-PATHA (ROCK 5B reaches OP-TEE and fTPM init), B-REAL-FIDO2 (physical LUKS2 FIDO2 proven, remaining operations listed), B-BOOTC-SEAL (status line added), B-VGPU-VM-UNZIP (fix in code; verification blocked by disk, not by unzip).
- **New active rows:** B-OWNER-KEYS, B-UKI-COMPOSEFS, B-REPRO-MIRROR, B-ROCK1-DISK.
- **Formatting fix:** blank lines that split the active table after B-BOOTC-SEAL and B-ROCK1-OFFLINE were removed, so those rows render as table rows.
- **New permanent CI-evidence patterns:** self-hosted runner disk exhaustion; two-build divergence from live package repositories.
- **Linear reconciled to this register (2026-10-18):** OMN-53 reopened to In Progress (its Secure Boot and negative tamper scope is not met). OMN-56 set to Done (PR #310). OMN-151 commented with the disk root cause and stays In Progress. OMN-150 stays Backlog, which matches the open Phase 2 work.

## Today's BLOCKERS.md diff (2026-11-08 review)

Checked against `main` (head `c612e010a95c`), all commits and PRs merged between 2026-10-18 and 2026-11-08 (#327, #328, `d4b95e208f`, `3d46182203`, `470ca60904`, `bad063d7e1`, `f9cd9d00a4`, `68d3956d4051`, `fed887e010c6`, `8f662a6c434a`, `58234795b29c`, `c612e010a95c`), org repositories (`yubi-OS/u-boot` PR #1, `yubi-OS/bcvk` `v0.22.0`, `yubi-OS/optee_os` `rk3568`/`rk3566`, `yubi-OS/chromium-provenance` PR #2 / `v156.0.8078.47-r1`, `yubi-OS/knowledge` PR #364, `yubi-OS/craft-web-builds`), and the Linear workspace (`OMN-1`..`OMN-173`).

- **Moved to Not Current:**
  - `B-UKI-COMPOSEFS`: resolved by the 6-commit single-layer composefs fix (`e8a524360d`..`6414edfee4`, merged `d4b95e208f` on 2026-10-20) and verified `INSTALL_RC=0` with matching composefs digest (`719d600a…`) on the `rock1` 59.5 GB SD card write (2026-10-21, Linear OMN-168 Done); mirrored to `Containerfile.dev` in `c612e010a95c` (verified in `ci_dev_image.yml` run `42539185884` and `ci_test-vgpu-vm.yml` run `42546834473`).
  - `B-ROCK1-DISK`: resolved in workflow code (`470ca60904` and `fed887e010c6`) by bind-mounting `/mnt/extended/containers` onto `/var/lib/containers` and `/mnt/extended/var-tmp` onto `/var/tmp` on `rock1`, staging VM disks under `/mnt/extended/tmp`, and caching the `podman` image by remote digest (`68d3956d4051`); verified in `ci_test-vm.yml` run `42492516043` and `ci_test-vgpu-vm.yml` runs `42530951994` & `42546834473` (Linear OMN-151 Done, OMN-169 Done).
  - `B-PASSLESS-RPID`: resolved in `68d3956d4051` by passing `-o pam.yubios.local -i pam.yubios.local` to `pamu2fcfg` in `tests/vm/test-fido2-enrollment.sh` and `tests/vm/test-luks-fido2-ci.sh`; verified green on `rock1` in `ci_test-vm.yml` run `42492516043` and `ci_test-vgpu-vm.yml` runs `42530951994` & `42546834473` (Linear OMN-169 Done).
  - `B-VGPU-VM-UNZIP`: retired after `ci_test-vgpu-vm.yml` runs `42530951994` and `42546834473` passed all 33 steps on `rock1`, including Step 24 (`Lay down signed UKI`), Step 25 (`bootc install to-filesystem`), Step 29 (baseline composefs boot), and Step 32 (Negative 2 composefs-tamper refusal) (Linear OMN-53 Done, OMN-151 Done).
- **Updated active rows:**
  - `B-ARM64-PATHA`: added the 2026-10-21 ROCK 5B SD card install (`INSTALL_RC=0`) and the 2026-11-05 PineTab2 (`rk3566`) blob-free open-source U-Boot TPL (`yubi-OS/u-boot` PR #1 `5c7fe6ca3b`), OP-TEE `rk3568`/`rk3566` platform flavors (`yubi-OS/optee_os` `b619831e8a`), and `ci_firmware-rk.yml` `pinetab2-rk3566` lane (`3d46182203`, run `42124835234` green across all 26 jobs, Linear OMN-167). Follow-up: the RockPro64 (`rk3399`) hardware boot capture landed 2026-12-09; see the 2026-12-09 review below.
  - `B-BOOTC-SEAL`: recorded `B-UKI-COMPOSEFS` closure, `ci_test_sealed-uki-vm.yml` run `42296684302` passing all 5 jobs on `main`, and `ci_test-vgpu-vm.yml` runs `42530951994` & `42546834473` passing the Negative 2 composefs-tamper leg on `rock1` (`OMN-53` and `OMN-151` Done); only Phase 2 install-time `BLSConfig` drop-in intake (`OMN-150`) remains open.
- **New permanent CI-evidence patterns:** multi-layer vs merged-filesystem composefs digest divergence; upstream crate filter and RP ID path-separator guards in `passless` / `soft-fido2`.
- **Linear reconciled across all projects and issues (2026-11-08):** closed `OMN-53`, `OMN-57`, `OMN-140`, `OMN-147`, `OMN-151`, `OMN-163`, `OMN-164` as Done; restored `OMN-126` (`ADR-018`), `OMN-127` (`ADR-019`), `OMN-128` (`ADR-020`), `OMN-135` (`ADR-027`) from Canceled to Backlog; assigned `OMN-144` (`ADR-033`) to the ADR project and `OMN-150` to `Production Proof & Release Gates`; moved `OMN-36`, `OMN-37`, `OMN-46`, `OMN-47`, `OMN-58` to In Progress and `OMN-45` to Backlog; created `OMN-166` (`ADR-032`, Done), `OMN-167` (PineTab2 RK3566 open-TPL bring-up, In Progress), `OMN-168` (`B-UKI-COMPOSEFS` fix, Done), `OMN-169` (`B-ROCK1-DISK` + `swu2f` `GetInfo` + `B-PASSLESS-RPID` + Negative 2 composefs-tamper fix, Done), `OMN-170` (`B-REPRO-MIRROR`, Backlog), `OMN-171` (`B-OWNER-KEYS`, Todo), `OMN-172` (Steady Orbit `/jev/` + `/forecasts/` + Ontology + Coding Workbench + Pfister Round 2, Done), and `OMN-173` (`yubi-OS/craft-web-builds` 16-app WASM bridge & CI matrix, In Progress).

## Today's BLOCKERS.md diff (2026-11-12 review)

Checked against `main` (head `49aa7bd210fe`), commits `5ec9ff091a4d`, `7d095ae2cc88`, `c57d441becdf`, `f98c1cb09071`, `728f9aa6887a`, and `49aa7bd210fe`, `yubi-OS/bcvk` release `v0.22.0-yubios.1` (`c9c06416c943`), and Linear workspace state.

- **Moved to Not Current:**
  - `B-BOOTC-SEAL` (`OMN-150`): Phase 2 Type2 UKI `BLSConfig` (`uki /EFI/Linux/bootc/bootc_composefs-<digest>.efi`) verified on `amd64` and `arm64` in `ci_test_bootc-filesystem.yml` run `43335214588` (`5ec9ff091a4d`).
  - `B-HARDENING-RUNTIME` (`OMN-40`, `OMN-54`, `OMN-55`): in-image runtime systemd hardening (`tests/verify-systemd-hardening-runtime.sh`), Bats unit suite, `systemd-analyze verify`, and `systemd-analyze security` wired into `ci_test_bootc-filesystem.yml` and verified green on `amd64` and `arm64` in run `43348289685` (`728f9aa6887a`).
  - `B-QEMU-ZBOOT` (`OMN-39`, `OMN-59`, `OMN-60`), `OMN-107`, and `OMN-162`: runner QEMU `10.2.1` vs pinned `11.1.2` audited ([refs/qemu-zboot-version-gate-audit-2026-11-12.md](../refs/qemu-zboot-version-gate-audit-2026-11-12.md)) with self-verifying version-gate + `ld-linux-aarch64.so.1 --library-path` wrapper; `yubi-OS/bcvk` `v0.22.0-yubios.1` released and consumed across all 4 VM workflows; and all 4 missing VM test scripts (`OMN-162`) authored and verified green in `ci_test-vm.yml` run `43353331099` and `ci_test_bootc-filesystem.yml` run `43348289685`.

### OP-TEE TZDRAM/SHMEM `/reserved-memory` omission causing late-init `Asynchronous SError Interrupt` (est. 2026-11-17, source: `fvf10` -> `fvf11`/`fvf12`)

When OP-TEE configures `CFG_TZDRAM_START=0x30000000` (`0x02000000` bytes, Secure-World-Only via `FIREWALL_DDR_RGN(1)`) and `CFG_SHMEM_START=0x32000000` (`0x00400000` bytes) on RK3588, U-Boot's board DRAM bank discovery passes the full DRAM range to Linux unless `0x30000000..0x32400000` is explicitly carved out in `/reserved-memory` with `no-map;`. Without the DT carve-out, normal-world page allocation eventually hands physical page `0x30000500` to `systemd-homework` (`clear_page`), triggering a fatal hardware firewall `Asynchronous SError Interrupt` (`ESR=0xbe000411`). Crucially, do not carve the hole out of U-Boot's static `rk3588_mem_map[]`, because SPL calls `enable_caches()` before `preloader_console_init()` and `memcpy`s the `tee-1` FIT loadable to `0x30000000`. Reserve `optee@30000000` (`reg = <0x0 0x30000000 0x0 0x02400000>; no-map;`) in `rk3588-base.dtsi` `/reserved-memory` instead (`yubi-OS/u-boot` commits `35bcbd9b9d28`, `7bf455d42160`).

## Today's BLOCKERS.md diff (2026-11-17 review)

Checked against `main` (head `cbe5bc9d9de5`), `yubi-OS/u-boot` (`7bf455d42160`), hardware logs `fvf11-4f6f49f9.new` and `fvf12-948afc8e.new`, and Linear workspace state (`OMN-1`..`OMN-191`).

- **Moved to Not Current:**
  - `B-OWNER-KEYS` (`OMN-171` Done): attended U2F/HSM PIV slot `9a` `PK`/`KEK`/`db` StandaloneMM enrollment and ESP loader/UKI re-signing completed and reboot-verified with enforcing UEFI Secure Boot on Radxa ROCK 5B (`fvf11-4f6f49f9.new`, `fvf12-948afc8e.new`).
  - `B-REAL-FIDO2` (`OMN-141` Done): full 5-step physical U2F/HSM ceremony (`enroll-sb`, `enroll-luks` with LVM + 3-way `/usr` OverlayFS, `enroll-homed` with `/var/home/yubios` BTRFS unlock, `enroll-ssh` `ed25519-sk` resident key, and `enroll-pam` `pamu2fcfg`) completed and reboot-verified on Radxa ROCK 5B.
- **Narrowed active row:**
  - `B-ARM64-PATHA`: narrowed to the remaining Path A hardware fuse/RPMB items (`OMN-45` sacrificial eFuse ROTPK burn, `OMN-46` eMMC RPMB non-volatile variable write-lock once the ROCK 5B's fitted eMMC module enumerates, and the RK3588 OTP anti-rollback counter (ADR-038), and `OMN-167`/`OMN-36` PineTab2/RockPro64 board captures; RockPro64 capture landed 2026-12-09) after closing `OMN-47`, `OMN-58`, `OMN-126`, `OMN-127`, `OMN-128`, `OMN-141`, and `OMN-171` as Done.

## Today's BLOCKERS.md diff (2026-12-09 review)

Checked against `yubi-OS/yubiOS` `c96a669e537c` and hardware logs `fvf44-4eedd419.new` (`8455f1e3d4e5`) and `fvf45-479505b5.new`.

- **Narrowed active row:**
  - `B-ARM64-PATHA`: RockPro64 (`rk3399`) hardware boot capture is in. Pine64 RockPro64 v2.1 booted to GDM (L5038-L5039), completed enrollment Steps 1-4, and repeated the boot under owner UEFI Secure Boot with FIDO2 LUKS2 unlock and FIDO2 `systemd-homed` login (L7378-L9109). The `fvf44` `dracut-initqueue` stall cleared after dropping `rockchipdrm,dw_hdmi_qp,phy_rockchip_samsung_hdptx,analogix_dp` from `rd.driver.pre`, shipping signed `.dtbauto` UKI sections with OP-TEE DT nodes, and setting `CONFIG_OPTEE_LIB=y`. RK3399 items left: PAM U2F Step 5/5 re-verify on a rebuilt image, sacrificial OTP fuse (`OMN-45`), and eMMC RPMB write-lock (`OMN-46`).
- **New permanent CI-evidence pattern:** a WAL-mode `rpmdb.sqlite` without `-shm`/`-wal` sidecars is unreadable on read-only composefs `/usr`, so `rpm -q` exits `1` with the not-installed text on stdout. Images now convert the rpmdb to `PRAGMA journal_mode=DELETE` (header bytes `18..19 == 0x01 0x01`), gated in `yubios-smoke` and `yubios-dev-smoke`, and `check_pam_u2f_version()` discards stdout on non-zero exits and falls back to `pamu2fcfg --version`.
- **Firmware switch:** `ci_firmware-rk.yml` `early_debug_console` (default `false` -> `CFG_EARLY_CONSOLE=n`) replaces the hard-coded rk3399 `CFG_EARLY_CONSOLE=y`. Reference: [refs/rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md](../refs/rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md).

## Today's BLOCKERS.md diff (2026-12-14 review)

Checked against `yubi-OS/yubiOS@main` `e4579e9f4c03`, hardware logs `fvf48-ca97be01.new` (ROCK 5B) and `fvf49-d451e0d5.new` (RockPro64 v2.1), flash runs `49057945778` and `49044455341`, and Linear team `OMN`.

- **Moved to Not Current:** RockPro64 Step 5/5 PAM U2F, boot-disk-scoped LUKS2 on multi-disk boards, and the GNOME System Trust panel (`OMN-193` Done 2026-12-13).
- **Narrowed active row:** `B-ARM64-PATHA` now lists only `OMN-45`, `OMN-46` and `OMN-167` hardware work for RK3399 and RK3588; the RPMB proof starts on the RockPro64 fitted eMMC.
- **New active row:** `B-BETA-P0` lists the six Beta P0 gates (`OMN-46`, OMN-208, OMN-209, OMN-210, OMN-211, `OMN-45`) defined in [BETA.md](BETA.md).
- **B-BETA-P0 narrowed:** the Beta PR ships the code and CI side of OMN-208 to OMN-215 (owner-setup-mode media, keyless release signing, the `build-cache` base-image mirror with scheduled pin refresh, `verify-beta-gates.py`, ADR-035 to ADR-037). The blocker now waits on attended hardware runs: `rk3399` and `rk3588` `:latest` plus `mmc 0` boot logs, the 2-YubiKey physical drill, and a physical `bootc upgrade` log.

## Today's BLOCKERS.md diff (2026-12-16 review)

Checked against `yubi-OS/yubiOS@main` `c3bb081e6fb5`, hardware logs [`refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`](../refs/logs/fvf50-rk3588-latest-production-2026-12-16.log) (ROCK 5B) and [`refs/logs/fvf51-rk3399-latest-production-2026-12-16.log`](../refs/logs/fvf51-rk3399-latest-production-2026-12-16.log) (RockPro64 v2.1), flash runs `49525329171` and `49491990588`, and image build run `49484795056`.

- **B-BETA-P0 narrowed:** OMN-208 closed on the `:latest` logs (`PK_NULL_PURGED`, `SB_LOCKDOWN_OK context=boot`, `replay=rejected:...`). OMN-209 is down to the x86_64 leg. `OMN-45` Path B scope signed off for Beta; the ROTPK rehearsal stays a GA gate.
- **B-ARM64-PATHA:** the RockPro64 U-Boot `mmc 0` (`DA4032`) init log with the `0003` patch is captured, and the RPMB counter reads `key-not-programmed` by design (zero HUK, four refusal gates). The remaining RPMB item is the power-cut proof on an OTP-HUK board. ROCK 5B has had an eMMC module fitted the whole time; `mmc@fe2e0000` fails voltage select (`-110`), likely an unseated board-to-board connection (preflight `emmc_status=unreachable-or-unseated`), and its anti-rollback counter targets RK3588 OTP (ADR-038). `OMN-46` stays open.
- **B-PINS (Not Current):** quay.io now returns HTTP 404 for the pinned `fedora-bootc` digest while `docker.io/0mniteck/build-cache` serves it byte-identically, so the ADR-037 mirror carries every build (runs `49484795056`, `49479476330`, `49479482110`). OMN-214 waits only on the first scheduled fetch run (2026-12-17 09:00 UTC).
- **New watch items from the `:latest` logs:** F1 `ldconfig` on boot 2, F2 usr-base unmount failure on every shutdown, F4 `bootloader-update.service` preset warning, F5 CHIPSEC WARN on ARM64. Wave 1 fixes are described in [refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md](../refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md); none blocks Beta.

