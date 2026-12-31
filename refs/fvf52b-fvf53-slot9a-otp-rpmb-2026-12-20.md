# fvf52b + fvf53 hardware proof, PIV slot 9a on fw 5.2.6, and the Wave 3 OTP / SeFuse / RPMB design

Date: 2026-12-20. Linear: `OMN-46` (counter), `OMN-212` (upgrade gate), `OMN-210` (slot `9a`), `OMN-209` (production boot proof).
Decision record: ADR-038 amendment (Wave 3) and ADR-037 amendment in [docs/ADR.md](../docs/ADR.md).
Repo base: `yubi-OS/yubiOS@e4fd1c0d8c69d40c772c89c09e361e43d95ff981`. U-Boot base: `yubi-OS/u-boot@8e7b49c78689957d3ee8eb217d7bdadad3026bd9`. OP-TEE base: `yubi-OS/optee_os@632e997f7d6fbf7321283418c50d1bd1100f2ea5`. OP-TEE pin after Wave 3 (`OPTEE_OS_REF`): `yubi-OS/optee_os@54fbb77d60b8048609003d3cb23ca2c6ab7dcf7a` (`yubi-OS/optee_os#3`).

Naming: Linear comments from 2026-12-17 already use `fvf52` for the 2026-12-16 two-key bench (`refs/logs/fvf52-two-key-bench-2026-12-16.log`). The RK3588 capture analysed here is a later session, so this document calls it `fvf52b`.

| Capture | Board | Raw sha256 |
| --- | --- | --- |
| `fvf52b` (`fvf52-3df6266b.new`, 147,709 B) | ROCK 5B, RK3588 | `3df6266b926196895566905568734d7927453083a7695805c1c642c8e7d3f21a` |
| `fvf53` (`fvf53-377a57d6.new`, 161,146 B) | RockPro64, RK3399 | `377a57d657505338f9d8926988cc5dc61960c6258b9eb7f1c10508ea236107ca` |

## 1. What both boards proved

Both boards ran the same production image: BL31 `v2.15.0(release):yubiOS-7fbdfa20`, Fedora 45, kernel `7.3.9-300.fc45.aarch64`, channel `production`, composefs `c002760c...a794`.

| Milestone | fvf52b (RK3588) | fvf53 (RK3399) |
| --- | --- | --- |
| Step 1 Secure Boot | `PK_NULL_PURGED removed=4 dirs=3`, `SB_OWNER_ENROLLED setupmode=0`, `SB_LOCKDOWN_OK context=enroll ... replay=rejected:ci_pk_null,owner_pk_stale,unauth_delete` | identical |
| Re-sign | `SB_RESIGN_OK images=4 signer=db` | identical |
| Steps 2 to 5 | LUKS2 FIDO2 key slot 2, homed, SSH, PAM all `ENROLL_STEP_OK` | identical |
| Boot health | `BOOT_HEALTH_OK composefs=c002760c...a794 blessed=already` | identical |
| Boot 2 | FIDO2 PIN plus touch opens LUKS2, `SB_LOCKDOWN_OK context=boot`, single `pam_u2f` prompt for `sudo su` | LUKS2 open with PIN plus touch, no shell commands run |

`BETA_HW_PREFLIGHT`, verbatim:

```
fvf52b: [yubiOS] BETA_HW_PREFLIGHT soc=rk3588 huk=otp-huk sb=1 setupmode=0 tpm=tpm0+tpmrm0 rpmb_devs=none rpmb_counter=no-rpmb-device rpmb_policy=emmc-unreachable emmc_status=unreachable-or-unseated counter_backend=rk3588-otp counter_state=needs-secure-reader usr_mount=ro usr_upper=sha256:e3b0c44298fc1c14 audit=1
fvf53:  [yubiOS] BETA_HW_PREFLIGHT soc=rk3399 huk=zero-stub-no-rpmb-write sb=1 setupmode=0 tpm=tpm0+tpmrm0 rpmb_devs=mmcblk2rpmb rpmb_counter=key-not-programmed rpmb_policy=refused-zero-huk emmc_status=present counter_backend=rk3399-rpmb counter_state=blocked-zero-stub-huk usr_mount=ro usr_upper=sha256:e3b0c44298fc1c14 audit=1
```

