# yubiOS Docker Build Policy
# Applied via: docker buildx build --policy reset=true,strict=true,filename=yubiOS.rego .
#
# Enforces supply chain rules on all build inputs before any layer executes.
# Violations fail the build immediately — nothing is pulled or built.
#
# Sources:
#   https://docs.docker.com/build/policies/
#   AGENTS.md — approved registries and build policy pattern

package docker

import future.keywords.if
import future.keywords.in

# ── Default deny ─────────────────────────────────────────────────────────────
default allow := false

# ── Approved base registries ──────────────────────────────────────────────────
# quay.io/fedora/      — official Fedora bootc images (yubiOS base)
# dhi.io/              — internal pinned build tooling (AGENTS.md default image)
# ghcr.io/actions/     — GitHub-hosted action containers (pages, attestations)
# ghcr.io/hadolint/    — Dockerfile/Containerfile linter
approved_registry(ref) if startswith(ref, "quay.io/fedora/")
approved_registry(ref) if startswith(ref, "dhi.io/")
approved_registry(ref) if startswith(ref, "ghcr.io/actions/")
approved_registry(ref) if startswith(ref, "ghcr.io/hadolint/")
# docker.io/docker/* images are NOT blanket-approved. Buildkit's internal
# syft-scanner is the only known consumer, handled by the explicit carve-
# out in Rule 2.5 below. Any future buildkit-internal helper still needs
# its own explicit exception (per the OMN-157 narrow-by-default doctrine).
# Rationale + digest pinning tracked in refs/slsa-l3-sbom-cosign-2026-08-04.md.

# ── Single-repository, digest-only carve-outs (OMN-170 / OMN-219) ────────────
# These match ONE repository each (the ":" / "@" suffix stops prefix look-alikes
# such as build-cache-evil) and are never blanket registry approvals.
#
# docker.io/0mniteck/build-cache: the yubi-OS owned digest-preserving mirror of
# quay.io/fedora/fedora-bootc (B-REPRO-MIRROR). quay.io garbage-collects the
# untagged :45 index on every daily rotation (9d63be4f / 28d69968 / f3afa8b1 all
# 404), so a mirrored copy keeps an old pin resolvable. Any digest is accepted,
# because the mirrored index digest is byte-identical to the upstream one.
build_cache_mirror(ref) if startswith(ref, "docker.io/0mniteck/build-cache@")
build_cache_mirror(ref) if startswith(ref, "docker.io/0mniteck/build-cache:")

# docker.io/docker/buildkit-syft-scanner: BuildKit's SBOM generator. Exactly one
# digest is accepted: yubiOS-bake.hcl SYFT_SCANNER_IMAGE (PINNED.md). The mutable
# :stable-1 tag is no longer accepted.
syft_scanner(ref) if startswith(ref, "docker.io/docker/buildkit-syft-scanner@")
syft_scanner(ref) if startswith(ref, "docker.io/docker/buildkit-syft-scanner:")

syft_scanner_digest := "sha256:a190379321cf51fba8c284a1834555b55e7bf58d577d574db23370461defc430"

syft_scanner_pinned(ref) if {
    syft_scanner(ref)
    endswith(ref, concat("@", ["", syft_scanner_digest]))
}

digest_only_repo(ref) if build_cache_mirror(ref)
digest_only_repo(ref) if syft_scanner(ref)

# ── Rule 1: local context (no FROM pull) ─────────────────────────────────────
# Pure local builds (e.g. COPY-only layers) always pass.
allow if input.local

# ── Rule 2: approved + digest-pinned ─────────────────────────────────────────
# FROM must be from an approved registry AND pinned to an immutable digest.
# Mutable tags (:latest, :42) are rejected — tag reassignment is a supply chain
# attack vector. Pin to @sha256:... for repeatable input selection; two clean
# builds and payload comparison are still required to prove reproducibility.
#
# To pin quay.io/fedora/fedora-bootc:
#   skopeo inspect --format '{{.Digest}}' docker://quay.io/fedora/fedora-bootc:45
#   → sha256:<hash>   (OCI index digest of the tracked :45 stream)
#   Then in Containerfile: FROM quay.io/fedora/fedora-bootc@sha256:<hash>
#   (digest-only form, OMN-170; fetch-fedora-bootc-manifest.yml keeps it current)
allow if {
    approved_registry(input.image.ref)
    input.image.isCanonical
}

