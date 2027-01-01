# yubiOS Docker Buildx Bake graph
#
# This file is the single source of truth for container-image build settings
# used by the non-ci_fork GitHub Actions workflows dispatched from ci.yml.
# GitHub Actions still owns runner selection, Docker/Buildx installation and
# active-builder selection, host/Podman/KVM tests, source commits, and
# imagetools assembly. Bake owns Dockerfiles, target dependencies, platforms,
# tags, outputs, labels, and Docker Build Policy enforcement.
#
# Docker primary references:
#   https://docs.docker.com/build/bake/reference/
#   https://docs.docker.com/build/bake/contexts/
#   https://docs.docker.com/build/policies/usage/
#   https://docs.docker.com/build/exporters/
#   https://docs.docker.com/reference/cli/docker/buildx/create/

variable "IMAGE" {
  type        = string
  default     = "docker.io/0mniteck/yubios"
  description = "Production Docker Hub repository."
}

variable "GIT_SHA" {
  type        = string
  default     = "local"
  description = "Source revision used by immutable tags and OCI labels."
}

variable "ARCH" {
  type        = string
  default     = "amd64"
  description = "Architecture suffix for native per-arch CI and publish tags."
}

variable "PLATFORM" {
  type        = string
  default     = "linux/amd64"
  description = "Single native platform built by the current runner."
}

variable "PUSH" {
  type        = bool
  default     = false
  description = "Use registry output and immutable publish tags when true."
}

variable "DEV_TAG_PREFIX" {
  type        = string
  default     = "dev"
  description = "Dev tag namespace; dev-diagnostic adds the x86-only pre-mount break."
}

variable "LOCAL_TAG" {
  type        = string
  default     = ""
  description = "Optional prefix for host-loaded local image and artifact tags."
}

variable "SOURCE_DATE_EPOCH" {
  type        = string
  default     = "0"
  description = "Canonical source commit timestamp propagated to supported builders."
}

variable "SOURCE_DATE_ISO8601" {
  type        = string
  default     = "1970-01-01T00:00:00Z"
  description = "RFC3339 form of SOURCE_DATE_EPOCH for OCI creation metadata."
}

variable "REPRO_DEST" {
  type        = string
  default     = "repro.oci"
  description = "Directory destination for the cache-isolated OCI reproduction target."
}

variable "FIRMWARE_CONTEXT" {
  type        = string
  default     = "fw"
  description = "Prepared context containing firmware/ for the scratch artifact."
}

variable "FIRMWARE_BOARD" {
  type        = string
  default     = "qemu-arm64"
  description = "Board identifier used by firmware tags and OCI metadata."
}

variable "FIRMWARE_BOARD_TITLE" {
  type        = string
  default     = "QEMU ARM64 CI baseline"
  description = "Human-readable board description for OCI metadata."
}

variable "FIRMWARE_PUBLISH_ORIGINAL" {
  type        = bool
  default     = false
  description = "Also publish the compatibility firmware and firmware-SHA tags."
}

variable "INSTALLER_CONTEXT" {
  type        = string
  default     = "inst"
  description = "Prepared context containing installer/ for the scratch artifact."
}

variable "UKI_CONTEXT" {
  type        = string
  default     = "uki"
  description = "Prepared context containing uki/ for the signed-UKI scratch artifact (kernel side of ADR-032 kernel+rootfs split)."
}

# OMN-219: BuildKit's SBOM generator, pinned by digest instead of the mutable
# :stable-1 tag. yubiOS.rego allows exactly this digest. Refresh both together:
#   skopeo inspect --format '{{.Digest}}' docker://docker.io/docker/buildkit-syft-scanner:stable-1
# (2026-12-15: :stable-1 = :1 = :latest = sha256:a1903793..., Docker Hub registry v2 HEAD).
variable "SYFT_SCANNER_IMAGE" {
  type        = string
  default     = "docker.io/docker/buildkit-syft-scanner@sha256:a190379321cf51fba8c284a1834555b55e7bf58d577d574db23370461defc430"
  description = "Digest-pinned BuildKit SBOM generator (attest type=sbom generator=)."
}