Reading the two lines:

- `fvf52b` `counter_state=needs-secure-reader`: OP-TEE at `632e997f` serves the counter through `yubios.rollback.pta` (`CMD 0 GET`), but nothing in the image opened a TEE session, so `/run/yubiOS/rollback-counter` never existed. The eMMC module still reads `unreachable-or-unseated`.
- `fvf53` `blocked-zero-stub-huk`: the RK3399 build uses `CFG_INSECURE=y` without `CFG_YUBIOS_RK3399_SEFUSE_HUK`, so the weak `otp_stubs.c` HUK is 16 zero bytes. `rpmb_counter=key-not-programmed` is the intended state (ADR-019, ADR-038).
- `usr_upper=sha256:e3b0c44298fc1c14` is the sha256 of empty input: the `/usr` overlay upper is empty.

`yubiOS-upgrade` on `fvf52b` printed `UPGRADE_STATUS ... bootcount=blessed` and `No changes in: docker.io/0mniteck/yubios:latest`: the spec tracks the `:latest` tag, so the OMN-212 digest-pin fix holds on hardware. Upgrade, tamper check and rollback were not run.

## 2. PIV slot 9a on the fw 5.2.6 backup key (fvf52b)

`yubiOS-enroll-backup` ran twice. Both runs stopped at the same line:

```
[yubiOS] Minting db-backup.crt on the BACKUP key slot 9a (PIN + touch)
Could not find or decode private key from pkcs11:token=YubiKey%20PIV%20%2312382359;id=%01;type=private
p11-kit: 'bound != NULL' not true at fixed1_C_CloseSession
```

Root cause, in order of weight:

1. `enroll-backup.sh` never exports `PKCS11_PROVIDER_MODULE` (or `PKCS11_MODULE_PATH`), so the OpenSSL pkcs11 provider falls back to `p11-kit-proxy`. The `fixed1_*` frames prove the proxy was in the path. The URI names a `ykcs11` token label, which the proxy does not serve under that label. `enroll-sb.sh` and `uki-sync-and-sign.sh` export both variables, which is why the primary ceremony works.
2. The step generates a fresh RSA-2048 key in slot `9a` and writes no certificate. On firmware 5.2.6 a PKCS#11 module surfaces a slot key through its certificate (GET METADATA only exists from 5.3), so a certificate-less key can stay invisible even once (1) is fixed.
3. On firmware below 5.3 a stale certificate left in `9a` makes `ykman piv keys export` and `ykcs11` report the certificate's public key. A certificate minted against it carries the wrong key under a valid signature, and `slot9a_matches` cannot see that.
4. `set -euo pipefail` turns the mint failure into an abort, so `homed`, `ssh` and `pam` never ran (no `BACKUP_STEP step=sb`, no `BACKUP_DONE`).

Overwrite state machine (one classifier shared by `enroll-backup.sh` and `enroll-sb.sh`; implemented by the `lib.sh` lane, recorded here for the hardware context):

| Slot 9a state | How it is decided | Default |
| --- | --- | --- |
| `ok` | true public key (metadata on 5.3+, attestation on 4.3 to 5.2) is RSA-2048 and equals the certificate key | reuse; `--overwrite-9a` regenerates |
| `no-key` | nothing found | overwrite allowed, prompt defaults to yes |
| `no-cert` | key present, certificate missing | overwrite allowed |
| `bad-cert` | `openssl x509 -noout` fails | overwrite allowed |
| `mismatch` | certificate key differs from the true key | overwrite allowed |
| `wrong-alg` | not RSA-2048 | overwrite allowed |
| `unknown` | imported key on firmware below 5.3 | treated as `ok` after a sign/verify probe |

Hard guards that hold even with `--overwrite-9a`: a backup key whose `9a` matches `db.crt`, `KEK.crt` or `PK.crt` is the primary and is never touched; a `db-backup.crt` already in the firmware db is never orphaned without `--force`; the primary slot is only regenerated in `phase_enroll` while `SetupMode=1`. Every minted certificate must pass `openssl verify -check_ss_sig` against itself before any `efi-updatevar`.

