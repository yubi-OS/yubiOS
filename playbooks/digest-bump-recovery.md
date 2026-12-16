# Digest bump recovery: mirror-first fedora-bootc pin (2026-12-16)

## Context

Apply when a build cannot fetch the pinned `fedora-bootc` base, for example `quay.io/fedora/fedora-bootc@sha256:...: not found`, `manifest unknown`, or an arm64 layer pull that dies mid-stream (`unexpected EOF` from `cdn01.quay.io`).

quay.io garbage-collects `fedora-bootc` indexes a few days after they rotate off the `:45` stream tag. Since ADR-037 (OMN-214) every resolved index is copied digest-for-digest into `docker.io/0mniteck/build-cache`, and the `Containerfile`, `ci_mkosi-installer.yml`, `ci_fork_gnome-control-center.yml` and the PINNED.md canonical row pin the mirror form `docker.io/0mniteck/build-cache@sha256:<digest>`. A quay.io 404 on the pinned digest is therefore expected and harmless while the mirror serves it. As of 2026-12-16 the pinned digest `sha256:ef0ad199...46b2` returns HTTP 404 on quay.io and HTTP 200 on the mirror, and every build pulls from the mirror.

This is self-mode fixable. Do not surface a stale pin to Jenny as a blocker.

## Decision

1. **Mirror first.** Builds pull the base from `docker.io/0mniteck/build-cache@sha256:<digest>`. `--preserve-digests` keeps the index digest byte-identical to quay.io, so `FROM` digests and reproducibility evidence do not change between registries.
2. **Scheduled refresh.** `fetch-fedora-bootc-manifest.yml` runs Monday and Thursday at 09:00 UTC (`cron: '0 9 * * 1,4'`), ahead of `fetch-dhi-manifest.yml` (09:15) and `fetch-released-tag-ref.yml` (09:30), all in the `pin-refresh` concurrency group with `cancel-in-progress: false`. Each run resolves `quay.io/fedora/fedora-bootc:45`, copies the index with `skopeo copy --all --preserve-digests` to `build-cache:fedora-bootc-45-<sha12>`, reads the copy back anonymously, and checks that the raw index sha256 equals the quay.io digest. It also rescues the previous pin while quay.io still serves it.
3. **One commit, never a hand edit.** The fetch workflow rewrites `Containerfile`, the two consumer workflows and `PINNED.md` together, then pushes with a 5-attempt `git fetch && git rebase && git push` loop. Hand-swapping the digest breaks the lockstep that `scripts/verify-beta-gates.py` gate G1 enforces.
4. **Re-dispatch at the new head.** After a bump, re-run the workflow that failed (usually `ci_dev_image.yml` or `yubiOS-ci.yml`) on the commit the fetch run pushed.

## Mechanism

```bash
REPO=yubi-OS/yubiOS
DIGEST=$(grep -oE 'sha256:[0-9a-f]{64}' Containerfile | head -1)
ACCEPT='application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json'

# 1. Where does the pin live? (anonymous; 200 = present, 404 = gone)
QT=$(curl -s "https://quay.io/v2/auth?service=quay.io&scope=repository:fedora/fedora-bootc:pull" | jq -r .token)
curl -s -o /dev/null -w 'quay %{http_code}\n' -I -H "Authorization: Bearer $QT" -H "Accept: $ACCEPT" \
  "https://quay.io/v2/fedora/fedora-bootc/manifests/${DIGEST}"
MT=$(curl -s "https://auth.docker.io/token?service=registry.docker.io&scope=repository:0mniteck/build-cache:pull" | jq -r .token)
curl -s -o /dev/null -w 'mirror %{http_code}\n' -I -H "Authorization: Bearer $MT" -H "Accept: $ACCEPT" \
  "https://registry-1.docker.io/v2/0mniteck/build-cache/manifests/${DIGEST}"

# 2. Byte identity of the mirror copy (must print the same hex as $DIGEST)
curl -s -H "Authorization: Bearer $MT" -H "Accept: $ACCEPT" \
  "https://registry-1.docker.io/v2/0mniteck/build-cache/manifests/${DIGEST}" | sha256sum
```

Read the result:

| quay.io | mirror | Meaning | Action |
|---|---|---|---|
| 200 | 200 | Normal | None. A failing build has another cause (often a transient CDN EOF): re-run it. |
| 404 | 200 | Upstream GC'd; mirror carries the build (live state since 2026-12-15) | None for the pin. If a build still names quay.io, check that it reads `FEDORA_BOOTC_IMAGE` or the `Containerfile` `FROM` and that gate G1 passes. |
| 200 | 404 | Mirror copy missing | Dispatch the fetch workflow now; it rescues the pin while quay.io serves it. |
| 404 | 404 | Unrecoverable pin | Dispatch the fetch workflow to move to the current `:45` index, then rebuild. |

```bash
# 3. Fire the fetch workflow (or the ci.yml fetches group); 204 = accepted
curl -sS -X POST \
  "https://api.github.com/repos/${REPO}/actions/workflows/fetch-fedora-bootc-manifest.yml/dispatches" \
  -H 'Accept: application/vnd.github+json' \
  -d '{"ref":"main","inputs":{"reason":"stale fedora-bootc digest"}}'

# 4. Verify the run itself, then the pushed commit
curl -sS "https://api.github.com/repos/${REPO}/actions/workflows/fetch-fedora-bootc-manifest.yml/runs?per_page=3" \
  | jq -r '.workflow_runs[] | "\(.id)\t\(.event)\t\(.conclusion)\t\(.head_sha[0:12])"'
curl -sS "https://api.github.com/repos/${REPO}/commits?path=Containerfile&per_page=1" \
  | jq -r '.[0] | "\(.sha[0:8]) \(.commit.message)"'

# 5. Re-dispatch the builder at the new head
curl -sS -X POST \
  "https://api.github.com/repos/${REPO}/actions/workflows/ci_dev_image.yml/dispatches" \
  -H 'Accept: application/vnd.github+json' \
  -d '{"ref":"main","inputs":{"Docker_push":"false"}}'
```

