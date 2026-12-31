# yubiOS — FIDO2-first immutable OS image (Fedora base)
# Build: use scripts/build-local-images.sh or initialize
# scripts/lib/reproducible-build.sh before invoking Bake directly.
# Source: bootc design https://github.com/bootc-dev/bootc
# Source: particleos ethos https://github.com/systemd/particleos

# Base: digest-only ref (OMN-170 / B-REPRO-MIRROR). The Fedora stream (:45) is
# tracked by .github/workflows/fetch-fedora-bootc-manifest.yml and recorded in
# PINNED.md; the FROM carries only the immutable OCI index digest so there is a
# single source of identity (no tag+digest ambiguity for Build Policy/tooling).
# 45, verified live 2026-12-14: quay.io :45 resolves to this OCI index (HTTP 200); the
# previous pin sha256:9d63be4f... was rotated off :45 and garbage-collected (HTTP 404).
# quay.io/fedora/fedora-bootc:45 (org.opencontainers.image.version=45.20261230.0)
FROM docker.io/0mniteck/build-cache@sha256:a606338c2a6ce73e86bfca84aea68ca8068baae2662b5f38120b0c7aa78c0e6b AS rootfs_prep

# BuildKit also consumes this special argument for OCI timestamps. Declaring it
# makes the same canonical epoch visible to package/build tools in RUN steps.
ARG SOURCE_DATE_EPOCH

# ── U2F/HSM and FIDO2 stack ──────────────────────────────────────────────
# libfido2:       FIDO2/CTAP2 library; used by systemd-cryptenroll, OpenSSH, pam-u2f
# yubikey-manager: ykman CLI for PIV, FIDO2, OATH management
# yubico-piv-tool: PIV operations for Secure Boot signing (slot 9c)
# opensc:          PKCS#11 middleware; systemd-sbsign uses this to talk to U2F/HSM PIV
# pam-u2f:         PAM module for FIDO2/U2F; requires >= 1.3.1 (CVE-2025-23013)
#                  Source: https://www.yubico.com/support/security-advisories/ysa-2025-01/
# pcsc-lite:       PC/SC daemon; needed for PIV/CCID interface
# audit:           auditd, the unicast kernel-audit consumer for audit=1 (ADR-035); keeps
#                  audit records off printk and the serial console
# mmc-utils:       mmc CLI; yubiOS-rotpk-preflight reads the eMMC RPMB write counter
# Fedora 45's DNF5 emits mutable cache, log, repository countme, and
# transaction-history state;
# package scriptlets also refresh ldconfig's regenerable auxiliary cache in
# filesystem-dependent order. RPM itself honors SOURCE_DATE_EPOCH, so remove
# those caches while retaining the installed RPM and runtime linker databases.
RUN dnf -y --setopt=history_record=false --setopt=install_weak_deps=False \
      --setopt=metadata_expire=never \
      --setopt=updates-testing.excludepkgs=kernel-headers,libXfont2,libcue,libfontenc,parted,pcsc-lite,pcsc-lite-ccid,pcsc-lite-libs,python3-devel,python3-keyring,python3-pip,taglib \
      install \
      libfido2 \
      yubikey-manager \
      yubico-piv-tool \
      opensc \
      pam-u2f \
      pamu2fcfg \
      pcsc-lite \
      pcsc-lite-ccid \
      tpm2-tools \
      tpm2-tss \
      cryptsetup \
      openssh-clients \
      openssh-server \
      fido2-tools \
      btrfs-progs \
      diffutils \
      python3-brotli \
      python3-pip \
      python3-devel \
      gcc \
      osslsigncode \
      efitools \
      pkcs11-provider \
      sbsigntools \
      keyutils \
      attr \
      audit \
      mmc-utils \
      systemd-boot-unsigned \
      systemd-ukify \
      ostree \
      rpm-ostree \
      python3-gobject \
      gdm \
      gnome-shell \
      gnome-session-wayland-session \
      gnome-control-center \
      ptyxis \
      nautilus \
      adwaita-icon-theme \
      dejavu-sans-fonts \
      liberation-fonts \
      mesa-dri-drivers \
      mesa-vulkan-drivers \
      xorg-x11-server-Xwayland \
      qt5-qtbase-gui \
      qt6-qtbase-gui \
      vulkan-loader \
      cups-libs \
      alsa-lib \
      alsa-ucm \
      alsa-utils \
      pipewire-alsa \
      pipewire-pulseaudio \
      at-spi2-atk \
      gtk3 \
      gtk4 \
      libxcb \
      libxkbcommon \
      nss \
      python3-pillow \
      plymouth \
      plymouth-system-theme \
      plymouth-theme-spinner \
      plymouth-plugin-two-step \
      plymouth-plugin-label \
      wget \
      xdg-utils && \
    dnf clean all && \
    rm -rf \
      /run/dnf \
      /var/cache/dnf \
      /var/cache/ldconfig/aux-cache \
      /var/cache/libdnf5 \
      /var/log/dnf* \
      /var/log/hawkey.log \
      /var/log/libdnf* \
      /var/lib/dnf/repos \
      /var/lib/dnf/system-repo.lock \
      /usr/lib/sysimage/libdnf5/transaction_history.sqlite* && \
    rm -f /etc/machine-id /var/lib/systemd/random-seed && \
    ! test -e /etc/machine-id && \
    ! test -e /var/lib/systemd/random-seed

# ── First-boot firmware validation (ADR-024) ─────────────────────────────
# CHIPSEC is distributed from PyPI rather than Fedora repos. Pin the source
# release and hash so the first-boot firmware checker is reproducible.
# chipsec==1.13.16 (sha256:63bed5ad4224402397817ea82b94c3a21736386a04ff778c003704bd6dfdbca3)
RUN echo 'chipsec==1.13.16 --hash=sha256:63bed5ad4224402397817ea82b94c3a21736386a04ff778c003704bd6dfdbca3' \
      > /tmp/chipsec-requirements.txt && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m pip install --no-cache-dir --no-compile \
      --break-system-packages --require-hashes \
      -r /tmp/chipsec-requirements.txt && \
    chipsec_site="$(PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c \
      'import sysconfig; print(sysconfig.get_path("platlib"))')" && \
    test -d "${chipsec_site}/chipsec" && \
    mkdir -p "${chipsec_site}/chipsec/library/tpm" /var/log/chipsec && \
    ln -sfn /var/log/chipsec "$(dirname "${chipsec_site}")/logs" && \
    printf '%s\n' 'from chipsec.library.tpm import tpm_defines' > "${chipsec_site}/chipsec/library/tpm/__init__.py" && \
    printf '%s\n' 'TPM1 = "1.2"' 'TPM2 = "2.0"' 'FIFO_LEGACY = "fifo_legacy"' 'FIFO = "fifo"' 'CRB = "crb"' > "${chipsec_site}/chipsec/library/tpm/tpm_defines.py" && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m compileall -f -q -j 1 \
      --invalidation-mode=checked-hash \
      "${chipsec_site}/chipsec" && \
    rm -rf /root/.cache /tmp/pip-* /tmp/chipsec-requirements.txt