## 3. Wave 3: RK3588 OTP counter and RK3399 SeFuse / RPMB, userspace and U-Boot

### 3.1 Locked PTA ABI

`yubios.rollback.pta`, UUID `8f3c1e2a-4b6d-4c1e-9a51-0e7b2d46c388`:

| CMD | Name | Params | Meaning |
| --- | --- | --- | --- |
| 0 | `GET` | OUT, OUT | `p0=(hw_index, capacity)`, `p1=(raw_w0, raw_w1)`; unchanged since `632e997f` |
| 1 | `GET_STATE` | OUT, OUT, OUT | `p0=(hw_index, capacity)`, `p1=(sim_index, mode_flags \| backend_id << 8)`, `p2=(raw_w0, raw_w1)` |
| 2 | `CHECK_SVN` | IN, OUT | `p0=(image_svn, use_sim)`, `p1=(floor_svn, verdict)`; verdict 0 allow, 1 refused |
| 3 | `SIM_ADVANCE` | IN, OUT, OUT | `p0=(target, expected_sim)` compare-and-swap, `p1=(new_sim, capacity)`, `p2=(delta_w0, delta_w1)` |
| 4 | `SIM_RESET` | none | simulation state back to the hardware words |
| 5 | `FUSE_ARM` | IN, OUT | `p0=(target, expected_hw)`, `p1=(challenge, ttl_sec)`; fuse-arm builds only |
| 6 | `FUSE_COMMIT` | IN, IN, OUT | `p0=(target, expected_hw)`, `p1=(challenge, 0x46555345)`, `p2=(new_hw, capacity)` |
| 7 | `RPMB_ADVANCE` | IN, OUT | `p0=(target, expected_hw)`, `p1=(new_hw, capacity)`; rk3399 RPMB backend |

`mode_flags`: `0x01` `SIM_SUPPORTED`, `0x02` `FUSE_UNLOCK` (fuse-arm build), `0x04` `FUSE_ARMED`, `0x08` `SIM_ACTIVE`, `0x10` `BLOCKED_HUK`, `0x20` `RPMB_NO_KEY`. `backend_id`: 1 `rk3588-otp`, 2 `rk3399-rpmb`, 3 `qemu-ram`.

`yubios.rk3399.sefuse.pta`, UUID `7a4e2b91-5c38-4d0f-8e62-1b9c3d57e399`, read-only:

| CMD | Name | Params | Meaning |
| --- | --- | --- | --- |
| 0 | `STATUS` | OUT, OUT | `p0=(huk_state, sefuse_flags)`, `p1=(word0, word31)` |
| 1 | `PROBE_PUBLIC` | OUT x4 | `p0=(word0, word31)`, `p1=(word16, word17)`, `p2=(nz_mask_1_15, nz_mask_24_30)`, `p3=(nz_mask_16_23, huk_word_base)` |

`huk_state`: 0 `efuse1-unprogrammed`, 1 `efuse1-provisioned`, 2 `efuse1-partial`, 3 `ephemeral-sim`. `sefuse_flags`: `0x01` word0 non-zero, `0x02` ROTPK words 16..23 non-zero, `0x04` word31 non-zero, `0x08` SeFuse HUK compiled in, `0x10` SeFuse HUK simulation compiled in, `0x20` `CFG_INSECURE`. HUK words are never returned.

Error code note: GlobalPlatform defines `TEE_ERROR_NOT_IMPLEMENTED` as `0xFFFF0009` and `TEE_ERROR_NOT_SUPPORTED` as `0xFFFF000A`. Older firmware answers an unknown command with one of them, so the client and the U-Boot command treat both as "command not in this firmware" and fall back from `GET_STATE` to `GET`.

### 3.2 Userspace