# ── Rule 2.4: owned fedora-bootc mirror (B-REPRO-MIRROR) ─────────────────────
# docker.io/0mniteck/build-cache, digest-pinned only.
allow if {
    build_cache_mirror(input.image.ref)
    input.image.isCanonical
}

# ── Rule 2.5: buildkit-syft-scanner (OMN-157, digest-pinned by OMN-219) ──────
# buildkit-syft-scanner is pulled by BuildKit during the `attest type=sbom`
# pass. It is a build-time tool only and never lands in a runtime image.
# yubiOS-bake.hcl passes generator=SYFT_SCANNER_IMAGE, so the pull is
# digest-pinned; only that one digest is allowed.
allow if {
    syft_scanner_pinned(input.image.ref)
    input.image.isCanonical
}

# ── Rule 3: provenance attestation (preferred, not yet required) ──────────────
# Uncomment to require SLSA provenance on all base images.
# Leave commented until quay.io/fedora/fedora-bootc ships provenance.
#
# allow if {
#     approved_registry(input.image.ref)
#     input.image.isCanonical
#     input.image.hasProvenance
# }

# ── Decision object (required by buildx policy evaluator) ────────────────────
decision := {
    "allow": allow,
    # Surface a human-readable reason on deny so the build log is actionable.
    "reason": reason,
}

# ── Default reason (keeps `decision` total so buildx's capability probe,
#    which evaluates with empty input, never gets a "zero result"). ──
default reason := "Build evaluated."

# ── Deny reasons ─────────────────────────────────────────────────────────────
# Every deny body requires `not allow` and `not input.local`, and the bodies are
# pairwise disjoint, so `reason` can never hold two values (no eval_conflict_error):
#   R1: neither approved_registry nor digest_only_repo
#   R2: approved_registry and not canonical
#   R3: digest_only_repo and not canonical
#   R4: syft_scanner, canonical, wrong digest
# approved_registry and digest_only_repo never overlap (different prefixes);
# "Build allowed." requires allow, which every deny body excludes.
reason := msg if {
    not allow
    not input.local
    not approved_registry(input.image.ref)
    not digest_only_repo(input.image.ref)
    msg := sprintf(
        "Image '%v' is not from an approved registry. Allowed: quay.io/fedora/, dhi.io/, ghcr.io/actions/, ghcr.io/hadolint/ (+ digest-pinned docker.io/0mniteck/build-cache, docker.io/docker/buildkit-syft-scanner)",
        [input.image.ref],
    )
}

reason := msg if {
    not allow
    not input.local
    approved_registry(input.image.ref)
    not input.image.isCanonical
    msg := sprintf(
        "Image '%v' uses a mutable tag. Pin to a digest: FROM %v@sha256:<hash>",
        [input.image.ref, input.image.ref],
    )
}

reason := msg if {
    not allow
    not input.local
    digest_only_repo(input.image.ref)
    not input.image.isCanonical
    msg := sprintf(
        "Image '%v' must be digest-pinned (mutable tags are refused for this repository; OMN-170 / OMN-219)",
        [input.image.ref],
    )
}

reason := msg if {
    not allow
    not input.local
    syft_scanner(input.image.ref)
    input.image.isCanonical
    not syft_scanner_pinned(input.image.ref)
    msg := sprintf(
        "SBOM generator '%v' is not the pinned digest %v (yubiOS-bake.hcl SYFT_SCANNER_IMAGE, OMN-219)",
        [input.image.ref, syft_scanner_digest],
    )
}

reason := "Build allowed." if allow