# ── Antimony Browser (yubi-OS/chromium-provenance antimony-v159.0.8154.112-r1) ──
# Pinned in PINNED.md under "yubi-OS Release Binaries". Verify both SHA-256 and
# SHA-512 before installing, then relocate /opt/antimony (/var/opt/antimony) to
# /usr/lib/opt/antimony so the browser payload resides inside the immutable
# composefs /usr tree and leaves build-time /var clean for `bootc container lint`.
RUN case "$(uname -m)" in \
      aarch64) \
        ant_arch="aarch64"; \
        ant_sha256="d75676d0d96139ef1eecf606cf5f02daff30eb758f6158a58ca6816331426400"; \
        ant_sha512="2c7b48f44988f701f959ca4d642a884a9341696137288d555c3493e82ade2f7e3e93dff41381bacafcb0e858d12e870bf24dc55512e21a99691d496fdf456df1" ;; \
      x86_64) \
        ant_arch="x86_64"; \
        ant_sha256="b3c693babd5ea33299e2545b43b8122553d68528348da090dae8379820a4c79c"; \
        ant_sha512="8091930da628bca7a9812f618f0392e78b4a498c2724a935206d15ae3038af5cee6a8c9dae3a4918c18e733350ba22eb46354fcc9dcefe4ceef1d722d847a1ca" ;; \
      *) echo "unsupported arch: $(uname -m)" >&2; exit 1 ;; \
    esac && \
    ant_url="https://github.com/yubi-OS/chromium-provenance/releases/download/antimony-v159.0.8154.112-r1/antimony-stable-159.0.8154.112-1.${ant_arch}.rpm" && \
    curl -fsSL --retry 3 --retry-delay 2 -o /tmp/antimony.rpm "${ant_url}" && \
    printf '%s  /tmp/antimony.rpm\n' "${ant_sha256}" > /tmp/antimony.sha256 && \
    printf '%s  /tmp/antimony.rpm\n' "${ant_sha512}" > /tmp/antimony.sha512 && \
    sha256sum --check --strict /tmp/antimony.sha256 && \
    sha512sum --check --strict /tmp/antimony.sha512 && \
    rpm -Uvh --nodigest --nosignature /tmp/antimony.rpm && \
    rm -f /tmp/antimony.rpm /tmp/antimony.sha256 /tmp/antimony.sha512 && \
    mkdir -p /usr/lib/opt && \
    if [ -d /var/opt/antimony ]; then \
      mv /var/opt/antimony /usr/lib/opt/antimony; \
    elif [ -d /opt/antimony ] && [ ! -L /opt/antimony ]; then \
      mv /opt/antimony /usr/lib/opt/antimony; \
    fi && \
    ln -sf /usr/lib/opt/antimony/antimony /usr/bin/antimony && \
    ln -sf /usr/lib/opt/antimony/antimony /usr/bin/antimony-stable && \
    test -x /usr/lib/opt/antimony/chrome

# ── GNOME Settings + System Trust panel (yubi-OS/gnome-control-center v51.2.1-yubios.2) ──
# Pinned in PINNED.md under "yubi-OS Release Binaries". Stock Fedora
# gnome-control-center stays in the dnf block above (pulls runtime deps); this
# upgrades main + filesystem subpackage together to 51.2.1-3.yubios.fc45 after
# verifying both SHA-256 and SHA-512. Two single-package transactions: the
# two-package `rpm -Uvh gcc.rpm gcc-fs.rpm` transaction aborted on fc45 with
# "error: open of nter-filesystem failed" (rpm CLI lost the main package's
# file key after the -filesystem element). Step 1 needs --nodeps only because
# the stock main package pins the old -filesystem EVR; step 2 runs the full
# dependency check against the new -filesystem.
# The installed gnome-system-trust-panel.desktop is then re-categorised in
# place (X-GNOME-SystemSettings -> HardwareSettings;X-GNOME-DevicesSettings;)
# so System Trust lists in the main Settings sidebar, not the System subpage,
# v51.2.1-yubios.2 (fork 28f9899455cc) already ships these Categories, so the
# sed is now a no-op kept as a guard; the grep asserts below still hold.
RUN case "$(uname -m)" in \
      aarch64) \
        gcc_arch="aarch64"; \
        gcc_sha256="73fb91b5e3b06069a465a5b53e9d1d7dcb8f3b61e56e8269ac452dde3ca47125"; \
        gcc_sha512="9ee85d083b0b2f9edf3a0ce59af1acb7e1eb377a68940137efd0c9de7a2891785c0b1231d6a048278f82d712faf1b55c84111c93d8cbbb219419ba09ebfed449" ;; \
      x86_64) \
        gcc_arch="x86_64"; \
        gcc_sha256="e4c8a61586155cc106c1643e94e32b2bc0a26885f3d4f1be3bb856f6bd0b77d5"; \
        gcc_sha512="d0a3ca87c93b8dd862e7e73bf36c10172f160ccc382bed2d178078c9becd5fb97b36085164a779f14313a1efe41caf6ee838bee8c4b879c143c952730f45140f" ;; \
      *) echo "unsupported arch: $(uname -m)" >&2; exit 1 ;; \
    esac && \
    gcc_fs_sha256="acc53a61a67ceafd7ff1103ae785700e33aa62c040723f83ac4715f0c05b484e" && \
    gcc_fs_sha512="efa578a30e1c5bf940163ec12349d9bfacec8ecadcee053cafb641e1cf0174b2a46979af4c73101ce19ffc4bfefe9219b828362de5bb4a4b7d44f50e76b9c7d7" && \
    gcc_base="https://github.com/yubi-OS/gnome-control-center/releases/download/v51.2.1-yubios.2" && \
    curl -fsSL --retry 3 --retry-delay 2 -o /tmp/gcc.rpm "${gcc_base}/gnome-control-center-51.2.1-3.yubios.fc45.${gcc_arch}.rpm" && \
    curl -fsSL --retry 3 --retry-delay 2 -o /tmp/gcc-fs.rpm "${gcc_base}/gnome-control-center-filesystem-51.2.1-3.yubios.fc45.noarch.rpm" && \
    printf '%s  /tmp/gcc.rpm\n%s  /tmp/gcc-fs.rpm\n' "${gcc_sha256}" "${gcc_fs_sha256}" > /tmp/gcc.sha256 && \
    printf '%s  /tmp/gcc.rpm\n%s  /tmp/gcc-fs.rpm\n' "${gcc_sha512}" "${gcc_fs_sha512}" > /tmp/gcc.sha512 && \
    sha256sum --check --strict /tmp/gcc.sha256 && \
    sha512sum --check --strict /tmp/gcc.sha512 && \
    rpm -Uvh --nodigest --nosignature --nodeps /tmp/gcc-fs.rpm && \
    rpm -Uvh --nodigest --nosignature /tmp/gcc.rpm && \
    sed -i 's/X-GNOME-SystemSettings;/HardwareSettings;X-GNOME-DevicesSettings;/g' /usr/share/applications/gnome-system-trust-panel.desktop && \
    grep -q 'X-GNOME-DevicesSettings;' /usr/share/applications/gnome-system-trust-panel.desktop && \
    ! grep -q 'X-GNOME-SystemSettings' /usr/share/applications/gnome-system-trust-panel.desktop && \
    rm -f /tmp/gcc.rpm /tmp/gcc-fs.rpm /tmp/gcc.sha256 /tmp/gcc.sha512 && \
    [ "$(rpm -q --qf '%{VERSION}-%{RELEASE} ' gnome-control-center gnome-control-center-filesystem)" = '51.2.1-3.yubios.fc45 51.2.1-3.yubios.fc45 ' ] && \
    test -f /usr/share/applications/gnome-system-trust-panel.desktop && \
    test -f /usr/share/icons/hicolor/scalable/apps/org.gnome.Settings-system-trust-symbolic.svg