function "ref" {
  params = [tag]
  result = "${IMAGE}:${tag}"
}

# Buildx evaluates this explicit policy for every target that can resolve a
# source. cwd:// anchors the shared policy at the Bake invocation directory;
# otherwise filenames resolve inside target contexts such as fw/ or inst/.
# reset+filename preserves the existing CLI contract, while strict fails closed
# when the selected BuildKit daemon cannot evaluate policies.
target "_policy" {
  policy = [
    {
      filename = "cwd://yubiOS.rego"
      reset    = true
      strict   = true
    },
  ]
}

target "_source-metadata" {
  labels = {
    "org.opencontainers.image.created"  = SOURCE_DATE_ISO8601
    "org.opencontainers.image.source"   = "https://github.com/yubi-OS/yubiOS"
    "org.opencontainers.image.revision" = GIT_SHA
  }
}

# BuildKit's Dockerfile frontend consumes SOURCE_DATE_EPOCH and
# BUILDKIT_MULTI_PLATFORM. The former fixes image config/history timestamps;
# exporter rewrite-timestamp below also clamps layer-member mtimes. Export
# targets override multi-platform mode where their format requires it.
target "_reproducible" {
  args = {
    SOURCE_DATE_EPOCH       = SOURCE_DATE_EPOCH
    BUILDKIT_MULTI_PLATFORM = "1"
  }
}

# Exporter selection is shared by every externally visible image. The active
# builder is deliberately not modeled here: each containerized workflow job
# creates a user-scoped `hardened` builder and selects it explicitly on the
# Bake CLI, while this file continues to bind every image target to yubiOS.rego.
target "_image-export" {
  # Attestations are stored as additional manifests in an image index. Keep
  # provenance on registry exports, but disable it for Docker exports because
  # the local Docker image store accepts only a single image manifest.
  # OMN-157: provenance mode=min->max adds embedded LLB + Dockerfile source
  # + source maps on top of the default mode=min (resolvedDependencies only).
  # The actual SLSA Build L3 claim requires an isolated builder the tenant
  # can't tamper with -- buildx-in-DinD is L2 with provenance-as-evidence,
  # not L3; commit message + refs/ note call this out honestly. SPDX SBOM
  # (buildkit-syft-scanner, pulled by buildkitd for the sbom pass; the pull IS
  # evaluated by yubiOS.rego, which allows only the SYFT_SCANNER_IMAGE digest,
  # OMN-219) is added as a second attestation child. Both attestations
  # are stored as additional manifests in the image index (media type
  # application/vnd.docker.attestation.manifest.v1+json) with platform
  # unknown/unknown -- verified by `docker buildx imagetools inspect --raw`.
  # Provenance-only on Docker exports because the local Docker store
  # accepts only a single image manifest.
  attest = [
    {
      type     = "provenance"
      mode     = "max"
      disabled = !PUSH
    },
    {
      type      = "sbom"
      generator = SYFT_SCANNER_IMAGE
      disabled  = !PUSH
    },
  ]
  # Even with one requested platform, BUILDKIT_MULTI_PLATFORM=1 returns a
  # manifest-list result that the Docker exporter cannot load. Registry output
  # supports that result and retains the deterministic multi-platform mode.
  args = {
    BUILDKIT_MULTI_PLATFORM = PUSH ? "1" : "0"
  }
  output = PUSH ? [
    {
      type                  = "registry"
      rewrite-timestamp     = true
      compression           = "gzip"
      compression-level     = 6
      force-compression     = true
      oci-mediatypes        = true
      compatibility-version = "20"
    },
  ] : [
    {
      type                  = "docker"
      rewrite-timestamp     = true
      compression           = "gzip"
      compression-level     = 6
      force-compression     = true
      compatibility-version = "20"
    },
  ]
}

