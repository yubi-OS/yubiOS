# Steady Control Plane · staging

[Open fleet inventory](https://scp-staging.yubi-os.com/) · [Design and future phases](../../docs/STEADY_CONTROL_PLANE.md)

Phase 1 is an opt-in inventory service for one staging tenant. The connected Cloudflare operator
can view inventory, issue an invitation, approve a reporting key and revoke a device. The dashboard
shows the latest observation, including its age. Refresh to retrieve another snapshot.
The service has no paths for commands, updates, boot signing, reboots or remote access.

**Trust boundary.** The owner's Secure Boot keys, PIV PIN, FIDO credentials and recovery keys
never enter this workflow. The device creates two separate keys for transport and reporting.
A Cloudflare client certificate authenticates the connection. The local Ed25519 reporting key
signs each inventory envelope. Neither key grants installation authority. A report is a claim
from an enrolled process. It cannot prove lockdown, measured boot, IMA state or a running UKI.

## Pair one test device

Use a regular unprivileged user on a yubiOS test machine. Python 3.11+, OpenSSL 3.5+, a
trusted system CA store and a working clock are required. From this directory in a reviewed checkout,
install only the agent. These steps leave the OS image and system services unchanged.

```sh
install -Dm755 agent/scp_agent.py "$HOME/.local/lib/steady-control-plane/scp_agent.py"
agent="$HOME/.local/lib/steady-control-plane/scp_agent.py"
state="$HOME/.local/state/steady-control-plane"
python3 -I -B "$agent" init-tls
openssl req -in "$state/client.csr" -noout -verify
```

1. **Device owner.** Send only `client.csr` to the authorized zone administrator over a trusted
   channel. Confirm the source of the request. Keep `client.key` on the device.
2. **Zone administrator.** Issue a short-lived [Cloudflare client certificate](https://developers.cloudflare.com/ssl/client-certificates/)
   for `yubi-os.com` using that existing CSR. The API is `POST /zones/{zone_id}/client_certificates`
   with the PEM string in `csr` and a lifetime in `validity_days` (for example, 30).
   Return only `result.certificate` as `client.crt`, and retain the certificate ID for revocation.
   Do not put a Cloudflare administrative token on the device or in the Worker.
3. **Device owner.** Save the certificate to `$state/client.crt`. The two public-key hashes
   below must match. Check the certificate dates and issuer.
4. **Operator.** Sign in to the dashboard using the permitted Cloudflare identity. Choose
   **Pair device**. Supply the single-use code privately at the agent prompt within ten minutes.
   The code is never passed as a command-line argument.

```sh
openssl req -in "$state/client.csr" -pubkey -noout | sha256sum
openssl x509 -in "$state/client.crt" -pubkey -noout | sha256sum
openssl x509 -in "$state/client.crt" -noout -issuer -dates
python3 -I -B "$agent" --origin https://scp-devices-staging.yubi-os.com \
  --cert "$state/client.crt" --key "$state/client.key" pair
python3 -I -B "$agent" status
```

5. **Operator.** Refresh inventory. Compare the full reporting-key fingerprint with the local
   `status` output through an independent channel. This fingerprint is different from the TLS
   public-key hashes. Approve only an exact match within 24 hours. Revoke unexpected requests.
6. **Device owner.** Run `python3 -I -B "$agent" report` and refresh the dashboard. The timer
   below is optional. It runs during the user session approximately every ten minutes.

```sh
install -Dm644 agent/scp-inventory.service "$HOME/.config/systemd/user/scp-inventory.service"
install -Dm644 agent/scp-inventory.timer "$HOME/.config/systemd/user/scp-inventory.timer"
systemctl --user daemon-reload
systemctl --user enable --now scp-inventory.timer
```

The agent reads architecture, OS version, kernel release, boot ID, booted OCI digest, EFI Secure
Boot flag and `/usr` mount flags. An unavailable digest, Secure Boot flag or mount result appears
as unknown. No hostname, serial number, MAC address, users, journal, raw attestation or boot key
is collected. Only the device's local state directory is written during setup. Reporting does
not invoke `sudo`, the upgrade tool, the attestation socket or a token.

### Stop, revoke or replace

Stop scheduled reports with `systemctl --user disable --now scp-inventory.timer`.
In the dashboard revoke the device and revoke its transport certificate in the zone.
Revocation removes inventory and outstanding challenges. A tombstone preserves the device ID,
public key and fingerprints, timestamps and event history. A revoked key or certificate cannot
be reused. Retire the old local state under owner control and repeat setup with fresh keys for
replacement, expiry or loss. If an enrollment reply was lost, reuse the same invitation and key
before expiry. Resolve any orphaned pending record before trying a fresh enrollment.

## Deployed boundary

| Host | Allowed operations | Authentication |
| --- | --- | --- |
| `scp-staging.yubi-os.com` | `GET /`, `GET /v1/fleet`, `POST /v1/pairings`, `POST /v1/devices/{id}/approve` and `/revoke` | Cloudflare Access and [Worker JWT verification](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/) with a pinned issuer, audience, lifetime and operator email digest. Writes require the same origin and a custom request header. |
| `scp-devices-staging.yubi-os.com` | `POST /v1/enroll`, `/v1/me/challenges` and `/v1/me/reports` | TLS 1.3 and a valid, unrevoked client certificate at the edge. Bind the certificate fingerprint to one device. Verify the enrollment and report signatures. |

Only these exact routes override the preexisting wildcard site. The deployed Worker
`steady-control-plane` has `workers.dev` and preview URLs disabled. The reviewed deployment
uses Cloudflare's REST upload of the `cf build` module. [Configuration](cloudflare.config.ts)
names the dedicated D1 binding `DB` (`steady-control-plane-staging`), rate limiter `LIMIT`,
`TEAM` (Access team hostname), `AUD` (application audience) and `OPERATOR_HASH` (SHA-256
of the lowercased allowed email). Build configuration reads the last three from environment
variables prefixed with `SCP_`. Empty Access values fail closed. Update both the Access
allowlist and the Worker binding when rotating operator access. Keep environment-specific
identifiers outside Git.

[Schema](schema.sql) stores only the latest snapshot. The Worker fixes the tenant server-side.
D1 uniqueness resolves concurrent pairing, with a retry returning the same pending record only
for the same key, certificate and live invitation. Challenges expire after 120 seconds. A single
conditional write checks revocation, certificate, device and nonce, consumes the challenge and
replaces the snapshot. Replaying a report cannot refresh last contact. Offline clients wait until
the next run to request a fresh challenge. Triggers record enrollment, approval, first inventory
and revocation. These events provide operational history only.

The staging limits are 4 KiB per request, 60 authenticated calls per minute per operator or
certificate per location, 20 invitations per ten-minute window and 500 total device records
including tombstones. Expired invitation hashes are pruned at the next invitation. Pending
requests expire for approval after 24 hours. Review pending and inactive records regularly.
This staging pilot retains lifecycle history until operator decommissioning.

## Verify or roll back

From this directory, use Node 24, Python 3 and OpenSSL 3.5 or later. Local Worker tests run
the compiled bundle in Miniflare with a disposable D1 database, generated keys and simulated
Cloudflare identity and client certificate metadata.

```sh
npm ci --ignore-scripts
npm test
(cd agent && python3 -B -m unittest)
bash verify-staging.sh
```

The [external smoke check](../../.github/workflows/scp-staging.yml) requires a direct network
path. It checks both default TLS handshakes, Access login redirects and the Worker's specific
client certificate denial. It never submits a real invitation, token or report. A successful
owner login and a physical device pairing are separate acceptance steps.

For a service rollback, restore the last reviewed Worker version and retain the Access and
certificate gates. For an emergency stop, block the two exact hostnames at the edge or deploy
a deny-only Worker on the same routes. Removing a route alone could expose the wildcard site.
Preserve D1 for review. Local boot, signing, unlock, maintenance and recovery are independent.