# ── yubiOS Default Wallpaper (yubi-OS/assets @ 09f209a48153c6cef4faae9b247146abce4c5441) ──
# Pinned in PINNED.md under "External GitHub Source Refs". Verify both SHA-256 and
# SHA-512 before installing into /usr/share/backgrounds/yubios/yubios-aurora-ridge-4k.jpg.
RUN wp_commit="09f209a48153c6cef4faae9b247146abce4c5441" && \
    wp_sha256="a700d15d5fe5b217a027c7a2b196c13f27f1aace9a675874310020ceb1d4918f" && \
    wp_sha512="330eaf8730cb5f8d37855d1bcf4214893153b6cc8a979d873425b4c9d809ef697d59cf68ea8672d2e03c0098d0911527b4ca86d09e1b199217ac41f021cebfe3" && \
    wp_url="https://raw.githubusercontent.com/yubi-OS/assets/${wp_commit}/wallpapers/yubios-aurora-ridge-4k.jpg" && \
    install -d -m 0755 /usr/share/backgrounds/yubios && \
    curl -fsSL --retry 3 --retry-delay 2 -o /tmp/yubios-aurora-ridge-4k.jpg "${wp_url}" && \
    printf '%s  /tmp/yubios-aurora-ridge-4k.jpg\n' "${wp_sha256}" > /tmp/wp.sha256 && \
    printf '%s  /tmp/yubios-aurora-ridge-4k.jpg\n' "${wp_sha512}" > /tmp/wp.sha512 && \
    sha256sum --check --strict /tmp/wp.sha256 && \
    sha512sum --check --strict /tmp/wp.sha512 && \
    install -m 0644 /tmp/yubios-aurora-ridge-4k.jpg /usr/share/backgrounds/yubios/yubios-aurora-ridge-4k.jpg && \
    rm -f /tmp/yubios-aurora-ridge-4k.jpg /tmp/wp.sha256 /tmp/wp.sha512 && \
    test -s /usr/share/backgrounds/yubios/yubios-aurora-ridge-4k.jpg && \
    logo_sha256="351fc8cbeead6060506938dd5a3cae2c18f96878e6b04fd7d89f5f370e65ad15" && \
    logo_sha512="5697513b6022af7cbeacd85d9eb2eaf404918922d357a68bd6189f0231cf8f035509cf2ec8907403b6e58061d26d5f760fd4787871751205c833fc528cc2141d" && \
    logo_url="https://raw.githubusercontent.com/yubi-OS/assets/${wp_commit}/new_logo/yubios-owner-orbit-2048.png" && \
    curl -fsSL --retry 3 --retry-delay 2 -o /tmp/yubios-owner-orbit-2048.png "${logo_url}" && \
    printf '%s  /tmp/yubios-owner-orbit-2048.png\n' "${logo_sha256}" > /tmp/logo.sha256 && \
    printf '%s  /tmp/yubios-owner-orbit-2048.png\n' "${logo_sha512}" > /tmp/logo.sha512 && \
    sha256sum --check --strict /tmp/logo.sha256 && \
    sha512sum --check --strict /tmp/logo.sha512 && \
    install -d -m 0755 /usr/share/yubiOS/splash /usr/share/plymouth/themes/spinner /usr/share/pixmaps /etc/plymouth && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c 'from PIL import Image; im = Image.open("/tmp/yubios-owner-orbit-2048.png").convert("RGB"); im.resize((512, 512), Image.Resampling.BOX).save("/usr/share/yubiOS/splash/yubios-owner-orbit.bmp", format="BMP"); im.resize((512, 512), Image.Resampling.BOX).save("/usr/share/pixmaps/yubios-logo.png", format="PNG"); im.resize((256, 256), Image.Resampling.BOX).save("/usr/share/plymouth/themes/spinner/header-image.png", format="PNG"); im.resize((128, 128), Image.Resampling.BOX).save("/usr/share/plymouth/themes/spinner/watermark.png", format="PNG"); im.resize((256, 256), Image.Resampling.BOX).save("/usr/share/pixmaps/fedora-logo-small.png", format="PNG"); im.resize((256, 256), Image.Resampling.BOX).save("/usr/share/pixmaps/system-logo-white.png", format="PNG")' && \
    printf '[Daemon]\nTheme=spinner\nShowDelay=0\nDeviceTimeout=8\n' > /etc/plymouth/plymouthd.conf && \
    printf '[Daemon]\nTheme=spinner\nShowDelay=0\nDeviceTimeout=8\n' > /usr/share/plymouth/plymouthd.defaults && \
    rm -f /tmp/yubios-owner-orbit-2048.png /tmp/logo.sha256 /tmp/logo.sha512 && \
    test -s /usr/share/yubiOS/splash/yubios-owner-orbit.bmp && \
    test -s /usr/share/plymouth/themes/spinner/header-image.png && \
    test -s /usr/share/plymouth/themes/spinner/watermark.png

# ── Overlay yubiOS config tree ───────────────────────────────────────────
COPY usr/ /usr/

# rk3588-es8316 UCM override (OMN-194): drops JackControl "Headphones Jack" so a
# mis-reporting hp-det GPIO cannot mark the ES8316 headphone/headset ports unavailable.
RUN test -f /usr/share/alsa/ucm2/Rockchip/rk3588-es8316/HiFi.conf && \
    ! grep -q 'JackControl' /usr/share/alsa/ucm2/Rockchip/rk3588-es8316/HiFi.conf

# ── Compile GNOME GSettings schema override, GDM dconf profile, & PM/audio configs ──
RUN glib-compile-schemas /usr/share/glib-2.0/schemas && \
    install -d -m 0755 /etc/dconf/profile /etc/dconf/db/local.d /etc/dconf/db/gdm.d /etc/systemd/sleep.conf.d /etc/systemd/logind.conf.d && \
    printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user && \
    printf 'user-db:user\nsystem-db:gdm\nsystem-db:local\n' > /etc/dconf/profile/gdm && \
    cp -f /usr/lib/dconf/db/local.d/00-yubios-wallpaper /etc/dconf/db/local.d/00-yubios-wallpaper && \
    cp -f /usr/lib/dconf/db/local.d/00-yubios-wallpaper /etc/dconf/db/gdm.d/00-yubios-wallpaper && \
    cp -f /usr/lib/systemd/sleep.conf.d/yubiOS-no-sleep.conf /etc/systemd/sleep.conf.d/yubiOS-no-sleep.conf && \
    cp -f /usr/lib/systemd/logind.conf.d/yubiOS-no-sleep.conf /etc/systemd/logind.conf.d/yubiOS-no-sleep.conf && \
    dconf update

# ── SSH: allow bcvk CI root key credentials only when present ─────────────
RUN mkdir -p /etc/ssh/sshd_config.d && \
    cp /usr/lib/yubiOS/sshd_config.d/10-yubiOS-bcvk-root-key.conf \
      /etc/ssh/sshd_config.d/10-yubiOS-bcvk-root-key.conf