target "_repro-export" {
  # OCI layouts support the deterministic manifest-list result used by the
  # isolated two-build comparison, even though those builds never push.
  args = {
    BUILDKIT_MULTI_PLATFORM = "1"
  }
  output = [
    {
      type                  = "oci"
      dest                  = REPRO_DEST
      tar                   = false
      rewrite-timestamp     = true
      compression           = "gzip"
      compression-level     = 6
      force-compression     = true
      oci-mediatypes        = true
      compatibility-version = "20"
    },
  ]
}

# Internal production image node. Keeping the unexported base separate means
# the dev target can consume it through target: context dependency without ever
# inheriting the production target's registry output or production tags.
target "_yubios-base" {
  inherits   = ["_policy", "_source-metadata", "_reproducible"]
  context    = "."
  dockerfile = "Containerfile"
  platforms  = [PLATFORM]
  pull       = true
}

# Build-only Secure Boot material (Containerfile `sbkeys` stage, Recon 2 F1). The
# production image purges ci-sb-db.key before its rootfs is flattened, so the dev and
# assured UKI/driver signing steps bind-mount it from this context instead. Never
# exported: it is only ever referenced as a target: context.
target "_yubios-sbkeys" {
  inherits = ["_yubios-base"]
  target   = "sbkeys"
}

target "yubios" {
  inherits = ["_yubios-base", "_image-export"]
  description = "Build the native production yubiOS bootc image."
  tags = PUSH ? [
    ref("${GIT_SHA}-${ARCH}"),
  ] : concat(
    ["yubios:ci-${ARCH}"],
    LOCAL_TAG != "" ? ["yubios:${LOCAL_TAG}"] : [],
  )
}

# Diagnostic views of the same production build, before and after UKI insertion.
# No image exporter or signing-key context is attached to the diagnostic target.
target "_composefs-rootfs" {
  inherits = ["_yubios-base"]
  target   = "rootfs"
}

target "composefs-diag" {
  inherits   = ["_policy", "_reproducible"]
  context    = "."
  dockerfile = "tools/composefs-matrix/Containerfile.diag"
  contexts = {
    stage-tree = "target:_composefs-rootfs"
    final-tree = "target:_yubios-base"
  }
  platforms = [PLATFORM]
  output    = [{ type = "local", dest = "out" }]
}