| Piece | Behaviour |
| --- | --- |
| `usr/lib/yubiOS/tee-rollback-pta.py` | stdlib Python 3, `/dev/tee0` through `TEE_IOC_OPEN_SESSION` `0x8010a402`, `TEE_IOC_INVOKE` `0x8010a403`, `TEE_IOC_CLOSE_SESSION` `0x8004a405`, `TEE_LOGIN_PUBLIC`. Subcommands `get`, `state`, `check-svn`, `sim-advance`, `sim-reset`, `fuse-arm`, `fuse-commit`, `rpmb-advance`, `sefuse-status`, `sefuse-probe`. Exit 0 ok, 3 refused or `SECURITY`, 4 `BAD_STATE`, 5 no PTA or no device, 6 not in this firmware, 7 `NO_DATA`, 1 other. `YUBIOS_TEE_MOCK_STATE` runs the same state machine on a JSON file for bats. |
| `rollback-counter.sh status` | live `GET_STATE`; as root writes `/run/yubiOS/rollback-counter` (`index= capacity= sim= mode= backend=`), and on rk3399 `/run/yubiOS/huk-status` plus `/run/yubiOS/sefuse-probe.json`. JSON keeps every earlier key and adds `pta_available`, `svn`, `sim_svn`, `mode`, `sefuse_huk_state`. |
| `rollback-counter.sh check` | `--image-svn` defaults to `YUBIOS_SVN` in `/usr/lib/os-release` (0 when absent). `YUBIOS_ROLLBACK_CHECK_SKIP` (no PTA, blocked HUK, RPMB key absent) exits 0, `YUBIOS_ROLLBACK_CHECK_OK` exits 0, `YUBIOS_ROLLBACK_REFUSED` exits 3, a reader fault exits 1. |
| `rollback-counter.sh test-sim` | `sim-reset`, `sim-advance hw+1 hw`, replay (CAS, exit 4), decrease (exit 3), above capacity (exit 1), `check-svn hw --sim` refused, `check-svn hw+1 --sim` allowed, `sim-reset`, re-read: hardware index and words unchanged. Prints `YUBIOS_ROLLBACK_SIM_OK backend= hw= tested_to=`. |
| `rollback-counter.sh advance --confirm-otp-fuse --to N` | rk3588, `mode=hardware-armed`, TTY on stdin and stdout, no `CI` / `GITHUB_ACTIONS` / `INVOCATION_ID`, `N = hw+1` unless `--allow-jump`; prints the unary plan and chip ID, runs `FUSE_ARM`, requires `<challenge> BURN OTP STEP <N>` typed back, then `FUSE_COMMIT`, re-reads and prints `YUBIOS_ROLLBACK_FUSED hw=N`. |
| `rollback-counter.sh advance --confirm-rpmb-counter --to N` | rk3399 only; refuses with the live SeFuse state while the HUK is blocked or the RPMB key is absent. |
| `yubiOS-rollback-check.service` | `After=systemd-modules-load.service local-fs.target`, `Before=yubiOS-rotpk-preflight.service yubiOS-boot-health.service boot-complete.target`, never against the display manager. `RequiredBy=yubiOS-boot-health.service boot-complete.target`: a refused downgrade fails the unit, so the trial entry is never blessed and the ADR-039 boot counter returns to the previous slot. `SuccessExitStatus=1` keeps a reader fault from blocking the boot. |
| `rotpk-preflight.sh` | reads the published `mode=` (`counter_mode`) and the rk3399 `efuse1` state (`sefuse_efuse1`) in JSON and the human report; the `BETA_HW_PREFLIGHT` line keeps its field order. The stale "OP-TEE fuses a random HUK on rk3588" note now says rk3588 fuses only in `huk_otp_ceremony`; rk3566/rk3568 keep `otp_huk_autofuse=yes`. |
| `enroll-rpmb.sh` | on rk3399 prints `live SeFuse EFUSE1 state:` (`efuse1-unprogrammed`, `efuse1-provisioned-awaiting-rom-sb` or `unavailable`) and keeps refusing. |
| `yubios-upgrade.sh` | `UPGRADE_STATUS` appends `rollback_svn=` only when the PTA answers. `upgrade` reads `org.yubios.svn` with `skopeo` and refuses with `UPGRADE_REFUSED_SVN` (exit 3) before `bootc upgrade` or `bootc switch`. `rollback` reads the rollback deployment's `YUBIOS_SVN` when reachable and refuses the same way. |
| Image | `YUBIOS_SVN=1` in `/usr/lib/os-release`; `LABEL org.yubios.svn="1"` on the `rootfs` stage of all three Containerfiles. |

