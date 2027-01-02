# Steady Control Plane (SCP) for yubiOS

**Phase 1 staging · 1 January 2027** · [Reviewed main](https://github.com/yubi-OS/yubiOS/tree/3344918bb168054cdff4a9544c31146ab31771b9) · [Run the preview](#run-the-preview)

The proposed Cloudflare Worker `steady-control-plane` helps an operator answer three questions.
Which machines need a change? Which owners have approved it? Which machines actually booted it?
An owner can keep using yubiOS without enrolling in SCP. Losing the service must leave local boot,
unlock, recovery and attended maintenance available.

**Phase 1 is deployed to staging.** [Fleet inventory](https://scp-staging.yubi-os.com/)
supports certificate-based pairing, fingerprint approval, signed inventory and revocation.
[Setup, operating limits and recovery](../tools/steady-control-plane/README.md) cover the
Worker, D1, Cloudflare Access and optional unprivileged user timer. The image and owner
signing path remain unchanged. The Quarry preview is local only. Release approvals, plans,
attestation verdicts and managed rollout remain proposed.

## Target architecture

```mermaid
flowchart TD
    Ops["Operator via Cloudflare Access"] -->|"select and propose"| SCP["steady-control-plane Worker"]
    Build["Bake, policy and CI"] -->|"images by digest"| OCI["OCI registry"]
    Build -->|"release evidence"| SCP
    SCP -->|"proposal for independent review"| Owner["Owner workstation and hardware keys"]
    Owner -->|"signed policy and TUF metadata"| SCP
    SCP <-->|"tenant records and events"| DB["Private D1 database"]
    SCP -->|"signed plan on device pull"| Agent["Opt-in outbound agent"]
    Agent -->|"challenge response and receipts"| SCP
    Agent -->|"display verified plan"| Local["Local owner and yubiOS-upgrade"]
    OCI -->|"pinned image"| Local
    Local -->|"post-boot observations"| Agent
    Token["Local PIV 9a with PIN and touch"] -->|"sign EFI locally"| Local
```

Use one Worker as the API and console entry point. Keep the website, other Workers and their
data separate. Start with a dedicated [D1](https://developers.cloudflare.com/d1/best-practices/query-d1/)
binding for bounded records, public verification material and small metadata. Keep OCI layers and
build evidence at their existing sources. The first phase needs no R2. Introduce private object
storage only if retention of large, encrypted evidence becomes a requirement. No public bucket,
registry write credentials or private signing keys belong in the Worker.

### What main provided before Phase 1

| Area | Available on reviewed main | Integration work identified |
| --- | --- | --- |
| Build and release | [Bake](../yubiOS-bake.hcl), [build policy](../yubiOS.rego), [pins](../PINNED.md) and [OCI checks](../tests/verify-oci-attestations.sh). The active checker verifies the cosign signature and presence of BuildKit SBOM and provenance. | A trusted importer enforces `COSIGN_REQUIRE_DIGEST=1`, resolves index to platform manifest and records source, architecture, SBOM and provenance subjects. Verify signed predicates and transparency policy independently. The defined `check_attestation` helper is not called by the current entry point. |
| Owner enrollment | [Primary](../usr/lib/yubiOS/enroll-sb.sh) and [backup](../usr/lib/yubiOS/enroll-backup.sh) enrollment, [ADR-002](ADR.md#adr-002-secure-boot-signing-via-piv-ccid-not-fido2-hidraw), [System Trust](../usr/lib/yubiOS/system-trust-status.sh) JSON. | Pair separately with a fleet. Record opaque device identity, owner-approved public pins and capabilities. The panel’s summary and certificate presence are inventory hints. |
| Machine evidence | [Local attestation](../usr/lib/yubiOS/attest/yubios_attest.py), [client](../usr/lib/yubiOS/attest/yubios-attest-cli), [restricted service](../usr/lib/systemd/system/yubiOS-attestd.service) and [Assured Node](../Containerfile.assured). | Add an outbound collector with minimal access, a challenge service, an independent verifier, trusted reference measurements and a freshness policy. Keep the Unix socket private. Preserve the Assured Node two-peer quorum. |
| OS lifecycle | [Attended updates](USAGE.md#day-2-bootc-upgrades), [upgrade wrapper](../usr/lib/yubiOS/yubios-upgrade.sh), [composefs binding](../usr/lib/yubiOS/uki/composefs-binding.py), boot counting and fallback. | Translate approved targets into local review requests. Correlate preflight, stage and a different boot. There is no separate unattended stage-only contract for SCP. |
| Runtime and drift | [Managed /usr](USAGE.md#customize-usr), [signed local RPM layer](../usr/lib/yubiOS/uki/rpm-deploy.sh), [IMA policy check](../usr/lib/yubiOS/ima/clear-live-ima-xattr.sh). | Compare the upper manifest independently of the base image. Track policy, driver, local layers and exceptions per machine. A base rollback can leave upper changes in place. |
| Management | [Varlink/WIMSE model](../tools/yubios-attest/varlink_wimse.py) and [self-test](../tests/unit/test-vm-scripts-unit.bats). | Add tenant roles, inventory, targeting, history, campaign gates, credential lifecycle and a real proof verifier. The HMAC test model cannot issue interoperable Quarry credentials. |

## Landscape-style operator workflow

[Landscape profiles](https://ubuntu.com/landscape/docs/reference/terms/profiles/) group devices
and schedule administrative work. In SCP, a profile describes a desired result. The operator
sees a separate record of owner approval and verified boot evidence.

| Console view | Operator decision | Authoritative input |
| --- | --- | --- |
| Fleet and groups | Filter by board, architecture, site, ring, last contact and evidence age. Compare desired, reported and verified releases. | Enrollment and approved membership. Local machine tags may narrow a selection. They cannot add a device or grant access. |
| Device | Review enrollment, lockdown, boot ID, expected and observed roots, upper digest, verification method, exceptions and last successful check. | Separate inventory, signed evidence and verifier verdicts. Distinguish stale, unknown, unsupported and mismatched. |
| Profiles and releases | Pick the approved repository, platform digest, config digest, policy revision, maintenance window and recovery floor. | Independently verified CI evidence and owner policy. A mutable tag may help discovery only. |
| Campaigns | Freeze members, preview impact, request approvals, monitor a pilot, pause or propose rollback. | A fixed denominator and per-device results. A schedule opens a review window. It never supplies a PIN or orders a reboot. |
| Vulnerabilities and audit | Join CVEs to the SBOM for the running platform digest. Show affected, fixed, overdue and unproven devices. Export a signed evidence bundle. | Verified post-boot inventory, advisory revision and dated exemptions. Track configuration drift separately. |
| Access and recovery | Revoke a device, suspend future plans, replace a reporting key or request local recovery. | Owner-approved trust changes. Later workload identity may depend on fresh proof and a patch deadline. |

**Example.** An operator selects ARM64 pilot boards. SCP freezes three device IDs and shows
the target and prior release for each. One owner needs to review the change, one report is stale, one is
missing. The result is **0 of 3 verified**. A new matching tag cannot expand this campaign.
Use separate pilots for each board family and x86-64. For the first live pilot require every
member to pass, a configured observation interval and explicit approval before widening.
Pause on missing evidence, fallback, failed health or a changed target. Never silently shrink
the cohort. A new cohort needs a new signed plan.

## Who can authorize a change?

| Authority | Held by | Power and limits |
| --- | --- | --- |
| Build identity | Existing project CI | Signs build artifacts. A valid CI signature alone gives no permission to install. |
| Fleet policy root and release delegation | Owner, offline or on owner-managed hardware separate from the boot key | Authorizes exact plans, devices, time windows, allowable rollback and delegated metadata keys. SCP carries public material and signed bytes. |
| Secure Boot PK, KEK, db and UKI | Owner’s local CCID/PKCS#11 token, PIV `9a` | The owner supplies PIN and touch locally. An enrolled backup db can sign deployments. PK remains primary. FIDO2 unlock and PAM are separate. |
| Device identity and measurements | Device-local reporting key and supported TPM, fTPM or vTPM | Authenticate the device and report. No fleet signing, boot signing or enrollment power. Software-only inventory has a lower, explicit assurance class. |
| Administration | Access user with tenant role | Viewer and auditor read, operator proposes and pauses, owner authorizes offline. An administrator cannot mint an owner approval. |

1. **Enroll at the machine.** Opt in after local lockdown verification, including the second boot
   when setup mode was active. Show a one-use, expiring pairing challenge. Confirm both the
   tenant root fingerprint and the new device key through an independent owner channel. Bind
   tenant, device, key, challenge and expiry. Consume the challenge once. A server-supplied
   replacement root, first-contact key or reused enrollment code fails closed.
2. **Review away from the server.** A trusted owner-side tool must resolve and verify the actual
   release evidence, show the diff and sign the exact versioned plan bytes. Include the tenant,
   sorted explicit device list, board/architecture, campaign ID, generation, permitted predecessor,
   registry/repository, index and platform digests, expected composefs root, UKI binding, allowed
   upper/config digests, evidence policy, validity window and rollback constraints. Use a standard
   signed envelope with a distinct payload type. Disallow duplicate keys, unknown critical fields,
   mutable references and commands. Keep owner TUF metadata signing outside Cloudflare too.
3. **Verify again locally.** Bundle the owner root out of band, persist trusted metadata and
   highest accepted generation across OS rollback, and check signature, scope, expiry, revocation,
   predecessor and digest pins before displaying a plan. Conflicting content for one generation
   is an error. Require trustworthy time and policy freshness for new actions. An offline node can
   use its current boot and local recovery. It cannot accept a new expired or uncheckable plan.
4. **Rotate and recover.** Use [TUF root rotation](https://theupdateframework.github.io/specification/latest/)
   with old and new thresholds. Revoke compromised delegates and device certificates, stop renewals
   and require local re-pairing on unexplained key changes. For lost roots use an independently
   provisioned recovery quorum or physical re-enrollment. Decommission by tombstoning the device,
   removing it from future cohorts and deleting local credentials under owner control.
5. **Bound a service compromise.** A malicious SCP can suppress updates or present stale inventory.
   The device checks the owner envelope, repository and local boot policy independently. Keep
   last-good boot entries and a local history. Export evidence and signed checkpoints to an
   owner-controlled archive so D1 alone cannot rewrite the owner’s audit history. Never upload
   PINs, FIDO secrets, private keys, recovery material, EFI authorization files or signing handles.

## Attended deployment and proof

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> OwnerReview: policy signed and checked locally
    OwnerReview --> Staged: local approval and PIV signing
    Staged --> TrialBoot: bindings and recovery checks pass
    TrialBoot --> Verified: new boot and fresh evidence match
    TrialBoot --> Held: fallback or failed evidence
    Staged --> Held: missing or unsafe receipt
    OwnerReview --> Held: declined or expired
    Held --> Proposed: reviewed replacement or rollback
    Verified --> [*]
```

- **Before staging** the owner verifies the registry evidence, current lockdown, booted binding and
  free space. Resolve any existing staged image. Pass exactly the same full
  `--image registry/repository@sha256:…` to `yubiOS-upgrade check` and the local
  `yubiOS-upgrade --apply`. The latter stages and signs together. Using defaults can resume a tag.
  Signing the UKI cannot authorize arbitrary registry contents or change the embedded root.
- **Before reboot** require `UPGRADE_STAGED`, the expected composefs digest, owner db or db-backup
  for both entries, rollback equal to the previous boot, a counted entry, `ima_driver_sync=verified`
  and `UKI_BINDING_OK` for staged and booted deployments. An exit code of zero alone is insufficient.
- **After reboot** require a different boot ID, `UPGRADE_BOOT_OK` for that staged root, booted
  binding, `BOOT_HEALTH_OK`, blessed boot count, `SB_LOCKDOWN_OK`, the IMA signer, `IMA_ETC_CLEAN`
  with `policy_loaded=yes` and the approved upper manifest. Keep the OCI digest and composefs
  measurement in different fields. Collect existing receipts passively. The local `--verify`
  command can change state. A local RPM layer additionally needs `verify-layer` and `RPM_LAYER_BOOT_OK`.
- **Failure** includes a missing trial receipt, unknown result, partial update, stale report or
  automatic fallback. Preserve evidence and stop promotion. Manual rollback needs a new higher
  policy generation, owner approval, rollback binding, allowed security version, `ROLLBACK_STAGED`
  and the same new-boot verification. A skipped version-floor check cannot satisfy a required floor.

## Proposed Cloudflare interfaces

The [staging API](../tools/steady-control-plane/README.md#deployed-boundary) implements the
inventory subset below for a single tenant and operator. The remaining interfaces describe
future phases. The separate local preview has no route on either staging host.

Use separate operator and device hostnames with explicit route allowlists. Keep `workers.dev` and
preview URLs off. Reject unknown hosts. For administrators, require Cloudflare Access and
[validate the assertion](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/)
on every request, including signature, team issuer, application audience and validity interval.
Resolve tenant and role from the authenticated subject. Scope viewers, auditors and operators by
group. Protect browser writes against cross-site requests. Require independent owner signatures
for policy. For devices, use outbound HTTPS, edge-verified mTLS mapped to a live enrollment
and a separate signed evidence envelope. Reject forwarded identity headers. Prove hybrid TLS
negotiation on the real update and attestation paths in CI under [ADR-025](ADR.md#adr-025-post-quantum-hybrid-tls-x25519mlkem768-for-updateattestation-endpoints)
before enabling them.

| Route family | Caller and behavior | Proposed D1 records |
| --- | --- | --- |
| `POST /v1/pairings` and `/v1/enroll` | Operator opens pairing. A device proves key possession over an expiring one-use invitation. Owner confirms public pins before activation. | `pairings`, `devices`, `device_keys`, `memberships` with status, key version and revocation time |
| `GET /v1/fleet` and `/v1/events` | Filter and paginate only authorized groups. Join last observation, verifier verdict and intended release separately. | Indexed projections of `devices`, `reports`, `verdicts` and append-only `events` |
| `POST /v1/releases` and `/v1/plans` | Restricted importer submits verified subjects. Operator drafts and freezes a cohort. A separate submission carries the owner-signed envelope. | `releases` keyed by platform digest and policy, `plans` by campaign and generation, `members` by plan and device |
| `GET /v1/me/plan` | Authenticated device polls with backoff, jitter and ETag. Return only its active, approved plan and trusted repository reference. | Membership, generation, signed bytes, validity, revocation and pause state |
| `POST /v1/me/challenges` and `/v1/me/reports` | Device requests a short-lived nonce, then submits signed evidence or a stage/boot receipt. Independent verifier appends a result against a specific policy revision. | `challenges`, `reports`, `verdicts` with nonce hash, context, evidence digest, server times and reason |
| `POST /v1/campaigns/{id}/pause` | Operator blocks new offers immediately. Resume or rollback requires renewed review. Offline clients honor a short online authorization lease before starting a change. | Conditional campaign revision and actor-attributed event |

Prefix every key, uniqueness constraint, lookup and foreign key with the authenticated tenant.
Derive the device from its credential. Use D1 prepared statements and a [transactional batch](https://developers.cloudflare.com/d1/worker-api/d1-database/#batch)
for each state transition. Compare the expected revision and enforce a single consumer for each
nonce. A zero-row update alone does not abort a batch. Guard dependent inserts by the winning
operation ID, check affected rows and reject conflicts. Uniquely bind each idempotency key to its
principal, route and request digest. Identical retries can retrieve the original result. Reject a
different payload or second use of a challenge. Use authoritative reads for revocation and leases.

Cap request size, submissions per credential, outstanding challenges and retention per tenant.
Store digests, verdicts and redacted reason codes by default. Avoid serial numbers, raw journals,
user lists and raw IMA paths in the console or Worker logs. Expire transient evidence after the
configured review period. Preserve owner-exported, signed checkpoints independently. Provide
no remote shell, arbitrary package jobs, URL proxy, generic Varlink relay or reboot endpoint.

### What counts as proof

- Keep [`yubiOS-attestd`](../usr/lib/yubiOS/attest/yubios-attestd) on `AF_UNIX` with
  `IPAddressDeny=any`. A separate least-privileged service can request `LocalAttest`.
  Bind `challenge_hex`, `challenge_index_hex` and `peer_binding_hex` to the verifier, tenant,
  device, plan digest and expected operation. Include the boot ID and report digest in signed
  context. Use server issue, expiry and receive times. A device-supplied age is a preview field.
- Protocol 1 carries runtime evidence v2. Preserve original signed bytes. Verify the pinned key,
  challenge, PCR selection, measurements and expected event log against independently approved
  references. A quote alone does not authenticate every runtime field. Verify coverage by the
  optional PIV/SSH co-signature or a separately approved device signature before relying on those
  fields. Do not trigger owner-token operations on a reporting timer.
- Enforce `require_usr_ro` and `allowed_usr_upper_sha256` at the verifier. They are optional
  library controls. Do not assume the daemon RPC enforces them. Verify the IMA measurement log
  against the policy and expected PCR where available. A nonempty hash alone proves little.
  Replace default OS version, file-backed counter and fallback event-log values with independently
  verifiable inputs before using them as evidence of freshness or downgrade resistance.
- Separate inventory-only, device-signed and hardware-verified results. yubiOS does not require
  a TPM. A software report cannot satisfy a hardware-required profile. Reject simulated backends,
  unknown keys, missing required fields, stale evidence and mismatched roots for promotion.
  [FVF60](../refs/logs/fvf60-fe3a528f.new#L235) and [FVF61](../refs/logs/fvf61-fe3a528f.new#L227)
  show signer sockets. Remote verification still needs an end-to-end test.

## Amutable and systemd reuse

[Foundations](https://amutable.com/blog/amutable-foundations-technical-overview) separates
system images, configuration and machine evidence. [Quarry](https://amutable.com/blog/distributing-images-quarry)
moves distribution checks to the client. Apply that split to the owner-controlled bootc path
described above. [Poettering’s design](https://0pointer.net/blog/fitting-everything-together.html)
explains the image and state model. The SCP design and API here are yubiOS proposals.

| Public implementation | Decision for yubiOS |
| --- | --- |
| [Quarry](https://github.com/amutable/quarry) · Apache-2.0 | **Used here.** The [workstation adapter](../tools/steady-control-plane/quarry-preview.mjs) delegates TUF refresh and target verification to the real CLI. It consumes one plan file. Keep OCI for image bytes and bootc for installation. |
| Michael Vogt, [Quarry #110](https://github.com/amutable/quarry/pull/110) and [#106](https://github.com/amutable/quarry/pull/106) | **Adapt next.** Refresh repository configuration after configuration extensions change it. Recompute eligible components as in the Kubernetes control-plane and worker example. Require signed repository pins and compare against frozen membership before accepting changes. |
| Joaquim Rocha, [Quarry #82](https://github.com/amutable/quarry/pull/82) and Vogt, [#107](https://github.com/amutable/quarry/pull/107) | **Interoperability test first.** Use upstream machine-authenticated reads and local identity-agent discovery. The [Go fixture generator](https://github.com/amutable/quarry/blob/2d42d5e38ad09328ded956f8f1e498c7b177ac7b/internal/fixtures/acp-sample-gen/acp-sample-gen.go) targets a Cloudflare Worker verifier with a fake issuer. Require issuer, audience, subject, expiry, key binding and proof over the actual request, including replay protection. The fixture does not supply a production issuer or verifier. |
| [Tine](https://github.com/amutable/tine) · MPL-2.0 · Martin Pitt [#382](https://github.com/amutable/tine/pull/382), Daan De Meyer [#500](https://github.com/amutable/tine/pull/500) | **Evaluate offline.** Compare `quarry.release()` target metadata with a signed export of the existing Bake outputs. Test PKCS#11 URI escaping and matching a key and certificate by `CKA_ID` on an owner workstation. Keep project build policy and PIV `9a` enrollment intact. |
| [Barrage](https://github.com/amutable/barrage) · MIT | **Test candidate.** Coordinate concurrent pilot clients, delayed boots and reordered receipts around the existing bcvk tests. No Python runtime in the Worker. |
| [Hetchy](https://github.com/amutable/hetchy) · Apache-2.0 | **Defer.** Git backed by object storage could serve a future configuration mirror. GitHub review already supplies policy history. Mirroring adds storage and a second source to reconcile. |
| Lennart Poettering, [reports #42595](https://github.com/systemd/systemd/pull/42595) and [tags #42223](https://github.com/systemd/systemd/pull/42223), Zbigniew Jędrzejewski-Szmek, [tag files #43851](https://github.com/systemd/systemd/pull/43851) | **Feature-detect.** Normalize tags into inventory, including `/etc/machine-tags.d/` where supported. Import signed reports only after verifying the original payload bytes and signer identity. |
| Chris Coulson, [TPM2 #42957](https://github.com/systemd/systemd/pull/42957) and Paul Meyer, [TSM #42683](https://github.com/systemd/systemd/pull/42683) | **Separate verifier profiles.** Evaluate TPM2 reports on supported hosts and TSM evidence for confidential VMs. Each requires appropriate platform endorsements, fresh context and reference measurements. Neither grants install authority. |

Check installed capabilities before using [`systemd-report`](https://www.freedesktop.org/software/systemd/man/devel/systemd-report.html).
Metrics arrived in v260, generation and upload in v261, signing in v262 (off by default), and a
report nonce in v263. Treat unsigned or unbound reports as inventory only.
[Component suggestions](https://www.freedesktop.org/software/systemd/man/devel/sysupdate.component.html)
such as `SuggestOnMachineTag=` and `SuggestOnFraction=` can explain eligibility. Review
[component enablement](https://github.com/systemd/systemd/pull/43191) for compatibility.
Do not expose the [Varlink HTTP bridge](https://github.com/systemd/varlink-http-bridge) to devices.

Keep one trusted repository for the trial. [Cross-repository links](https://github.com/amutable/quarry/pull/73)
were still under development at review. The [multi-component updater](https://github.com/amutable/quarry/blob/2d42d5e38ad09328ded956f8f1e498c7b177ac7b/cmd/quarry-sysupdate/update.go#L96)
documents partial installation risk. Never let two updaters manage the base OS. No upstream source
is vendored and no new binaries enter the image.

## Run the preview

Use Node.js 24 with `import.meta.main` support (tested with 24.24.0).
From the repository root, the tests need only Node. The local Worker uses the locked dev tools.

```sh
cd tools/steady-control-plane
node --test worker.test.mjs
npm ci --ignore-scripts
./node_modules/.bin/cf build
SCP_LOCAL_PREVIEW=1 ./node_modules/.bin/cf dev
```

From the same directory in another terminal, use the loopback port printed by `cf dev`.

```sh
curl -sS -H 'Content-Type: application/json' --data-binary @example.json \
  http://127.0.0.1:5173/v1/preview
```

Use [synthetic fixtures](../tools/steady-control-plane/example.json) only. The
[Worker](../tools/steady-control-plane/worker.mjs) has no authentication, persistence,
external calls or device actions. It accepts at most 64 KiB, 1–100 distinct cohort members and
up to 100 reports. Tags like `ring=pilot` are normalized SCP labels. The example returns `owner-review`, `stale` and `missing-report` in member
order. A matching OCI digest still yields `check-boot-evidence`. Every response with a result
says `unverified-preview` and `promotionAllowed: false`. The fixture omits production plan
fields and must never double as the owner authorization format.

### Optional Quarry round trip

Use an isolated workstation, a trusted Quarry binary on `PATH` and its
[repository guide](https://github.com/amutable/quarry/blob/2d42d5e38ad09328ded956f8f1e498c7b177ac7b/docs/getting-started.md).
Export `jq '.plan' example.json > scp-plan.json` and publish that exact file as the signed
`scp-plan.json` target using disposable test keys. Use one trusted repository, a persistent
client cache and `root_trust = { type = "bundled", path = "/absolute/path/root.json" }`
with a root provisioned independently. The adapter relies on the operator to secure the config,
cache and executable. Never trust a root supplied alongside a plan on first contact.

```sh
QUARRY_CLIENT_CONFIG=/absolute/path/client/config.toml node quarry-preview.mjs
```

The adapter runs `quarry client refresh` followed by `quarry client fetch --output=- scp-plan.json`.
It waits for successful exit before parsing stdout and runs the same preview with synthetic
reports locally. There is no upload. With Quarry `2d42d5e38ad0` and Hardhat we verified the
three decisions, then changed `lab-01` to `lab-99` without republishing metadata. Quarry
rejected the digest and the adapter emitted no result. The test used upstream HTTP test flags
only on loopback. Require HTTPS and a reviewed production build for any real deployment.

## Delivery and acceptance

| Phase | Gate before advancing |
| --- | --- |
| 0 · Local preview | Run [unit tests](../tools/steady-control-plane/worker.test.mjs), build locally, check HTTP error paths and exercise the trusted and modified targets. No deployment. |
| 1 · Inventory in staging | Validate Access, D1 and per-device credentials. Test tenant isolation, wrong audience, replay, expiry, pairing races, revocation, quotas and offline retries. Verify TLS negotiation. Keep real machines read-only. |
| 2 · Evidence | Reconcile independently verified build subjects and signed device challenges on ARM64 and x86-64. Reject simulated quotes, forged runtime fields, old boot IDs, missing log evidence, wrong architectures and conflicting aliases. Verify export and retention. |
| 3 · Owner-reviewed pilot | Test wrong owner, expired or replayed generation, changed membership, compromised service, primary and backup tokens, interrupted staging, fallback, rollback and a persistent upper change. Require fresh evidence for every pilot device before promotion. |
| 4 · Wider use | Exercise restore from owner checkpoints, key rotation, network partition and incident pause. Disable new offers and local polling in an emergency. Verify local boot, unlock and recovery without Cloudflare. |

[OMN-227](BETA.md#scp-staging-enrollment) makes the first RockPro64 enrollment and signed
inventory report a P1 Beta gate. [Issue #373](https://github.com/yubi-OS/yubiOS/issues/373)
tracks the missing physical receipt. Other SCP phases remain outside the Beta cut. The pilot
does not replace OMN-211 or make fleet enrollment mandatory for yubiOS users.