Rules that keep this boring:

- **One dispatch per POST.** An unconfirmed `204` gets retried and duplicates a run within 10 to 20 s. List runs immediately and cancel a duplicate with `POST /actions/runs/{id}/cancel` (`202`).
- **Let the dispatcher settle after a bump.** One clean fetch round confirms currency; don't loop it.
- **`Docker_push` renames on forward.** Children declare `ci_Docker_push`; forwarding the outer name returns 422.
- **Never delete `fedora-bootc-*` tags.** `ci_docker-purge.yml` skips them in every mode; keep it that way.
- **Fail loud.** A failed copy or read-back fails the fetch run after the quay.io pin is pushed, so the gap shows on the run. Treat a red fetch run as a mirror gap and fix it before the next build.

**Adjacent case: dev tag and short-SHA mismatch.** A fresh digest but a `:dev` image that won't resolve means the `dev-<short-sha>` tag points at a pre-bump build. Commit `95565a0e` (2026-07-30) added a third `-t "$DEV_SHORT_SHA_TAG"` from `${GITHUB_SHA:0:8}` to the `ci_dev_image.yml` `merge-manifest` step. Resolve to a digest and pass the digest, not the tag, to VM dispatches:

```bash
skopeo inspect --raw docker://docker.io/0mniteck/yubios:dev-<short-sha> | sha256sum
```

## Verified working (2026-12-16)

Mirror-first era (ADR-037):

| Date | Check | Evidence |
|---|---|---|
| 2026-12-15 | `fetch-fedora-bootc-manifest.yml` mirrored `sha256:ef0ad199...` and read it back | run `49478775921` (manual dispatch, success, `3dfc96af1e75`) |
| 2026-12-15 | `FEDORA_BOOTC_IMAGE` and `FROM` moved to the mirror form after a transient quay CDN EOF failed `ci_fork_gnome-control-center.yml` run `49478376604` | commit `7c6a2222f9` |
| 2026-12-15 | Builds pulled the base only from `docker.io/0mniteck/build-cache` (179, 111 and 113 mirror references; 0 quay.io references for the digest) | `yubiOS-ci.yml` run `49484795056` at `c3bb081e6fb5`; `ci_dev_image.yml` run `49479476330` and `ci_assured_image.yml` run `49479482110` at `7c6a2222f9b4`; all success |
| 2026-12-16 22:02 UTC | quay.io HTTP 404, mirror HTTP 200, mirror index sha256 equals the pin | [refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md](../refs/arm64-fvf50-fvf51-latest-production-proof-2026-12-16.md) |
| pending | First scheduled run (Thursday 2026-12-17 09:00 UTC) with an anonymous read-back; closes OMN-214 and moves ADR-037 to Accepted | `docs/BETA.md` Gate Status |

Quay-era history (2026-07, before the mirror):

| # | Date | From and to | Commit |
|---|---|---|---|
| 1 (OMN-139) | 2026-07-26 | `sha256:f6b5b775...` (arm64 stream truncation at layer 16,045,778), re-resolved | rebuilt via `fetch-fedora-bootc-manifest.yml` |
| 2 | 2026-07-29 | `f6b5b775...` to `sha256:1dcca7ac54b243bef0cf65bfca165fb4a514d7891854db216a4ab6cbc10215ff` | `8ccffa71` |
| 3 | 2026-07-30 | `1dcca7ac...` (404) to `sha256:c7e6b35744792c2fc22c6e345d8a820ca83e08b94819f6c06fad4048810c96be` | `d2646452` |

Incident 3 was recovered entirely in self-mode under Jenny's standing directive "stale image? just re-run the fetch group ci". The same failure later hit `sha256:f3afa8b1...` and `sha256:9d63be4f...` (45.20261212.0, 404 within four days of its 2026-12-10 pin), which led to ADR-037.

## Tradeoffs

Rebuilding a released tag now depends on the integrity of `docker.io/0mniteck/build-cache`. Digest identity is preserved and `yubiOS.rego` admits the mirror only by digest, so a tampered copy fails the pull instead of building. A live registry pre-check in `ci_dev_image.yml` that fails fast on a dead pin is still unimplemented; today a dead pin costs about 50 s of build before the error.

## Cross-references

- ADR-037 in `docs/ADR.md`; ADR-015, ADR-030; Linear OMN-214, OMN-170, OMN-139.
- `docs/BLOCKERS.md`: B-PINS and Permanent CI-Evidence Patterns.
- `PINNED.md` Container Images rows for `quay.io/fedora/fedora-bootc` and `docker.io/0mniteck/build-cache`.
- `scripts/verify-beta-gates.py` gates G1 (lockstep, either registry form) and O1 (digest alive on quay.io or the mirror).
- Workflows: `fetch-fedora-bootc-manifest.yml` (the recovery tool), `fetch-dhi-manifest.yml`, `fetch-released-tag-ref.yml`, `ci_docker-purge.yml`, `ci_dev_image.yml`, `ci_test-fedora-bootc-arm64-pull.yml`.
- `refs/digest-bump-checklist-2026-07-25.md`, `refs/history/fedora-bootc-base-images-status-2026-07-23.md`.
- Commits `8ccffa71`, `d2646452`, `95565a0e`, `7c6a2222f9`.
- Playbooks: [dispatch-chain-verification](dispatch-chain-verification.md). Step 4 is not optional.