# ── Permissions for enrollment and first-boot scripts + staged Secure Boot keys ──
RUN chmod +x /usr/lib/yubiOS/*.sh /usr/lib/yubiOS/chipsec/*.sh /usr/lib/yubiOS/uki/*.sh /usr/lib/yubiOS/uki/*.py /usr/lib/kernel/install.d/*.install \
      /usr/lib/dracut/modules.d/99yubios-readahead/*.sh \
      /usr/lib/yubiOS/ima/stage-ima-policy.sh /usr/lib/yubiOS/ima/clear-live-ima-xattr.sh /usr/lib/dracut/modules.d/99yubios-ima/*.sh && \
    mkdir -p /etc/kernel/install.d /etc/ostree /usr/lib/yubiOS/secureboot /boot/EFI/yubiOS/secureboot /boot/EFI/yubiOS/keys && \
    printf '#include <time.h>\ntime_t time(time_t *t){time_t v=1767225600;if(t)*t=v;return v;}\n' > /tmp/faketime_sb.c && \
    gcc -shared -fPIC -O2 /tmp/faketime_sb.c -o /usr/lib/yubiOS/uki/libfaketime_sb.so && \
    rm -f /tmp/faketime_sb.c && \
    printf '[options]\nbroken_system_clock = true\n' > /etc/e2fsck.conf && \
    install -d -m 0755 /usr/lib/systemd/system/systemd-homed.service.d && \
    printf '[Service]\n# 64 MiB home journal (zeroed synchronously in seconds) instead of the 1 GiB default.\n# No assume_storage_prezeroed/lazy_journal_init: LUKS2-on-sparse-file is not pre-zeroed.\n# mke2fs keeps only the last -E and these options follow the -E systemd-homework passes, so restate nodiscard\n# (fvf35/OMN-36: no discard may punch the fully allocated image file during mkfs).\nEnvironment="SYSTEMD_HOME_MKFS_OPTIONS_EXT4=-J size=64 -E lazy_itable_init=1,nodiscard"\n' \
      > /usr/lib/systemd/system/systemd-homed.service.d/yubiOS-homed.conf && \
    rm -f /usr/lib/yubiOS/uki/libfast_homed.so \
          /etc/systemd/system/systemd-homed.service.d/yubiOS-homed.conf \
          /etc/systemd/system/gdm.service.d/yubiOS-homed.conf \
          /usr/lib/systemd/system/gdm.service.d/yubiOS-homed.conf && \
    if [ ! -f /usr/lib/yubiOS/secureboot/PK.auth ]; then \
      LD_PRELOAD=/usr/lib/yubiOS/uki/libfaketime_sb.so SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1700000000}" /usr/lib/yubiOS/uki/stage-ci-sb-keys.sh /; \
    fi && \
    # Signed IMA custom policy (Option 1, no shim). CI prepares the IMA CA/signer/signature and the
    # CA-patched drivers once on the runner (stage-ci-sb-keys.sh -> stage-ima-policy.sh --prepare-only),
    # so this step only installs /etc/ima/ima-policy and signs the pre-patched driver with ci-sb-db.key:
    # deterministic across Build 1 and Build 2. Runs before dracut bakes 99yubios-ima.
    LD_PRELOAD=/usr/lib/yubiOS/uki/libfaketime_sb.so SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1700000000}" /usr/lib/yubiOS/ima/stage-ima-policy.sh / && \
    test -s /usr/lib/yubiOS/ima/yubios-ima.der && \
    test -s /usr/lib/yubiOS/ima/yubios-ima-ca.der && \
    test -s /usr/lib/yubiOS/ima/ima-policy.sig.hex && \
    cmp -s /usr/lib/yubiOS/ima/ima-policy /etc/ima/ima-policy && \
    test -z "$(find /usr/lib/yubiOS/ima /etc/ima -name '*.key' -print -quit)" && \
    cp -f /usr/lib/yubiOS/secureboot/* /boot/EFI/yubiOS/secureboot/ && \
    cp -f /usr/lib/yubiOS/secureboot/* /boot/EFI/yubiOS/keys/ && \
    rm -f /boot/EFI/yubiOS/secureboot/ci-sb-db.key /boot/EFI/yubiOS/keys/ci-sb-db.key && \
    test -s /usr/lib/yubiOS/secureboot/PK.auth && \
    test -s /usr/lib/yubiOS/secureboot/PK_null.auth && \
    test -s /boot/EFI/yubiOS/secureboot/PK.auth && \
    test -s /boot/EFI/yubiOS/secureboot/PK_null.auth && \
    test -s /boot/EFI/yubiOS/keys/PK.auth && \
    test -s /boot/EFI/yubiOS/keys/PK_null.auth && \
    cp -f /usr/lib/ostree/prepare-root.conf /etc/ostree/prepare-root.conf && \
    cp -f /usr/lib/kernel/install.d/05-rpmostree.install /etc/kernel/install.d/05-rpmostree.install && \
    cp -f /usr/lib/kernel/install.d/95-yubios-uki-resign.install /etc/kernel/install.d/95-yubios-uki-resign.install

# ── /usr/bin symlinks for enrollment commands ────────────────────────────
# Wrapper scripts in /usr/lib/yubiOS/ exec the real scripts.
# Symlinks here make commands available as: yubiOS-enroll-sb, -luks, -pam, -ssh
RUN ln -sf /usr/lib/yubiOS/enroll.sh              /usr/bin/yubiOS-enroll       && \
    ln -sf /usr/lib/systemd/systemd-sbsign        /usr/bin/systemd-sbsign      && \
    ln -sf /usr/lib/yubiOS/enroll-sb-wrapper.sh   /usr/bin/yubiOS-enroll-sb   && \
    ln -sf /usr/lib/yubiOS/enroll-luks-wrapper.sh /usr/bin/yubiOS-enroll-luks && \
    ln -sf /usr/lib/yubiOS/enroll-pam-wrapper.sh  /usr/bin/yubiOS-enroll-pam  && \
    ln -sf /usr/lib/yubiOS/enroll-ssh-wrapper.sh  /usr/bin/yubiOS-enroll-ssh  && \
    ln -sf /usr/lib/yubiOS/enroll-homed-wrapper.sh /usr/bin/yubiOS-enroll-homed && \
    ln -sf /usr/lib/yubiOS/uki/uki-sync-and-sign.sh /usr/bin/yubiOS-uki-sync && \
    ln -sf /usr/lib/yubiOS/system-trust-status.sh   /usr/bin/yubiOS-trust-status && \
    ln -sf /usr/lib/yubiOS/rotpk-preflight.sh       /usr/bin/yubiOS-rotpk-preflight && \
    ln -sf /usr/lib/yubiOS/enroll-rpmb.sh           /usr/bin/yubiOS-enroll-rpmb && \
    ln -sf /usr/lib/yubiOS/enroll-backup.sh         /usr/bin/yubiOS-enroll-backup && \
    ln -sf /usr/lib/yubiOS/verify-backup.sh         /usr/bin/yubiOS-verify-backup && \
    ln -sf /usr/lib/yubiOS/verify-sb-lockdown.sh    /usr/bin/yubiOS-verify-sb-lockdown && \
    ln -sf /usr/lib/yubiOS/verify-sb-lockdown.sh    /usr/bin/yubiOS-verify-sb && \
    ln -sf /usr/lib/yubiOS/yubios-upgrade.sh        /usr/bin/yubiOS-upgrade && \
    ln -sf /usr/lib/yubiOS/rollback-counter.sh      /usr/bin/yubiOS-rollback-counter && \
    ln -sf /usr/lib/yubiOS/usr-txn.sh               /usr/bin/yubiOS-usr-txn && \
    ln -sf /usr/lib/yubiOS/boot-health.sh           /usr/bin/yubiOS-boot-health && \
    ln -sf /usr/lib/yubiOS/bootcount-finalize.sh    /usr/bin/yubiOS-bootcount-finalize && \
    if [ ! -e /usr/lib64/libykcs11.so ] && [ -e /usr/lib64/libykcs11.so.2 ]; then \
      ln -sf libykcs11.so.2 /usr/lib64/libykcs11.so; \
    fi

# ── Wire PAM: yubiOS-sudo config → /etc/pam.d/sudo ──────────────────────
# Replaces Fedora's stock sudo PAM with yubiOS policy:
#   auth required pam_u2f.so  (U2F/HSM touch ALWAYS needed, not optional)
# Recovery if locked out: boot with rd.break, remount rw, comment out pam_u2f
# Source: https://github.com/Yubico/pam-u2f
RUN cp /usr/lib/pam.d/yubiOS-sudo /etc/pam.d/sudo && cp /usr/lib/pam.d/yubiOS-sudo /usr/lib/pam.d/sudo

# ── Wire PAM: yubiOS-system-auth → /etc/pam.d/system-auth ────────────────────
# Adds pam_systemd_home.so to the system auth stack so homed users are activated
# on login. Homed FIDO2 handles auth for homed users; pam_u2f handles classic users.
# suspend=1: forgets key material on system suspend.
# Source: https://www.man7.org/linux/man-pages/man8/pam_systemd_home.8.html
RUN rm -f /etc/pam.d/system-auth /etc/pam.d/password-auth && \
    cp /usr/lib/pam.d/yubiOS-system-auth /etc/pam.d/system-auth && \
    cp /usr/lib/pam.d/yubiOS-system-auth /etc/pam.d/password-auth && \
    cp /usr/lib/pam.d/yubiOS-system-auth /usr/lib/pam.d/system-auth && \
    cp /usr/lib/pam.d/yubiOS-system-auth /usr/lib/pam.d/password-auth && \
    if [ -d /etc/authselect ]; then \
      cp /usr/lib/pam.d/yubiOS-system-auth /etc/authselect/system-auth && \
      cp /usr/lib/pam.d/yubiOS-system-auth /etc/authselect/password-auth; \
    fi && \
    ln -sf /dev/null /etc/systemd/system/authselect-apply-changes.service && \
    ln -sf /dev/null /usr/lib/systemd/system/authselect-apply-changes.service

# ── Apply systemd presets ─────────────────────────────────────────────────
# systemctl preset-all inside a container build invokes systemd-machine-id-setup,
# which writes a random /etc/machine-id and /var/lib/systemd/random-seed with
# fresh random content on every build. Those two files break reproducibility
# (run 30197303995: two isolated builds produced different layer[77] digests
# because machine-id and random-seed content differed). bootc generates both
# on first boot anyway, so removing them here is the same pattern as the dnf
# cache cleanup above -- strip nondeterministic build-time state.
# Install + enable first-boot services (ADR-024 + OMN-150).
# yubiOS-chipsec-firstboot.service is the documented precedent (ADR-024). The new
# yubios-uki-install.service follows the same pattern (ConditionFirstBoot=yes,
# ConditionPathExists=...) for OMN-150 Phase 2: it fires install-uki.sh at first boot
# when the signed UKI is present at /usr/lib/yubiOS/uki/yubios.efi. The unit is a
# no-op when the UKI is absent (bootc OCI image built without the yubios-uki
# Bake target), so this lands safely before the UKI-into-image wiring ships.
# The unit ships only in /usr/lib/systemd/system (COPY usr/ above). A copy in the
# persistent /etc would shadow every future /usr update of the unit (fvf46 C1).
COPY usr/lib/systemd/system/yubios-uki-install.service /usr/lib/systemd/system/yubios-uki-install.service

RUN systemctl preset-all && \
    systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service && \
    systemctl preset yubios-uki-install.service && \
    systemctl enable yubiOS-lvm-usr-overlay.service && \
    mkdir -p /usr/lib/systemd/system/local-fs.target.wants /usr/lib/systemd/system/multi-user.target.wants && \
    ln -sf ../yubiOS-lvm-usr-overlay.service /usr/lib/systemd/system/local-fs.target.wants/yubiOS-lvm-usr-overlay.service && \
    ln -sf ../yubiOS-lvm-usr-overlay.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-lvm-usr-overlay.service && \
    ln -sf ../yubiOS-uki-resign.path /usr/lib/systemd/system/multi-user.target.wants/yubiOS-uki-resign.path && \
    ln -sf ../yubiOS-ostree-composefs-sync.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-ostree-composefs-sync.service && \
    systemctl enable auditd.service && \
    ln -sf ../yubiOS-verify-sb-lockdown.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-verify-sb-lockdown.service && \
    ln -sf ../yubiOS-rotpk-preflight.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-rotpk-preflight.service && \
    ln -sf ../yubiOS-boot-health.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-boot-health.service && \
    ln -sf ../yubiOS-bootcount-finalize.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-bootcount-finalize.service && \
    mkdir -p /usr/lib/systemd/system/sysinit.target.wants && \
    ln -sf ../yubiOS-ima-etc-clean.service /usr/lib/systemd/system/sysinit.target.wants/yubiOS-ima-etc-clean.service && \
    mkdir -p /usr/lib/systemd/user/default.target.wants && \
    ln -sf ../yubiOS-ssh-stub-import.service /usr/lib/systemd/user/default.target.wants/yubiOS-ssh-stub-import.service && \
    rm -f /etc/systemd/system/yubios-uki-install.service && \
    ln -sf /dev/null /etc/systemd/system/boot.automount && \
    ln -sf /dev/null /usr/lib/systemd/system/boot.automount && \
    ln -sf /dev/null /etc/systemd/system/geoclue.service && \
    ln -sf /dev/null /usr/lib/systemd/system/geoclue.service && \
    ln -sf /dev/null /etc/systemd/system/bootloader-update.service && \
    ln -sf /dev/null /usr/lib/systemd/system/bootloader-update.service && \
    rm -f /usr/share/dbus-1/system-services/org.freedesktop.GeoClue2.service /usr/lib/systemd/system/multi-user.target.wants/bootloader-update.service /etc/systemd/system/multi-user.target.wants/bootloader-update.service && \
    for u in sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target systemd-suspend.service systemd-hibernate.service systemd-hybrid-sleep.service systemd-suspend-then-hibernate.service; do \
      ln -sf /dev/null "/etc/systemd/system/$u"; \
      ln -sf /dev/null "/usr/lib/systemd/system/$u"; \
    done && \
    systemctl enable gdm.service && \
    systemctl set-default graphical.target && \
    rm -f /etc/machine-id /var/lib/systemd/random-seed

# ── ADR-038 / OMN-46: OS security version and early anti-rollback check ──
# YUBIOS_SVN in /usr/lib/os-release (inside composefs-verified /usr and the UKI
# .osrel section) is the OS security version. LABEL org.yubios.svn on the rootfs
# stage carries the same value so yubiOS-upgrade refuses a downgrade before
# staging it. yubiOS-rollback-check.service runs rollback-counter.sh check early:
# without a PTA it logs YUBIOS_ROLLBACK_CHECK_SKIP; a downgrade fails the unit,
# yubiOS-boot-health.service (Requires= via the .requires link) never blesses the
# trial entry and the boot counter falls back. All TEE ioctls live in
# tee-rollback-pta.py (stdlib python3).
RUN chmod 0755 /usr/lib/yubiOS/tee-rollback-pta.py && \
    { [ -z "$(tail -c1 /usr/lib/os-release)" ] || echo >> /usr/lib/os-release; } && \
    sed -i '/^YUBIOS_SVN=/d' /usr/lib/os-release && \
    printf 'YUBIOS_SVN=1\n' >> /usr/lib/os-release && \
    test "$(grep -c '^YUBIOS_SVN=' /usr/lib/os-release)" -eq 1 && \
    grep -qx 'YUBIOS_SVN=1' /usr/lib/os-release && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 /usr/lib/yubiOS/tee-rollback-pta.py --help > /dev/null && \
    mkdir -p /usr/lib/systemd/system/multi-user.target.wants /usr/lib/systemd/system/yubiOS-boot-health.service.requires /usr/lib/systemd/system/boot-complete.target.requires && \
    ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/multi-user.target.wants/yubiOS-rollback-check.service && \
    ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/yubiOS-boot-health.service.requires/yubiOS-rollback-check.service && \
    ln -sf ../yubiOS-rollback-check.service /usr/lib/systemd/system/boot-complete.target.requires/yubiOS-rollback-check.service && \
    grep -qx 'ExecStart=/usr/lib/yubiOS/rollback-counter.sh check' /usr/lib/systemd/system/yubiOS-rollback-check.service && \
    ! grep -Eq '^(Before|After|Requires|Wants|RequiredBy|WantedBy)=.*(gdm|display-manager)' /usr/lib/systemd/system/yubiOS-rollback-check.service

# ── ADR-039: boot counting, health gate, panic reboot and hardware watchdog ──
# COPY usr/ above lands the scripts, units, the systemd-bless-boot ESP drop-in and
# system.conf.d/yubiOS-watchdog.conf; preset-all plus the static wants links above
# enable both units. Fail the build if any piece is missing or the guard rails broke.
RUN test -x /usr/lib/yubiOS/boot-health.sh && \
    test -x /usr/lib/yubiOS/bootcount-finalize.sh && \
    test -L /usr/bin/yubiOS-boot-health && \
    test -L /usr/bin/yubiOS-bootcount-finalize && \
    test -L /usr/lib/systemd/system/multi-user.target.wants/yubiOS-boot-health.service && \
    test -L /usr/lib/systemd/system/multi-user.target.wants/yubiOS-bootcount-finalize.service && \
    test -x /usr/lib/yubiOS/ima/clear-live-ima-xattr.sh && \
    test -L /usr/lib/systemd/system/sysinit.target.wants/yubiOS-ima-etc-clean.service && \
    grep -qx 'ExecStart=/usr/lib/yubiOS/ima/clear-live-ima-xattr.sh' /usr/lib/systemd/system/yubiOS-ima-etc-clean.service && \
    ! grep -Eq '^(Before|After|Requires|Wants|RequiredBy|WantedBy)=.*(gdm|display-manager)' /usr/lib/systemd/system/yubiOS-ima-etc-clean.service && \
    grep -qx 'Environment=SYSTEMD_ESP_PATH=/run/yubiOS/efi' /usr/lib/systemd/system/systemd-bless-boot.service.d/yubiOS-esp.conf && \
    grep -qx 'RuntimeWatchdogSec=30s' /usr/lib/systemd/system.conf.d/yubiOS-watchdog.conf && \
    grep -Fq '"panic=10",' /usr/lib/bootc/kargs.d/50-yubiOS.toml && \
    ! grep -qx 'blacklist dw_wdt' /usr/lib/modprobe.d/yubiOS-rockchip.conf && \
    ! grep -Eq '^Before=.*(gdm|display-manager)' /usr/lib/systemd/system/yubiOS-boot-health.service && \
    ! test -e /usr/lib/systemd/system/gdm.service.d/yubiOS-boot-health.conf

# ── PAM: initialise u2f_keys file (populated by yubiOS-enroll-pam) ───────
RUN mkdir -p /etc/yubico && touch /etc/yubico/u2f_keys && chmod 600 /etc/yubico/u2f_keys

# ── Serial Console: default to 115200 baud across all boards & DTBs ──────
# hadolint ignore=SC2016
RUN install -d -m 0755 /usr/lib/systemd/system/serial-getty@.service.d && \
    printf "[Service]\nExecStart=\nExecStart=-/sbin/agetty -o '-p -- \\\\\\\\u' --keep-baud 115200,57600,38400,9600 - \$TERM\n" \
      > /usr/lib/systemd/system/serial-getty@.service.d/05-yubiOS-baud.conf && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c 'import glob; [open(p, "wb").write(d.replace(b"serial2:1500000n8\x00", b"serial2:115200n8\x00\x00")) for p in glob.glob("/usr/lib/modules/*/dtb/rockchip/*.dtb") for d in [open(p, "rb").read()] if b"serial2:1500000n8\x00" in d]' && \
    if [ "$(uname -m)" = "aarch64" ]; then \
      set -- /usr/lib/modules/*/ && \
      kver="$(basename "$1")" && \
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 /usr/lib/yubiOS/uki/patch-rockchip-dtb-optee.py \
        "/usr/lib/modules/${kver}/dtb/rockchip/rk3399-rockpro64.dtb" \
        "/usr/lib/modules/${kver}/dtb/rockchip/rk3588-rock-5b.dtb"; \
    fi

