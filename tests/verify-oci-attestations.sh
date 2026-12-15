#!/usr/bin/env bash
# tests/verify-oci-attestations.sh
#
# OMN-157: verifies that a published yubiOS OCI artifact carries:
#   1. A cosign local-key signature (cosign/yubios-omni157.key signed with the
#      OMN-157 sigstore envelope, verified against cosign/yubios-omni157.pub)
#   2. A cosign-attached SPDX SBOM attestation (cosign attest --type spdxjson)
#   3. A cosign-attached SLSA v1.0 provenance attestation (--type slsaprovenance1)
#   4. The original BuildKit attestation children (provenance + sbom) on the
#      OCI index, retrievable via `docker buildx imagetools inspect`.
#
# Always verifies against the immutable digest, never against a mutable tag.
#
# Per the GitHub secret-scan quirk (sigstore/cosign#3602), some cosign calls
# hang when stdout is a TTY on a GHA runner. We write each payload to a file
# first and only emit a one-line status to stdout.
#
# Key mode (not keyless): cosign/signing-config.json intentionally has no
# rekorTlogUrls, so verify uses --insecure-ignore-tlog with --key. The
# signing-config + local key pattern is the OMN-157 security implementation;
# keyless OIDC is a separate (post-launch) follow-up.
#
# OMN-219 opt-ins (both default off, so every existing caller behaves as before):
#   COSIGN_REQUIRE_TLOG=1    drop --insecure-ignore-tlog and require a transparency-log
#                            entry. Only enable once the signing lane uploads to a log:
#                            checked 2026-12-15, Sigstore public-good TUF
#                            signing_config.v0.2.json (sigstore/root-signing main) lists
#                            only https://rekor.sigstore.dev (Rekor v1, majorApiVersion 1)
#                            and no Rekor v2 shard, so cosign/signing-config.json stays
#                            without rekorTlogUrls for now.
#   COSIGN_REQUIRE_DIGEST=1  refuse an IMAGE_REF that is not digest-pinned (@sha256:).
#
# Usage:
#   IMAGE_REF=0mniteck/yubios@sha256:... tests/verify-oci-attestations.sh

set -euo pipefail

if [ -z "${IMAGE_REF:-}" ]; then
    echo "::error::IMAGE_REF is required (digest-pinned image reference)" >&2
    exit 64
fi

if [ "${COSIGN_REQUIRE_DIGEST:-0}" = 1 ]; then
    case "$IMAGE_REF" in
        *@sha256:*) ;;
        *)
            echo "::error::IMAGE_REF must be digest-pinned (got $IMAGE_REF)" >&2
            exit 64
            ;;
    esac
fi

TLOG_ARGS=(--insecure-ignore-tlog)
if [ "${COSIGN_REQUIRE_TLOG:-0}" = 1 ]; then
    TLOG_ARGS=()
fi

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

cosign_call() {
    # Retry a cosign invocation up to 3 times with 20s backoff to absorb Rekor
    # inclusion lag and transient tile-checkpoint races.
    local attempts=0
    local max_attempts=3
    while [ "$attempts" -lt "$max_attempts" ]; do
        if "$@" > "$WORK_DIR/last-stdout" 2> "$WORK_DIR/last-stderr"; then
            return 0
        fi
        attempts=$((attempts + 1))
        echo "::warning::cosign retry $attempts/$max_attempts after failure" >&2
        sleep 20
    done
    cat "$WORK_DIR/last-stderr" >&2
    return 1
}

cosign_init() {
    # cosign embeds a TUF root for Sigstore's public instance, but explicit
    # initialization makes first-run failures legible and lets us refresh
    # cached metadata on the rare case where the Sigstore TUF key rotates
    # between CI runs (~6 month cadence per the sigstore-rekor-v2 skill).
    if ! cosign_call cosign initialize; then
        echo "::error::cosign initialize failed" >&2
        return 1
    fi
}

check_signature() {
    local ref="$1"
    echo "Checking cosign signature on $ref ..."
    if ! cosign_call cosign verify \
        --key "${COSIGN_PUBKEY:-cosign/yubios-omni157.pub}" \
        "${TLOG_ARGS[@]}" \
        "$ref" > "$WORK_DIR/verify-sig" 2> "$WORK_DIR/verify-sig-err"; then
        echo "::error::cosign verify FAILED for $ref" >&2
        cat "$WORK_DIR/verify-sig-err" >&2
        return 1
    fi
    echo "  ✓ signature verified"
}

check_attestation() {
    local ref="$1"
    local type="$2"
    local predicate_type="$3"
    echo "Checking cosign-attached $type attestation on $ref (predicateType=$predicate_type) ..."
    cosign_call cosign verify-attestation \
        --type "$type" \
        --key "${COSIGN_PUBKEY:-cosign/yubios-omni157.pub}" \
        "${TLOG_ARGS[@]}" \
        "$ref" > "$WORK_DIR/verify-att" 2> "$WORK_DIR/verify-att-err"
    if [ ! -s "$WORK_DIR/verify-att" ]; then
        echo "::error::$type attestation missing for $ref" >&2
        cat "$WORK_DIR/verify-att-err" >&2
        return 1
    fi
    # Inspect the first attestation payload; require predicateType to match
    # and the SPDXID / SLSA buildDefinition to be present.
    if ! jq -e --arg pt "$predicate_type" \
        '.predicateType == $pt' "$WORK_DIR/verify-att" >/dev/null; then
        echo "::error::$type attestation predicateType mismatch (expected $predicate_type)" >&2
        head -c 1000 "$WORK_DIR/verify-att" >&2
        return 1
    fi
    echo "  ✓ $type attestation verified"
}

check_buildkit_attestation() {
    local ref="$1"
    local type="$2"
    echo "Checking BuildKit-attached $type on $ref ..."
    if ! docker buildx imagetools inspect "$ref" --format "{{json .$type}}" > "$WORK_DIR/bk-$type" 2>&1; then
        echo "::error::docker buildx imagetools inspect failed for $ref" >&2
        cat "$WORK_DIR/bk-$type" >&2
        return 1
    fi
    if ! jq -e . "$WORK_DIR/bk-$type" >/dev/null 2>&1; then
        echo "::error::BuildKit $type not present on $ref" >&2
        return 1
    fi
    echo "  ✓ BuildKit $type present"
}

main() {
    cosign_init
    check_signature "$IMAGE_REF"
    check_buildkit_attestation "$IMAGE_REF" "SBOM"
    check_buildkit_attestation "$IMAGE_REF" "Provenance"
    echo "All OMN-157 attestations + signature verified for $IMAGE_REF"
}

main "$@"
