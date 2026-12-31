# OMN-46: RK3399 RPMB and RK3588 OTP anti-rollback counters

Date: 2026-12-16 (written 2026-12-17 UTC). Status: OS tooling ready, firmware series drafted, hardware proof pending. Linear `OMN-46` stays open. Decision record: ADR-038 in [docs/ADR.md](../docs/ADR.md).

Sources read for this spec, at the pinned refs used by `.github/workflows/ci_firmware-rk.yml` on `yubi-OS/yubiOS@4e39f66934bc`:

| Component | Ref | Files |
| --- | --- | --- |
| `yubi-OS/optee_os` | `OPTEE_OS_REF` `462e8e6793b9` (= `yubios` branch head) | `core/arch/arm/plat-rockchip/{conf.mk,sub.mk,platform_config.h,platform_rk3399.c,platform_rk3588.c}`, `core/drivers/rockchip_otp.c`, `core/kernel/otp_stubs.c`, `core/tee/tee_fs_key_manager.c`, `core/kernel/initcall.c` |
| `yubi-OS/arm-trusted-firmware` | `TFA_REF` `da738d5eae93` (the `yubios` branch head is `8d96428a33f9`, not the pinned ref) | `plat/rockchip/rk3399/drivers/secure/secure.{c,h}`, `plat/rockchip/rk3399/drivers/soc/soc.c`, `plat/rockchip/rk3588/drivers/secure/secure.c`, `plat/rockchip/rk3588/plat_sip_calls.c` |
| Linux (torvalds `master`) | | `drivers/nvmem/rockchip-otp.c`, `drivers/nvmem/rockchip-efuse.c`, `rk3399-base.dtsi`, `rk3588-base.dtsi`, `rk3588-rock-5b-5bp-5t.dtsi`, `include/dt-bindings/clock/rk3399-cru.h` |
| Rockchip vendor U-Boot (`rockchip-linux/u-boot` `next-dev`) | | `include/configs/rk3588_common.h`, `arch/arm/mach-rockchip/spl.c` (`fit_*_otp_rollback_index`) |
| RK3399 TRM V1.4 Part 1, Rockchip Secure Boot AppNote (via Bootlin, "Rockchip SoCs: a foray into eFuse territory") | | address map, ch. 16 eFuse, table 16-4 secure slave types, SeFuse layout |

## 1. Hardware record correction (ROCK 5B, `fvf50`)

An eMMC module has been fitted on the ROCK 5B the whole time. Every capture shows the same signature:

```
MMC:   mmc@fe2c0000: 1, mmc@fe2d0000: 2, mmc@fe2e0000: 0
Card did not respond to voltage select! : -110      (x3)
rpmb_get_dev_info:MMC device 0 init failed
```

(`refs/logs/fvf50-rk3588-latest-production-2026-12-16.log` L24, L38 to L41, L2655, L2669 to L2672.) Linux probes `sdhci-dwcmshc fe2e0000.mmc` and enumerates no card. CMD1 (voltage select) timing out on an enabled host is what a module with a bad or unseated board-to-board connection produces. The fix is mechanical: reseat the module and re-capture.

The preflight now says so. With the host enabled in the DT, probed in sysfs and no card under it, it reports `emmc_status=unreachable-or-unseated`, `rpmb_counter=no-rpmb-device` and `rpmb_policy=emmc-unreachable`. It prints `no-rpmb-device` only when no eMMC host is described at all.

## 2. Threat model

| Asset | Attacker | What the counter must give |
| --- | --- | --- |
| Minimum accepted firmware or OS version | Root on the running OS; anyone who can write the SD card or eMMC boot area; physical attacker with a UART and SD slot | The index never decreases, and the enforcing code cannot be replaced by an older image |

Two properties are needed and they come from different places:

1. **Monotonic storage.** RK3588 OTP gives it in silicon: a bit goes 0->1 once and never back. An eMMC RPMB write counter also only grows, but every authenticated data block behind it is only as safe as the RPMB key.
2. **A verifier the attacker cannot swap.** Only ROM-verified boot gives that. Without it, root writes an older loader to the boot media, the boot ROM runs it in the secure world, and it ignores the counter. On RK3588 this is `OMN-45` (OTP RSA hash words `0x270..0x277`, enable bits in word `0x8`). Until `OMN-45` lands, the OTP counter is an honest, tamper-evident record, and it is not yet an enforcement point.

The same reasoning sets the bar for a HUK. A HUK is secret only if no attacker-chosen code ever runs in the secure world. Without ROM-verified boot, any loader the boot ROM starts can read the secure OTP or secure eFuse. That holds on both SoCs.

## 3. Part A: RockPro64 (`rk3399`) RPMB counter

### 3.1 What the pinned firmware does

- `ci_firmware-rk.yml` builds OP-TEE with `PLATFORM=rockchip PLATFORM_FLAVOR=rk3399`, `CFG_INSECURE=y`, `CFG_RPMB_FS=y`, `CFG_RPMB_TESTKEY=n`, `CFG_RPMB_WRITE_KEY=n`, and TF-A `PLAT=rk3399 SPD=opteed` (`bl31` only, with the M0 `-Os` and 115200 baud seds).
- `plat-rockchip/sub.mk` compiles only `platform_rk3399.c` for `rk3399`. It maps `SGRF_BASE` (`0xff330000`) and implements `platform_secure_ddr_region()`. It has no `tee_otp_get_hw_unique_key()`.
- `core/kernel/otp_stubs.c` defines `__weak tee_otp_get_hw_unique_key()` that memsets 16 zero bytes, inside `#ifdef CFG_INSECURE`. With `CFG_INSECURE=y`, that stub is the `rk3399` HUK. With `CFG_INSECURE=n` and no strong symbol the link would fail.
- `rk3588` does not use the stub: `platform_rk3588.c` defines a strong `tee_otp_get_hw_unique_key()` (section 4.2).

### 3.2 RK3399 eFuse banks and the SGRF

| Bank | Base | Size | Clock / reset | Access |
| --- | --- | --- | --- | --- |
| EFUSE0 (NS eFuse) | `0xff690000` | 32 x 32 bits | `PCLK_EFUSE1024NS`, `CRU_CLKGATE_CON22` bit 14; `SRST_P_EFUSE_1024`, `CRU_SOFTRST_CON12` bit 7 | TRM table 16-4 "per configure" (SGRF chooses). Linux `efuse@ff690000` (`rockchip,rk3399-efuse`) reads it: `cpu-id@7` (16 bytes), leakage bytes `0x17..0x1b`, `wafer-info@1c` |
| EFUSE1 (secure eFuse) | `0xfffa0000` | 32 x 32 bits | `PCLK_EFUSE1024S`, `CRU_CLKGATE_CON22` bit 15; `SRST_P_EFUSE_1024S`, `CRU_SOFTRST_CON12` bit 8 | TRM table 16-4 "secure": fixed in hardware, no SGRF bit opens it. A normal-world read takes an SError (Bootlin reproduced the panic) |

EFUSE1 layout (Rockchip Secure Boot AppNote section 2): word 0 bits 0..7 security enable flags; words 1..15 reserved; words 16..23 SHA-256 of the RSA public key; words 24..30 reserved; word 31 write-lock bits. Rockchip documents no OEM words in EFUSE1.

Controller registers (Linux `rockchip_rk3399_efuse_read()`): `CTRL` `+0x0`, `DOUT` `+0x4`; address field bits `[25:16]` (`A_SHIFT 16`, `A_MASK 0x3ff`); `STROBSFTSEL` bit 9, `RSB` bit 7, `PD` bit 5, `PGENB` bit 3, `LOAD` bit 2, `STROBE` bit 1, `CSB` bit 0. Read: write `LOAD|PGENB|STROBSFTSEL|RSB`, then per word set `STROBE` plus the address, wait 1 us, read `DOUT`, clear `STROBE`; finish with `PD|CSB`. That EFUSE1 uses the same register interface is an assumption (the TRM describes both banks as the same array) to confirm with a read-only probe.