# ── Strip group/world write from every shipped unit, PAM, yubiOS, dracut, udev, ──
# ── tmpfiles, repart, bootc and kernel-install path (fvf46/fvf47 C1) ───────────
# The build context can carry 0666/0777 modes (runner umask), and COPY keeps them:
# fvf46 showed world-writable /usr/lib/systemd/system/yubiOS-*.service and
# /etc/systemd/system/yubios-uki-install.service, i.e. any local user could rewrite a
# root unit. Fail the build if anything group/world-writable is left.
# /usr/lib/clock-epoch: systemd's clock floor on boards without an RTC battery; its
# mtime is pinned to SOURCE_DATE_EPOCH by the normalization step below.
RUN for d in /usr/lib/systemd /usr/lib/yubiOS /usr/lib/pam.d /usr/lib/dracut /usr/lib/dracut.conf.d \
      /usr/lib/udev /usr/lib/tmpfiles.d /usr/lib/repart.d /usr/lib/bootc /usr/lib/kernel \
      /usr/lib/systemd/user /etc/systemd /etc/pam.d /etc/kernel /etc/yubico; do \
      if [ -e "$d" ]; then chmod -R go-w "$d"; fi; \
    done && \
    find /usr/lib/systemd/user -xdev -type f -name 'yubiOS-*.conf' -exec chmod 0644 {} + && \
    test -z "$(find /usr/lib/systemd /usr/lib/yubiOS /etc/systemd -xdev ! -type l -perm /022 -print -quit)" && \
    touch -d "@${SOURCE_DATE_EPOCH:-1700000000}" /usr/lib/clock-epoch && \
    test -f /usr/lib/clock-epoch