target "yubios-smoke" {
  inherits    = ["_policy", "_reproducible"]
  description = "Verify production bootc, dracut, scripts, symlinks, and PAM wiring in-build."
  context     = "."
  contexts = {
    yubios-base = "target:_yubios-base"
  }
  dockerfile-inline = <<-DOCKERFILE
    FROM yubios-base
    RUN bootc container lint --fatal-warnings --skip nonempty-boot && \
        test -x /usr/lib/bootc/initramfs-setup && \
        test -x /usr/lib/dracut/modules.d/51bootc/module-setup.sh && \
        grep -Fq 'add_dracutmodules+=" bootc "' /usr/lib/dracut.conf.d/51-yubiOS-composefs.conf && \
        ! grep -Eq '^add_dracutmodules\+="[^"]*(composefs|dm-verity)' /usr/lib/dracut.conf.d/51-yubiOS-composefs.conf && \
        test -x /usr/lib/yubiOS/enroll-sb-wrapper.sh && \
        test -L /usr/bin/yubiOS-enroll-sb && \
        test -L /usr/bin/yubiOS-enroll-luks && \
        test -L /usr/bin/yubiOS-enroll-pam && \
        test -L /usr/bin/yubiOS-enroll-ssh && \
        test -L /usr/bin/yubiOS-enroll-homed && \
        test -f /usr/lib64/security/pam_u2f.so && \
        command -v pamu2fcfg && \
        test "$(od -An -tu1 -j18 -N2 /usr/share/rpm/rpmdb.sqlite | tr -d ' \n')" = "11" && \
        ! test -e /usr/share/rpm/rpmdb.sqlite-wal && \
        ! test -e /usr/share/rpm/rpmdb.sqlite-shm && \
        rpm -q pam-u2f pamu2fcfg && \
        bash -c '. /usr/lib/yubiOS/lib.sh && check_pam_u2f_version' && \
        grep -q pam_u2f /etc/pam.d/sudo && \
        ! find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print | grep -q . && \
        ! test -e /etc/systemd/system/yubios-uki-install.service && \
        test -f /usr/lib/systemd/system/yubios-uki-install.service && \
        test -f /usr/lib/clock-epoch && \
        test -f /usr/lib/systemd/zram-generator.conf && \
        test -L /usr/lib/systemd/user/default.target.wants/yubiOS-ssh-stub-import.service && \
        ! find /usr/lib/yubiOS/secureboot /boot/EFI/yubiOS -name '*.key' | grep -q . && \
        test -s /usr/lib/yubiOS/secureboot/db.crt && \
        grep -Fq '"audit=1",' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
        grep -Fq '"audit_backlog_limit=8192",' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
        ! grep -Fq 'audit=0' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
        grep -Fq '"audit=1"' /usr/lib/bootc/install/50-yubiOS.toml && \
        rpm -q audit mmc-utils && \
        test -L /etc/systemd/system/multi-user.target.wants/auditd.service && \
        test -x /usr/lib/yubiOS/usr-txn.sh && \
        test -x /usr/lib/yubiOS/verify-sb-lockdown.sh && \
        test -x /usr/lib/yubiOS/rotpk-preflight.sh && \
        test -L /usr/bin/yubiOS-usr-txn && \
        test -L /usr/bin/yubiOS-verify-sb-lockdown && \
        test -L /usr/bin/yubiOS-rotpk-preflight && \
        test -L /usr/lib/systemd/system/multi-user.target.wants/yubiOS-verify-sb-lockdown.service && \
        test -L /usr/lib/systemd/system/multi-user.target.wants/yubiOS-rotpk-preflight.service && \
        grep -qx 'ConditionUser=!root' /usr/lib/systemd/user/pipewire.service.d/yubiOS-no-root.conf && \
        grep -qx 'ConditionUser=!root' /usr/lib/systemd/user/pipewire.socket.d/yubiOS-no-root.conf && \
        grep -qx 'ConditionUser=!root' /usr/lib/systemd/user/wireplumber.service.d/yubiOS-no-root.conf && \
        grep -qx 'ConditionUser=!root' /usr/lib/systemd/user/pipewire-pulse.service.d/yubiOS-no-root.conf && \
        grep -qx 'ConditionUser=!root' /usr/lib/systemd/user/pipewire-pulse.socket.d/yubiOS-no-root.conf && \
        test -L /usr/bin/yubiOS-verify-sb && \
        ! test -e /usr/lib/yubiOS/.dev-image
  DOCKERFILE
  platforms = [PLATFORM]
  output    = [{ type = "cacheonly" }]
}

group "yubios-ci" {
  description = "Build and smoke-test the native production image."
  targets     = ["yubios", "yubios-smoke"]
}

target "yubios-repro" {
  inherits    = ["yubios", "_repro-export"]
  description = "Export production yubiOS as a canonical OCI layout for two-build comparison."
  tags        = []
}

target "yubios-dev" {
  inherits    = ["_policy", "_source-metadata", "_reproducible", "_image-export"]
  description = "Build the isolated swu2f development/test image."
  context     = "."
  contexts = {
    yubios-base   = "target:_yubios-base"
    yubios-sbkeys = "target:_yubios-sbkeys"
  }
  dockerfile = "Containerfile.dev"
  platforms  = [PLATFORM]
  args = {
    DEV_X86_RD_BREAK = DEV_TAG_PREFIX == "dev-diagnostic" && ARCH == "amd64" ? "1" : "0"
  }
  tags = PUSH ? [
    ref("${DEV_TAG_PREFIX}-${GIT_SHA}-${ARCH}"),
  ] : concat(
    ["yubios:${DEV_TAG_PREFIX}-${ARCH}"],
    LOCAL_TAG != "" ? ["yubios:${LOCAL_TAG}-${DEV_TAG_PREFIX}"] : [],
  )
}

