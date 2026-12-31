# Architecture Decision Records - yubiOS

Last reviewed: 2026-11-17

## ADR-001: U2F/HSM as TPM replacement

**Status:** Accepted

**Context:** Most secure-boot / disk-encryption stacks assume a TPM 2.0 chip.
TPMs are OEM-controlled, soldered to specific motherboards, and can be provisioned
with vendor keys the user never sees.

**Decision:** Use the U2F/HSM 5 series as the sole trust anchor.

**Rationale:**
- Hardware-bound key material that travels with the user, not the board
- Open specification (FIDO2/CTAP2, PIV/PKCS#11, OATH)
- Touch-required by default -- no silent decryption
- User-generated keys: no OEM or manufacturer trust chain

**Trade-offs:**
- Lost U2F/HSM = locked out without recovery key; document recovery in ONBOARDING.md
- Single point of failure; recommend enrolling a backup U2F/HSM
- FIDO2 credentials are device-bound; cannot be backed up cryptographically

---

## ADR-002: Secure Boot signing via PIV (CCID), not FIDO2 (hidraw)

**Status:** Accepted (amended 2026-10-11 / 2026-10-17 / 2026-11-12: PIV slot `9a`)

**Context:** The user wants U2F/HSM /dev/hidraw* interfaces throughout.
Secure Boot UKI signing requires an asymmetric signing operation with a
certificate that can be enrolled in the UEFI Secure Boot `db`.

**Decision:** Use U2F/HSM PIV slot `9a` (PIV Authentication) via PKCS#11 for the
owner Secure Boot chain: the self-signed `PK`, the `KEK` and `db` certificates, and
UKI signing all come from the slot `9a` key (RSA-2048, PIN policy ALWAYS, touch
policy ALWAYS). Interface: CCID (USB smartcard), not hidraw. The slot is used for
signing only; owner keys only, never CI keys. The implementation is
`usr/lib/yubiOS/enroll-sb.sh` (PR #318, merged 2026-10-17), which refuses to run
unless slot `9a` holds an RSA-2048 key, builds PK/KEK/db from it in setup mode,
and verifies each signature against `db.crt`.

**Historical note:** Early Phase 0 drafts of this ADR (and docs that copied it)
named PIV slot `9c` (Digital Signature). The owner chose slot `9a` on 2026-10-11,
PR #318 landed it in `enroll-sb.sh` on 2026-10-17, and this ADR was brought into
line on 2026-11-12 (OMN-83, closing the "ADR-002 still names slot 9c" drift noted
under `B-OWNER-KEYS`). Any remaining slot `9c` reference in Secure Boot context is
stale and should be corrected to `9a`.

**Why slot `9a` over `9c`:**
- One owner key, one PIN-and-touch ceremony: `9a` already carries the owner's PIV
  identity, so the Secure Boot chain does not need a second slot minted and backed
  up separately.
- `enroll-sb.sh` enforces PIN policy ALWAYS and touch policy ALWAYS on the slot,
  which removes the practical difference that made `9c` attractive (its
  always-PIN default for signatures).
- UEFI needs RSA keys; the script checks for RSA-2048 before any enrollment step,
  so the slot choice and the algorithm floor are verified in one place.

**Signing toolchain:** Use `systemd-sbsign` (systemd v257+; yubiOS base is now pinned to v261+, see ADR-015 and ADR-016) via `--key pkcs11:...` pointing at slot `9a`.
This replaces legacy `sbsigntools` (`sbsign --engine pkcs11`). Both speak PKCS#11;
systemd-sbsign integrates tighter with the UKI pipeline and is now the upstream default.

**Why not FIDO2 for signing:**
- FIDO2 HMAC-secret CAN wrap a signing key (key encrypted on disk, FIDO2
  derives the AES key), but neither `sbsign` nor `systemd-sbsign` support this path natively.
- PIV/PKCS#11 is directly supported and battle-tested in all signing tools.
- Source: https://developers.yubico.com/yubico-piv-tool/

**Future:** A fully hidraw-only signing path (FIDO2 HMAC-secret wrapping a
Secure Boot key) is tracked in TODO.md. `age-plugin-fido2-hmac` is a candidate.

**Consequence:** Users need `pcscd` running for PIV ops. On 2026-11-17 (`fvf11-4f6f49f9.new`, `fvf12-948afc8e.new`), the attended PIV slot `9a` ceremony completed on the physical Radxa ROCK 5B (`rk3588`): `enroll-sb.sh` generated `PK`, `KEK`, and `db`, enrolled them into OP-TEE StandaloneMM (`SetupMode: 1 -> 0`), re-signed all 3 ESP EFI binaries (`systemd-bootaa64.efi`, `BOOTAA64.EFI`, and the composefs UKI), and rebooted under enforcing UEFI Secure Boot (`secureboot: Secure boot enabled`, `Kernel is locked down from EFI Secure Boot mode`), retiring `B-OWNER-KEYS` (`OMN-171` Done, `OMN-47` Done).

```bash
ykman config usb --enable FIDO --enable CCID
ykman piv keys generate -a RSA2048 --pin-policy ALWAYS --touch-policy ALWAYS 9a slot9a-pub.pem
```


**Amendment (2026-07-28):** Reviewed against today's `docs/BLOCKERS.md` — no blocking
blockers retired today affect this ADR. The `systemd v257+` floor in the signing-toolchain
line above is the correct `systemd-sbsign` minimum (per ADR-008, sbsign landed in v257 in
Dec 2024); the yubiOS base remains pinned to v261 per ADR-015/ADR-016. This PR completes
the v257→v261 doc-sync flagged in `RECENT_ACTIVITY.md` (2026-07-08 entry); no further
swap is needed in this ADR.

**Amendment (2026-11-12, OMN-83):** Slot `9c` -> slot `9a` for the owner PK/KEK/db
chain and UKI signing, matching the 2026-10-11 owner decision and PR #318
(2026-10-17, `usr/lib/yubiOS/enroll-sb.sh`). The early-draft slot `9c` wording is
kept above as a historical note.

**Amendment (2026-12-14, OMN-210): dual-certificate `db` for the backup U2F/HSM.**
The owner `db` and `KEK` become two-entry EFI signature lists under `OWNER_GUID`: the
primary PIV slot `9a` certificate plus the backup key's slot `9a` certificate. Each is
written as a full replace, signed by the primary `KEK` (for `db`) or `PK` (for `KEK`),
with an authenticated-variable timestamp strictly newer than `.sb-auth-time`. `PK` stays
primary-only. With the primary key lost, the backup key can sign UKIs and authorize `db`
changes, and rotating `PK` takes a Setup Mode re-enrollment. On boards with volatile
StandaloneMM, the ESP copies of `db.auth` and `KEK.auth` in `EFI/yubiOS/secureboot/` are
the persistence anchor until OMN-46 lands (see the ADR-020 amendment). `yubiOS-enroll-backup`
drives this enrollment; `yubiOS-verify-backup` checks it without writing.
Replay rejection is proven within one power cycle (`SB_LOCKDOWN_OK`); rejection across
power loss is bounded by ESP integrity until StandaloneMM runs on RPMB.

<last-reviewed-against-blockers>2026-11-12</last-reviewed-against-blockers>
---

## ADR-003: LUKS2 + FIDO2 via systemd-cryptenroll (no TPM)

**Status:** Accepted

**Decision:** Disk encryption uses LUKS2 with `systemd-cryptenroll --fido2-device=auto`.
No TPM slot is enrolled.

**Rationale:**
- FIDO2 credential (HMAC-secret extension) stored in LUKS2 token header -- no TPM needed
- Disk unlockable on any machine with the U2F/HSM (TPM-bound disks are board-locked)
- Touch required at every boot -- prevents silent decryption
- FIDO2 enrollment does NOT bind to PCR hash values, so OS updates never require
  re-enrollment (unlike TPM2 PCR-hash policies which break on every kernel/initrd change)
- Source: https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptenroll.html

**v261 review (2026-07-11):** No regressions for this ADR. `systemd-cryptenroll --fido2-device=auto` and `--fido2-with-client-pin=yes` are unchanged. New or reviewed systemd items tracked in ADR-016 (`ConditionSecurity=measured-os`, `RestrictFileSystemAccess=`, `systemd-tpm2-swtpm.service`, and the existing `RestrictFileSystems=` hardening control) do not affect the disk-unlock path.

**PIN policy:** `--fido2-with-client-pin=yes` is the default in yubiOS.
Requires FIDO2 PIN + touch at boot. Strongest available option without biometrics.

**Recovery key:** `systemd-cryptenroll --recovery-key` MUST be enrolled alongside
FIDO2. This is the only escape hatch if the U2F/HSM is lost or damaged.
Print the recovery key and store it physically offline.

**Boot phase binding (TPM-present systems only):** On hardware with a TPM (or the
yubiOS-owned ARM64 fTPM, ADR-018), the DEK can also be sealed to PCR 11 phase
word `initrd-enter`; once `initrd-leave` is measured it can no longer be unsealed from
userspace, protecting against post-boot extraction. On the no-TPM configuration this
layer does not apply: FIDO2 hmac-secret has no PCR-sealing mechanism, and the
post-boot guarantee rests on the key never being stored at rest (it is derived per-boot
from the U2F/HSM with PIN + touch). This is consistent with the no-PCR-binding rationale
above, which concerns PCR *hash* policies; phase-word sealing is a separate, optional,
TPM-dependent layer.

**Dracut:** The `fido2` dracut module must be enabled for FIDO2 unlock at boot.
This ships in `usr/lib/dracut.conf.d/50-yubiOS-fido2.conf`.


**Amendment (2026-07-28):** Reviewed against today's `docs/BLOCKERS.md` — no blocking
blockers retired today affect this ADR. The 2026-07-11 v261 review note above remains
accurate: no FIDO2/U2F/HSM regressions from v257 → v261 affect the
`systemd-cryptenroll --fido2-device=auto` / `--fido2-with-client-pin=yes` paths used by
this ADR. This PR completes the v257→v261 doc-sync flagged in `RECENT_ACTIVITY.md`
(2026-07-08 entry).

<last-reviewed-against-blockers>2026-07-28</last-reviewed-against-blockers>
---

## ADR-004: ed25519-sk resident keys for SSH

**Status:** Accepted

**Decision:** SSH uses `ed25519-sk` with `-O resident` (discoverable credentials).

**Rationale:**
- Private key never leaves U2F/HSM; only a credential ID + public key stub on disk
- `-O resident` stores the key in U2F/HSM internal FIDO2 storage (limited slots)
- `ssh-keygen -K` can regenerate the stub on a new machine from the U2F/HSM alone
- `-O verify-required` forces FIDO2 PIN on every SSH use (stronger than touch-only)
- Source: https://www.openssh.com/txt/release-8.2 (OpenSSH 8.2 FIDO2 support)
- Source: libfido2 v1.16.0, hidraw communication verified

**Requires:** OpenSSH >= 8.2, libfido2 >= 1.10, U2F/HSM firmware >= 5.2.3 for ed25519-sk

---

## ADR-005: pam-u2f >= 1.3.1 required (CVE-2025-23013)

**Status:** Accepted

**Decision:** pam-u2f is used for sudo and login. Minimum version 1.3.1.

**Rationale:**
- CVE-2025-23013: partial authentication bypass in pam-u2f < 1.3.1
- Source: https://www.yubico.com/support/security-advisories/ysa-2025-01/
- `auth required pam_u2f.so` (not `sufficient`) -- U2F/HSM touch always needed
- `authfile=/etc/yubico/u2f_keys` centralises enrolled keys for easier audit

**Recovery:** If U2F/HSM is lost, boot to emergency shell (add `rd.break` karg),
mount rootfs, comment out pam_u2f line in /etc/pam.d/sudo.

---

## ADR-006: Both mkosi and bootc build paths

**Status:** Accepted

**Decision:** Provide both `mkosi.conf` (particleos ethos) and `Containerfile` (bootc design).

**Rationale:**
- mkosi path: UKI with embedded verity, signed at build time, particleos-style offline build
- bootc path: OCI image, day-2 upgrades via `bootc upgrade`, registry-pull workflow
- Both consume the same `usr/` overlay tree; identical runtime behavior
- Maintainers can choose based on deployment model

**mkosi produces:** signed UKI `.efi`, dm-verity root, composefs image
**bootc produces:** OCI image deployable via `bootc install to-filesystem`

---

## ADR-007: composefs + dm-verity for immutable root

**Status:** Accepted

**Decision:** Use composefs over a dm-verity-checked erofs partition for the
read-only root filesystem, following the particleos pattern.

**Rationale:**
- composefs provides a cryptographically-verified directory tree via fs-verity
- erofs backing store is signed by systemd-repart's verity support
- Roothash is embedded in the UKI kernel cmdline at build time -- tampering is
  detected before any userspace runs
- Fully compatible with bootc day-2 upgrades: each new OCI layer produces a
  new erofs+verity pair; old layers are garbage-collected

**Implementation:**
- dracut: `add_dracutmodules+=" composefs dm-verity"` in 51-yubiOS-composefs.conf
- repart: `Type=root` + `Verity=data` + matching `Type=root-verity` in 50-yubiOS-root.conf
- mkosi: `Verity=signed` already set in mkosi.conf

**Source:** https://github.com/containers/composefs

---

## ADR-008: systemd-sbsign over legacy sbsigntools

**Status:** Accepted

**Context:** Two tools can sign UEFI PE binaries (UKIs) via PKCS#11: legacy `sbsign`
(sbsigntools project) and `systemd-sbsign` added in systemd v257 (Dec 2024).

**Decision:** Use `systemd-sbsign` as the UKI signing tool going forward.

**Rationale:**
- `systemd-sbsign` is maintained inside the systemd tree -- same release cycle, same
  PKCS#11 integration, co-developed with `ukify` and the unified kernel image pipeline
- Supports `--key pkcs11:slot=0;id=02` (U2F/HSM PIV slot 9c) natively
- Generates and verifies PCR 11 signatures in one step (`--pcr-private-key` /
  `--pcr-public-key`) alongside the SecureBoot signature -- no separate invocations
- Upstream mkosi switched its signing backend to `systemd-sbsign` in v25+
- Source: https://www.freedesktop.org/software/systemd/man/latest/systemd-sbsign.html
- Source: https://0pointer.net/blog/announcing-systemd-v257.html

**Migration:** Replace any `sbsign --engine pkcs11 --key ...` invocations in
FinalizeScripts and CI with `systemd-sbsign --key pkcs11:... --certificate cert.pem`.

**Consequence:** Requires systemd >= 257. yubiOS base is now pinned to v261 (ADR-015/ADR-016); Debian Trixie ships systemd 257.x.

---

## ADR-009: systemd-homed for per-user LUKS2+FIDO2 home directories

**Status:** Accepted

**Context:** Traditional Linux home directories rely on system-wide FDE for data protection.
This means all users share one encryption key; any system compromise exposes all user data,
and data is readable whenever the system is unlocked -- including during suspend.

**Decision:** Use systemd-homed for all user home directories. Each home is an independent
LUKS2-encrypted volume unlocked by the user's own U2F/HSM FIDO2 credential.

**Rationale:**
- Per-user encryption: user data cryptographically inaccessible even when system is running
  but the user is not logged in
- Suspend security: homed locks (flushes LUKS2 keys) before system suspend; resumes only
  after U2F/HSM re-authentication -- key never sits in RAM during suspend
- Portable homes: LUKS2 volume is a self-contained file; can migrate between machines with
  `homectl adopt` without re-encryption
- Dynamic UID assignment at login via uidmap mounts -- no fixed UID conflicts across machines
- Source: https://0pointer.net/blog/authenticated-boot-and-disk-encryption-on-linux.html
  (section: How to Encrypt/Authenticate the User's Home Directory)

**Implementation:**
- `homectl create --fido2-device=auto <user>` at first boot (enrollment wizard step)
- Backup token: `homectl update --fido2-device=auto <user>` for second U2F/HSM
- Signing key management (v258+): `homectl add-signing-key <user>` for portable home
  migration between machines
- btrfs is required for the home volume filesystem (online resize support)

**v258 additions used:**
- `homectl add-signing-key` -- enroll FIDO2 signing key for portable home across machines
- `homectl adopt` -- import an existing home onto a new machine
- `homectl list-signing-keys` -- audit enrolled keys

---

## ADR-010: Discoverable Partitions Specification (DPS) - no /etc/fstab

**Status:** Accepted

**Context:** Traditional Linux installations encode mount points in /etc/fstab, which lives
inside the root filesystem -- creating a circular dependency (you need the root fs to know
where the root fs is). Boot loader configs duplicate this information, creating drift.

**Decision:** Partition all yubiOS disks using GPT partition type UUIDs from the
Discoverable Partitions Specification. Ship no /etc/fstab. Let systemd-gpt-auto-generator
handle all mount discovery at boot.

**Rationale:**
- DPS UUIDs are self-describing: partition type encodes role (/usr, root, home, swap,
  ESP, verity data, verity sig) and architecture -- no external config needed
- Same disk image boots on bare metal, in a VM, and in a systemd-nspawn container with
  zero configuration changes -- all three entry points understand DPS
- systemd-dissect, systemd-repart, systemd-nspawn, systemd-gpt-auto-generator all consume
  DPS natively; the same toolset handles image introspection, provisioning, and booting
- A/B versioning is encoded in GPT partition labels (`yubiOS_0.8`) -- strverscmp() picks
  the newest automatically in every tool that dissects the image
- Source: https://systemd.io/DISCOVERABLE_PARTITIONS
- Source: https://0pointer.net/blog/the-wondrous-world-of-discoverable-gpt-disk-images.html

**Partition layout (shipped image):**

```text
(1) ESP              - systemd-boot + UKI
(2) /usr A           - erofs, immutable, Verity-protected, label: yubiOS_<ver>
(3) /usr A verity    - Merkle tree data
(4) /usr A sig       - PKCS#7 signature of Verity root hash
```

**Created on first boot by systemd-repart:**

```text
(5-7) /usr B + verity + sig  - initially _empty, filled on first update
(8)   root fs                - LUKS2 btrfs, U2F/HSM FIDO2 enrolled
(9)   home fs                - integrity-protected, systemd-homed per-user LUKS2
(10)  swap                   - encrypted
```

---

## ADR-011: FIDO2 HMAC-secret enrollment survives OS updates (vs TPM2 PCR re-enrollment)

**Status:** Accepted

**Context:** When using TPM2 PCR-hash policies for LUKS2 unlock, every kernel, initrd, or
boot configuration change produces new PCR values -- invalidating the existing enrollment.
Users must re-enroll the LUKS2 volume after every OS update, or pre-enroll future PCR
values using signed PCR policies (complex, distribution-dependent).

**Decision:** yubiOS uses FIDO2 HMAC-secret for all LUKS2 enrollments and does NOT bind
to TPM PCR hash values. Updates require zero re-enrollment.

**Rationale:**
- FIDO2 HMAC-secret produces a deterministic key from (credential_id, salt, PIN) --
  this key is independent of what OS or kernel version is running
- Updating the UKI, rebuilding the initrd, or changing kernel args has no effect on
  the LUKS2 token -- it will still unlock on next boot with the same U2F/HSM + PIN
- Contrast with TPM2 PCR policies: PCR 11 changes on every UKI rebuild (different hash);
  the enrolled DEK is inaccessible unless the PCR policy is updated ahead of each update
- The signed PCR policy approach (Brave New Trusted Boot World, 2022) does solve the
  update problem for TPM2, but requires a distribution-maintained signing infrastructure;
  FIDO2 achieves the same update-survivability with hardware possession as the proof
- Source: https://0pointer.net/blog/unlocking-luks2-volumes-with-tpm2-fido2-pkcs11-security-hardware-on-systemd-248.html
- Source: https://0pointer.net/blog/brave-new-trusted-boot-world.html

**Trade-off:** FIDO2 does not verify *which OS* is running before releasing the key --
the disk will unlock if the correct U2F/HSM is present regardless of the boot environment.
This is a conscious trade-off: the U2F/HSM's physical possession requirement provides the
equivalent protection, and it avoids OEM/distribution trust dependencies.

---

## ADR-012: systemd-repart for first-boot partitioning (no traditional installer)

**Status:** Accepted

**Context:** Traditional OS installation involves running an installer that provisions
partitions, generates encryption keys, and configures the system -- before the first real
boot. This means cryptographic keys are generated outside the target device, creating
opportunities for leakage during manufacturing or distribution.

**Decision:** yubiOS ships a minimal disk image (ESP + /usr A only). All remaining
partitions are created and encrypted by systemd-repart running from the initrd on first boot.
Cryptographic key material for the root filesystem is generated on the target device and
never leaves it.

**Rationale:**
- First-boot key generation: LUKS2 root fs key is created by systemd-repart on the target
  device; never exists on the build host or in transit
- Live image = installer image: `dd` the shipped image to a USB stick, it IS the installer;
  no separate installer artifact needed
- Adaptive sizing: systemd-repart reads the physical disk size and sizes the root fs
  partition to fill available space -- no fixed-size pre-allocation
- Factory reset is the inverse: systemd-repart erases partitions 8-10 on next boot and
  recreates them with fresh keys (triggered via EFI variable or kernel argument)
- Source: https://0pointer.net/blog/fitting-everything-together.html
- Source: https://www.freedesktop.org/software/systemd/man/latest/systemd-repart.html

**Implementation:**
- `usr/lib/repart/` directory contains partition definitions
- `bootc/install/` config passes `--repart-offline` to systemd-repart
- U2F/HSM FIDO2 enrollment runs from the `yubiOS-enroll.service` on first console login
  after repart creates the LUKS2 volume

---

## ADR-013: A/B updates via systemd-sysupdate + Boot Assessment counters

**Status:** Accepted

**Context:** OS updates are the most dangerous system operation: a failed update can render
a device unbootable. yubiOS needs atomic, rollback-capable updates that degrade gracefully
on failure without requiring user intervention.

**Decision:** Use systemd-sysupdate for A/B partition updates with Boot Assessment
counters embedded in UKI filenames.

**Mechanism:**
- Each update downloads 4 artifacts: new /usr partition, its Verity data partition,
  its PKCS#7 signature partition, and a new UKI into the ESP
- The new UKI filename includes a boot counter: `yubiOS_0.9+3`
- systemd-boot decrements the counter on each boot attempt. If the counter reaches zero,
  that UKI is excluded from the boot menu and the system falls back to the previous version
- On successful boot, userspace calls `bootctl set-boot-good` to strip the counter
  (marking the entry permanently good)
- Version selection is automatic: `strverscmp()` on partition labels and UKI filenames;
  newest version is always preferred without manual intervention

**Source:** https://systemd.io/AUTOMATIC_BOOT_ASSESSMENT
**Source:** https://0pointer.net/blog/fitting-everything-together.html

**Consequence:**
- The `yubiOS-upgrade.service` unit must call `bootctl set-boot-good` after verifying
  a successful boot (network up, key services healthy)
- Rollback is automatic if the counter hits zero -- but active monitoring should alert on
  rollback events so regressions are caught before affecting all deployed instances

---

## ADR-014: Rootless Docker (Docker Buildx) over rootless Podman

**Status:** Accepted

**Context:** The build pipeline needs a rootless container build tool. Both Podman and
Docker Buildx can build OCI images without root. The project already depends on Docker Buildx
for Build Policies enforcement (`docker buildx bake --file yubiOS-bake.hcl ...`)
per the OPA/Rego supply-chain strategy. Carrying two separate container runtimes -- Podman
for builds, Docker Buildx for policy enforcement -- adds redundant tooling and an extra
surface in the trust chain.

**Decision:** Use rootless Docker Buildx as the sole container build
runtime. Remove Podman from the build dependency chain.

**Rationale:**
- **One dependency, not two.** Every tool that processes the image before signing is an
  attack surface. Collapsing to a single runtime means a single audit target.
- **Build Policies require Buildx.** OPA/Rego Build Policies (`--policy`) are a
  Docker Buildx / BuildKit feature. Podman's Buildah backend has no equivalent.
- **Native provenance and SBOM.** Buildx's `--attest type=provenance,mode=max` and
  `--attest type=sbom` generate SLSA provenance at build time in one flag.
- **Uniform install path.** The runtime command for installing yubiOS to disk is already
  Docker-CLI/bootc-oriented.
- **daemonless trade-off accepted.** Docker requires a daemon (`dockerd`) or Docker-in-Docker
  in CI. This overhead is accepted in exchange for the unified toolchain above.

**Migration:** Replace all `podman build` invocations with `docker buildx bake` targets and
all `podman run` with `docker run`. The `Containerfile` syntax is identical.

**Source:** https://docs.docker.com/build/policies/intro/
**Source:** https://docs.docker.com/build/attestations/

---

## ADR-015: fedora-bootc:45 as pinned-digest base image

**Status:** Accepted

**Context:** The Containerfile previously used `quay.io/fedora/fedora-bootc:latest` -- a
mutable tag that silently pulls different content on each build.

**Decision:** Pin the base image by digest and use [PINNED.md](../PINNED.md) as the live source of truth for the current digest.

**Rationale:**
- **Reproducibility.** A SHA256 digest is content-addressed and immutable.
- **Self-consistency.** Brings the Containerfile into compliance with `yubiOS.rego`.
- **Systemd version guarantee.** The selected base must satisfy the systemd features required by current docs.
- **fedora-bootc is the right base.** It is purpose-built for bootc deployments.

**Digest update policy:**
- Digest MUST be updated via tooling or a reviewed manual bump when a new Fedora 45 point release is published.
- Before bumping: verify the new digest still ships required floors, including systemd target, pam-u2f >= 1.3.1, OpenSSL 3.5+, and relevant Go TLS support.
- Never revert to a mutable tag (`:latest`, `:45`) without a digest suffix.
- When Fedora 46 is released and stable, open a separate ADR amendment to bump the major version.

**Amendment (2026-07-07):** Historical digests in this ADR are not current pins. Do not copy digests from ADR text; [PINNED.md](../PINNED.md) is the single source of truth.

**Amendment (2026-07-11):** The planning cycle removed old README/TODO language that treated run-specific digests as evergreen. Future docs should cite [PINNED.md](../PINNED.md) rather than embedding digest examples unless they are explicitly marked as historical evidence.

---

## ADR-016: systemd v261 adoption and yubiOS impact

**Status:** Accepted

**Context:** systemd v261 shipped in June 2026. Several features affect yubiOS architecture: a new software TPM service for VM coverage, a security condition for measured-boot units, a new filesystem access primitive, a native OS installer, and live-update/kexec state handover. The 2026-07-11 research cycle corrected one earlier wording issue: `RestrictFileSystems=` is not the v261 addition. `RestrictFileSystemAccess=` is.

**Decision:** Track and adopt the following v261 features for yubiOS where they match the threat model. Keep existing controls such as `RestrictFileSystems=` in the hardening toolbox, but do not misattribute their version floor.

### v261 Feature 1: `systemd-tpm2-swtpm.service` - software TPM for VMs

**What it is:** A service that starts IBM's `swtpm` software TPM emulator and exposes it to the system.

**yubiOS action (CI):**
- Use TPM emulation to exercise measured-boot paths in CI without physical hardware.
- yubiOS itself still uses U2F/HSM FIDO2 for secrets (ADR-003 unchanged).
- bcvk DirectBoot cannot rely on an in-guest service for `/dev/tpm0`; the shipped route is host-side QEMU vTPM attachment through `swtpm`, `-tpmdev emulator`, and architecture-aware `tpm-tis`/`tpm-crb` devices.

**Source:** https://github.com/systemd/systemd/releases/tag/v261

### v261 Feature 2: `ConditionSecurity=measured-os`

**What it is:** A unit condition that is true only when the running OS has full measured-boot semantics.

**yubiOS action:** Add `ConditionSecurity=measured-os` to services that must refuse to run on an unmeasured boot, especially enrollment and first-boot validation paths.

```ini
[Unit]
ConditionSecurity=measured-os
```

**Source:** https://github.com/systemd/systemd/releases/tag/v261

### v261 Feature 3: `RestrictFileSystemAccess=` plus existing `RestrictFileSystems=`

**Correction (2026-07-11):** Earlier text in this ADR and related docs described `RestrictFileSystems=` as a new v261 feature. That was inaccurate. `RestrictFileSystems=` is the existing `systemd.exec(5)` BPF-LSM filesystem-type limiter. systemd v261 introduced `RestrictFileSystemAccess=`, a separate filesystem access primitive.

**yubiOS action:**
- Use `RestrictFileSystems=` when a service should be limited by filesystem type and the kernel has BPF LSM support.
- Evaluate `RestrictFileSystemAccess=` separately during the next unit-hardening audit after confirming distro availability and syntax.
- Do not block `RestrictFileSystems=` usage on a systemd v261 floor; block it on the actual systemd/kernel support it needs.

**Sources:**
- https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- https://github.com/systemd/systemd/releases/tag/v261

### v261 Feature 4: `systemd-sysinstall` - native text-based OS installer

**What it is:** A native installer that orchestrates `systemd-repart`, `bootctl`, and `systemd-creds` via Varlink.

**yubiOS context:** ADR-012 already uses systemd-repart for first-boot partitioning. `systemd-sysinstall` confirms the design direction and may become useful for guided install UX, but it is not required for the current single-image model.

### v261 Feature 5: Live Update / Kexec Handover (LUO/KHO)

**What it is:** PID1 support for carrying FD store state, service state, and credentials across kexec.

**yubiOS context:** A/B partition updates via systemd-sysupdate and Boot Assessment remain the baseline. LUO/KHO is worth tracking for server/appliance deployments.

**Minimum version notes:**

| Feature | Min version / requirement |
|---|---|
| `systemd-tpm2-swtpm.service` | 261 |
| `ConditionSecurity=measured-os` | 261 |
| `RestrictFileSystemAccess=` | 261 |
| `systemd-sysinstall` | 261 |
| `FileDescriptorStorePreserve=yes` | 261 |
| `RestrictFileSystems=` | Existing `systemd.exec(5)` control; requires BPF LSM support for enforcement |

**Immediate action after 2026-07-11 review:** Keep [PINNED.md](../PINNED.md) as the package-floor source, add `ConditionSecurity=measured-os` where the corresponding service exists, and schedule a unit-hardening audit that treats `RestrictFileSystems=` and `RestrictFileSystemAccess=` as separate controls.

---

## ADR-017: ARM64 Multi-Architecture Profile

**Date:** 2026-06-24
**Status:** Accepted; platform priority superseded by ADR-023

**Context:** yubiOS is designed around FIDO2 hardware trust, immutable /usr, and UKI-based boot -- none of which are x86-64-specific. ARM64/aarch64 is dominant in embedded, server, and mobile-adjacent hardware, and is the natural platform for the owner-owned secure-world work.

**Decision:** Ship yubiOS as a multi-arch project. The trust chain above the UKI is architecturally identical on ARM64 and x86-64. ADR-023 later changed the platform priority: ARM64 is primary; x86-64 is supported secondary.

**Build changes:**
- Native amd64 and arm64 jobs invoke the shared `yubiOS-bake.hcl` graph, then merge per-architecture staging tags into multi-architecture manifests.
- The fedora-bootc:45 base image is multi-arch.
- bcvk native-to-disk works on ARM64 target hardware without modification once the corresponding runner/hardware path is live.

**Consequences:**
- CI must continue multi-platform builds.
- ARM64 hardware testing is distinct from x86-64 VM CI.
- MITIGATE.md tracks ARM-specific mitigations and residual risks.

**Amendment (2026-07-11):** Any older text that says x86-64 is primary should be read through ADR-023. The current docs now state ARM64 primary, x86-64 supported secondary.

---

## ADR-018: yubiOS-Owned ARM64 Secure-World Stack (TF-A + OP-TEE + fTPM)

**Date:** 2026-06-24 (amended 2026-11-17: Accepted; proven on Radxa ROCK 5B `rk3588` in `fvf11-4f6f49f9.new` / `fvf12-948afc8e.new`, Linear OMN-126 Done)
**Status:** Accepted

**Decision:** Post-launch, build the ARM64 secure-world stack: TF-A as EL3 monitor and Trusted Board Boot chain, OP-TEE as BL32, the Microsoft `ms-tpm-20-ref` fTPM as an OP-TEE Trusted Application, and U-Boot as BL33.

**fTPM vs U2F/HSM:** The fTPM is the platform-integrity root; the U2F/HSM stays the user-identity root and primary disk-unlock path. The fTPM must never become the sole disk-unlock gate.

**Consequences:** Per-SoC TF-A bring-up is significant. Prove on QEMU first, then on selected boards, before claiming production Path A hardware support.

---

## ADR-019: Dual Root-of-Trust Provisioning Paths (Fuse-Enforcing vs Measured/Attested)

**Date:** 2026-06-24 (amended 2026-07-11, 2026-10-11, 2026-11-12)
**Status:** Accepted for Technical Preview: Path B is the active target; Path A remains open as the production hardware-root proof (see [FUTURE.md](FUTURE.md))

**Decision:** Support two provisioning paths:
- **Path A - fuses burnable (enforcing):** owner-burned ROTPK hash in OTP/eFuse, full TBB, BL1 rejects any image that does not chain to it.
- **Path B - no/locked/unburned fuses (measured + attested):** software root via U-Boot FIT verified boot plus measured boot into the fTPM; trust is decided after boot by attestation and secret release.

**Honest framing:** Path B records what ran and can withhold secrets when measurements are wrong, but compromised code may execute long enough to measure itself. Path A is stronger.

**Amendment (2026-07-11):** RPi 5 remains Path B only because the Broadcom VideoCore firmware remains in the root chain. RK3588 remains the preferred Path A family.

**Amendment (2026-10-11 / 2026-11-12, OMN-83): Path B for Technical Preview; Path A deferred.**

- **Technical Preview target is Path B.** The Technical Preview boot chain is
  measured and attested without burning irreversible eFuses:
  TF-A (BL31) -> OP-TEE (BL32) with the fTPM TA and StandaloneMM -> U-Boot UEFI
  (BL33) -> signed UKI (owner `db`, PIV slot `9a` per ADR-002) -> sealed composefs
  digest (Type2 `BLSConfig`, `B-BOOTC-SEAL` / `B-UKI-COMPOSEFS`). The 2026-10-11
  ROCK 5B boot of CI-built firmware to OP-TEE and fTPM init (`YUBIOS_TPM_OK`) is
  the first hardware evidence on this path.
- **TBB stays exercised continuously in CI.** TF-A Trusted Board Boot flags are
  built and booted in the QEMU lane (`ci_test-vm.yml`) on every run, so the Path A
  image format and chain-of-trust code paths do not rot while the fuses stay unburned.
- **Path A is deferred past Technical Preview.** Sacrificial ROTPK eFuse
  provisioning (OMN-45) and hardware eMMC RPMB key programming and write-lock
  (OMN-36, OMN-46, OMN-47, OMN-58) are not Technical Preview entry criteria.
- **Path A remains the production gate.** yubiOS must not claim a hardware-enforced
  boot-ROM root of trust on any board until Path A evidence (burned ROTPK, BL1
  rejection of an unsigned image, RPMB-locked variables, fTPM NV) is recorded in
  `refs/` for that board. Technical Preview material describes the boot chain as
  "measured and attested", never as "fuse-enforced".
- **Board scope.** Path B applies to all three ADR-029 boards (`rock5b-rk3588`,
  `rockpro64-rk3399`, `pinetab2-rk3566`). Which board carries the first Path A
  proof follows the ADR-029 pairwise rule rather than a fixed primary.

See [refs/technical-preview-entry-criteria-2026-11-12.md](../refs/technical-preview-entry-criteria-2026-11-12.md) for the gate tiers.

**Amendment (2026-12-14, OMN-45 / OMN-46): Beta Path B contract and GA fuse gate.**

- **`v0.9.0-beta.1` is Path B on every board** (measured and attested; ROTPK unburned).
  Beta material keeps the "measured and attested" wording from the 2026-11-12 amendment.
- **GA fuse gate, per board, before any "fuse-enforced" claim:** (a) a sacrificial-board
  rehearsal of the RK3588 ROTPK burn through `rk_secure_boot.pta` `BURN_HASH` and then
  `LOCKDOWN_DEVICE`, built with `CFG_RK_SECURE_BOOT_SIMULATION=n`; (b) the boot ROM
  rejecting an unsigned loader; (c) `rotpk-preflight.sh` evidence captured before and after.
  The `burn_otp_fuses` CI input stays `false`; a `true` build is never pushed and never
  flashed by automation.
- **RK3399 has a zero hardware unique key (HUK).** `platform_rk3399.c` does not override
  `tee_otp_get_hw_unique_key`, so the weak stub in `core/kernel/otp_stubs.c` returns 16 zero
  bytes. The RPMB key is `HMAC(HUK_SUBKEY_RPMB, CID)` and the eMMC CID is readable from
  sysfs, so an RPMB key programmed by this firmware on a RockPro64 would be computable by
  anyone, forever. RPMB key programming (`CFG_RPMB_WRITE_KEY=y` or `CFG_RPMB_TESTKEY=y`) is
  prohibited on `rk3399`, and `CFG_TEE_ENDORSEMENT_SEED` stays off there because every board
  would share one endorsement seed. RK3399 secure storage gives no confidentiality and no
  rollback protection in Beta.
- **Historical HUK behavior (RK3588 superseded by ADR-038).** `platform_rk3588.c` (OTP words
  `0x104..0x107`) and `platform_rk3568.c` read the HUK from OTP and, when it is all zero,
  generate one from the TRNG and burn it with `rockchip_otp_write_secure` the first time
  secure storage initializes (`tee_fs_init_key_manager`, every boot while `CFG_REE_FS` or
  `CFG_RPMB_FS` is built in). This irreversible OTP write happens independently of
  `burn_otp_fuses` and `CFG_RK_SECURE_BOOT_SIMULATION`. Any ROCK 5B or PineTab2 that has
  booted this OP-TEE has a fused per-device HUK, which is the property the RPMB ceremony needs.
- **ESP reload trust boundary.** While StandaloneMM storage is volatile, U-Boot reseeds
  `PK`, `KEK` and `db` from `EFI/yubiOS/secureboot/*.auth` on `mmc 1:1` at every cold boot,
  in Setup Mode. An attacker who can write the ESP before a boot can install their own `PK`
  at that boot. Beta accepts this boundary in writing; PCR 7 is the only in-band signal, and
  closing it is OMN-46 (StandaloneMM on RPMB) on an OTP-HUK board.
- **Sign-off (2026-12-16, OMN-45).** The maintainer accepted the Path B scope above for
  `v0.9.0-beta.1`. The sacrificial-board ROTPK rehearsal and any fuse burn stay GA gates under
  OMN-36. Evidence: `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`.

---

## ADR-020: U-Boot as the ARM64 UEFI Firmware + Authenticated Variable Store (OP-TEE StandaloneMM)

**Date:** 2026-06-24 (amended 2026-11-17: Accepted; proven on Radxa ROCK 5B `rk3588` in `fvf11-4f6f49f9.new` / `fvf12-948afc8e.new`, Linear OMN-128 Done)
**Status:** Accepted

**Decision:** On ARM64, U-Boot provides the UEFI environment and chainloads the same systemd-boot + UKI artifacts that x86-64 uses. Secure Boot variables are stored through EDK2 StandaloneMM running as an OP-TEE module and backed by RPMB on production boards.

**Consequences:** ARM64 avoids a bespoke boot path while preserving owner-controlled Secure Boot and fTPM measurement.

**Amendment (2026-12-14, OMN-46): storage order, the ESP-file model, and the RPMB ceremony.**

- **Backend order.** StandaloneMM storage requests go to RPMB first, then the REE FS, then
  the RAM mirror (`CFG_STMM_VOLATILE_STORAGE`). Every successful read is mirrored to RAM. In
  U-Boot there is no REE FS service, so with RPMB unusable the U-Boot phase is RAM-only, and
  in Linux the REE FS integrity anchor is RPMB too. All Beta boards run volatile StandaloneMM.
- **ESP-file model for Beta.** In volatile mode U-Boot reseeds `PK`/`KEK`/`db` from the ESP
  `*.auth` files at every cold boot. Any writer of the ESP (physical access, or root on the
  running system) can take Setup Mode ownership at the next boot. The ADR-019 amendment
  records this boundary; BETA.md lists it as a Beta limitation.
- **RPMB key programming only through a CID-pinned ceremony.** The OP-TEE build programs an
  RPMB key only with `CFG_RPMB_WRITE_KEY=y` plus `CFG_RPMB_WRITE_KEY_CID=<CID>` for one chip,
  on an OTP-HUK SoC (`rk3588`, `rk3566`/`rk3568`), from an attended ceremony build that is
  never pushed as a normal firmware tag. The normal firmware keeps `CFG_RPMB_WRITE_KEY=n`
  and verifies an already-programmed key. `rk3399` is excluded (zero HUK, ADR-019 amendment).
- **First RPMB proof board.** The Beta RPMB proof moves off the RockPro64 to a PineTab2
  (onboard eMMC, OTP HUK) or the ROCK 5B's fitted eMMC module on `fe2e0000.mmc` once it
  enumerates (correction 2026-12-17: the module was fitted the whole time; see ADR-038). The RockPro64
  keeps the U-Boot `mmc 0` divider fix (`firmware/u-boot/0003-*.patch`) for boot evidence.

**Amendment (2026-12-16, OMN-46): hardware RPMB state and the `rpmb_policy=` field.**

- **Observed on production `:latest` (`c3bb081e`).** RockPro64 (`rk3399`) enumerates the
  `DA4032` eMMC in U-Boot (`mmc 0`, with the `0003` patch) and in Linux (`mmcblk2rpmb`, in-kernel
  RPMB through `rpmb-core` and `optee`, no `tee-supplicant`). A read-only
  `mmc rpmb read-counter` returns JEDEC result `0x0007`, reported as
  `rpmb_counter=key-not-programmed`. ROCK 5B (`rk3588`) enumerates no card on `fe2e0000` in
  any of 18 captures (U-Boot `Card did not respond to voltage select! : -110`) and reported
  `rpmb_counter=no-emmc`. Correction 2026-12-17: an eMMC module has been fitted on that board the
  whole time; the `-110` points to a bad or unseated board-to-board connection, and the preflight
  now reports `emmc_status=unreachable-or-unseated` (ADR-038). Logs:
  `refs/logs/fvf51-rk3399-latest-production-2026-12-16.log` and
  `refs/logs/fvf50-rk3588-latest-production-2026-12-16.log`.
- **`rpmb_policy=` names the decision, read-only.** `rotpk-preflight.sh` adds `rpmb_policy=`
  to the `BETA_HW_PREFLIGHT` summary and its JSON: `refused-zero-huk` (`rk3399`: the key would
  be derived from a zero HUK and the public CID, so programming stays refused at the CI policy
  step, the build-step SoC check, the OP-TEE `conf.h` assertion and `enroll-rpmb.sh` exit 3),
  `no-emmc` (renamed by ADR-038 to `emmc-unreachable` when the eMMC host is enabled but no card
  answers, and `no-rpmb-device` otherwise), `ceremony-pending` (OTP-HUK SoC with an unprogrammed eMMC; normal
  firmware keeps `CFG_RPMB_WRITE_KEY=n` until a CID-pinned `enroll-rpmb.sh` ceremony build),
  `provisioned`, or `unknown`. The field never writes to the device.
- Forensic detail: `refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md`.

---

## ADR-021: U-Boot as the Sole ARM64 Bootloader and UEFI Firmware Provider

**Date:** 2026-06-24
**Status:** Accepted - post-launch (see [FUTURE.md](FUTURE.md))

**Decision:** U-Boot is the sole UEFI firmware provider on ARM64. edk2-rk3588 as a BL33 replacement is rejected for yubiOS's current path.

**Why U-Boot wins:** It integrates with TF-A + OP-TEE, provides EFI_LOADER, supports Secure Boot and TCG2 measurement, has board defconfigs for target boards, and keeps the Linux/Device-Tree path aligned with yubiOS goals.

---

## ADR-022: Unified OCI Distribution - Per-Artifact Tags on 0mniteck/yubios

**Date:** 2026-07-07
**Status:** Accepted - firmware and installer tags both implemented

**Decision:** `0mniteck/yubios` is the single distribution surface with one tag family per artifact class.

| Tag | Artifact | Status |
|---|---|---|
| `latest`, `<sha>` | bootc OS image | live |
| `firmware`, `firmware-<sha>` | ARM64 firmware bundle | live for CI/QEMU class; real hardware still needs Path A proof |
| `installer`, `installer-<sha>` | mkosi disk image + UKI | live |
| `dev`, `dev-<sha>` | TEST-only swu2f-enabled image | live via ADR-026 |

**Caveat:** Production and TEST-only tags must never be interchangeable. Dev image contents are not allowed in `latest`.

---

## ADR-023: ARM64 as Primary Target Platform

**Date:** 2026-07-08
**Status:** Accepted

**Decision:** ARM64, especially RK3588 Path A, is yubiOS's primary target platform. x86-64 remains supported secondary.

**Rationale:** Owner-owned trust below the UKI is the mission. ARM64/RK3588 can plausibly deliver this through owner-provisioned firmware and secure-world work; x86-64 cannot without replacing OEM firmware, which is out of scope.

**Consequences:** Docs and CI triage should use ARM64 primacy as the tie-breaker for platform-specific issues. x86-64 is not deprecated.

---

## ADR-024: chipsec First-Boot Firmware Validation as a Portable Service

**Date:** 2026-07-08
**Status:** Accepted - design + unit shipped; hardware validation post-launch

**Decision:** Ship `yubiOS-chipsec-firstboot.service` as a one-shot, first-boot firmware validation service. It runs a yubiOS-relevant CHIPSEC subset plus best-effort WPBT/Computrace surface checks and writes structured results to `/run/yubiOS/chipsec-result` and the journal.

**Honesty note:** CHIPSEC does not provide a reliable automated Absolute/Computrace verdict. Computrace/WPBT scanning is informational, not a pass/fail guarantee.

**Security exception:** CHIPSEC needs raw hardware access. This exception is scoped to the one-shot service and must not become a persistent base-system privilege.

**Amendment (2026-11-12, OMN-18):** Completed the portable-service packaging and enrollment-result gating: `mkosi.conf.d/chipsec-portable/mkosi.conf` + `usr/lib/yubiOS/chipsec/build-portable-image.sh` build the `Format=portable` `Verity=signed` GPT `.raw` image (`yubios-chipsec-portable`), `usr/lib/yubiOS/chipsec/yubiOS-chipsec-portable.conf` provides the opt-in `RootImage=/var/lib/portables/yubios-chipsec.raw` (`RootImagePolicy=root=signed:usr=signed+absent:=absent`) drop-in, `usr/lib/yubiOS/chipsec/run-firstboot-check.sh` writes `/run/yubiOS/chipsec-firstboot.status` and `/var/lib/yubiOS/chipsec-firstboot.status` (`RESULT=PASS|WARN|FAILED`) and exits `1` on `FAILED`, and `yubiOS-enroll.service` (`After=yubiOS-chipsec-firstboot.service`, `ExecCondition=/usr/lib/yubiOS/chipsec/check-enrollment-gate.sh`) plus `usr/lib/yubiOS/enroll.sh` refuse U2F/HSM provisioning when `RESULT=FAILED` while logging a warning and continuing on `RESULT=WARN`. See [refs/chipsec-portable-and-enrollment-gating-2026-11-12.md](../refs/chipsec-portable-and-enrollment-gating-2026-11-12.md).

**Amendment (2026-12-16): x86-64 only.** CHIPSEC platform modules are x86-only, so on ARM64
`run-firstboot-check.sh` could only return `WARN` (`fvf50` L1362, `fvf51` L1811), a structural
result with no firmware meaning. `yubiOS-chipsec-firstboot.service` gains
`ConditionArchitecture=x86-64`. On ARM64 the unit is skipped, no status file is written, and
`check-enrollment-gate.sh` treats the absent file as a skip (exit 0), so enrollment proceeds
without the WARN banner. ARM64 firmware evidence comes from the fTPM measurements and
`rotpk-preflight.sh` instead.

---

## ADR-025: Post-Quantum Hybrid TLS (X25519MLKEM768) for Update/Attestation Endpoints

**Date:** 2026-07-08
**Status:** Accepted - satisfied by pinned dependencies; CI verification required

**Decision:** No application-level TLS code is required today. OpenSSL 3.5+ and Go 1.24+ already negotiate `X25519MLKEM768` by default on the relevant paths when defaults are not overridden. yubiOS should verify this in CI and avoid local curve pinning away from upstream defaults.

**2026-07-11 research confirmation:** OpenSSL 3.5 release notes and Go 1.24 release notes both document the default hybrid group behavior. The active risk is regression through future base-image/toolchain changes, not missing implementation.

**Consequences:** If yubiOS adds a first-party attestation server later, that server must inherit this ADR's verification requirement.

---

## ADR-026: `dev`/`dev-<sha>` Test Image Tag (swu2f-Enabled) on `0mniteck/yubios`

**Date:** 2026-07-08
**Status:** Accepted

**Decision:** Publish a TEST-only `dev`/`dev-<sha>` tag family that layers the swu2f software FIDO2 authenticator onto the same base OS for VM validation.

**Guardrails:**
- `Containerfile.dev` is never referenced by the production build/push path.
- Dev images carry explicit TEST-only labels.
- CI asserts `passless --version` before push.
- Production tags must not include swu2f tooling.

---

## ADR-027: U-Boot Console/Shell Authentication Gate (FIDO2/U2F Break-In Protection)

**Date:** 2026-07-08
**Status:** Proposed - idea-stage, post-launch

**Decision:** Scope an ARM64-only U-Boot console protection experiment using CTAP1/U2F at the `abortboot()` / autoboot key-sequence gate. CTAP2/libfido2 is out of scope for the first spike because U-Boot is a freestanding pre-Linux environment.

**Recovery requirement:** Backup enrollment and non-bricking recovery behavior must be designed before this can ship.

**Risk:** Adds a USB HID parser before Linux starts. This needs its own threat-model and audit pass.

---

## ADR-028: 2026-07-11 Documentation Planning Cycle

**Date:** 2026-07-11
**Status:** Accepted

**Context:** A docs and research planning cycle reviewed current repo markdown, recent merged PRs, and upstream sources for systemd v261, OpenSSL 3.5, Go 1.24, bootc installation, and QEMU zstd EFI zboot. The review found repeated stale statements across docs.

**Decision:** Use [refs/planning-cycle-2026-07-11.md](../refs/planning-cycle-2026-07-11.md) as the evidence log for this cycle and update the docs around four consistency rules:

1. `PINNED.md` is the live source for current image/tool digests.
2. ARM64 is primary; x86-64 is supported secondary.
3. `RestrictFileSystems=` and `RestrictFileSystemAccess=` are separate systemd controls.
4. TEST-only swu2f/dev artifacts must stay isolated from production artifacts.

**Consequences:** Future planning cycles should add dated refs and then update the source-of-truth docs that repeat the affected claims. Do not leave resolved blockers in `BLOCKERS.md` or active tasks in `TODO.md` merely for historical context.

**Sources:** [refs/planning-cycle-2026-07-11.md](../refs/planning-cycle-2026-07-11.md), [CITATION.md](CITATION.md).

---

## ADR-029: Pairwise Rockchip Board Paths -- ROCK 5B (RK3588), RockPro64 (RK3399), PineTab2 (RK3566); First to a Full Open-Source Stack Becomes the Reference Flagship

**Date:** 2026-07-16 (amended 2026-11-12; RockPro64 hardware evidence added 2026-12-09)
**Status:** Accepted (amended 2026-11-12, OMN-83: pairwise framing replaces primary/secondary; PineTab2 added)

**Context:** ADR-023 established ARM64 as the primary yubiOS platform direction but left the first concrete production-root board open. The original 2026-07-16 decision named Radxa ROCK 5B (RK3588) as the primary Path A board and ROCKPro64 (RK3399) as a supported secondary. Since then the evidence has shifted: ROCK 5B boots CI-built firmware to OP-TEE and fTPM but still depends on a proprietary Rockchip DDR blob, RockPro64 builds blob-free from source, and on 2026-11-05 PineTab2 (RK3566) gained a blob-free open-source DRAM init path verified in CI. A fixed primary/secondary hierarchy no longer describes which board is closest to the yubiOS goal of owner-owned trust below the UKI on a fully open-source stack.

**Decision:** Replace the static primary/secondary hierarchy with a pairwise framing across three active Rockchip board paths:

| Variant | Board | SoC | DRAM init | Firmware tag family |
|---|---|---|---|---|
| `rock5b-rk3588` | Radxa ROCK 5B | RK3588 (4x A76 + 4x A55) | Proprietary `rkbin` DDR/TPL blob, checksum-pinned at `3e288fe8` (PR #310) | `firmware-rock5b-rk3588[-<sha>]` |
| `rockpro64-rk3399` | Pine64 RockPro64 | RK3399 (2x A72 + 4x A53) | Open-source U-Boot TPL (`sdram_rk3399.c`, `requires_rockchip_tpl: false`); hardware boot, enrollment Steps 1-4, and owner-Secure-Boot second boot verified 2026-12-09 (`fvf45`) | `firmware-rockpro64-rk3399[-<sha>]` |
| `pinetab2-rk3566` | Pine64 PineTab2 | RK3566 (4x A55) | Open-source U-Boot TPL LPDDR4 driver, `1056 MHz` cap (`requires_rockchip_tpl: false`) | `firmware-pinetab2-rk3566[-<sha>]` |

**Governing rule:** The three boards compete and complement each other pairwise. No board is permanently primary. Whichever path is first to achieve a full open-source stack supporting the complete yubiOS architecture becomes the reference flagship. "Full open-source stack" means: source-built DRAM init (no `rkbin` TPL), mainline TF-A BL31 with TBB flags, OP-TEE BL32 with the fTPM TA and StandaloneMM, U-Boot UEFI BL33, a signed UKI enrolled under the owner PIV slot `9a` chain (ADR-002), the sealed composefs digest, and an attended boot to userspace captured on UART. Path B (ADR-019) is enough to claim flagship status for Technical Preview; Path A evidence is needed before the flagship carries a production hardware-root claim.

**PineTab2 (`pinetab2-rk3566`) roster evidence (2026-11-05):**
- Pavel Golikov's 18-patch open-source U-Boot TPL DRAM controller series (`20260517-rk3568-raminit-v1`, hardware-validated on 4 GB LPDDR4; patch 18/18 caps DDR at `1056 MHz` for RK3566) was identified in [refs/flipper-one-rk3576-rk3566-ddr-2026-11-05.md](../refs/flipper-one-rk3576-rk3566-ddr-2026-11-05.md).
- Ported to `yubi-OS/u-boot:main` in PR #1 (`5c7fe6ca3b`, merged 2026-11-05), which enables the open TPL in `pinetab2-rk3566_defconfig` and drops the `rk3566_ddr_1056MHz_v1.26.bin` fetch.
- Paired with OP-TEE `rk3568`/`rk3566` platform support in `yubi-OS/optee_os` (`b619831e8a`).
- Verified in `ci_firmware-rk.yml` (`3d46182203`), run `42124835234`: two-build reproducible, `requires_rockchip_tpl: false`.

**RockPro64 (`rockpro64-rk3399`) hardware evidence (2026-12-09, `fvf45-479505b5.new` at `c96a669e537c`):**
- `fvf44` (`8455f1e3d4e5`) hung in `dracut-initqueue` waiting on `LABEL=yubiOS-root`; `c96a669e537c` dropped the Rockchip DRM preloads from `rd.driver.pre` (now `tee,optee,tpm_ftpm_tee`), shipped Secure-Boot-signed `.dtbauto` UKI sections with `/reserved-memory/optee@30000000` and `/firmware/optee`, and set `CONFIG_OPTEE_LIB=y`.
- RockPro64 v2.1 booted TF-A `v2.15.0` -> OP-TEE 4.11 (`462e8e6793b988c5`, fTPM `/dev/tpm0` + `/dev/tpmrm0`, StMM EFI variables) -> U-Boot UEFI -> signed UKI -> Fedora 45 `7.3.8-300.fc45.aarch64` -> composefs -> GDM (L1940-L5039).
- `yubiOS-enroll` Steps 1-4 passed on hardware (owner `PK`/`KEK`/`db` from PIV slot `9a` via StandaloneMM, LUKS2 FIDO2, `systemd-homed`, `ed25519-sk`); the second boot enforced owner UEFI Secure Boot (L7378), unlocked LUKS2 with the FIDO2 PIN (L8701-L8754), and logged `yubios` in through FIDO2 `systemd-homed` at GDM (L9109).
- Step 5/5 PAM U2F failed on a WAL-mode `rpmdb.sqlite` under read-only composefs `/usr`; the rollback-mode rpmdb conversion and the `check_pam_u2f_version()` fix are pending a hardware re-verify. Sacrificial OTP fuse and eMMC RPMB write-lock proofs remain open. See [refs/rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md](../refs/rockpro64-rk3399-bringup-and-rpmdb-wal-2026-12-09.md).

**Pairwise Comparison Matrix:**

1. **`RK3566` (PineTab2) vs `RK3588` (ROCK 5B).** `RK3566` has a 100% open-source boot chain from the reset vector (`requires_rockchip_tpl: false`, open-source U-Boot TPL DRAM init merged and CI-verified), whereas `RK3588` currently requires the checksum-pinned proprietary `rkbin` DDR blob (`3e288fe8`, PR #310) until mainline RK3588 DRAM init matures. Conversely, `RK3588` has the higher compute ceiling (8-core A76/A55, up to 16 GB RAM) and the deeper hardware evidence: OP-TEE + fTPM on the board (`YUBIOS_TPM_OK`, 2026-10-11) and a 59.5 GB SD `bootc install` (`INSTALL_RC=0`, 2026-10-21). PineTab2 leads on openness; ROCK 5B leads on hardware bring-up depth.
2. **`RK3566` (PineTab2) vs `RK3399` (RockPro64).** Both run 100% open-source DRAM init in U-Boot TPL (`requires_rockchip_tpl: false`). `RK3566` brings the newer Cortex-A55 SoC generation, an integrated form factor (tablet with keyboard and display), and freshly verified open-source LPDDR4 TPL (`1056 MHz`) plus the `optee_os` `rk3568`/`rk3566` flavor. `RK3399` has the longest-standing mainline TF-A/OP-TEE history (including `CFG_SECURE_TIME_SOURCE_CNTPCT` for SecTime) and currently serves as the live `rock1` self-hosted ARM64 KVM/flashing runner, which limits how much destructive boot testing it can take.
3. **`RK3588` (ROCK 5B) vs `RK3399` (RockPro64).** `RK3588` leads on active target-board OS/fTPM bring-up and compute headroom; `rock1` stays dedicated to CI and flashing duties while ROCK 5B takes destructive and boot tests. `RK3399` already has mainline open-source TPL DRAM init without `rkbin`, which ROCK 5B lacks.

**Reading the matrix:** ROCK 5B is furthest along on hardware bring-up but is the only path with a closed DRAM blob. PineTab2 is the only path that is both blob-free and a dedicated target board (not tied up as the CI runner), so it is the current front-runner for "first to a full open-source stack" once its UART boot capture and fTPM bring-up land. RockPro64 stays the open-source regression baseline, and as of 2026-12-09 it is the second board with a hardware boot-to-GDM, owner-Secure-Boot, and FIDO2 enrollment capture (`fvf45`), alongside ROCK 5B.

**Workflow and artifact consequences:**
- Real-hardware firmware workflows use explicit variant names: `rock5b-rk3588`, `rockpro64-rk3399`, and `pinetab2-rk3566`. No variant is the implicit default; `ci_firmware-rk.yml` builds all three.
- The production bootc OS image remains board-neutral: `0mniteck/yubios:latest` and `0mniteck/yubios:<sha>` identify the shared OS artifact, not a board-specific build.
- `dev`/`dev-<sha>` and `installer`/`installer-<sha>` also remain board-neutral unless their payloads actually diverge by board.
- Board-specific firmware tags live in the existing `0mniteck/yubios` namespace: `firmware-rock5b-rk3588[-<sha>]`, `firmware-rockpro64-rk3399[-<sha>]`, and `firmware-pinetab2-rk3566[-<sha>]`.

**Consequences:** Board selection is complete; TODO.md tracks evidence per variant. Documentation names the specific variant (`rock5b-rk3588`, `rockpro64-rk3399`, `pinetab2-rk3566`) instead of generic SoC language, and describes boards as paths in a pairwise comparison, not as primary/secondary. When one path meets the full open-source stack definition above, record it in a dated `refs/` note and amend this ADR to name it the reference flagship. ADR-023's "RK3588 Path A" wording should be read through this amendment.

**Historical note (2026-07-16 original decision):** "Use Radxa ROCK 5B (RK3588) as the primary Path A production-root proof board. Treat ROCKPro64 (RK3399) as a supported secondary board for bring-up and regression evidence." Rationale at the time: RK3588 was the preferred Path A family in ADR-019 and ADR-023, and a single primary board kept ROTPK/fuse, RPMB, OP-TEE, StandaloneMM, fTPM NV, and U-Boot UEFI evidence from spreading across too many variants before the first proof. The pairwise rule keeps that discipline through the "first to full stack" criterion instead of a fixed ranking.

---

## ADR-030: Reproducible, Policy-Gated Workflow Build Substrate

**Date:** 2026-07-21
**Status:** Accepted

**Context:** Production, development, installer, and firmware workflows previously repeated enough setup that builder behavior, policy flags, output tags, or fetched tools could drift between lanes. The workflows also need a precise security description: their outer GitHub Actions job runs in a privileged Docker Hardened Image (DHI), while the inner Docker daemon and BuildKit builder run as an unprivileged user. A green build is not sufficient if an unpinned input can change underneath it or if a target silently bypasses policy.

**Decision:** Standardize publish-capable workflow builds on all of the following as one indivisible pattern:

1. Run the job inside the digest-pinned DHI base recorded in [PINNED.md](../PINNED.md). The outer container is privileged only because nested container and image-build operations require it; this is the Docker-in-Docker boundary, not a claim that the entire stack is rootless.
2. Install the checksum-pinned Docker CLI, rootless extras, and Buildx binaries, create a dedicated unprivileged `docker-rootless` account, and run `dockerd-rootless.sh` on its user-owned socket and data directory.
3. Create and explicitly select the user-scoped Buildx builder named `hardened`. No workflow may rely on an ambient/default builder, and the BuildKit daemon image must be pinned independently from the Buildx client.
4. Invoke targets through [yubiOS-bake.hcl](../yubiOS-bake.hcl), not ad hoc `docker buildx build` commands. Bake owns contexts, platforms, tag families, deterministic exporter settings, subject metadata, and the policy attachment shared by every image target. Provenance/SBOM attestations are verified as a separate envelope around the subject image.
5. Keep [yubiOS.rego](../yubiOS.rego) default-deny with `reset=true` and `strict=true`. The policy must reject unapproved registries and non-canonical external image references; every Bake target must inherit the common policy target.
6. Pin GitHub Actions to full commit SHAs, container bases to OCI digests, source checkouts to immutable commit refs, and downloaded tools/blobs to a reviewed version plus checksum. [PINNED.md](../PINNED.md) is the live manifest for those values. A workflow must fail rather than silently fall back to a moving tag, branch, unsigned download, faked firmware blob, or unverified alternate source.
7. Build each supported architecture natively where a runner exists, publish architecture-qualified staging tags, and create the public multi-architecture tag only after every required leg succeeds.

```mermaid
flowchart TD
    DHI["Digest-pinned DHI job container<br/>privileged outer boundary"]
    RD["rootless dockerd<br/>unprivileged user + private socket"]
    HB["named Buildx builder: hardened"]
    BAKE["yubiOS-bake.hcl<br/>one target graph"]
    POLICY["yubiOS.rego<br/>reset + strict + default deny"]
    OUT["native per-arch artifacts<br/>then merged manifest"]

    DHI --> RD --> HB --> BAKE
    POLICY --> BAKE --> OUT
```

**Reproducibility rule:** Pinning and policy enforcement are necessary for bit-for-bit reproducibility, but they are not themselves proof of it. Package repository state, timestamps, compression, generated metadata, and attestations may still vary. A release may claim bit-for-bit reproducibility only after two isolated builds from the same declared inputs produce identical intended payload digests, with intentionally variable attestations compared separately and the evidence retained. Production and TEST-only dev OCI subjects enforce that gate on ARM64, the project's primary architecture. The firmware workflow also rebuilds StandaloneMM and every board on a second clean ARM64 lane, then compares the intended unsigned components and retains board-scoped evidence. The installer follows the same model for its canonical unsigned root filesystem contents and metadata, initrd, and package manifest after removing the regenerable `ldconfig` auxiliary cache; its random SoftHSM certificate, root-resident signed systemd-boot binary, signed UKI, ESP, Btrfs block serialization, and full-disk wrapper remain separately recorded envelopes. The QEMU TF-A `CREATE_KEYS=1` envelope and the RK3588 external-TPL-dependent final image likewise remain outside the complete-image claim.

**Enforcement and review:**

- A new Bake target is incomplete until it inherits `_policy` and `_reproducible`, declares its attestation boundary, and has a policy-negative test or equivalent inspection path.
- A source or download bump must update the pin and its verifier in the same change. Reviewers should reject a digest in prose that conflicts with `PINNED.md`.
- Rootless-in-privileged-DHI reduces the privileges of the daemon and builder but does not erase the privileged outer-container risk. Secrets remain scoped to publish steps, and workflow permissions stay least-privilege.
- Per-architecture staging tags are implementation artifacts. Board-neutral public tags are merged only after all required architectures pass; firmware remains board-scoped where payloads differ.

**Evidence:** [refs/docker-bake-consolidation-2026-07-17.md](../refs/docker-bake-consolidation-2026-07-17.md), [refs/ci-evidence-2026-07-21.md](../refs/ci-evidence-2026-07-21.md), and [refs/reproducible-builds-2026-07-22.md](../refs/reproducible-builds-2026-07-22.md).

---

## ADR-031: GPU Trust Boundary -- virtio-gpu Default, vfio-user Preferred, IOMMU-Gated PCI Passthrough Gate

**Date:** 2026-07-25
**Status:** Accepted -- default/vfio-user posture proven in CI; IOMMU passthrough access gate is an accepted design, hardware enforcement is post-launch (see [FUTURE.md](FUTURE.md))

**Context:** A GPU is the largest DMA-capable, firmware-carrying peripheral in the machine, and it sits inside the same memory domain that U2F/HSM-unsealed secrets (LUKS2 volume keys, homed keys) are decrypted into (ADR-001, ADR-003, ADR-009). The base OS's bootc/OCI images are launched as VM guests through libvirt-class hypervisor tooling (bcvk today, virt-manager/libvirt XML `<hostdev>` PCI assignment in the wild) via one of three architectures: emulated `virtio-gpu`, kernel `vfio-pci` passthrough, or a userspace `vfio-user` device server. Only the first and third are honestly testable in CI without real IOMMU hardware. `vfio-pci` passthrough without a working, isolated IOMMU group is a key-extraction primitive: an untranslated DMA-capable device can read an unsealed volume key straight out of guest RAM. Full analysis: [refs/vgpu-vfio-user-trust-boundary-2026-07-25.md](../refs/vgpu-vfio-user-trust-boundary-2026-07-25.md).

**Decision:**

1. Default yubiOS images ship **`virtio-gpu` only**. No `vfio-pci` autoload, no `vfio.conf`, no initramfs binding shipped by default (enforced via `usr/lib/modprobe.d/50-yubiOS-no-vfio.conf` + `usr/lib/dracut.conf.d/52-yubiOS-no-vfio.conf`, commit `afbc94a`).
2. **OCI image GPU access gate:** before a libvirt-class launcher (bcvk, virt-manager, or any `<hostdev>` PCI-assignment path) may attach a PCI GPU to a yubiOS guest, the gate must confirm: the host IOMMU is enabled and reporting groups, the target GPU is alone in its IOMMU group (or the operator has explicitly assigned the whole group), and an operator has set explicit passthrough policy with a documented deviation on record. Absent any one condition, the gate refuses the attach outright -- it never silently degrades to an unisolated or emulated fallback.
3. New VFIO code paths prefer **iommufd + the device cdev** over the legacy container/group ioctls; the kernel docs mark the legacy path for deprecation.
4. Userspace device models (the CI-testable, no-IOMMU-required path) use **vfio-user**: unprivileged process, `0600` socket owned by the VMM user, mutual distrust per spec. Never expose a vfio-user socket beyond a single host namespace until the protocol has authentication.
5. **No trust-boundary component may consume GPU state.** Adding or removing a GPU (virtio-gpu or a gated passthrough device) must be a no-op for Secure Boot, LUKS2 FIDO2 unlock (ADR-003), homed (ADR-009), pam-u2f (ADR-005), and fTPM PCR behaviour.
6. GPU resource quota/lockout (Frost/Panfrost, see [FUTURE.md](FUTURE.md) Milestone Frost) is a separate concern from this access gate and makes no claims here about per-cgroup enforcement.
7. **Boot-time image attestation gates libvirt launches.** Before any libvirt-class launcher (bcvk, virt-manager, or any `<hostdev>` PCI-assignment path) may attach a PCI GPU -- through any of the three architectures in rules 1-5 (virtio-gpu, vfio-user, vfio-pci) -- to a yubiOS guest, the gate must also confirm: (a) the bootc OCI image digest matches a pinned reference digest in the launcher's reference value store, AND (b) the SLSA provenance attestation attached to that image verifies against the expected builder-id. **Enforcement is software-only -- no TEE required.** The builder-id reference is operator-set today (same trust model as rule 2's operator-set passthrough policy); a future iteration may anchor the builder-id to a hardware root of trust (fTPM PCR or U2F/HSM attestation). The existing `ci_test-vgpu-vm.yml` matrix extends with a `YUBIOS_ATTESTED=1` leg to prove the gate end to end.

**Evidence landed with this decision:**

- `.github/workflows/ci_test-vgpu-vm.yml` re-runs the full VM e2e suite (fTPM, LUKS2 FIDO2, homed, pam-u2f) with a vGPU attached, proving rule 5, plus:
- `tests/vm/test-vgpu-virtio-ci.sh` -- guest leg asserting the **negative** surface required by rule 1: no `/dev/vfio`, nothing bound to `vfio-pci`, no `vfio_pci` module loaded in a default image.
- `tests/vm/test-vfio-user-host-ci.sh` -- real vfio-user client/server handshake with zero kernel VFIO modules, proving rule 4 is exercised end to end.
- Tracking issue: [OMN-108](https://linear.app/omni-agent/issue/OMN-108/gpu-trust-boundary-vfio-uservirtio-gpu-default-design-vgpu-e2e-ci).
- Full design + prior-art + novelty verdict: [refs/attested-bootc-gpu-cutover-2026-07-30.md](../refs/attested-bootc-gpu-cutover-2026-07-30.md) (BORDERLINE verdict, mechanism established via ADR-031, policy layer novel).

**Honesty note:** Rule 2's IOMMU access gate and rule 7's image-attestation gate are accepted as design and rules, not yet implemented as enforcement code or proven on real hardware. Real `vfio-pci` GPU passthrough, IOMMU isolation, and DMA-ownership enforcement need a real IOMMU plus a real GPU -- no hosted or self-hosted runner in this org has that combination today (see [FUTURE.md](FUTURE.md) Post-Launch Hardware Work). The image-attestation gate (rule 7) is software-only and CI-testable, but the reference value store is operator-set today, not hardware-anchored. Do not describe either gate as fully validated until (a) the IOMMU evidence exists for rule 2, AND (b) the builder-id reference store is hardware-anchored for rule 7.

**Amendment (2026-11-12, OMN-101 / OMN-108 / OMN-149 — Shipped Rule 2 IOMMU/VFIO Cutoff Enforcement & CI Proof):**

The default-deny half of the passthrough gate now ships as enforcement code in every default image. A default yubiOS guest exposes no `/dev/vfio` and loads no kernel VFIO driver; any future passthrough path has to be an explicit, policy-gated deviation that removes these layers on purpose (rule 2 conditions plus the rule 7 image-attestation check). Four layers enforce the cutoff, each one catching what the layer before it misses:

1. **Kernel module blacklist and initramfs exclusion** (commit `afbc94a`). `usr/lib/modprobe.d/50-yubiOS-no-vfio.conf` blacklists `vfio`, `vfio_pci`, `vfio_pci_core`, `vfio_iommu_type1` and `vfio_virqfd` and maps each to `install <module> /bin/false`, so a load by name fails as well as an alias match. `usr/lib/dracut.conf.d/52-yubiOS-no-vfio.conf` sets `omit_drivers+=` for the same five drivers, keeping them out of the initramfs that bcvk DirectBoot uses, so no early hook can bind a device before modprobe.d is read.
2. **Lexicographically-ordered `systemd-tmpfiles` override** (`OMN-149`, commit `f92c6010`). Upstream systemd's `static-nodes-permissions.conf` runs `z /dev/vfio/vfio 0666` and recreates the device node on every boot whether or not the module is present. `usr/lib/tmpfiles.d/vfio-yubiOS-no-static-vfio.conf` answers with `r /dev/vfio/vfio` and `r /dev/vfio`. tmpfiles.d(5) orders files by filename alone, so the earlier name `53-yubiOS-no-static-vfio.conf` sorted before `static-...` and lost the race; the leading `v` (0x76) sorts after `s` (0x73), so the yubiOS removal now runs after the upstream recreate. The shipped lines use plain `r`, without the `!` boot-only modifier.
3. **Udev rule plus early-boot purge unit** (`OMN-149`, commit `afc214c4`). The `2a0d5e58` diagnostic showed devtmpfs recreating `/dev/vfio` about a minute after `systemd-tmpfiles-setup` finished. `usr/lib/udev/rules.d/yubiOS-no-vfio-udev.rules` deletes the node on its `add` uevent (`KERNEL=="vfio"` and `KERNEL=="vfio*"`, `RUN+="/bin/rm ..."`). `usr/lib/systemd/system/yubiOS-no-vfio-purge.service` is a `Type=oneshot` unit with `DefaultDependencies=no` and `ConditionPathExists=/dev/vfio`, ordered `After=systemd-tmpfiles-setup.service systemd-udevd.service` and pulled in by `multi-user.target`. It removes `/dev/vfio/vfio` and `/dev/vfio`, runs `udevadm settle`, and appends a line to `/run/yubiOS-no-vfio-purge.log` as a per-boot audit trail. When the earlier layers already cleared the node, the condition skips the unit.
4. **Runtime and VM e2e verification.** `tests/vm/test-vgpu-virtio-ci.sh` asserts the negative surface inside a booted guest (`test ! -e /dev/vfio`, nothing bound to `vfio-pci`, `vfio_pci` absent from `/proc/modules`) and gathers the OMN-149 diagnostic bundle on failure. `tests/verify-systemd-hardening-runtime.sh` checks that the image ships `yubiOS-no-vfio-purge.service` with `ConditionPathExists=/dev/vfio`, `DefaultDependencies=no` and `Type=oneshot`; it passed in `ci_test_bootc-filesystem.yml` run [`43391302172`](https://github.com/yubi-OS/yubiOS/actions/runs/43391302172) on amd64 and arm64 at `d81d4635`. `ci_test-vgpu-vm.yml` run [`42546834473`](https://github.com/yubi-OS/yubiOS/actions/runs/42546834473) passed both the hosted amd64 leg and the self-hosted arm64 KVM leg on `rock1` at `c612e010`, which contains all four layers.

**Pairing with ADR-033.** These layers decide whether a guest can reach kernel VFIO at all: the answer for a default image is no, at boot, with no workload input. ADR-033 (`OMN-144..147`) covers the other end of the boundary: once a workload holds mediated access through the vfio-user server, its severity ladder (INFO, WARN, THROTTLE, SEVER) decides when that access is cut, capturing state at each tier before escalating. The default-deny cutoff here and ADR-033's misbehavior-triggered cutoff do not overlap: one closes the static device surface, the other revokes a granted mediation socket at runtime.

**What this amendment does not claim.** The conditional unlock path of rule 2 (checking that the host IOMMU reports groups, that the GPU is alone in its group, and that an operator deviation is on record before a `<hostdev>` attach) is still design without code, and no runner in the org has a real IOMMU plus a real GPU. The rule 7 builder-id store is still operator-set. The honesty note above stands for both gates; this amendment records that the default-deny side of rule 1 and rule 2 is enforced and CI-proven in software, and that `docs/TODO.md` item "Open a follow-up ADR (or amend ADR-031)" is answered for the shipped half. Some shipped file comments still cite "ADR-024 rule 1" from the pre-renumbering ADR index; they refer to this ADR.

## ADR-032: Kernel+Rootfs Split as a First-Class yubiOS Principle

**Date:** 2026-07-29
**Status:** Accepted
**ADR:** ADR-032
**Related:** ADR-006 (both mkosi and bootc build paths), ADR-007 (composefs), ADR-013 (A/B updates via systemd-sysupdate), ADR-022 (Unified OCI Distribution), OMN-51, B-BOOTC-SEAL

**Context.** Three pre-existing ADRs implicitly define a kernel+rootfs split that the codebase has not named as a single principle:

- **ADR-006** contrasts the two build paths and notes mkosi produces "signed UKI `.efi`, dm-verity root, composefs image" (3 separate artifacts) while the bootc path produces a single "OCI image deployable via `bootc install to-filesystem`".
- **ADR-013** (A/B updates) describes updates as 4 separate artifacts: new `/usr` partition, verity data partition, PKCS#7 signature partition, and a new UKI in the ESP — the kernel (`/EFI/Linux/bootc/...`) is structurally separable from the rootfs (`/sysroot`).
- **ADR-022** (Unified OCI Distribution) already publishes kernel and rootfs as separate OCI tags on `0mniteck/yubios`: `firmware`, `installer` (UKI), `latest` (bootc OS image), `dev` (test-only). The tag scheme acknowledges the split at the distribution surface.

The phrase "kernel+rootfs split" is **not** present in `docs/ADR.md` anywhere; grep across the file confirms 0 occurrences. The three ADRs above establish the pattern as an implicit invariant.

The split matters because:

1. **A/B updates (ADR-013)** move only the rootfs when the kernel is unchanged, and only the kernel when the rootfs is unchanged; conflating them forces both to be re-fetched and re-verified on every update.
2. **Reproducibility (ADR-030)** is sharper when each artifact is independently pinable: a kernel regression pins to a known UKI digest, a rootfs regression pins to a known composefs digest, and provenance attestations can target each piece separately.
3. **Bootc's composefs fsverity chain (B-BOOTC-SEAL)** is "unsealed" specifically because the BLS digest anchor mutates per image rebuild — the fix (PR #2305 in bootc v1.16.4, plus the BLSConfig `uki` key from PR #2269 in v1.16.3) requires the kernel artifact to be addressable separately so its digest stays stable across rootfs-only changes.

**Decision.** yubiOS adopts the **kernel+rootfs split as a first-class principle**. Specifically:

1. **The kernel (UKI) is a separately-published OCI artifact** at `docker.io/0mniteck/yubios:uki-<sha>-<arch>`, alongside the bootc OS image (`latest`, `<sha>`). The UKI is built once, signed once via `systemd-sbsign` + PKCS#11 against U2F/HSM PIV slot 9c (ADR-008), and published per ADR-022's per-artifact tag scheme.
2. **The bootc OCI image is the rootfs.** Its `/usr/` is composed of composefs EROFS + fsverity (ADR-007). The image's `containers.bootc` label is unchanged; the image is installed via `bootc install to-filesystem` with the standard yubiOS install config (`usr/lib/bootc/install/50-yubiOS.toml`).
3. **Both paths (mkosi, bootc) agree on the cmdline.** The bootc install config sets `[install] kargs = ["root=dissect", "mount.usr=dissect", "rw", "audit=1", "audit_backlog_limit=8192"]` (added by this ADR; `audit=1` since ADR-035), matching `mkosi.conf`'s `[Content] KernelCommandLine`. bootc embeds these in the `.cmdline` PE section of its auto-generated UKI at install time, so the two paths produce byte-identical kernel cmdlines at runtime (per ADR-006's "both paths behave identically at runtime" principle).
4. **A BLSConfig drop-in for the pre-built UKI is staged as Phase 2.** The signed `yubios.efi` lands inside the `0mniteck/yubios:uki-<sha>` artifact; `usr/lib/yubiOS/uki/install-uki.sh` (shipped now, not yet wired) documents the install-time copy path: write the UKI to the ESP at `/EFI/Linux/bootc/bootc_composefs-<digest>.efi` (bootc 1.16.3 hard-coded path per `crates/lib/src/bootc_composefs/boot.rs`), write a BLS `.conf` containing `uki /EFI/Linux/bootc/bootc_composefs-<digest>.efi` (v1.16.3 BLSConfig key per PR #2269). The wiring is Phase 2 because bootc 1.16.3 has no project-authored BLSConfig drop-in intake; the intake mechanism is one of the follow-ups listed below.

**Follow-ups (deferred, not part of this ADR).**

- **B-BOOTC-SEAL Phase 2:** bootc-side patch to mirror the secureboot-keys flow at `/usr/lib/bootc/install/loader-entries/` so yubiOS can ship a BLS `.conf` drop-in alongside the UKI artifact. Without this, the pre-built UKI is published but bootc's install still generates its own UKI at install time.
- **Base bump to fedora-bootc carrying bootc v1.16.4+** for the `bootc container split-kernel-and-rootfs` subcommand (the documented sealed-flow enabler in `docs/ARCHITECTURE.md` L244-278) and the user-provided-kargs extension (PR #2305). v1.16.4 was released 2026-07-15; Fedora 45 rebuilds lag by 1-2 weeks.
- **`bootc container ukify` integration in the build pipeline** as the long-term signer, replacing the mkosi `--secure-boot-sign-tool systemd-sbsign` step. Requires packaging `pkcs11-provider` and `softhsm2` into fedora-bootc, or a different buildroot strategy; the sealed-flow design in `docs/ARCHITECTURE.md` L264-271 sketches the invocation.

**Consequences.**

- The bootc install config (`usr/lib/bootc/install/50-yubiOS.toml`) gains a `[install] kargs = [...]` line so bootc's auto-generated UKI matches mkosi's.
- `yubiOS-bake.hcl` gains a `yubios-uki` target that packages the pre-built signed UKI as a separate scratch-rootfs OCI artifact. `ci_mkosi-installer.yml` is extended to extract the signed UKI into `inst/uki/` and publish the artifact via Bake.
- `docs/BLOCKERS.md` `B-BOOTC-SEAL` is downgraded in scope: the kernel-side artifact split is now shipped (this ADR closes that half); the install-time BLSConfig wiring to use the pre-built UKI remains open (Phase 2 follow-up above).
- `refs/kernel-rootfs-split-2026-07-29.md` is the research note that motivated this ADR; it cites the exact bootc upstream source paths (v1.16.3 PR #2269, PR #2305) and the yubiOS-side seams (yubiOS-bake.hcl target naming, ci_mkosi-installer.yml SoftHSM pipeline).

## ADR-033: Misbehavior-Triggered PCI-Mediation Cutoff Policy

**Date:** 2026-07-30
**Status:** Proposed
**ADR:** ADR-033
**Related:** ADR-031 (GPU trust boundary — virtio-gpu default, vfio-user preferred, IOMMU-gated PCI passthrough), OMN-144 (one-pager), OMN-145 (prior-art search), OMN-146 (bare-metal PCI-passthrough scope), OMN-147 (trigger model), `drm-gpu-quota-secure-time` skill (cousin: resource-exhaustion policy)
**Background:** [refs/adr-033-misbehavior-cutoff-policy-2026-07-28.md](../refs/adr-033-misbehavior-cutoff-policy-2026-07-28.md) ([SOLO] ideation, V3 finalist), [refs/adr-033-prior-art-search-2026-07-28.md](../refs/adr-033-prior-art-search-2026-07-28.md) (sources + gap analysis)

**Context.** ADR-031 established the yubiOS GPU trust boundary: virtio-gpu is the default device model, vfio-user is the preferred mediation layer when a workload must reach a physical GPU, and IOMMU-gated PCI passthrough is the post-launch hardware enforcement gate. ADR-031 settled the *mechanism*. This ADR settles the *policy* that decides when to invoke the boundary.

A workload (typically an AI/ML model inside a yubiOS bootc VM) that reaches a GPU via vfio-user can misbehave in ways that the device boundary can observe but the model cannot observe or attack: DMA-window anomaly patterns, suspicious region-access frequencies, syscall sequences inconsistent with the declared workload. ADR-031's rule 5 (no trust-boundary component may consume GPU state) closes the model-self-policing failure mode — the policy that decides when to invoke ADR-031's mechanism must therefore live outside the model, in the same place ADR-031 puts the device: the vfio-user server.

The threat model is concrete: an untranslated DMA-capable device can read an unsealed LUKS volume key straight out of guest RAM. The current policy (ADR-031 only) is "let the workload run; trust the boundary." That trust is correct for well-behaved workloads but cannot be unconditional for workloads that exhibit behavioral patterns known to be unsafe. A behavioral cutoff policy is the missing piece.

The mechanism family decision tree (per the prior-art search at `refs/adr-033-prior-art-search-2026-07-28.md`):

1. **vfio-user protocol** (QEMU, Nutanix libvfio-user) — the substrate. Mutual-distrust validation is per-message, not per-pattern. Built-in response to misbehavior is reset (discards state). No trigger vocabulary. No severity ladder. No forensic-state capture.
2. **VFIO mdev** (kernel-mediated, vendor-driver) — isolation unit = IOMMU group, not the mdev itself. Behavioral handling is delegated to vendor driver error paths. No shared policy engine across vendors. No severity ladder.
3. **NVIDIA vGPU / SR-IOV / MIG** — closest commercial cousin. Resource-scheduling policies (Best Effort / Equal Share / Fixed Share) are orthogonal modes, not escalating tiers. Suspend-resume discards in-flight GPU work. Policy lives in the hypervisor/orchestration layer, not the device boundary.

The closest cousin in the yubiOS repo is `drm-gpu-quota-secure-time` (per-cgroup VRAM quota + SMC hard cutoff on Rockchip). Different trigger (resource exhaustion, not behavioral) and complementary, not duplicative.

**Decision.** yubiOS adopts a **4-tier severity ladder** (INFO → WARN → THROTTLE → SEVER) for behavioral cutoff of AI/ML workloads at the vfio-user boundary, with **state-preservation-before-cutoff** as the design invariant. Specifically:

1. **The ladder lives in the vfio-user server process**, not the orchestrator/hypervisor. Closes the model-self-policing failure mode — the model cannot observe or attack its own evaluator (per ADR-031 rule 5). The server exposes a pluggable trigger evaluator interface; the initial evaluator is a DMA-window anomaly score with tunable threshold.

2. **Each tier captures the prior tier's state before escalating.** Forensic preservation is monotonic: an INFO log is captured before a WARN snapshot; a WARN metadata snapshot is captured before a THROTTLE state snapshot; a THROTTLE state snapshot is captured before a SEVER full-VM snapshot. The design invariant: a higher tier never fires without the lower-tier capture being durable first.

3. **SEVER snapshots and severs — does not kill.** VM state (qcow2 + bootc delta) is snapshotted; the vfio-user socket is revoked; the VM is frozen; an operator webhook fires. The VM stays alive at SEVER — only the device access is severed. A fresh vfio-user socket can be attached later in a clean environment.

4. **The trigger model is workload-agnostic** (per OMN-147, not finalized here). No LLM-agent-vs-training-vs-inference distinctions in the policy itself; workload-specific triggers can be downstream issues.

5. **The honesty note carries forward from ADR-031.** ADR-031's hardware IOMMU enforcement is post-launch. The SEVER cutoff operates in *software* on top of ADR-031's *design* — the policy is in scope now, even before the hardware gate is validated. The software policy is also the right test bed for what the hardware gate eventually enforces.

**Key Assumptions to Validate (per OMN-144 one-pager).**

- [ ] **A1.** Misbehavior can be detected from a vfio-user-server-side observer without seeing model internals. *Test:* prototype a vfio-user server watching DMA-window patterns and flagging anomalies; check false-positive rate against known-good traffic.
- [ ] **A2.** VM state can be snapshotted at SEVER without losing GPU's pending work. *Test:* qcow2 snapshot + vfio-user socket teardown + cold-restore; measure model recovery time.
- [ ] **A3.** Operators will respond to a SEVER alert within the model-state-preservation window (e.g., minutes, not hours). *Test:* simulation with synthetic operator response times.
- [ ] **A4.** The severity ladder is monotonic — a higher tier is never triggered without a lower one being captured first. *Test:* policy state-machine verification.

**Consequences.**

- The vfio-user server (currently a thin protocol layer) gains a pluggable trigger evaluator interface and a 4-tier policy engine. The protocol itself is unchanged — the policy sits on top, like ADR-031's mechanism sits below.
- An audit log captures every tier transition with: timestamp, trigger signal, tier, action, snapshot hash. This is the "what was the system doing when it misbehaved" log that AI safety papers currently lack.
- The NVIDIA vGPU Fixed Share + suspend-resume pattern is the closest commercial analogue but is policy-mode (orthogonal modes), not escalation; ADR-033's contribution is *escalation with state-preservation*. NVIDIA's discard-on-suspend is the explicit differentiator — ADR-033's SEVER preserves.
- The `drm-gpu-quota-secure-time` skill's SMC-based hard cutoff (resource-exhaustion) and ADR-033's behavioral ladder operate at different layers (DRM cgroup vs vfio-user server); both can fire on the same workload with different state captures. They are complementary, not duplicative.
- OMN-146 (bare-metal PCI-passthrough testing in scope for v1?) and OMN-147 (trigger model — what counts as misbehavior?) are downstream of this ADR. The policy is in scope now; the trigger model and the hardware test bed are post-launch or scope-deferred per their respective Linear threads.

**Follow-ups (deferred, not part of this ADR).**

- **OMN-146:** Decide whether bare-metal PCI-passthrough testing is in scope for v1 launch. Affects whether A2's "qcow2 snapshot + vfio-user socket teardown + cold-restore" test runs on real hardware or stays in QEMU-only.
- **OMN-147:** Define the trigger model. Affects what "DMA-window anomaly" means precisely. Default-first evaluator is anomaly-score with tunable threshold; the formal vocabulary is OMN-147's work.
- **Open Questions (carried forward from the one-pager):**
  - OQ1. Where do trigger evaluators live — in the vfio-user server, in a sidecar, or in a separate observer process? Default: in-process for the initial evaluator, sidecar-extractable later.
  - OQ2. Who owns the snapshot at SEVER — the host (operator can reattach) or the guest (guest controls its own state)? ADR-031's rule 5 cuts against guest-side capture; default is host-owned snapshot.
  - OQ3. How does this interact with `drm-gpu-quota-secure-time`? Both can fire; their state captures differ. The MVP does not unify them.
  - OQ4. What's the recovery story after SEVER? Fresh vfio-user socket + cold VM resume. A "clean room" vfio-user server with verified inputs is a downstream improvement.

**Where the depth lives.** The ideation one-pager ([SOLO] V3 finalist, refs/adr-033-misbehavior-cutoff-policy-2026-07-28.md) and the prior-art search (refs/adr-033-prior-art-search-2026-07-28.md, 14 cited sources across the vfio-user / mdev / NVIDIA vGPU families) carry the long-form reasoning. This ADR is the decision anchor.

## 2026-09-18 drift check (wayfinder round 11, cycle 5)

ADR.md (round-9 cycle-1 mojibake-repaired): the ADR corpus is unchanged this round; the round-8 upstream note (bootc v1.16.13) keeps ADR-032/OMN-150 option (b) viable; note additive.

---

## ADR-034: Local Composefs OCI Image Repository and Automatic U2F/HSM UKI Re-Signing on Kernel and OS Updates

**Date:** 2026-11-17
**Status:** Accepted
**ADR:** ADR-034
**Related:** ADR-002 (Secure Boot signing via PIV slot 9a), ADR-006 (both mkosi and bootc build paths), ADR-007 (composefs + dm-verity), ADR-008 (`systemd-sbsign`), ADR-013 (A/B updates), ADR-032 (Kernel+Rootfs Split), Linear OMN-171, OMN-191
**Background:** Hardware bring-up and enrollment logs `fvf11-4f6f49f9.new` and `fvf12-948afc8e.new` on Radxa ROCK 5B (`rk3588`), [refs/rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md](../refs/rock5b-hardware-milestone-and-uki-local-oci-2026-11-17.md)

**Context.** On 2026-11-17 (`fvf11-4f6f49f9.new` and `fvf12-948afc8e.new`), the Radxa ROCK 5B (`rk3588`) completed full 5-step physical U2F/HSM enrollment (`enroll-sb.sh` PIV slot `9a` `PK`/`KEK`/`db` StandaloneMM enrollment + UKI re-signing, `enroll-luks.sh` `crypt > lvm > (usr_a 1%, usr_b 1%, yubios-root 96%, 2% free)` + 3-way `/usr` OverlayFS, `enroll-homed.sh`, `enroll-ssh.sh`, `enroll-pam.sh`) and rebooted cleanly under enforcing UEFI Secure Boot (`secureboot: Secure boot enabled`, `Kernel is locked down from EFI Secure Boot mode`).

Subsequent testing of a package/kernel update (`kernel-7.3.3-300.fc45.aarch64` -> `kernel-7.3.4-300.fc45.aarch64` in `fvf12-948afc8e.new` L4552-L6675) exposed two structural gaps in the day-2 upgrade lifecycle:

1. **Cross-device `EXDEV` in `05-rpmostree.install` and missing UKI re-sign hook:** When `dnf`/`rpm` or `rpm-ostree` installs a new kernel while `/usr` is mounted as the 3-way OverlayFS (`lowerdir=/run/yubiOS/ab/usr-b/lower:/run/yubiOS/ab/usr-base,upperdir=/run/yubiOS/ab/usr-a/upper,workdir=/run/yubiOS/ab/usr-a/work`), upstream `/usr/lib/kernel/install.d/05-rpmostree.install` runs `dracut` in `/tmp` (`tmpfs`) and attempts an cross-filesystem `rename()` into `/usr/lib/modules/<kver>/initramfs.img`, failing with `Invalid cross-device link (os error 18)`. Furthermore, neither the `dnf`/`rpm` route nor the `rpm-ostree`/`bootc` route had a hook to rebuild the Type2 UKI (`ukify` / `bootc container ukify`) and re-sign it with the owner's attached U2F/HSM PIV slot `9a` `db` key (`systemd-sbsign`). Under enforcing UEFI Secure Boot (`SetupMode=0`), an unsigned or CI-signed UKI is rejected at the next boot.
2. **No local composefs OCI image store on the machine for re-signed ukified images:** In CI (`Containerfile` stages `rootfs` -> `uki` -> `prefinal` -> `FROM scratch`), `bootc` images are sealed by computing the rootfs composefs digest (`bootc container compute-composefs-digest`), embedding `composefs=<digest>` into `/boot/EFI/Linux/<kver>.efi`, and packaging the single-layer OCI image. On the booted machine, however, `enroll-sb.sh` only signed the EFI binaries in-place on the ESP without recording or committing a local composefs OCI image containing the owner-signed UKI, and kernel/OS updates had no local OCI repository (`oci:/var/lib/yubiOS/oci`) to stage and deploy re-signed ukified images.

**Decision.** yubiOS establishes a unified **on-device UKI re-sign and local composefs OCI image pipeline** (`/usr/lib/yubiOS/uki/uki-sync-and-sign.sh`, symlinked as `/usr/bin/yubiOS-uki-sync`) that is invoked both on **every kernel/initramfs/UKI update** (across both `dnf`/`rpm` and `rpm-ostree`/`bootc` routes) and during **initial `yubiOS-enroll` (`enroll-sb.sh` / `enroll.sh`)**:

1. **Same-filesystem `dracut` initramfs generation in `05-rpmostree.install`:**
   - `/usr/lib/kernel/install.d/05-rpmostree.install` (and its `/etc/kernel/install.d/05-rpmostree.install` shadow so package upgrades cannot clobber it) overrides upstream's cross-device `rename()` behavior when `/usr` is writable (3-way OverlayFS or unlocked deployment). It stages the new initramfs to a same-filesystem temporary file `/usr/lib/modules/<kver>/.initramfs.img.tmp.$$` via `dracut --no-hostonly --force --kver "<kver>"` and atomically renames it to `/usr/lib/modules/<kver>/initramfs.img`, eliminating `os error 18` (`EXDEV`).
2. **Automatic UKI assembly and U2F/HSM PIV slot `9a` re-signing across both `dnf`/`rpm` and `rpm-ostree`/`bootc`:**
   - `/usr/lib/kernel/install.d/95-yubios-uki-resign.install`, `/usr/lib/rpm/macros.d/macros.yubios-uki` (`%transfiletriggerin` on `/usr/lib/modules` and `/boot/EFI/Linux`), and `yubiOS-uki-resign.path` / `yubiOS-uki-resign.service` all converge on `/usr/lib/yubiOS/uki/uki-sync-and-sign.sh`.
   - When invoked for a kernel version `<kver>` (or `--from-signed-esp` during `enroll-sb.sh`), `uki-sync-and-sign.sh`:
     a. Resolves the active or staged rootfs composefs digest (`bootc container compute-composefs-digest`, `/proc/cmdline` `composefs=`, or `fsverity digest` / `sha512sum`).
     b. Builds a Type2 UKI (`bootc container ukify` or `ukify build`) combining `/usr/lib/modules/<kver>/vmlinuz`, `/usr/lib/modules/<kver>/initramfs.img`, the kernel command line (`composefs=<digest>` + `/usr/lib/bootc/kargs.d/50-yubiOS.toml` + `/usr/lib/bootc/install/50-yubiOS.toml`), and `/usr/lib/os-release`.
     c. Signs the resulting UKI (and `systemd-boot` loader binaries on the ESP if unsigned or updated) with the attached U2F/HSM PIV slot `9a` key (`pkcs11:id=%01;type=private`) via `systemd-sbsign` and verifies each signature against `/var/lib/yubiOS/secureboot/db.crt` with `sbverify`.
3. **Local composefs OCI Image Repository (`/var/lib/yubiOS/oci`):**
   - Mirroring the `Containerfile` `uki` -> `FROM scratch` OCI build path, `uki-sync-and-sign.sh` maintains a standard OCI Image Layout v1.0.0 repository at `/var/lib/yubiOS/oci` (persisted on `/var/home/.yubios-oci` when the LUKS2+LVM `yubios-root` volume is mounted):
     - `oci-layout` (`{"imageLayoutVersion": "1.0.0"}`)
     - `blobs/sha256/<digest>` storing the gzipped tar layer (`/boot/EFI/Linux/<kver>.efi` + `/boot/EFI/Linux/bootc/bootc_composefs-<composefs_digest>.efi` + `/usr/lib/yubiOS/uki/yubios.efi`), the deterministic OCI image config JSON (`Labels: {"containers.bootc": "1", "ostree.bootable": "true", "org.yubios.uki.kver": "<kver>", "org.yubios.uki.composefs": "<composefs_digest>", "org.yubios.uki.signer": "piv-slot-9a"}`), and the OCI image manifest JSON.
     - `index.json` publishing local tags `yubios-local:latest`, `yubios-local:<kver>`, and `yubios-uki:<composefs_digest>` (consumable via `oci:/var/lib/yubiOS/oci:yubios-local:latest`).
     - `composefs/bootc_composefs-<composefs_digest>.efi` and `last-deployed.json` recording the active signed UKI sha256, composefs digest, kernel version, and OCI manifest digest.
4. **Unified ESP + `BLSConfig` + `bootc` Deployment at Both Enrollment and Upgrade Time:**
   - Every run of `uki-sync-and-sign.sh` (including at the end of `enroll-sb.sh resign` / `all` during initial `yubiOS-enroll`) atomically installs the U2F/HSM-signed UKI to `/EFI/Linux/bootc/bootc_composefs-<composefs_digest>.efi` on the ESP, updates `/loader/entries/bootc_yubios-<version>-1.conf` (`uki /EFI/Linux/bootc/bootc_composefs-<composefs_digest>.efi`), and stages the local OCI reference in `/var/lib/yubiOS/oci`.

**Consequences:**
- Both `dnf`/`rpm` kernel updates (on the 3-way `/usr` OverlayFS) and `rpm-ostree`/`bootc` image updates share a single fail-closed UKI re-sign and local OCI store path.
- If a kernel update runs while no U2F/HSM or `db.crt` is enrolled yet (pre-enrollment setup mode), `uki-sync-and-sign.sh` still builds the UKI, commits the unsigned staging artifact into `/var/lib/yubiOS/oci`, and stages it on the ESP so `yubiOS-enroll` can sign and seal it later; once `db.crt` is enrolled (`SetupMode=0` / `.sb-enrolled` present), `uki-sync-and-sign.sh` requires the U2F/HSM PIV slot `9a` signature and `sbverify` check to pass before replacing any signed UKI on the ESP.

**Amendment (2026-12-14, OMN-210 / OMN-212): backup signer selection and A/B rollback preservation.**

- `uki-sync-and-sign.sh` picks the signing certificate by matching a freshly exported slot
  `9a` public key against `db.crt` or `db-backup.crt`; it never trusts a cached
  `slot9a-pub.pem`. With several keys inserted it addresses the key by its per-serial
  PKCS#11 token URI, so a backup U2F/HSM can re-sign UKIs after the primary is lost.
- A rebuilt UKI command line is `kargs.d` plus `composefs.digest=`/`composefs=`, taken from
  the booted command line or the staged deployment.
- BLS entries written by `bootc` are re-signed in place and are never rewritten to point at
  the newest UKI, so the previous deployment stays bootable as the A/B fallback and
  `bootc rollback` keeps a signed target. `yubiOS-upgrade` runs `bootc upgrade`, the
  attended slot `9a` re-sign and the post-boot verification as one owner action.

---

## ADR-035: Runtime Integrity: composefs verity=require (image), Read-Only-by-Default /usr Upper with Attested Drift, IMA Measurement + Signed Policy, audit=1, SELinux Off for Beta

**Date:** 2026-12-14
**Status:** Proposed (lands with the Beta PR; Accepted once the OMN-211 VM and one-board tamper legs are green)
**Related:** ADR-003, ADR-007, ADR-013, ADR-016, ADR-032, ADR-034, OMN-207, OMN-211, OMN-218, OMN-205
**Background:** `fvf48-ca97be01.new` (ROCK 5B) and `fvf49-d451e0d5.new` (RockPro64) at `e4579e9f`; the BETA.md runtime-integrity gate.

**Context.** Production kargs shipped `selinux=0 audit=0 ima_policy=tcb rw`. The signed IMA
custom policy (`stage-ima-policy.sh`, the `yubios-ima-mokvar` driver, dracut `99yubios-ima`)
loads on every boot of both boards, including Boot 2 after owner enrollment. `/usr` is a
3-way OverlayFS whose lower layer is the composefs image (`verity=require`, digest bound
into the Secure-Boot-signed UKI command line) and whose upper layer is `lvm/usr_a` (ext4,
LUKS2 with FIDO2 at rest), kept so `dnf` and `kernel-install` day-2 updates persist
(ADR-034). The old kargs comment "/usr execution appraisal is enforced by composefs +
fs-verity" holds for the lower layer only.

**Decision.**

1. **Image layer: composefs is the enforcement mechanism.** fs-verity checks every byte
   reachable through the lower layer against the composefs EROFS metadata whose digest sits
   in the signed UKI. A tampered object fails closed with `EIO`. Beta adds no IMA appraisal
   for `BPRM_CHECK`, `MMAP_CHECK` or `FILE_CHECK`.
2. **Upper layer: read-only by default.** `ab-etc-merge.sh` remounts the `/usr` overlay
   mount read-only (per-mount flag) right after mounting it. Writes happen only inside
   `yubiOS-usr-txn <cmd>`, which runs `<cmd>` in a private mount namespace where the `/usr`
   mount is flagged read-write again. `/etc/yubiOS/usr-upper-writable` opts a machine out for
   development, and attestation reports that flag.
3. **Upper drift is measured and attested.** Every boot, `ab-etc-merge.sh` writes
   `/run/yubiOS/usr-upper.manifest` (sha256, mode, owner per regular file, sorted) and
   `/run/yubiOS/usr-upper.sha256`. `yubios-attestd` adds the digest, file count and opt-out
   flag to protocol v2 bundles, so a verifier can require an empty upper or an allow-listed
   manifest.
4. **IMA: measurement plus signed policy appraisal.** `ima_policy=tcb ima_hash=sha256` stays,
   with the signed `/etc/ima/ima-policy` (`POLICY_CHECK` appraised under Secure Boot). On the
   ARM64 boards the fTPM is a module, so IMA runs in TPM-bypass and PCR 10 is never extended;
   the IMA log is evidence without a TPM binding until the fTPM is available before `init_ima`.
5. **`audit=1`** in all three command-line sources (`usr/lib/bootc/kargs.d/50-yubiOS.toml`,
   `usr/lib/bootc/install/50-yubiOS.toml`, `mkosi.conf`) with `audit_backlog_limit=8192`, and
   `auditd.service` enabled. auditd consumes records over unicast netlink, so the kernel keeps
   audit records off printk and the serial console. No syscall audit rules ship by default.
6. **SELinux stays off for Beta** (`selinux=0`). The composefs image is built unlabeled
   (rootless BuildKit on Ubuntu runners), and enforcing or permissive mode with an unlabeled
   root breaks `systemd-journald`, `dbus-broker`, `polkit` and `systemd-homed`. Substitute
   controls: Secure Boot with lockdown, composefs `verity=require`, BPF-LSM
   `RestrictFileSystems=` with systemd sandboxing, and the read-only `/usr` upper. Revisit
   when (a) build-time `setfiles -r` labels survive the two-build reproducibility proof,
   (b) a VM lane boots `enforcing=0` with zero AVCs on the enrollment, GDM and homed path, and
   (c) one board then runs permissive for one release.

**Consequences.**

- Tamper tests (CI VM plus one board): `touch /usr/bin/yubios-tamper` returns `EROFS`; a
  modified composefs object behind `/usr/bin/true` makes its execution fail with `EIO`;
  `yubiOS-usr-txn dnf -y reinstall <pkg>` succeeds and the next boot reports a changed upper
  manifest digest.
- On a device, `dnf` runs as `yubiOS-usr-txn dnf ...`; plain `dnf` gets `EROFS` on `/usr`,
  which is the intended failure.
- Root can still remount. Prevention against an attacker who already holds root is out of
  Beta scope; detection comes from the attested upper manifest and the IMA log.

---

## ADR-036: Self-Service owner-setup-mode Media and the RK3588 TPL Redistribution Gate

**Date:** 2026-12-14
**Status:** Proposed (lands with the Beta PR; Accepted once a non-author installs from `docs/INSTALL.md` alone, OMN-213)
**Related:** ADR-002, ADR-019, ADR-020, ADR-022, ADR-029, OMN-209, OMN-213, OMN-221

**Context.** Until this change, every yubiOS medium came from `scripts/flash-device-e2e.sh`
on the `rock1` runner or a root shell, and it copied the image's CI-staged `PK`/`KEK`/`db`
and `PK_null.auth` onto the ESP. That contradicts the Beta self-service bar ("first-boot
owner enrollment works with no runner-staged CI keys"). `enroll-sb.sh all` already enrolls
an owner from PIV slot `9a` when `SetupMode=1`, and a fresh ARM64 card boots with an empty
volatile store, so a medium without ESP keys is the correct artifact. The ROCK 5B loader
embeds the proprietary Rockchip DDR/TPL blob (`rk3588_ddr_lp4_2112MHz_lp5_2400MHz_v1.24.bin`,
PINNED.md), whose redistribution PINNED.md ties to a licence decision.

**Decision.**

1. `FLASH_SB_KEY_STAGING=owner-setup-mode` in `flash-device-e2e.sh` stages no Secure Boot
   variables, removes any `*.auth`, `*.esl`, `*.key`, `*.crt` or `*.cer` that `bootc install`
   placed under `EFI/yubiOS/`, refuses to run with a flash-time U2F/HSM, and writes the
   marker `EFI/yubiOS/KEY_STAGING`. The default stays `ci`, so `rock1` runs are unchanged.
   CI-signed loaders are checked against the image's public `db.crt` (`CI_DB_CRT`) in both
   modes, and no `*.key` file from the image is ever copied.
2. `scripts/build-board-sd-image.sh` assembles that medium on a loop device and emits
   `yubios-<board>.img.zst`, `yubios-<board>.MANIFEST.txt` and `SHA256SUMS`. It accepts only
   a digest-pinned `--image`, needs a host of the target architecture (or
   `FLASH_HOST_UNAME_OVERRIDE` with qemu-user binfmt), and checks the finished ESP itself.
3. `ci_mkosi-installer.yml` builds `rockpro64-rk3399` and `x86_64-uefi` media from
   `docker.io/0mniteck/yubios:latest` (resolved to its digest) on GitHub-hosted runners. With
   `release_tag` set, `release-assets` signs every `.img.zst` and `SHA256SUMS` keyless
   (GitHub OIDC, Fulcio, `cosign sign-blob --bundle`), verifies each bundle against the
   `ci_mkosi-installer.yml` workflow identity, splits files above 2 GiB, and uploads them.
4. **RK3588 TPL gate.** `rock5b-rk3588` media join the matrix only when the
   `publish_rk3588_tpl` input is `true`; it defaults to `false`. Flipping it is the recorded
   licence decision for that release. RockPro64 (open TPL) and x86_64 media carry no
   Rockchip blob.
5. The x86_64 artifact is a raw GPT USB image with the UEFI fallback loader
   (`EFI/BOOT/BOOTX64.EFI`). A hybrid ISO is out of Beta scope.

**Consequences.**

- The first boot's Setup Mode window becomes the enrollment trust point: whoever holds the
  device before first boot can enroll their own PIV key. THREAT_MODEL.md records this.
- ESP loaders stay CI-signed until `enroll-sb.sh` re-signs them with the owner key.
- Release verification needs no repository key:
  `cosign verify-blob --bundle <f>.sigstore.json --certificate-identity-regexp '^https://github\.com/yubi-OS/yubiOS/\.github/workflows/ci_mkosi-installer\.yml@refs/(heads|tags)/.+$' --certificate-oidc-issuer https://token.actions.githubusercontent.com <f>`.

---

## ADR-037: Digest-Preserved Base-Image Mirror (docker.io/0mniteck/build-cache) and Race-Free Scheduled Pin Refresh

**Date:** 2026-12-14
**Status:** Accepted under the scheduled refresh condition (OMN-214). [Fedora mirror verification and push](https://github.com/yubi-OS/yubiOS/actions/runs/50091268913/job/154437792216) landed [c501729a](https://github.com/yubi-OS/yubiOS/commit/c501729a8d69b2868053f50ee47db5c4d0862528) on 2026-12-17. [DHI refresh](https://github.com/yubi-OS/yubiOS/actions/runs/50093151395/job/154444490215) followed. [Image](https://github.com/yubi-OS/yubiOS/actions/runs/50155961394) and [installer](https://github.com/yubi-OS/yubiOS/actions/runs/50183463508) builds passed.
**Related:** ADR-015, ADR-030, OMN-170, OMN-214, PINNED.md, `playbooks/digest-bump-recovery.md`

**Context.** quay.io garbage-collects `quay.io/fedora/fedora-bootc` indexes soon after they
rotate off `:45`. The pin `sha256:9d63be4f...` (45.20261212.0) returned HTTP 404 within four
days of being pinned on 2026-12-10, after the same failure with `sha256:f3afa8b1...`. Every
commit pinning a collected digest stops building, and an unmirrored digest is unrecoverable.
The three fetch workflows ran only by hand and pushed with a bare `git push`, so the
`ci.yml` `fetches` group raced: the second and third pushes were rejected as
non-fast-forward.

**Decision.**

1. `fetch-fedora-bootc-manifest.yml` copies every resolved `:45` index, changed or not,
   with `skopeo copy --all --preserve-digests` to
   `docker.io/0mniteck/build-cache:fedora-bootc-45-<sha12>`. It also rescues the previous pin
   while quay.io still serves it. It first ensures the repository exists and is public
   through the Docker Hub API (non-fatal), then reads the copy back anonymously by digest and
   requires the raw index sha256 to equal the quay.io digest.
2. When the copy verifies and both `yubiOS.rego` and `tests/verify-package-floors.sh` accept
   `docker.io/0mniteck/build-cache@sha256:`, the workflow pins `Containerfile`,
   `ci_mkosi-installer.yml`, `ci_fork_gnome-control-center.yml` and the PINNED.md canonical
   `FROM` to the mirror ref. Until then pins stay on quay.io and the mirror is a retention
   copy. `--preserve-digests` keeps the index digest byte-identical, so reproducibility
   evidence and `FROM` digests do not change between the two registries.
3. The three fetch workflows run on a schedule: `fetch-fedora-bootc-manifest` Monday and
   Thursday 09:00 UTC, `fetch-dhi-manifest` 09:15, `fetch-released-tag-ref` 09:30. Scheduled
   runs share the `pin-refresh` concurrency group with `cancel-in-progress: false`. Each push
   is a 5-attempt `git fetch origin <branch> && git rebase origin/<branch> && git push origin
   HEAD:<branch>` loop. A manual dispatch from `main` still lands on `main` at once, which
   keeps the "run fetch CI, then build CI" flow intact.
4. `ci_docker-purge.yml` never deletes `fedora-bootc-*` tags in `build-cache`, in any mode
   and for any `repos` input.

**Consequences.**

- Rebuilding a released tag depends on the integrity of `docker.io/0mniteck/build-cache`.
  Digest identity is preserved, and policy admits the mirror only by digest.
- A failed copy or read-back fails the workflow after the quay.io pin is pushed, so the gap
  is visible on the run.
- `scripts/verify-beta-gates.py` (G1) accepts either registry form for the pinned digest,
  and in release mode (O1) it requires the digest to resolve on quay.io or the mirror.

**Amendment (2026-12-20, OMN-46 / ADR-038 Wave 3).** The mirror pins the Fedora base
only. The yubiOS image adds its own security version on top: `YUBIOS_SVN=1` in
`/usr/lib/os-release` (inside the composefs-verified `/usr` and the UKI `.osrel`
section) and the matching OCI label `org.yubios.svn="1"` on the `rootfs` stage of
`Containerfile`, `Containerfile.dev` and `Containerfile.assured`. A rebuild of a released
tag from the mirror keeps the SVN it shipped with; the SVN moves only forward and only
in a commit that says why. `yubiOS-upgrade` reads the label before staging and
`yubiOS-rollback-check.service` reads `os-release` on every boot (ADR-038 amendment).

---

## ADR-038: Dual-SoC Anti-Rollback Counter: RK3588 OTP Unary Counter on ROCK 5B, Gated RK3399 RPMB on RockPro64

**Date:** 2026-12-17
**Status:** Proposed. [Firmware built](https://github.com/yubi-OS/yubiOS/actions/runs/51677452713) with the Wave 3 pin. Hardware counter, simulation and OTP-HUK storage evidence remain pending (OMN-46).
**Spec:** [refs/omn46-rk3399-rpmb-rk3588-otp-counter-2026-12-16.md](../refs/omn46-rk3399-rpmb-rk3588-otp-counter-2026-12-16.md)

**Context.**

- The ROCK 5B (`fvf50`) has had an eMMC module fitted the whole time. U-Boot lists
  `mmc@fe2e0000: 0` and then prints `Card did not respond to voltage select! : -110` three
  times and `rpmb_get_dev_info: MMC device 0 init failed`; Linux probes the `sdhci-dwcmshc`
  host and enumerates no card. That is the signature of a bad or unseated board-to-board
  connection. Earlier records that said "no eMMC fitted" were wrong.
- The RockPro64 (`rk3399`) eMMC (`DA4032`, `mmcblk2rpmb`) enumerates, but OP-TEE at the
  pinned `optee_os` ref has no `rk3399` HUK: `platform_rk3399.c` defines no
  `tee_otp_get_hw_unique_key()`, so the weak `core/kernel/otp_stubs.c` stub (compiled because
  `rk3399` builds with `CFG_INSECURE=y`) returns 16 zero bytes. The RPMB key
  `huk_subkey_derive(HUK_SUBKEY_RPMB, CID)` would be a public function of the CID.
- `rk3588` OP-TEE reads its HUK from secure OTP words `0x104..0x107` (`OTP_S` at
  `0xfe3a0000`) and, at the pinned ref, generates and fuses one on the first HUK request
  when they are blank (`platform_rk3588.c` `generate_huk()` plus `persist_huk()`, reached from
  `tee_fs_init_key_manager()` at boot). That is an automatic physical OTP write, which the
  yubiOS hardware safety rule forbids.

**Decision.**

1. **ROCK 5B counter backend is RK3588 secure OTP.** Words `0x54..0x55` (Rockchip vendor
   U-Boot `OTP_UBOOT_ROLLBACK_OFFSET 0x150` bytes, `OTP_UBOOT_ROLLBACK_WORDS 2`), unary from bit
   0 of word `0x54`, 64 steps. OTP bits only go 0->1, so the index cannot decrease. Linux
   `rockchip-otp` maps only words `0x300..0x3ff` (`read_offset 0xc00`), so OP-TEE reads the
   counter, logs `YUBIOS_ROLLBACK otp_index=N/64` and serves it through a read-only PTA.
2. **No automatic OTP programming.** `CFG_YUBIOS_RK_HUK_AUTOFUSE ?= n`: a blank `rk3588` HUK
   stays blank and secure storage reports itself unavailable. HUK fusing and counter
   increments exist only in attended, per-chip ceremony builds (`huk_otp_ceremony`,
   `rollback_otp_target` plus `rollback_otp_commit`), which disable publish and Docker push.
   `rollback_otp_target` without `rollback_otp_commit` builds the same ceremony in simulation.
3. **RockPro64 RPMB stays refused** until OP-TEE reports a secret HUK
   (`huk_status=provisioned-secure`) from a ROM-verified chain. The opt-in
   `CFG_YUBIOS_RK3399_SEFUSE_HUK` plumbing reads EFUSE1 (`0xfffa0000`, secure-only in hardware)
   and fails with `TEE_ERROR_NO_DATA` on blank words, never falling back to zeros or to the
   public EFUSE0 CPU ID. It is off by default.
4. **OS side is read-only.** `rotpk-preflight.sh` adds `emmc_status=`, `counter_backend=` and
   `counter_state=` and a `--counter-dry-run` planner; `yubiOS-rollback-counter` adds
   `status`, `plan` and `ceremony` and refuses every write verb.

**Consequences.**

- An anti-rollback counter only protects a chain whose verifier is ROM-verified. On `rk3588`
  that is `OMN-45` (OTP RSA hash at words `0x270..0x277`, enable flag at word `0x8`); until it
  lands, the counter is a monotonic record that old firmware can ignore.
- A secret `rk3399` HUK needs, together: RK3399 ROM secure boot (SeFuse word 0 flags and
  words 16..23 RSA hash, a Rockchip-format signed loader that mainline U-Boot does not
  produce for `rk3399`), Rockchip confirmation that the chosen SeFuse reserved words (1..15 or
  24..30) are unused by the boot ROM, and an attended per-chip burn. None is in place, so
  RockPro64 RPMB key programming stays refused and the board stays on Path B.
- New `rk3588` boards flashed after the `OPTEE_OS_REF` bump keep a blank HUK until the owner
  runs the HUK ceremony build. Boards whose HUK was fused by earlier firmware are unaffected.
- `OMN-46` stays open: the ROCK 5B module needs reseating before its RPMB proof, and the
  OTP counter needs a compiled firmware build, a read-only boot log, and a rehearsal in
  simulation before any committed ceremony.

**Amendment (2026-12-20, Wave 3: OTP and SeFuse/RPMB userspace, OMN-46 / OMN-212).**
Spec: [refs/fvf52b-fvf53-slot9a-otp-rpmb-2026-12-20.md](../refs/fvf52b-fvf53-slot9a-otp-rpmb-2026-12-20.md).
Hardware context: `fvf52b` (RK3588) printed `counter_state=needs-secure-reader` and
`fvf53` (RK3399) printed `huk=zero-stub-no-rpmb-write counter_state=blocked-zero-stub-huk`.
Neither board had a userspace reader for the PTA that `optee_os@632e997f` already serves.

5. **Locked PTA ABI.** `yubios.rollback.pta` (`8f3c1e2a-4b6d-4c1e-9a51-0e7b2d46c388`)
   keeps `CMD 0 GET` unchanged and adds `GET_STATE` (1), `CHECK_SVN` (2), `SIM_ADVANCE`
   (3), `SIM_RESET` (4), `FUSE_ARM` (5), `FUSE_COMMIT` (6, magic `0x46555345`) and
   `RPMB_ADVANCE` (7). `mode_flags` bits: `0x01` simulation supported, `0x02` fuse-arm
   build, `0x04` armed, `0x08` simulation active, `0x10` HUK blocked, `0x20` RPMB key
   absent; `backend_id` 1 `rk3588-otp`, 2 `rk3399-rpmb`, 3 `qemu-ram`. A new read-only
   `yubios.rk3399.sefuse.pta` (`7a4e2b91-5c38-4d0f-8e62-1b9c3d57e399`) answers `STATUS`
   and `PROBE_PUBLIC` and never returns HUK words.
6. **One TEE client.** `usr/lib/yubiOS/tee-rollback-pta.py` (stdlib Python, `/dev/tee0`
   through the `<linux/tee.h>` ioctls) is the only file that talks to the TEE. Firmware that
   answers `NOT_IMPLEMENTED` to `GET_STATE` falls back to `GET` and reports
   `mode=legacy-readonly`. `YUBIOS_TEE_MOCK_STATE` runs the same state machine against a
   JSON file for the bats suite.
7. **Early boot check, A/B fallback.** `yubiOS-rollback-check.service` runs
   `rollback-counter.sh check` after `systemd-modules-load.service`, before
   `yubiOS-rotpk-preflight.service` and `yubiOS-boot-health.service`, and never against the
   display manager. It compares `YUBIOS_SVN` with the hardware floor and publishes
   `/run/yubiOS/rollback-counter` (`index= capacity= sim= mode= backend=`) and, on rk3399,
   `/run/yubiOS/huk-status` plus `sefuse-probe.json`, so `BETA_HW_PREFLIGHT` prints
   `counter_state=otp-index=N/64` on ROCK 5B and the live `blocked-<huk>-huk` reason on
   RockPro64. A downgrade exits 3 and fails the unit. The unit is `RequiredBy=` both
   `yubiOS-boot-health.service` and `boot-complete.target`, so the trial entry is never
   blessed and the ADR-039 boot counter falls back to the previous slot. No PTA, a blocked
   HUK or an unprogrammed RPMB key is a logged skip, and a reader fault exits 1, which the
   unit accepts (`SuccessExitStatus=1`).
8. **Upgrade gate.** `yubiOS-upgrade upgrade` reads the candidate's `org.yubios.svn` label
   with `skopeo inspect` and refuses to stage it (`UPGRADE_REFUSED_SVN`, exit 3) when
   `yubiOS-rollback-counter check --image-svn` refuses. `yubiOS-upgrade rollback` checks
   the rollback deployment's `YUBIOS_SVN` the same way when its `os-release` is reachable.
   `UPGRADE_STATUS` appends `rollback_svn=<floor>` only when the PTA answers, so the line
   is byte-identical on boards without one.
9. **Attended ceremonies only.** `rollback-counter.sh test-sim` exercises
   `SIM_ADVANCE`, compare-and-swap replay, a decrease, capacity, `CHECK_SVN` and
   `SIM_RESET` with zero burn and confirms the hardware index did not move.
   `advance --confirm-otp-fuse --to N` needs rk3588, `mode=hardware-armed` (a
   `rollback_otp_fuse_unlock` build), a terminal on stdin and stdout, no `CI`,
   `GITHUB_ACTIONS` or `INVOCATION_ID`, `N = hw+1` unless `--allow-jump`, and the operator
   typing `<challenge> BURN OTP STEP <N>` back before `FUSE_COMMIT`.
   `advance --confirm-rpmb-counter` refuses on rk3399 with the live SeFuse reason while the
   HUK or the RPMB key is unprovisioned. Bare write verbs stay refused.
10. **U-Boot check.** `firmware/u-boot/0004-cmd-yubios-rollback-pta-check.patch` adds
    `yubios_rollback check`, inserted right after the `YUBIOS_TPM_OK` marker in the Rockchip
    `CONFIG_BOOTCOMMAND`. It prints `YUBIOS_ROLLBACK_SKIP` and continues without a PTA, with
    a blocked HUK or with an unprogrammed RPMB key (a RockPro64 never hangs on it), and
    hangs only when `CONFIG_YUBIOS_FW_SVN` (0 today) is below the hardware counter.
11. **CI defaults stay safe.** `ci_firmware-rk.yml` gains `rollback_otp_fuse_unlock`
    (default `false`, rk3588 only, ceremony-only, publish and push off) and passes
    `CFG_YUBIOS_RK3399_SEFUSE_PTA=y` and `CFG_YUBIOS_RK3399_ROLLBACK_RPMB=y` to rk3399.
    The conf.h guard requires `CFG_YUBIOS_RK_ROLLBACK 1` plus a linked `yubios_rollback`
    symbol (`nm`) on rk3588, and refuses `CFG_YUBIOS_RK_ROLLBACK_FUSE_UNLOCK 1` outside
    its build. `CFG_RPMB_WRITE_KEY`, `CFG_RPMB_TESTKEY`, `burn_otp_fuses` and the fuse-arm
    input all default off.

Consequences of the amendment: `OPTEE_OS_REF` is pinned to `yubi-OS/optee_os@54fbb77d60b8048609003d3cb23ca2c6ab7dcf7a`
(squash of `yubi-OS/optee_os#3`), which moves the rollback PTA to `core/pta/yubios_rollback.c`
behind `CFG_YUBIOS_ROLLBACK_PTA` and adds the rk3399 SeFuse PTA and RPMB backend. The rk3399
SeFuse/RPMB assertions now run on every rk3399 build and fail closed when the ABI header
or a config is missing.
The OS SVN gate only protects a chain whose firmware is ROM-verified (`OMN-45`); until then
it is a monotonic record plus an upgrade-time refusal. The PIV slot `9a` root cause found
on `fvf52b` (fw 5.2.6 backup key) is fixed in its own lane under `OMN-210`.

## ADR-039: Native bootc Composefs A/B with BLS Boot Counting, Health-Gated Blessing and a Post-Switch-Root Watchdog

**Date:** 2026-12-17
**Status:** Accepted (code shipped; hardware proof pending under `OMN-212`)
**Builds on:** ADR-034 (owner re-sign of every BLS UKI), ADR-035 (`audit=1` kargs line)

**Context.**

- The real ESP is the vfat `p1` mounted at `/run/yubiOS/efi`. `/boot` is the ext4
  `/sysroot/boot` on `p2`, and only `/boot/EFI` is a bind of `/run/yubiOS/efi/EFI`, so
  `/boot/loader/entries` never sees the `loader/entries.staged/` directory that `bootc upgrade`
  and `bootc switch` write. `uki-sync-and-sign.sh` and `yubiOS-upgrade` searched `/efi`,
  `/boot/efi` and `/boot` and read only `loader/entries/`, so `yubiOS-upgrade upgrade`,
  `resign` and `--check` missed the staged UKI and left it CI-signed.
- `bootc` writes the new UKI straight to `ESP/EFI/Linux/bootc/bootc_composefs-<digest>.efi` and
  the staged BLS pair (`bootc_fedora-<ver>-1.conf` primary, `bootc_fedora-<ver>-0.conf`
  rollback) to `ESP/loader/entries.staged/`. `bootc-finalize-staged.service` swaps that
  directory into `loader/entries/` at shutdown with `renameat2(RENAME_EXCHANGE)`.
- A staged deployment that panics, hangs in userspace or never brings up its desktop had no
  automatic way back: the owner had to pick the rollback entry by hand on the serial console.
  The kernel default `CONFIG_PANIC_TIMEOUT=0` hangs forever after a panic, and `dw_wdt` was
  blacklisted, so no hardware watchdog ever fired.
- `p2` at `8G` held one composefs image with little room for a staged one, and the local OCI
  repository (`/var/lib/yubiOS/oci`) kept every blob and every `bootc_composefs-*.efi` copy it
  ever committed.

**Decision.**

1. **Storage.** `p2` (`yubiOS-root`) grows from `8G` to `16G`, formatted `ext4 -O verity`
   with `-J size=64 -m 1`, and stays the single `/sysroot` that holds the `bootc` composefs
   store (`/sysroot/composefs/images/<digest>` plus the shared fs-verity object store). A
   `12%VG` `yubios-var` logical volume on the LUKS2 `lvm` VG takes `/var/lib/yubiOS/oci` and
   `/var/lib/containers` off `/sysroot`. After every local OCI commit,
   `prune_local_oci_repo` deletes blobs that no manifest in `index.json` references (manifest,
   `config.digest` and `layers[].digest` form the keep-set) and every
   `bootc_composefs-<d>.efi` copy whose `<d>` is neither the current digest nor named by a
   `.conf` in `loader/entries/`, `loader/entries.staged/` or `/boot/loader/entries/`.
2. **One enlarged `/sysroot` with native `bootc` composefs A/B, in place of
   `sysroot-a`/`sysroot-b` partitions.** `bootc` hardcodes `/sysroot` as its physical root. The
   signed UKI `.cmdline` embeds `root=LABEL=yubiOS-root` from `kargs.d`, so a second root
   partition would need a second label and a second signed UKI for every deployment. `bootc`
   garbage-collects ESP UKIs that no deployment references, so UKIs for a partition slot it does
   not track would be deleted. Composefs shares content-addressed objects between deployments
   in one store, so two deployments fit in `16G` where two partition slots would each carry a
   full copy.
3. **Automatic fallback.**
   - `yubiOS-upgrade upgrade` (and `resign` when a staged deployment exists) re-signs the staged
     UKI with PIV slot `9a`, checks staged and rollback UKIs with `verify_pair`, and only then
     renames the staged entry `<stem>.conf` to `<stem>+3.conf` (`YUBIOS_BOOT_TRIES`). `bootc`
     parses every `*.conf` by content (`yubi-OS/bootc@0c5dd064`, `status.rs:309`,
     `rollback.rs:63`), so `bootc status` and the finalize swap keep working with counted names.
     `/var/lib/yubiOS/upgrade.state` records `staged_digest`, `rollback_digest` and `tries`.
   - Each boot of a counted entry moves the counter `+3` -> `+2-1` -> `+1-2` -> `+0-3`. U-Boot
     renames the file on the FAT ESP with `FAT_WRITE` and `FAT_RENAME`; an exhausted `+0-3`
     entry sorts after the rollback entry, so the next boot selects the rollback deployment.
   - `yubiOS-bootcount-finalize.service` (`Before=bootc-finalize-staged.service`, `ExecStop=`)
     runs after the shutdown swap. On an owner-enrolled system it demotes a new primary entry
     whose UKI verifies against neither `db.crt` nor `db-backup.crt` (`sort-key
     zzz-unsigned-staged`, the owner-signed rollback gets `sort-key bootc-fedora-0`) and logs
     `BOOTCOUNT_GUARD_UNSIGNED_STAGED`, so a bare `bootc upgrade` cannot make the next boot fail
     at UEFI Secure Boot. Otherwise it arms an uncounted primary entry with `+3`
     (`BOOTCOUNT_ARMED`).
   - `yubiOS-boot-health.service` (`Before=boot-complete.target`, no display-manager ordering)
     checks the composefs/overlay/erofs root, `systemd-homed`, the LUKS2 `/usr` overlay plus
     `/var/home` mount, and GDM on a graphical target. Healthy: `systemd-bless-boot good` with
     `SYSTEMD_ESP_PATH=/run/yubiOS/efi`, then a direct rename of the booted `<stem>+N.conf` to
     `<stem>.conf` on the ESP, because U-Boot sets no `LoaderBootCountPath`. Unhealthy trial
     boot with a rollback entry next to it: `BOOT_HEALTH_FAIL_REBOOT` and a reboot into the
     counter. A blessed or single-entry system only logs `BOOT_HEALTH_WARN`, so it never
     boot-loops.
   - `panic=10` in `kargs.d/50-yubiOS.toml` reboots 10 s after a kernel or initramfs panic.
   - `dw_wdt` leaves the modprobe blacklist. `53-yubiOS-optee-ftpm.conf` still omits it from the
     initramfs, so it loads only after switch-root, where PID 1 pets it
     (`system.conf.d/yubiOS-watchdog.conf`: `RuntimeWatchdogSec=30s`, `RebootWatchdogSec=10min`)
     and the initramfs FIDO2 PIN wait never races it.

**Consequences.**

- A staged deployment that panics, hangs or fails its health gate returns to the previous
  owner-signed deployment within three boots with no owner action; `yubiOS-upgrade verify`
  then reports `UPGRADE_BOOT_ROLLED_BACK ... auto_fallback=yes`.
- Health checks are availability controls. A malicious but owner-signed userspace can still
  bless itself; authenticity stays with the owner signature on every UKI (ADR-034).
- Cards flashed before the `16G` layout keep their `8G` `p2`; boot counting and the guard work
  on them, and the OCI GC keeps their store from growing without bound.
- Hardware proof (counted boot, forced health failure, exhausted fallback, watchdog reset) on
  ROCK 5B and RockPro64 stays open under `OMN-212`.

**Amendment 2026-12-20 (`OMN-212`, fvf52): bootc `/etc` merge vs the boot-time `security.ima`.**

- Symptom on ROCK 5B: `sudo yubiOS-upgrade upgrade` stopped inside `bootc upgrade` with
  `Collecting xattrs: lgetxattr: Numerical result out of range (os error 34)`.
- Cause: bootc `crates/etc-merge/src/lib.rs` `collect_xattrs()` (same code at tag `v1.17.6`)
  reads every `/etc` xattr into a 128-byte buffer and returns `ERANGE` as an error before its
  resize branch. `99yubios-ima/load-ima-key.sh` writes the 265-byte RSA-2048 `security.ima` onto
  `$NEWROOT/etc/ima/ima-policy` at `dracut-pre-pivot` on every boot, and `ab-etc-merge.sh` set it
  again after boot. The published image layers carry no xattr on that file.
- Kernel facts (upstream `security/integrity/ima/ima_appraise.c`, `ima_policy.c`, `ima_efi.c`):
  `ima_inode_removexattr()` returns `-EPERM` only without `CAP_SYS_ADMIN`; with it the removal
  is allowed. The Secure Boot arch rules appraise only `MODULE_CHECK`, `KEXEC_KERNEL_CHECK` and
  `POLICY_CHECK`, and `POLICY_CHECK` fires only when a policy file is written to
  `/sys/kernel/security/ima/policy`. Our custom policy has `measure`/`dont_measure` rules only,
  so `unlink`, `rename` and `open(O_RDONLY)` of `/etc/ima/ima-policy` are never appraised.
- Decision:
  - `yubiOS-ima-etc-clean.service` (`DefaultDependencies=no`, after `local-fs.target` and
    `yubiOS-lvm-usr-overlay.service`, before `sysinit.target`) runs
    `ima/clear-live-ima-xattr.sh` once PID 1 `ima_setup()` has loaded the policy. The helper
    writes the same bytes to a fresh `0644` `0:0` inode and renames it over the path, so it
    never depends on `removexattr`; `setfattr -x` is only a fallback. It logs
    `IMA_ETC_CLEAN ... policy_loaded=<yes|tcb|unknown>`.
  - `ab-etc-merge.sh` still syncs the policy bytes but no longer sets `security.ima`.
  - `yubiOS-upgrade` runs the helper right before `bootc upgrade` and `bootc switch` (fail
    closed) and before `bootc rollback` (warn only).
  - With 0 xattrs and image-identical bytes, mode and owner, etc-merge sees the file as
    unmodified and takes the new image's copy. The initramfs of whichever deployment boots
    next re-applies its own signature, so `POLICY_CHECK` appraisal at switch-root is unchanged.
- Staged IMA CA: `uki-sync-and-sign.sh` skipped the `yubios-ima-mokvar` driver whenever the ESP
  copy already verified against `db.crt`, so an upgrade kept the booted build's IMA CA.
  `yubiOS-upgrade upgrade` now opens the staged deployment read-only from
  `/sysroot/composefs/images/<digest>` (EROFS plus overlayfs with
  `lowerdir=<erofs>::/sysroot/composefs/objects`, `metacopy=on`, `redirect_dir=on`,
  `verity=require`, the way composefs-rs mounts it, after an `fsverity measure` digest match)
  and passes `YUBIOS_FORCE_DRIVER_SYNC=1` plus that root's `YUBIOS_IMA_DIR` to the same attended
  re-sign step. `rollback` does the same for the rollback deployment, and `deployment_svn` now
  reads `YUBIOS_SVN` from composefs deployments too.
- Trade-off: the ESP holds one IMA CA. If the staged build fails and the boot counter falls back,
  the older build's `load-ima-key.sh` freeze guard drops the signed policy and that boot stays on
  `ima_policy=tcb` until `yubiOS-upgrade rollback` re-signs its driver. A durable fix in bootc
  (grow the buffer on `ERANGE` like cap-std-ext) should still go upstream.