# ── Regenerate the shipped initramfs so usr/lib/dracut.conf.d/* actually applies ──
# COPY usr/ above lands dracut.conf.d fragments (fido2, composefs, and the
# ADR-031 VFIO omission in 52-yubiOS-no-vfio.conf) AFTER the base image's own
# kernel-install already produced /usr/lib/modules/<kver>/initramfs.img. bcvk
# DirectBoot (tests/vm/test-vgpu-virtio-ci.sh, ephemeral run) boots that file
# verbatim -- without regenerating it here, the shipped initramfs reflects
# dracut config from before any yubiOS customization existed, so
# omit_drivers+=" vfio ..." (ADR-031 rule 1) never took effect and a default
# guest still exposed /dev/vfio. --no-hostonly matches the generic/portable
# image this container ships (never probe the container-build host's own
# hardware); --force overwrites the stale baked-in initramfs.img in place.
# No pipes here on purpose (hadolint DL4006/SC2012, run 30188695768): a glob
# via `set --` picks the first /usr/lib/modules/*/ match without `ls`, and
# lsinitrd's listing is written to a file before grep instead of piped.
RUN set -- /usr/lib/modules/*/ && \
    kver="$(basename "$1")" && \
    if [ "$(uname -m)" != "aarch64" ]; then \
      sed -i 's/optee tpm_ftpm_tee tee_stmm_efi dw_mmc.*"/"/' /usr/lib/dracut.conf.d/53-yubiOS-optee-ftpm.conf; \
      sed -i 's/xhci_plat_hcd ehci_platform ohci_platform dwc3 dwc3_of_simple phy_rockchip_inno_usb2 phy_rockchip_naneng_combphy phy_rockchip_usbdp rockchipdrm dw_hdmi_qp phy_rockchip_samsung_hdptx analogix_dp //' /usr/lib/dracut.conf.d/50-yubiOS-fido2.conf; \
    fi && \
    dracut --no-hostonly --force --add yubios-ima --kver "$kver" "/usr/lib/modules/$kver/initramfs.img" && \
    lsinitrd "/usr/lib/modules/$kver/initramfs.img" > /tmp/yubiOS-initramfs-listing.txt && \
    { ! grep -q "/vfio\.ko" /tmp/yubiOS-initramfs-listing.txt; } && \
    grep -q "pre-pivot/61-load-ima-key\.sh" /tmp/yubiOS-initramfs-listing.txt && \
    grep -q "usr/lib/yubiOS/ima/yubios-ima\.der" /tmp/yubiOS-initramfs-listing.txt && \
    grep -q "usr/lib/yubiOS/ima/ima-policy\.sig\.hex" /tmp/yubiOS-initramfs-listing.txt && \
    grep -q "bin/keyctl" /tmp/yubiOS-initramfs-listing.txt && \
    if [ "$(uname -m)" = "x86_64" ]; then \
      grep -q "pre-mount/10-yubios-readahead\.sh" /tmp/yubiOS-initramfs-listing.txt; \
    else \
      ! grep -q "pre-mount/10-yubios-readahead\.sh" /tmp/yubiOS-initramfs-listing.txt; \
    fi && \
    if [ "$(uname -m)" = "aarch64" ]; then \
      grep -q "optee\.ko" /tmp/yubiOS-initramfs-listing.txt && \
      grep -q "tpm_ftpm_tee\.ko" /tmp/yubiOS-initramfs-listing.txt; \
    fi && \
    grep -q "usr/lib/modules-load.d/yubiOS-optee-ftpm.conf" /tmp/yubiOS-initramfs-listing.txt && \
    rm -f /tmp/yubiOS-initramfs-listing.txt

# Build leftovers: /run and /tmp must be empty in a bootc image (lint nonempty-run-tmp), and the
# regenerable journal catalog cache under /var is not image state (lint var-tmpfiles). Clean them
# here, in the rootfs stage, so the UKI stage and the final stage hash the same tree.
# /run/systemd/resolve/stub-resolv.conf is bind-mounted by the build runtime; it is kept
# (the bootc lint ignores it too). Everything else under /run and /tmp is removed.
RUN PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c 'import os, sqlite3; paths = sorted({os.path.realpath(p) for p in ("/usr/share/rpm/rpmdb.sqlite", "/var/lib/rpm/rpmdb.sqlite") if os.path.isfile(p)}); assert paths; [(c := sqlite3.connect(rp), c.execute("PRAGMA journal_mode=DELETE").fetchall(), c.close()) for rp in paths]; assert all(open(rp, "rb").read(20)[18:20] == b"\x01\x01" for rp in paths)' && \
    rm -f /var/lib/systemd/catalog/database \
          /usr/share/rpm/rpmdb.sqlite-shm /usr/share/rpm/rpmdb.sqlite-wal \
          /var/lib/rpm/rpmdb.sqlite-shm /var/lib/rpm/rpmdb.sqlite-wal && \
    rm -rf /sysroot/ostree /var/cache/fontconfig /var/cache/gdm /var/cache/libX11 /var/lib/dnf /var/lib/rpm-state /var/log/gdm && \
    mkdir -p /sysroot/ostree && \
    ln -sfn sysroot/ostree /ostree && \
    find /var -xdev -mindepth 1 -type f ! -path '/var/log/chipsec*' -delete && \
    find /var -xdev -mindepth 1 -type l -delete && \
    PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -c 'import os, stat; lines = ["# SPDX-License-Identifier: LGPL-2.1-or-later", "d /var/lib/yubiOS 0755 root root - -", "d /var/lib/yubiOS/oci 0755 root root - -", "d /var/opt 0755 root root - -", "L+ /var/opt/antimony - - - - /usr/lib/opt/antimony"];     [lines.append(f"d {r} {stat.S_IMODE(os.lstat(r).st_mode):04o} root root - -") for r, _, _ in os.walk("/var") if r != "/var"];     open("/usr/lib/tmpfiles.d/yubiOS-state.conf", "w").write("\n".join(sorted(set(lines))) + "\n")' && \
    find /tmp -mindepth 1 -delete && \
    find /run -mindepth 1 -maxdepth 1 ! -name systemd -exec rm -rf {} + && \
    find /run/systemd -mindepth 1 -maxdepth 1 ! -name resolve -exec rm -rf {} +

# Remove the identity files as the last rootfs step. The early removal after preset-all
# did not hold: run 39247824761 still shipped etc/machine-id and var/lib/systemd/random-seed
# with per-build random content (isolated OCI layouts differ). The assert fails this step
# if either file reappears.
RUN rm -f /etc/machine-id /var/lib/systemd/random-seed && \
    ! test -e /etc/machine-id && \
    ! test -e /var/lib/systemd/random-seed

# Stage systemd-boot and the EFI directory skeleton in rootfs_prep before mtime
# normalization so the flattened rootfs base layer (layer[0]) already carries
# them and the final stage only needs to overlay the UKI in layer[1] (Path V8).
RUN case "$(uname -m)" in \
      aarch64) efi_arch=aa64; efi_upper=AA64 ;; \
      x86_64)  efi_arch=x64; efi_upper=X64 ;; \
      *) echo "unsupported arch: $(uname -m)" >&2; exit 1 ;; \
    esac && \
    mkdir -p /boot/EFI/Linux /boot/EFI/BOOT /boot/EFI/systemd && \
    if [ -f /usr/lib/yubiOS/secureboot/ci-sb-db.key ] && [ -f /usr/lib/yubiOS/secureboot/db.crt ]; then \
      LD_PRELOAD=/usr/lib/yubiOS/uki/libfaketime_sb.so sbsign \
        --key /usr/lib/yubiOS/secureboot/ci-sb-db.key \
        --cert /usr/lib/yubiOS/secureboot/db.crt \
        --output "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi.signed" \
        "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi" && \
      mv -f "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi.signed" \
        "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi" && \
      sbverify --cert /usr/lib/yubiOS/secureboot/db.crt "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi" && \
      for drv in /usr/lib/systemd/boot/efi/drivers/*.efi; do \
        [ -f "$drv" ] || continue; \
        src="/usr/lib/yubiOS/ima/$(basename "$drv").patched"; [ -f "$src" ] || src="$drv"; \
        LD_PRELOAD=/usr/lib/yubiOS/uki/libfaketime_sb.so sbsign \
          --key /usr/lib/yubiOS/secureboot/ci-sb-db.key \
          --cert /usr/lib/yubiOS/secureboot/db.crt \
          --output "$drv.signed" "$src" && \
        mv -f "$drv.signed" "$drv" && \
        sbverify --cert /usr/lib/yubiOS/secureboot/db.crt "$drv" || exit 1; \
      done; \
    fi && \
    mkdir -p /boot/EFI/systemd/drivers && \
    cp -f /usr/lib/systemd/boot/efi/drivers/*.efi /boot/EFI/systemd/drivers/ && \
    test -s "/boot/EFI/systemd/drivers/yubios-ima-mokvar-${efi_arch}.efi" && \
    cp "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi" "/boot/EFI/systemd/systemd-boot${efi_arch}.efi" && \
    cp "/usr/lib/systemd/boot/efi/systemd-boot${efi_arch}.efi" "/boot/EFI/BOOT/BOOT${efi_upper}.EFI" && \
    ! test -e /etc/machine-id && \
    ! test -e /var/lib/systemd/random-seed

# ── Secure Boot build key hand-off (Recon 2 F1) ────────────────────────────
# ci-sb-db.key signed systemd-boot and the EFI drivers above and still has to sign the UKI
# below, but it must never ship in :latest, :dev or :assured. The `sbkeys` stage carries the
# staged Secure Boot material out of rootfs_prep as a build-only context: the UKI stages
# bind-mount it, Containerfile.dev / Containerfile.assured receive it through the
# yubios-sbkeys named context (yubiOS-bake.hcl _yubios-sbkeys), and no exported image
# contains it.
FROM scratch AS sbkeys
COPY --from=rootfs_prep /usr/lib/yubiOS/secureboot/ /

FROM rootfs_prep AS rootfs_sealed
ARG SOURCE_DATE_EPOCH
# Purge every private key after build-time EFI signing and before the mtime clamp and the
# rootfs flatten; fail the build if one survives.
RUN rm -f /usr/lib/yubiOS/secureboot/*.key /boot/EFI/yubiOS/secureboot/*.key /boot/EFI/yubiOS/keys/*.key && \
    test -z "$(find /usr/lib/yubiOS/secureboot -name '*.key' -print -quit)" && \
    test -z "$(find /boot/EFI/yubiOS -name '*.key' -print -quit)" && \
    test -s /usr/lib/yubiOS/secureboot/db.crt && \
    test -s /usr/lib/yubiOS/secureboot/PK.auth

# Reproducibility: run Fedora add-determinism (add-det, keszybz/add-determinism) if present to
# clamp residual .pyc/.gz/.zip/.ar metadata before normalizing all file mtimes to SOURCE_DATE_EPOCH.
RUN if command -v add-det >/dev/null 2>&1; then \
      SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH}" add-det /usr/lib /usr/share || true; \
    fi && \
    find / -xdev -mindepth 1 \( -path /proc -o -path /sys -o -path /dev -o -path /etc/hosts -o -path /etc/resolv.conf -o -path /etc/hostname -o -path /run/systemd/resolve \) -prune -o -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + && \
    touch -h -d "@${SOURCE_DATE_EPOCH}" /

# Flatten fedora-bootc's 65 rpm-ostree splitstream layers into a canonical base
# rootfs layer (layer[0]) before ukify so overlayfs (/target) and composefs-rs's
# OCI tar-stream merger agree on all directory mtimes and hardlinks
# (containers/composefs-rs#132, verified by ci_test_uki-composefs-matrix.yml Path V8).
FROM scratch AS rootfs
# hadolint ignore=DL3067
COPY --from=rootfs_sealed / /
LABEL containers.bootc="1" ostree.bootable="true"
# ADR-038: must equal YUBIOS_SVN in /usr/lib/os-release (yubiOS-upgrade SVN gate).
LABEL org.yubios.svn="1"
CMD ["/sbin/init"]

# ── Sealed UKI boot path (bootc UKI install, ADR-032) ───────────────────────
# efitools, pkcs11-provider, sbsigntools: owner signing tools for enroll-sb.sh
# (PIV slot 9a db key, signing only). systemd-boot-unsigned: loader and linux
# stub. systemd-ukify: the backend for `bootc container ukify`.
# bootc install picks a UKI under /boot/EFI/Linux over the raw kernel
# (crates/lib/src/kernel.rs find_kernel), so the board gets a UKI entry instead
# of a BLS kernel entry. bootc container ukify refuses the active root
# ("Cannot operate on active root filesystem"), so the UKI is built from a
# read-only bind mount of the rootfs stage, as in bootc's sealed-image recipe.
# The db signing key comes from the build-only `sbkeys` stage (never from the rootfs).
# Pin /out and /out/${kver}.efi mtimes to SOURCE_DATE_EPOCH so the COPY-only
# top layer (layer[1]) is deterministic without a final FROM scratch squash.
FROM rootfs AS uki
ARG SOURCE_DATE_EPOCH
RUN --mount=type=bind,from=rootfs,target=/target --mount=type=bind,from=sbkeys,target=/run/yubiOS-sbkeys \
    set -- /target/usr/lib/modules/*/ && \
    kver="$(basename "$1")" && \
    mkdir -p /out && \
    test -z "$(find /target/usr/lib/yubiOS/secureboot /target/boot/EFI/yubiOS -name '*.key' -print -quit)" && \
    set -- --splash /target/usr/share/yubiOS/splash/yubios-owner-orbit.bmp --output "/out/${kver}.efi" && \
    if [ "$(uname -m)" = "aarch64" ]; then \
      rk3399_dtb="/target/usr/lib/modules/${kver}/dtb/rockchip/rk3399-rockpro64.dtb" && \
      rk3588_dtb="/target/usr/lib/modules/${kver}/dtb/rockchip/rk3588-rock-5b.dtb" && \
      test -s "$rk3399_dtb" && \
      test -s "$rk3588_dtb" && \
      set -- --devicetree-auto="$rk3399_dtb" --devicetree-auto="$rk3588_dtb" "$@"; \
    fi && \
    bootc container ukify --rootfs /target -- "$@" && \
    if [ -f /run/yubiOS-sbkeys/ci-sb-db.key ] && [ -f /run/yubiOS-sbkeys/db.crt ]; then \
      LD_PRELOAD=/target/usr/lib/yubiOS/uki/libfaketime_sb.so sbsign \
        --key /run/yubiOS-sbkeys/ci-sb-db.key \
        --cert /run/yubiOS-sbkeys/db.crt \
        --output "/out/${kver}.efi.signed" "/out/${kver}.efi" && \
      mv -f "/out/${kver}.efi.signed" "/out/${kver}.efi" && \
      sbverify --cert /target/usr/lib/yubiOS/secureboot/db.crt "/out/${kver}.efi"; \
    fi && \
    touch -h -d "@${SOURCE_DATE_EPOCH}" /out "/out/${kver}.efi"

# Reproducibility diagnostic: print the composefs digest bootc embeds in the UKI and the UKI's sha256.
RUN --mount=type=bind,from=rootfs,target=/target echo "UKIDIAG composefs=$(bootc container compute-composefs-digest /target)" ; echo "UKIDIAG uki_sha256=$(sha256sum /out/*.efi)" ; true

# 2-layer shipped image (Path V8): layer[0] is the flattened rootfs base,
# layer[1] is the sealed UKI under /boot/EFI/Linux/.
FROM rootfs
COPY --from=uki /out/ /boot/EFI/Linux/