target "yubios-dev-smoke" {
  inherits    = ["_policy", "_reproducible"]
  description = "Fail if the TEST-only passless authenticator is absent or rpmdb/pam-u2f regressed to WAL."
  context     = "."
  contexts = {
    yubios-dev-base = "target:yubios-dev"
  }
  dockerfile-inline = <<-DOCKERFILE
    FROM yubios-dev-base
    RUN command -v passless && passless --version && \
        test -f /usr/lib64/security/pam_u2f.so && \
        command -v pamu2fcfg && \
        test "$(od -An -tu1 -j18 -N2 /usr/share/rpm/rpmdb.sqlite | tr -d ' \n')" = "11" && \
        ! test -e /usr/share/rpm/rpmdb.sqlite-wal && \
        ! test -e /usr/share/rpm/rpmdb.sqlite-shm && \
        rpm -q pam-u2f pamu2fcfg && \
        bash -c '. /usr/lib/yubiOS/lib.sh && check_pam_u2f_version' && \
        ! find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print | grep -q . && \
        test -x /usr/lib/systemd/system-generators/yubios-dev-serial-getty-generator && \
        ! test -e /usr/lib/systemd/system/getty.target.wants/serial-getty@ttyAMA0.service && \
        ! test -e /usr/lib/systemd/system/getty.target.wants/serial-getty@ttyS0.service && \
        ! find /usr/lib/yubiOS/secureboot /boot/EFI/yubiOS -name '*.key' | grep -q . && \
        grep -Fq '"audit=1",' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
        grep -Fq '"earlycon",' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
        test -f /usr/lib/yubiOS/.dev-image && \
        test -f /etc/yubiOS/.dev-image
  DOCKERFILE
  platforms = [PLATFORM]
  output    = [{ type = "cacheonly" }]
}

group "yubios-dev-ci" {
  description = "Build and smoke-test the isolated swu2f dev image."
  targets     = ["yubios-dev", "yubios-dev-smoke"]
}

target "yubios-dev-repro" {
  inherits    = ["yubios-dev", "_repro-export"]
  description = "Export TEST-only yubiOS dev as a canonical OCI layout for two-build comparison."
  tags        = []
}

target "yubios-assured" {
  inherits    = ["_policy", "_source-metadata", "_reproducible", "_image-export"]
  description = "Build the multi-arch (amd64 + arm64) Cloud Assured Node image (vTPM + Local StrongBox Pair quorum)."
  context     = "."
  contexts = {
    yubios-base   = "target:_yubios-base"
    yubios-sbkeys = "target:_yubios-sbkeys"
  }
  dockerfile = "Containerfile.assured"
  platforms  = [PLATFORM]
  tags = PUSH ? [
    ref("assured-${GIT_SHA}-${ARCH}"),
  ] : concat(
    ["yubios:assured-${ARCH}"],
    LOCAL_TAG != "" ? ["yubios:${LOCAL_TAG}-assured"] : [],
  )
}

target "yubios-assured-smoke" {
  inherits    = ["_policy", "_reproducible"]
  description = "Verify Cloud Assured Node image carries yubiOS-attestd, cloud-vtpm role, and zero dev/passless bypasses."
  context     = "."
  contexts = {
    yubios-assured-base = "target:yubios-assured"
  }
  dockerfile-inline = <<-DOCKERFILE
    FROM yubios-assured-base
    RUN test -x /usr/bin/yubiOS-attest && \
        test -x /usr/lib/yubiOS/attest/yubios-attestd && \
        test -x /usr/lib/yubiOS/attest/yubios-attest-cli && \
        test -f /usr/lib/yubiOS/assured-node-cloud.env && \
        grep -q 'YUBIOS_NODE_ROLE=cloud-vtpm' /usr/lib/yubiOS/assured-node-cloud.env && \
        ! command -v passless && \
        ! test -e /usr/lib/systemd/system/serial-getty@.service.d/10-yubiOS-test-autologin.conf && \
        ! find /usr/lib/yubiOS/secureboot /boot/EFI/yubiOS -name '*.key' | grep -q . && \
        ! test -e /usr/lib/yubiOS/.dev-image && \
        PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 /usr/lib/yubiOS/attest/yubios-attest-cli --help >/dev/null
  DOCKERFILE
  platforms = [PLATFORM]
  output    = [{ type = "cacheonly" }]
}