TF-A `secure_sgrf_init()` at the pinned ref writes `SGRF_SLV_SECURE_CON0_4(0..3)` (`SGRF_BASE + 0xe3c0 + 4n`) to `SGRF_SLV_S_WMSK | SGRF_SLV_S_ALL_NS` (every per-configure slave non-secure, EFUSE0 included) and `SGRF_SLV_SECURE_CON0_4(4)` to `SGRF_INTSRAM_S`. TF-A `v2.15` has no `rk3399` `efuse.c` and no eFuse SiP call. The bit that maps EFUSE0 inside `SLV_SECURE_CON0..3` is in TRM table 16-4 and is not in any source read here. Firewalling EFUSE0 would also make the Linux `efuse@ff690000` node take an SError, so it would have to be removed from the DT first.

### 3.3 Can `rk3399` get a real HUK?

Only with all of these, and none is in place:

1. **ROM-verified boot on RK3399.** EFUSE1 word 0 enable flags plus words 16..23 RSA hash, and a loader signed in Rockchip's format. Mainline U-Boot does not produce a signed `rk3399` idbloader, so this needs Rockchip's `rkbin` tooling. Without it, any SPL the boot ROM starts runs in the secure world and can read EFUSE1 (and EFUSE0).
2. **A secret in eFuse words the boot ROM does not use.** EFUSE1 words 1..15 and 24..30 are documented only as "reserved". Burning a random 128-bit secret there needs Rockchip's confirmation per word. EFUSE0 is not an option without a firewall: Linux already reads it, and its CPU ID is public.
3. **An attended per-chip burn** of that secret, with read-back.

The public CPU ID (`cpu-id@7`, readable by non-secure root) must never feed the HUK. Hashing it, or hashing zeros, yields a value anyone can compute, and an RPMB key derived from it can never be changed afterwards.

### 3.4 What is built now for `rk3399`

- OP-TEE patch `0003` (opt-in, default off): with `CFG_YUBIOS_RK3399_SEFUSE_HUK=y`, a strong `tee_otp_get_hw_unique_key()` reads four EFUSE1 words starting at `CFG_YUBIOS_RK3399_SEFUSE_HUK_WORD`. The word has no default (build error), and a preprocessor check keeps it inside 1..15 or 24..30. Blank words return `TEE_ERROR_NO_DATA` and log `YUBIOS_HUK status=unprovisioned`; OP-TEE then logs "Secure storage will not be available" (`tee_fs_init_key_manager()`, non-fatal initcall) and RPMB is never keyed. It never programs an eFuse and never falls back to zeros or EFUSE0.
- OS: `counter_backend=rk3399-rpmb`, `counter_state=blocked-zero-stub-huk` (or `blocked-unprovisioned-huk` once firmware publishes that). `enroll-rpmb.sh` exits 3 on `rk3399` even if firmware reports `provisioned-secure`, because the CI ceremony lane for `rk3399` is still refused at four gates.

## 4. Part B: ROCK 5B (`rk3588`) OTP counter

### 4.1 OTP map

The RK3588 OTP has a secure controller and a non-secure controller over one array, addressed in 32-bit words.