### 3.3 U-Boot and CI

`firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch` (`cmd/yubios_rollback.c`, `cmd/Kconfig`, `cmd/Makefile`) applies with `git apply --check` and `git am` on `8e7b49c7`. `yubios_rollback check [image_svn]` opens the PTA with `TEE_LOGIN_PUBLIC`, reads `GET_STATE` (falls back to `GET`) and:

| Case | Console | Result |
| --- | --- | --- |
| no TEE or `ITEM_NOT_FOUND` | `YUBIOS_ROLLBACK_SKIP backend=none reason=no-pta` | continue |
| `flags & 0x10` | `YUBIOS_ROLLBACK_SKIP backend=rk3399-rpmb reason=huk-unprovisioned` | continue (a RockPro64 never hangs here) |
| `flags & 0x20` | `YUBIOS_ROLLBACK_SKIP backend=rk3399-rpmb reason=rpmb-key-unprogrammed` | continue |
| `CONFIG_YUBIOS_FW_SVN < hw_index` | `YUBIOS_ROLLBACK_REFUSED backend=<name> svn= image_svn=` | `hang()` |
| PTA present but unreadable | `YUBIOS_ROLLBACK_ERR rc= tee_ret=` | `hang()` (fail closed) |
| otherwise | `YUBIOS_ROLLBACK_OK backend=<name> svn= image_svn= capacity=`, env `yubios_rollback_svn` | continue |

`ci_firmware-rk.yml`: sha256-pinned apply step on every Rockchip board; `CONFIG_CMD_YUBIOS_ROLLBACK=y` and `CONFIG_YUBIOS_FW_SVN=0` in the Rockchip fragment; `yubios_rollback check; ` right after `echo YUBIOS_TPM_OK; ` so the existing bootcommand regexes and the `tpm2 init` prefix still match; build asserts on `.config`, `nm u-boot` and the `u-boot.bin` string. New input `rollback_otp_fuse_unlock` (default `false`, rk3588 only, ceremony-only). rk3399 OP-TEE gets `CFG_YUBIOS_RK3399_SEFUSE_PTA=y` and `CFG_YUBIOS_RK3399_ROLLBACK_RPMB=y`; both OP-TEE builds get `CFG_YUBIOS_FW_SVN=0`. The conf.h guard requires `CFG_YUBIOS_RK_ROLLBACK 1` and a linked `yubios_rollback` symbol on rk3588 and refuses a stray `CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK 1`. The rk3399 SeFuse and RPMB checks arm themselves once `OPTEE_OS_REF` carries the Wave 3 PTA; until the Integrator bumps the ref they print a notice.

### 3.4 What stays off by default

`CFG_RPMB_WRITE_KEY`, `CFG_RPMB_TESTKEY`, `CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK`, `burn_otp_fuses`, `rollback_otp_commit` and `rollback_otp_fuse_unlock` all default off. No code path in the image or the firmware writes OTP or an RPMB key on boot.

## 4. Next hardware steps

| Step | Board | Irreversible |
| --- | --- | --- |
| Flash the Wave 3 firmware, boot, read `BETA_HW_PREFLIGHT` (`counter_state=otp-index=N/64`) and `YUBIOS_ROLLBACK_OK` on the UART | ROCK 5B | no |
| `sudo yubiOS-rollback-counter test-sim` | ROCK 5B | no (RAM only) |
| `sudo yubiOS-rollback-counter status` on RockPro64; expect `efuse1-unprogrammed` and U-Boot `reason=huk-unprovisioned` | RockPro64 | no |
| Re-run `yubiOS-enroll-backup` after the slot `9a` lane lands | ROCK 5B, then RockPro64 | slot `9a` overwrite only when the classifier allows it |
| `advance --confirm-otp-fuse` in a `rollback_otp_fuse_unlock` build | ROCK 5B | yes, attended, owner consent, after a `test-sim` pass |
| SeFuse HUK burn and RK3399 RPMB key | RockPro64 | yes; blocked on the program sequence, the program supply and RK3399 ROM secure boot |