group "yubios-assured-ci" {
  description = "Build and smoke-test the multi-arch Cloud Assured Node image."
  targets     = ["yubios-assured", "yubios-assured-smoke"]
}

target "yubios-assured-repro" {
  inherits    = ["yubios-assured", "_repro-export"]
  description = "Export Cloud Assured Node yubiOS image as a canonical OCI layout for two-build comparison."
  tags        = []
}


target "firmware" {
  inherits    = ["_policy", "_source-metadata", "_reproducible", "_image-export"]
  description = "Package one prepared ARM64 board firmware payload as an OCI image."
  context     = FIRMWARE_CONTEXT
  dockerfile-inline = <<-DOCKERFILE
    FROM scratch
    COPY firmware/ /firmware/
  DOCKERFILE
  platforms = ["linux/arm64"]
  labels = {
    "org.opencontainers.image.title"       = "yubiOS ARM64 firmware bundle (${FIRMWARE_BOARD})"
    "org.opencontainers.image.description" = "Board-specific TF-A + OP-TEE StMM/fTPM + U-Boot firmware for ${FIRMWARE_BOARD_TITLE}"
    "io.yubios.firmware.board"              = FIRMWARE_BOARD
  }
  tags = PUSH ? concat(
    [
      ref("firmware-${FIRMWARE_BOARD}"),
      ref("firmware-${FIRMWARE_BOARD}-${GIT_SHA}"),
    ],
    FIRMWARE_PUBLISH_ORIGINAL ? [
      ref("firmware"),
      ref("firmware-${GIT_SHA}"),
    ] : [],
  ) : concat(
    ["yubios:firmware-${FIRMWARE_BOARD}"],
    LOCAL_TAG != "" ? [
      "yubios:${LOCAL_TAG}-firmware-${FIRMWARE_BOARD}",
    ] : [],
  )
}

target "installer" {
  inherits    = ["_policy", "_source-metadata", "_reproducible", "_image-export"]
  description = "Package the prepared mkosi disk/UKI installer payload as an OCI image."
  context     = INSTALLER_CONTEXT
  dockerfile-inline = <<-DOCKERFILE
    FROM scratch
    COPY installer/ /installer/
  DOCKERFILE
  platforms = [PLATFORM]
  labels = {
    "org.opencontainers.image.title"       = "yubiOS mkosi installer image"
    "org.opencontainers.image.description" = "DPS disk image + PKCS#11-signed UKI (minimal profile); installs the base system that runs the bootc images"
  }
  tags = PUSH ? [
    ref("installer-${GIT_SHA}-${ARCH}"),
  ] : concat(
    ["yubios:installer-${ARCH}"],
    LOCAL_TAG != "" ? ["yubios:${LOCAL_TAG}-installer"] : [],
  )
}

