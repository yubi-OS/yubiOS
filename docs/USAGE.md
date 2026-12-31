# Using yubiOS after enrollment

Once you have [verified the first owner-key boot](INSTALL.md#5-first-boot-and-enrollment),
open a terminal on the enrolled machine. Run the examples as your normal user.
Only the commands marked with `sudo` need administrator access.

**Keep personal apps in your home directory when possible.** The extra space
for system-wide packages is small. A `bootc` rollback changes the OS deployment
and leaves your home directory, application data and local `/usr` changes in place.

[Install apps](#install-apps) · [Customize /usr](#customize-usr) · [Day-2 bootc upgrades](#day-2-bootc-upgrades)

## Install apps

| I want to… | Use | How to update it |
| --- | --- | --- |
| Run a desktop app for my account | [Flatpak](#desktop-apps-with-flatpak) if available | Update the user Flatpak |
| Run a downloaded program | [Standalone executable or AppImage](#standalone-programs-and-appimages) | Replace the file after verifying the new download |
| Use a Python tool or a separate Linux environment | [Virtual environment or rootless container](#developer-tools) | Rebuild the environment or pull a new container image |
| Add a command or library for everyone on one machine | [RPM through the owner transaction](#install-a-host-package) | Update that package through the same helper |
| Add signed RPMs to a new sealed deployment on this machine | [Owner-signed RPM layer](#stage-an-owner-signed-rpm-layer) | Roll back or switch to a newer base and build a fresh layer |
| Ship software with every installation | [Build it into the image](#software-for-every-installation) | Deploy a new OS image |

Check the CPU architecture, home directory space and available tools first.
The examples below are alternatives. If an optional runtime is unavailable,
choose another method or ask the owner to add it to the image.

```sh
uname -m
df -h "$HOME"
for tool in flatpak python3 podman toolbox dnf yubiOS-usr-txn yubiOS-upgrade; do
    command -v "$tool" || echo "$tool unavailable"
done
```

### Desktop apps with Flatpak

If [Flatpak](https://docs.flatpak.org/en/latest/using-flatpak.html) is available,
use `--user` to keep the app and runtime in your account. Inspect existing
sources first. If you trust Flathub and it is missing, add it for your user.

```sh
flatpak remotes --user --show-details
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
```

For example, install GNOME Calculator. Review the requested permissions before
accepting the install. You can launch the app from GNOME or the terminal.

```sh
flatpak install --user flathub org.gnome.Calculator
flatpak info --user --show-permissions org.gnome.Calculator
flatpak run org.gnome.Calculator
```

To update it, run `flatpak update --user org.gnome.Calculator`. To remove it,
run `flatpak uninstall --user org.gnome.Calculator`. User data can remain in
`~/.var/app/org.gnome.Calculator`.

If Flatpak is missing, the owner can follow the [host package procedure](#install-a-host-package)
with `sudo yubiOS-usr-txn dnf install flatpak`. Review the space required
before confirming. For multiple machines, consider adding it to the image.

### Standalone programs and AppImages

Choose the publisher's build for `x86_64` (AMD64) or `aarch64` (ARM64).
Verify the publisher's signature or trusted checksum first. These programs run
with your account's permissions. Use a new filename so you don't overwrite an
existing tool. From the download directory, substitute your actual filename.

```sh
install -Dm755 ./my-tool "$HOME/.local/bin/my-tool"
"$HOME/.local/bin/my-tool" --help
```

For an [AppImage](https://docs.appimage.org/user-guide/run-appimages.html),
keep the executable in your home directory and run it directly.

```sh
install -Dm755 ./Example.AppImage "$HOME/Applications/Example.AppImage"
"$HOME/Applications/Example.AppImage"
```

Some AppImages require FUSE or additional host libraries. If the runtime is
missing or your home mount disallows execution, choose another package format.
Avoid running a downloaded app with `sudo`. To uninstall, remove the file you
installed and review any settings or data the program created.

### Developer tools

For a Python CLI, use a separate [virtual environment](https://docs.python.org/3/library/venv.html).
This example installs the Black formatter without modifying system Python.

```sh
python3 -m venv "$HOME/.local/share/venvs/black"
"$HOME/.local/share/venvs/black/bin/python" -m pip install black
"$HOME/.local/share/venvs/black/bin/black" --version
```

To update it, repeat the install command with `--upgrade` before `black`.
After a system Python version change, recreate the environment if needed.
Remove just that environment directory when you no longer need the tool.

For a disposable shell, first check that [Podman](https://docs.podman.io/en/latest/markdown/podman-run.1.html)
works as your user. If `podman info` fails, check rootless user mappings and
storage before continuing. The following example uses a Fedora container.

```sh
podman info
podman run --rm -it registry.fedoraproject.org/fedora:45 bash
```

Install build dependencies inside the shell. Exiting removes the container
and its changes. The downloaded image stays cached. Use `podman pull` with
the same image reference to refresh it. This example shares no host project
directory. Only mount directories the workload needs.

For a persistent development environment, if [Toolbx](https://containertoolbx.org/)
is installed and configured, run `toolbox create` once and `toolbox enter`
to return to it. Install packages inside that shell. Toolbx shares your home
directory and host services, so use it only with trusted tools.

### Software for every installation

The [Containerfile](../Containerfile) installs the base packages and bundles
Antimony Browser. For a maintained system dependency, add it to your image
build, [build and test the image](../README.md#build-from-source-with-bake),
then deploy the trusted image through the [owner upgrade process](#day-2-bootc-upgrades).

For service authors, [system extensions](../tests/vm/test-sysext-overlay.sh)
can add a version-matched layer over `/usr`, and [portable services](../tests/vm/test-portable-service.sh)
can package a daemon with its own filesystem. Inspect available integrations
with `systemd-sysext status` or `portablectl list` if installed. Test new images
in a disposable VM first, especially before stacking another mount over `/usr`.
These are experimental integration options.

### RPMs on a sealed system

**You can add RPMs above the immutable root.** Choose whether the package
should stay on this machine or ship as part of a new verified OS.

| Goal | Use | What changes |
| --- | --- | --- |
| Inspect the RPM and OSTree state | `rpm -q tree`, `rpm-ostree status` | No package or boot changes |
| Add a local tool | [`sudo yubiOS-usr-txn dnf install tree`](#install-a-host-package) | The writable upper layer and its inventory change. The sealed root digest stays the same. OS rollback leaves the addition in place. |
| Seal local RPMs into a trial deployment | [`sudo yubiOS-upgrade layer ./package.rpm`](#stage-an-owner-signed-rpm-layer) | The owner signs the new UKI and local OCI manifest. OS rollback removes the layer from the booted system. |
| Include a package in the verified root | [Build a new image](#software-for-every-installation), then [deploy it with the owner key](#day-2-bootc-upgrades) | The new UKI carries the new composefs digest. Booting the previous image restores its base packages. |

#### Where rpm-ostree fits

The main images ship both `rpm-ostree` and `bootc`. On a conventional
[rpm-ostree deployment](https://coreos.github.io/rpm-ostree/architecture-core/),
`rpm-ostree install` composes a new deployment from the base commit and
requested packages. **Running it directly on a sealed yubiOS host does
not rebuild the UKI or obtain the owner's signatures.** Do not wrap it in
`yubiOS-usr-txn`. Its system daemon runs outside the helper's private mount
namespace. The `layer` command below runs `rpm-ostree install` in container
mode on a copy of the system image with a temporary OSTree repository.

You can inspect what the two tools see without changing packages.

```sh
rpm-ostree status
sudo ostree --repo=/sysroot/ostree/repo ls -R yubios/latest /usr
sudo bootc status --json
```

The [boot sync script](../usr/lib/yubiOS/ostree-composefs-sync.sh) registers
the sealed system with libostree. On a fresh installation it creates
`yubios/latest` with two copies of `os-release` and copies the RPM database
separately into the deployment directory. That commit lacks the full OS
tree needed for layering. The service also sets `sysroot.bootloader=none`.
Seeing a deployment in `rpm-ostree status` tells you the registration worked.

[OSTree supports signed composefs deployments](https://ostreedev.github.io/ostree/composefs/).
It can record the digest in `ostree.composefs.v0`, sign the commit and
verify it in the initramfs with `enabled=signed`. The main images use
`enabled=yes` for OSTree. Their [sealed bootc path](https://bootc.dev/bootc/bootc-composefs.7.html)
authenticates the root through the signed UKI. These are separate checks.

A local package transaction does not reseal the root or sign an OCI image.
Kernel installation hooks can sign a UKI for an existing root. The
[background service](../usr/lib/systemd/system/yubiOS-uki-resign.service)
only reports pending signatures. Neither creates a new sealed OS from a
package transaction. The local UKI copies in `/var/lib/yubiOS/oci` do not
contain a rebuilt OS.

#### Stage an owner-signed RPM layer

**Experimental on x86_64 and aarch64.** Use a recoverable test machine
running a registry image whose `yubiOS-upgrade --help` lists `layer` and
`verify-layer`. Start with a healthy, blessed owner boot. Follow the
[preflight checks](#1-check-the-current-boot-and-target), record the upstream
reference and current root digest, and resolve any pending upgrade or
rollback first. Check free space for the rootful Podman store, build files,
another deployment and the new UKI.

```sh
sudo df -h /var/tmp /var/lib/containers /sysroot /run/yubiOS/efi
sudo bootc status --json
sudo yubiOS-upgrade verify-binding booted
```

Supply all additions, including any missing dependencies, as regular local
RPM files for this architecture or `noarch`. Use packages from trusted
sources. Their scriptlets run as root inside the build container. Each file
must verify against keys already trusted by the base image. The builder
disables remote RPM repositories and rejects package replacements and
changes to protected boot files. Fetching the exact booted OCI manifest
may still need registry access.

Insert the primary or enrolled backup key. Replace the example filenames
with your files. Review the package list before authorizing PIV slot
`9a` PIN and touch requests.

```sh
sudo yubiOS-upgrade layer ./tool.rpm ./dependency.rpm
sudo yubiOS-upgrade verify-binding staged
sudo yubiOS-upgrade verify-binding booted
sudo yubiOS-upgrade status
```

The [builder](../usr/lib/yubiOS/uki/rpm-layer.sh) checks the base against
the running composefs digest, freezes the layer, rebuilds the UKI and
rechecks both embedded digests after packaging. The [deployment helper](../usr/lib/yubiOS/uki/rpm-deploy.sh)
uses the owner key on the host for Secure Boot signing and a separate
detached signature over the local OCI manifest. It never publishes the image.
It imports the candidate with `bootc switch --download-only`, checks the
manifest, measured root, package inventory, signed UKI and fallback,
syncs the owner-signed IMA driver, and arms a counted trial before calling
`bootc switch --from-downloaded`.

**Stay on the current boot unless the command succeeds and prints
`RPM_LAYER_STAGED`.** Match its digest, rollback root and boot counter with
the checks above. Require `ima_driver_sync=verified`. A failed attempt can
leave a locked download. Inspect `sudo bootc status --json`. Never unlock
it manually or use `resign` to bypass a failed check.

When all checks pass, run `sudo systemctl reboot`. After login run the
following checks and review the [boot health and IMA logs](#3-reboot-and-verify).

```sh
sudo yubiOS-upgrade --verify
sudo yubiOS-upgrade verify-layer
sudo yubiOS-upgrade status
cat /usr/lib/yubiOS/layered-rpms
```

Expect `RPM_LAYER_BOOT_OK`, `UPGRADE_BOOT_OK` for the staged root and
`bootcount=blessed`. Verification reads the package database from the
measured deployment. Local mounts can still shadow files at runtime.
`RPM_LAYER_PENDING` means the staging boot is still running. A failed
trial stays unblessed. With a fallback available, repeated failed trials
can return to the previous deployment and report `UPGRADE_BOOT_ROLLED_BACK`.

To undo a booted layer, [check the rollback entry](#return-to-the-previous-image-if-needed),
run `sudo yubiOS-upgrade --rollback` once, then reboot after
`ROLLBACK_STAGED` and run `sudo yubiOS-upgrade --verify`. Require
`UPGRADE_BOOT_OK` for the previous root.

**Plan the next update.** This operation switches tracking to a local
`containers-storage` image. Keep its Podman tag and the signed evidence in
`/var/lib/yubiOS/layers/<composefs-digest>/`. The `upstream` file records
the original reference. This version accepts one set of additions per
registry base. To change the set, roll back first. To move to a newer
registry image, use the same explicit `--image` with `check` and
`--apply` as described below. That replaces the layer. After verifying
the new base, submit the desired RPMs again.

## Customize /usr

For one account, use `~/.config` or `~/.local/share`. For system settings,
prefer the application's configuration under `/etc` or a systemd drop-in
created with `sudo systemctl edit UNIT`. Use the extra `/usr` space when an
application needs files in the system tree.

### Check the mounts

[Enrollment](../usr/lib/yubiOS/enroll-luks.sh) creates two ext4 logical volumes
inside the encrypted data partition. Each gets 1% of the LVM volume group.
The [mount service](../usr/lib/yubiOS/ab-etc-merge.sh) combines them with
the OS image using OverlayFS. Files at the same path take precedence in
this order, from highest to lowest.

| Layer | Backing path | Purpose |
| --- | --- | --- |
| `usr_a` | `/run/yubiOS/ab/usr-a/upper` | Persistent local additions, replacements and deletion markers |
| `usr_b` | `/run/yubiOS/ab/usr-b/lower` | Additional lower layer, read through the merged mount |
| OS image | Original `/usr` from composefs | Verified files supplied by the booted deployment |

The two volumes mount at `/run/yubiOS/ab/usr-a` and `/run/yubiOS/ab/usr-b`.
Their contents persist across boots. A and B keep their roles when you upgrade
or roll back the OS. Only the space on A is available for normal additions.

New enrollments use a separate volume for `/var/home`. The `yubios-var` volume
backs `/var/lib/containers` and `/var/lib/yubiOS/oci` when mounted. Older
installations may keep those paths on the system partition. Check the actual
mount with `findmnt -T /var/lib/containers` before storing large images.

```sh
systemctl is-active yubiOS-lvm-usr-overlay.service
findmnt -M /usr -o TARGET,FSTYPE,VFS-OPTIONS,FS-OPTIONS
sudo lvm lvs lvm
sudo df -h /run/yubiOS/ab/usr-a /run/yubiOS/ab/usr-b
```

Expect an active service and an `overlay` mount with `ro` in **VFS-OPTIONS**.
The underlying filesystem can still show `rw` in **FS-OPTIONS**. If the
overlay is missing or unexpectedly writable, inspect
`sudo journalctl -b -u yubiOS-lvm-usr-overlay.service` before changing anything.
Leave the backing directories and OverlayFS work directory alone. Always
address files through the merged `/usr` path. Some paths, such as `/usr/local`,
may resolve elsewhere. Check with `readlink -f /usr/local` before choosing a
destination.

### Install a host package

The [owner transaction helper](../usr/lib/yubiOS/usr-txn.sh) makes `/usr`
writable for one command and its children in a private mount namespace.
The host mount stays read-only. The command runs as root and can affect
other paths. Its arguments are logged, so keep secrets out of them.

For example, check whether `tree` is already installed and whether a trusted
repository offers it.

```sh
rpm -q tree
dnf info tree
```

If `tree` is absent, install it and check the version. Review the size and
dependencies DNF proposes before confirming.

```sh
sudo yubiOS-usr-txn dnf install tree
tree --version
```

For a local RPM, use `rpmkeys --checksig --verbose ./example.rpm` and require
a valid signature from a publisher you trust. Check its architecture before using
`sudo yubiOS-usr-txn dnf install ./example.rpm`. RPM scriptlets run as root.

- To update an added package, use `sudo yubiOS-usr-txn dnf upgrade tree`.
- To undo your addition, use `sudo yubiOS-usr-txn dnf remove tree`. Review
  what else DNF proposes to remove before accepting.

Keep changes small. A full DNF upgrade can fill the upper layer and leave
local libraries shadowing future security fixes. Use [bootc](#day-2-bootc-upgrades)
for the OS, kernel and bundled apps.

### Add a shared file and undo it

For example, make a wallpaper available to all users. Start with a local
`wallpaper.jpg` and a destination name that no package or user already owns.
After installation, users can select it as a background in GNOME Settings.

```sh
dest=/usr/share/backgrounds/local-office-wallpaper.jpg
if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "Choose a different name. $dest already exists."
else
    sudo yubiOS-usr-txn install -Dm644 ./wallpaper.jpg "$dest"
fi
```

Check the file and the upper-layer inventory. The manifest uses paths
relative to `/usr`.

```sh
cmp ./wallpaper.jpg /usr/share/backgrounds/local-office-wallpaper.jpg
sudo grep -F 'share/backgrounds/local-office-wallpaper.jpg' /run/yubiOS/usr-upper.manifest
sudo sha256sum /run/yubiOS/usr-upper.manifest
sudo cat /run/yubiOS/usr-upper.sha256
```

The two hashes should match. To remove **only the new file you added**, run
`sudo yubiOS-usr-txn rm -- /usr/share/backgrounds/local-office-wallpaper.jpg`.
Deleting an image file through [OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html)
can leave a deletion marker (whiteout) that hides the file even after an
upgrade. Use distinct names for additions and keep backups of overrides.

The helper attempts to refresh the manifest even when a command fails.
**A failed command can leave changes behind.** Check
`sudo journalctl -b -t yubiOS-usr-txn` and inspect the affected files.
`sudo yubiOS-usr-txn --refresh-manifest` rebuilds the inventory only.
Attestation reports the digest and entry count. A matching digest checks the manifest
file only. It cannot establish that the installed files are safe.

## Day-2 bootc upgrades

Use [`yubiOS-upgrade`](../usr/lib/yubiOS/yubios-upgrade.sh) on the enrolled
machine. It calls `bootc` and handles owner signing of Unified Kernel Images
(UKIs) and the target's Integrity Measurement Architecture (IMA) EFI driver.
A plain `bootc upgrade` can leave a CI-signed UKI that your firmware will reject.

These steps require an installed `yubiOS-upgrade` that lists `verify-binding`
in `yubiOS-upgrade --help`. Earlier images lack this check. Use a trusted
build containing the updated tools for this procedure.

For a [local sealed layer](#stage-an-owner-signed-rpm-layer), the device
builds and signs the candidate. For a published image, the build and the
device each have a job.

1. Add the RPM in `rootfs_prep` in the [production](../Containerfile) or
   [development](../Containerfile.dev) build. Rebuild the target architecture
   through the full [image build](../README.md#build-from-source-with-bake).
   The build runs [`bootc container ukify`](https://bootc.dev/bootc/building/bootc-sealed-images.7.html)
   against the finished tree and embeds its composefs digest in the UKI's
   `.cmdline` section. Finish signing and publishing the image through your
   trusted build process. Adding an RPM after this step invalidates the pairing.
2. On the machine, verify the source and select the trusted OCI image.
   The owner key signs the supplied UKI, including its embedded digest.
   It does not sign the registry manifest or rewrite the digest. Re-signing
   an old UKI cannot bind it to a new root.

### 1. Check the current boot and target

Back up important data, have the recovery key available offline and connect
reliable power. Insert your primary security key or a backup enrolled in the
Secure Boot `db`. Be ready for a PIV slot `9a` PIN prompt and touch.

```sh
sudo journalctl -b -u yubiOS-verify-sb-lockdown.service --no-pager
sudo bootc status --json
sudo yubiOS-upgrade status
sudo yubiOS-upgrade verify-binding booted
sudo df -h /sysroot /run/yubiOS/efi
sudo yubiOS-upgrade check
```

Check `spec.image.image` in the JSON for the tracked reference. Confirm
`SB_LOCKDOWN_OK` for this boot, an owner-signed booted entry and
enough space on the system and EFI partitions. Record the current `booted=`
digest. Resolve any existing staged deployment first. Check the registry
output for errors even if the command exits successfully. `update=unknown`
means the comparison was inconclusive.

- **Local RPM layer.** Choose a trusted new registry image explicitly with
  `--image` or roll back to the previous base. The RPMs are not replayed.
- **Tagged registry image.** The wrapper keeps the configured tag, including `:dev` on the
  [development flash](../README.md#flash-from-the-oci-image).
- **Digest-pinned image.** By default, applying the update switches
  the same repository to `:dev` on a dev image or when
  `/etc/yubiOS/dev-mode` exists, otherwise to `:latest`.
- **Explicit target.** Pass the same option to both
  `check` and `--apply`. Use `--channel latest` or `--channel dev` to select
  a channel. To stay pinned, use `--image` with the full trusted
  `registry/repository@sha256:…` reference on both commands. Repeat the
  option on future upgrades to keep the pin.

### 2. Stage and sign

Once you have confirmed the target, stage the update. This example uses the
default selection above. Keep the terminal open for PIN and touch prompts.

```sh
sudo yubiOS-upgrade --apply
```

If you see `UPGRADE_NONE`, there is no staged update to boot. Otherwise save
the `UPGRADE_STAGED` line and check the actual EFI files before rebooting.

```sh
sudo yubiOS-upgrade verify-binding staged
sudo yubiOS-upgrade verify-binding booted
sudo yubiOS-upgrade status
```

Expect `UKI_BINDING_OK` for both deployments. The [binding check](../usr/lib/yubiOS/uki/composefs-binding.py)
compares `status.<deployment>.composefs.verity` from bootc with the EFI
entry's UKI command line and the kernel's fs-verity measurement of
`/sysroot/composefs/images/<digest>`. The wrapper checks the owner signature
and, for the running system, `/proc/cmdline`. The next boot menu must also
retain an entry for the running root as a fallback.

Main UKIs carry a primary
`composefs.digest=v1-sha512-12:…` and a different `composefs=…` for older
clients. A match only on that second value fails this check.

If you see `UKI_BINDING_FAIL`, **stay on the current boot**. A deployment
may already be staged. Inspect `sudo bootc status --json` and the EFI entries.
Restore the matching image and UKI from a trusted build before retrying.
Do not copy the running UKI to the new filename or use `resign` to fix
a digest mismatch.

**Reboot only after `--apply` succeeds, both bindings verify and all four checks pass.**

| Check | Expected result |
| --- | --- |
| New deployment | `digest=` matches the new `staged=` in status. The signer is `piv-slot-9a:db` or `piv-slot-9a:db-backup`. |
| Rollback deployment | The `rollback=` value on the staging line matches the previously recorded booted digest. `rollback_signer=` is `db` or `db-backup`. |
| Driver | `ima_driver_sync=verified`. A zero exit status is possible with `unavailable`. |
| Trial boot | The staged entry has a counter, normally `tries=3`, an entry ending in `+3.conf` and `staged_bootcount=+3` in status. |

Stay on the current boot if anything is missing, failed or unknown. For
`UPGRADE_NOT_SAFE` or `UKI_RESIGN_PENDING`, use `sudo yubiOS-upgrade resign`
with the enrolled key and repeat the checks above. Require
`ima_driver_sync=verified` on the new receipt. For missing driver evidence, inspect the
`IMA_DRIVER_SYNC` messages and resolve the cause before rebooting.
`UPGRADE_REFUSED_SVN` or `ROLLBACK_REFUSED_SVN` means a hardware security
version floor rejected the target. Choose a permitted deployment.

### 3. Reboot and verify

After the checks pass, reboot and unlock the machine as usual.

```sh
sudo systemctl reboot
```

After signing back in, check the deployment, boot health and current policy.

```sh
sudo yubiOS-upgrade --verify
sudo yubiOS-upgrade verify-binding booted
sudo yubiOS-upgrade status
sudo journalctl -b -u yubiOS-boot-health.service -u yubiOS-verify-sb-lockdown.service --no-pager
sudo journalctl -b -u yubiOS-ima-etc-clean.service --no-pager
sudo journalctl -k -b --grep='yubios-ima:' --no-pager
```

Look for `UPGRADE_BOOT_OK` with the saved staged **composefs** digest.
The OCI registry digest identifies a different object. Confirm
`BOOT_HEALTH_OK`, `bootcount=blessed` and `SB_LOCKDOWN_OK`.

Look for `loaded yubios-ima signer into .ima` and `IMA_ETC_CLEAN` with
`policy_loaded=yes`. The [policy check](../usr/lib/yubiOS/ima/clear-live-ima-xattr.sh)
looks for every rule from the [image policy](../usr/lib/yubiOS/ima/ima-policy)
in `/sys/kernel/security/ima/policy`. A value of `tcb` means rules are missing.
An absent result or `unknown` leaves the policy unverified. Investigate before
returning the machine to service. Test your apps and check whether any local
files still override newer versions from the image.

- `UPGRADE_BOOT_ROLLED_BACK` means the previous deployment booted or
  the trial entry ran out of attempts.
  `auto_fallback=yes` indicates an exhausted trial entry. Save the logs
  before retrying.
- `UPGRADE_BOOT_UNKNOWN` or `UPGRADE_VERIFY ... state=none` leaves the result
  unconfirmed. Compare `sudo bootc status`, the recorded digests and the boot logs.

### Return to the previous image if needed

Use this only when you deliberately want to revert the OS. Confirm that
`sudo yubiOS-upgrade status` lists a known, bootable `rollback=` deployment.
Run `sudo yubiOS-upgrade verify-binding rollback` and require
`UKI_BINDING_OK` for the expected digest. Have the owner key ready.

```sh
sudo yubiOS-upgrade --rollback
```

Require a successful `ROLLBACK_STAGED` with the expected `target=`,
`signer=db` or `signer=db-backup`, and `ima_driver_sync=verified`. Check
the entry signers with `sudo yubiOS-upgrade status` before you
[reboot and verify](#3-reboot-and-verify). A deliberate rollback should
report `UPGRADE_BOOT_OK` for the chosen older digest. A sealed RPM layer
follows the deployment. Undo writable `yubiOS-usr-txn` changes separately.

The [Beta gate status](BETA.md#gate-status) tracks hardware validation of
runtime integrity (OMN-211) and the upgrade, rollback and automatic fallback
sequence (OMN-212). Keep a recovery path available during testing.