| Range (word index) | Owner | Source |
| --- | --- | --- |
| `0x008` | Secure boot status: `0x00ff` enable, `0x3000` RSA-4096 | OP-TEE `ROCKCHIP_OTP_SECURE_BOOT_STATUS_*`; vendor `OTP_SECURE_BOOT_ENABLE_ADDR 0x20` bytes |
| `0x020..0x027` | Firmware encryption key | vendor `OTP_FW_ENC_KEY_ADDR (0x20 * 4)` |
| `0x028..0x03f`, `0x068..0x06f` | OEM keys 0..3 | vendor `OTP_OEM_KEY{0..3}_ADDR` |
| **`0x054..0x055`** | **Anti-rollback, unary, 64 steps (this spec)** | vendor `OTP_UBOOT_ROLLBACK_OFFSET 0x150` bytes, `OTP_UBOOT_ROLLBACK_WORDS 2` |
| `0x104..0x107` | OP-TEE HUK (128 bits) | OP-TEE `ROCKCHIP_OTP_HUK_INDEX 0x104`, `_SIZE 0x4` |
| `0x270..0x277` | SHA-256 of the RSA ROTPK | OP-TEE `ROCKCHIP_OTP_RSA_HASH_INDEX`; vendor `OTP_RSA_HASH_ADDR 0x9c0` bytes |
| `0x300..0x3ff` | Non-secure window seen by Linux | Linux `rk3588_data`: `size 0x400`, `read_offset 0xc00`, `word_size 4`; cells `cpu-code@2`, `id@7`, leakage `0x17..0x1b`, `cpu-version@1c` |

Secure controller `OTP_S` at `0xfe3a0000` (OP-TEE maps 64 KiB secure): `AUTO_CTRL +0x04` (`index << 16 | count << 8 | cmd`, read 0, write 2), `AUTO_EN +0x08`, `PROG_DATA +0x10`, `DOUT +0x20..`, `INT_ST +0x84` (`RD_DONE` bit 1, `VERIFY` bit 2, `WR_DONE` bit 3, `ERROR` bit 4). `rockchip_otp_read_secure()` accepts at most 8 words per burst and indexes below `0x300`. `rockchip_otp_write_secure()` reads each word first, refuses any request that would clear a fused bit, and programs only the new 0->1 bits. Non-secure controller at `0xfecc0000` (Linux `otp: efuse@fecc0000`, `rockchip,rk3588-otp`, `/sys/bus/nvmem/devices/rockchip-otp0/nvmem`) has the same `AUTO_CTRL`/`AUTO_EN`/`DOUT0`/`INT_ST` layout and is read-only in Linux (`read_only = true`, no `reg_write`).

TF-A at the pinned ref has no RK3588 OTP SiP call: `plat/rockchip/rk3588/plat_sip_calls.c` only forwards to the common Rockchip SiP handler. OTP access stays inside OP-TEE.

The counter words sit in the secure range, so normal-world root cannot read them and cannot program them through Linux. Rockchip's vendor SPL uses the same words and the same encoding (`fit_read_otp_rollback_index()` sums `fls()` per word; `fit_write_otp_rollback_index()` writes `0xffffffff >> (32 - n)` per word), so a board moved to vendor tooling reads the same index.

### 4.2 HUK auto-fuse at the pinned ref

`platform_rk3588.c` `tee_otp_get_hw_unique_key()` reads words `0x104..0x107`; when all are zero it takes 16 bytes from `TRNG_S` (`0xfe398000`), rejects all-zero output and calls `rockchip_otp_write_secure()`. `tee_fs_init_key_manager()` asks for the HUK at boot, so any `rk3588` board that booted yubiOS OP-TEE with blank words has already had a HUK fused, without an explicit owner action. The preflight's `huk=otp-huk` on `fvf50` comes from a SoC table, so it does not show whether those words were fused by yubiOS firmware or were already set; Linux cannot read them.

OP-TEE patch `0001` makes this opt-in: `CFG_YUBIOS_RK_HUK_AUTOFUSE ?= n`. A blank HUK returns `TEE_ERROR_NO_DATA` and logs `YUBIOS_HUK status=unprovisioned`; boards whose HUK is already fused behave as before.

### 4.3 Counter encoding

Index `n` (0..64) is stored as `w0 = unary(min(n, 32))`, `w1 = unary(max(n - 32, 0))`, with `unary(k) = 2^k - 1` (`0xffffffff` for 32). Valid only if each word is of the form `2^k - 1` and `w1 == 0` unless `w0 == 0xffffffff`; anything else is `corrupt` and is never written over. A step from `m` to `n` programs `new & ~old` per word and is refused when `n < m`, `n > 64`, or `old & ~new != 0`. Example from `rotpk-preflight.sh --counter-dry-run 40 --counter-from 33`:

```
word 0x54: 0xffffffff -> 0xffffffff (program 0x00000000)
word 0x55: 0x00000001 -> 0x000000ff (program 0x000000fe)
```

64 steps is the documented capacity. Spending one step per security-relevant release (not per build) is the intended pace.

### 4.4 Firmware pieces (`yubi-OS/optee_os` series, drafted)

| Patch | Effect | Default |
| --- | --- | --- |
| `0001` gate OTP HUK auto-fuse | `CFG_YUBIOS_RK_HUK_AUTOFUSE`; logs `YUBIOS_HUK status=` | `n` (no OTP write) |
| `0002` OTP anti-rollback counter | `rk3588_rollback.c`: boot read and log `YUBIOS_ROLLBACK otp_index=N/64 words=W0,W1`; read-only PTA `8f3c1e2a-4b6d-4c1e-9a51-0e7b2d46c388` cmd 0 returns index, capacity and raw words; ceremony step only when `CFG_YUBIOS_RK_ROLLBACK_TARGET` > index | `TARGET=0`, `SIMULATION=y` |
| `0003` rk3399 SeFuse HUK | section 3.4 | `n` |

The series applies cleanly to `462e8e6793b9` and was regenerated with `git format-patch`. It has not been compiled yet: no aarch64 toolchain in this lane. The first CI build after the ref bump is the compile gate.

Proposed `ci_firmware-rk.yml` change (ships with the `OPTEE_OS_REF` bump, not before): inputs `huk_otp_ceremony` (bool, default false), `rollback_otp_target` (`0..64`, default `0`) and `rollback_otp_commit` (bool, default false). Any of them disables publish and Docker push and shortens artifact retention to 1 day. A target without `commit` builds the same ceremony in simulation. Both OP-TEE `make` calls pass `CFG_YUBIOS_RK_HUK_AUTOFUSE`, `CFG_YUBIOS_RK_ROLLBACK_TARGET` and `CFG_YUBIOS_RK_ROLLBACK_SIMULATION`; the `conf.h` guard fails the build if auto-fuse or a committed counter appears outside its ceremony; the manifest records `rollback_otp_target` and `rollback_otp_simulation`. The existing `burn_otp_fuses` (ROTPK) input stays separate, so a counter ceremony never burns the ROTPK and the reverse.

### 4.5 OS pieces (`yubi-OS/yubiOS`, ready)

- `rotpk-preflight.sh`: `emmc_status=`, `counter_backend=` (`rk3588-otp`, `rk3399-rpmb`, `rk356x-rpmb`), `counter_state=` (`otp-index=N/64`, `needs-secure-reader`, `otp-not-visible`, `corrupt`, `blocked-*-huk`, `rpmb-counter=N`), JSON `huk_status`, `counter_capacity`, `counter_writes_allowed: false`, and `--counter-dry-run N [--counter-from M | --counter-raw W0,W1]`. Firmware publishes the index through `/proc/device-tree/chosen/yubios,rollback-index` (big-endian u32) or `/run/yubiOS/rollback-counter`; until a reader exists the state is `needs-secure-reader`.
- `rollback-counter.sh`, linked as `/usr/bin/yubiOS-rollback-counter` by the `Containerfile` (`ln -sf`, like `yubiOS-upgrade`): `status [--json]`, `plan`, `ceremony`; `write`, `burn`, `fuse`, `commit`, `increment` exit 3.
- Tests: `tests/unit/test-rollback-counter.bats` (14 cases) and the updated `tests/unit/test-firmware-rpmb-and-rotpk.bats`.

## 5. Ceremony steps (owner-attended, per chip)

ROCK 5B OTP counter:

1. Boot normal firmware with patch `0002`. Capture `YUBIOS_ROLLBACK otp_index=M/64 words=W0,W1` on UART. Expect `0/64 words=0x00000000,0x00000000` on a board that never ran vendor SPL rollback.
2. `yubiOS-rollback-counter plan N --raw W0,W1`. It must print only 0->1 bits.
3. Rehearse: dispatch `rollback_otp_target=N`, `rollback_otp_commit=false`. Flash it attended; the log shows the plan and `simulation: no OTP bit was programmed`.
4. Only with Jenny's explicit go for that chip: dispatch `rollback_otp_target=N`, `rollback_otp_commit=true`. Flash attended, boot once, confirm `otp_index=N/64`.
5. Flash the normal firmware back. It reads and logs the index and never fuses.

ROCK 5B eMMC RPMB (separate, after the module enumerates): reseat the module, confirm a card on `fe2e0000`, run `yubiOS-enroll-rpmb`, then the existing CID-pinned ceremony.

RockPro64: no ceremony. Section 3.3 lists the preconditions.

## 6. Ready now vs gated

| Piece | State |
| --- | --- |
| Hardware record (ROCK 5B module fitted, `-110` likely unseated) | Corrected in docs and preflight output |
| Preflight `emmc_status` / `counter_*` / dry-run, `yubiOS-rollback-counter`, bats | Ready: 50/50 on the current workflow, 52/52 with the proposed workflow diff |
| OP-TEE `0001` HUK auto-fuse gate | Drafted, applies cleanly, compile pending, then `OPTEE_OS_REF` bump |
| OP-TEE `0002` OTP counter read, log and PTA | Same; read path needs a boot log on `fvf50` |
| Userspace PTA reader that writes `/run/yubiOS/rollback-counter` | Implemented 2026-12-20 (Wave 3 lane 3): `usr/lib/yubiOS/tee-rollback-pta.py` + `yubiOS-rollback-check.service`; see [fvf52b-fvf53 refs](fvf52b-fvf53-slot9a-otp-rpmb-2026-12-20.md) |
| Zero-burn PTA simulation (`yubiOS-rollback-counter test-sim`) | Implemented 2026-12-20; needs the Wave 3 `OPTEE_OS_REF` bump for `SIM_ADVANCE`/`SIM_RESET` on hardware |
| OS SVN gate (`YUBIOS_SVN`, `org.yubios.svn`, U-Boot `yubios_rollback check`) | Implemented 2026-12-20; `CONFIG_YUBIOS_FW_SVN=0`, `YUBIOS_SVN=1` |
| RK3399 SeFuse STATUS/PROBE reader and live `huk-status` | Implemented 2026-12-20 on the OS side; firmware PTA lands with the `optee_os` Wave 3 lane |
| OTP counter increment | Gated: per-chip owner consent, rehearsal first, ideally after `OMN-45` |
| RK3588 HUK ceremony on a blank-OTP board | Gated: per-chip owner consent |
| RK3399 secret HUK and RPMB key | Blocked: needs RK3399 ROM secure boot, Rockchip confirmation of usable SeFuse words, a per-chip burn |
| ROCK 5B eMMC RPMB proof | Blocked on reseating the module |

## 7. Open questions

- Which bit of `SGRF_SLV_SECURE_CON0..3` gates EFUSE0 (RK3399 TRM table 16-4)? Only matters if EFUSE0 is ever firewalled.
- Does EFUSE1 share EFUSE0's `CTRL`/`DOUT` layout? Settle with a read-only OP-TEE probe of word 0 and words 16..23 on a board whose SeFuse is known blank.
- Were `fvf50` OTP words `0x104..0x107` fused by yubiOS firmware on first boot? The patch `0001` boot log answers it (`YUBIOS_HUK status=provisioned-otp` vs `unprovisioned`).
- Does any Rockchip boot ROM path read words `0x54..0x55` on RK3588? The vendor SPL does; the boot ROM is not documented to.