# yubios-uki -- kernel side of the ADR-032 kernel+rootfs split.
# ADR-032 names "kernel+rootfs split" as a first-class yubiOS principle;
# the kernel half is the signed UKI published here as a separate OCI
# artifact, so it can be built, signed, and inspected independently of
# the bootc OCI image (which carries the rootfs). The UKI itself is
# produced by mkosi's --secure-boot-sign-tool systemd-sbsign path in
# ci_mkosi-installer.yml; this target is the packaging step.
#
# The signed UKI inside this artifact matches what mkosi.conf's
# [Validation] SecureBoot=yes produces on the disk-image path
# (ci_mkosi-installer.yml's minimal profile). The bootc install config
# usr/lib/bootc/install/50-yubiOS.toml sets [install.kargs] so bootc's
# own auto-generated UKI uses the same cmdline (root=dissect
# mount.usr=dissect rw audit=1 audit_backlog_limit=8192, ADR-035), per ADR-006's "both paths behave
# identically at runtime" principle.
target "yubios-uki" {
  inherits    = ["_policy", "_source-metadata", "_reproducible", "_image-export"]
  description = "Package the PKCS#11-signed UKI as a separate OCI image (kernel side of ADR-032 kernel+rootfs split; OMN-51)."
  context     = UKI_CONTEXT
  dockerfile-inline = <<-DOCKERFILE
    FROM scratch
    COPY . /usr/lib/yubiOS/uki/
  DOCKERFILE
  platforms   = [PLATFORM]
  labels = {
    "org.opencontainers.image.title"       = "yubiOS signed UKI"
    "org.opencontainers.image.description" = "PKCS#11-signed UKI (kernel side of ADR-032 kernel+rootfs split). Built via mkosi --secure-boot-sign-tool systemd-sbsign against the U2F/HSM PIV slot 9a anchor (mocked with SoftHSM in CI; production uses the real U2F/HSM, ADR-002/ADR-008)."
    "io.yubios.artifact.role"               = "uki-kernel"
    "io.yubios.uki.sign-tool"               = "systemd-sbsign"
    "io.yubios.uki.pkcs11"                  = "provider:pkcs11 against SoftHSM (CI) / U2F/HSM PIV slot 9a (production)"
    "io.yubios.adr"                         = "ADR-032"
  }
  tags = PUSH ? [
    ref("uki-${GIT_SHA}-${ARCH}"),
  ] : concat(
    ["yubios:uki-${ARCH}"],
    LOCAL_TAG != "" ? ["yubios:${LOCAL_TAG}-uki"] : [],
  )
}

# A live network verification must never be satisfied by an old RUN cache.
target "pq-tls-verify" {
  inherits    = ["_policy", "_reproducible"]
  description = "Verify the OpenSSL 3.5+ PQ hybrid TLS default against the live endpoint."
  context     = "."
  dockerfile-inline = <<-DOCKERFILE
    # dhi.io/debian-base:trixie-debian13-dev
    FROM dhi.io/debian-base@sha256:b93ce81f8faf27f636b83d1e5885072b8c97860d1fd3d3afcb7a900c50e9c840
    SHELL ["/bin/bash", "-c"]
    RUN <<'VERIFY'
    set -euo pipefail
    apt-get update -qq
    apt-get install -y -qq curl
    v=$(openssl version | awk '{print $2}')
    echo "openssl version: $v"
    major=$(printf '%s' "$v" | cut -d. -f1)
    minor=$(printf '%s' "$v" | cut -d. -f2)
    if [ "$major" -lt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -lt 5 ]; }; then
      echo "OpenSSL $v is below the 3.5 PQ hybrid floor" >&2
      exit 1
    fi
    group=$(curl -sv https://omniteck.com/ 2>&1 | grep -o 'SSL connection using[^"]*' || true)
    echo "negotiated: $group"
    case "$group" in
      *X25519MLKEM768*|*SecP256r1MLKEM768*|*SecP384r1MLKEM1024*|*MLKEM*)
        echo "PQ hybrid group confirmed against omniteck.com (accepted policy: X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024)"
        ;;
      *)
        echo "No accepted MLKEM hybrid group negotiated against the live TLS endpoint" >&2
        exit 1
        ;;
    esac
    if command -v go >/dev/null 2>&1; then
      go_version=$(go version | awk '{print $3}' | sed 's/^go//')
      echo "go version: $go_version"
      go_major=$(printf '%s' "$go_version" | cut -d. -f1)
      go_minor=$(printf '%s' "$go_version" | cut -d. -f2)
      if [ "$go_major" -lt 1 ] || { [ "$go_major" -eq 1 ] && [ "$go_minor" -lt 24 ]; }; then
        echo "Go $go_version is below the 1.24 PQ hybrid floor" >&2
        exit 1
      fi
    else
      echo "Go is not installed; reporting the distro candidate for drift visibility."
      apt-cache policy golang-go || true
    fi
    VERIFY
  DOCKERFILE
  no-cache = true
  output   = [{ type = "cacheonly" }]
}
