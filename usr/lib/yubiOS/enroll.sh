#!/bin/bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# yubiOS enrollment wizard — runs on first boot via yubiOS-enroll.service
# Guides user through: Secure Boot → Disk Encryption → Homed User → SSH → PAM

set -euo pipefail
export HOME="${HOME:-/root}"

# ADR-024 / OMN-18: refuse to enroll when the first-boot CHIPSEC platform
# check reported FAILED. yubiOS-enroll.service already gates on this via
# ExecCondition=; repeating it here covers manual runs of the wizard.
YUBIOS_CHIPSEC_GATE="${YUBIOS_CHIPSEC_GATE:-/usr/lib/yubiOS/chipsec/check-enrollment-gate.sh}"
chipsec_gate() {
  if [[ -x "$YUBIOS_CHIPSEC_GATE" ]]; then
    "$YUBIOS_CHIPSEC_GATE"
    return
  fi
  # Fallback when the gate helper is missing: same contract, inline.
  local f="${YUBIOS_CHIPSEC_STATE_FILE:-/run/yubiOS/chipsec-firstboot.status}"
  [[ -r "$f" ]] || f="${YUBIOS_CHIPSEC_PERSIST_FILE:-/var/lib/yubiOS/chipsec-firstboot.status}"
  [[ -r "$f" ]] || return 0
  case "$(sed -n 's/^RESULT=//p' "$f" | tail -n 1 | tr -d '[:space:]')" in
    FAILED)
      echo "FAIL: CHIPSEC first-boot platform check reported FAILED; blocking U2F/HSM enrollment per ADR-024." >&2
      return 1 ;;
    WARN)
      echo "WARN: CHIPSEC first-boot platform check reported WARN; proceeding with enrollment (review journal for firmware warnings)." >&2 ;;
  esac
  return 0
}
if ! chipsec_gate; then
  exit 1
fi
# Test hook (tests/unit/test-enroll-unit.bats): stop after the gate.
if [[ "${YUBIOS_ENROLL_GATE_ONLY:-0}" == 1 ]]; then
  exit 0
fi

# Dual-console PTY multiplexer: when yubiOS-enroll.service runs on first boot,
# /dev/console in the Linux kernel points only to the last console= device
# (typically serial /dev/ttyS2 on ARM64 SBCs), so user-space writes and /dev/tty
# PIN prompts from openssl, systemd-cryptenroll, homectl, ssh-keygen, and
# pamu2fcfg would not appear on the HDMI framebuffer console (/dev/tty1).
# Re-exec enroll.sh inside a Python PTY multiplexer that mirrors every output
# byte to BOTH the serial console (/dev/ttyS2 / /dev/ttyAMA0 / /dev/ttyS0) and
# the HDMI video console (/dev/tty1) and accepts keyboard input from either.
# Secret mode (OMN-209): a child step wraps a recovery-key printout in
# yubiOS_secret_mode on|off (lib.sh), which emits in-band markers
# (ESC ]777;yubios-secret;on|off BEL, ordered with the key bytes) and toggles the
# flag file /run/yubiOS/mux-secret-mode. On production (:latest) images the mux
# then keeps recovery keys and QR blocks off the serial consoles (redacted) while
# the local display (tty1) shows them; after the user confirms ("off") the local
# tty screen and scrollback are cleared. :dev images (or yubiOS.serial-secrets=1
# on the kernel cmdline) keep mirroring to serial and clear every tty on "off".
if [[ -z "${YUBIOS_DUAL_CONSOLE_MUX:-}" ]] && command -v python3 >/dev/null 2>&1; then
  current_tty="$(tty 2>/dev/null || true)"
  case "$current_tty" in
    /dev/console|/dev/tty1|/dev/tty0|/dev/ttyS*|/dev/ttyAMA*)
      if [[ -c /dev/tty1 ]]; then
        chvt 1 2>/dev/null || true
      fi
      export YUBIOS_DUAL_CONSOLE_MUX=1
      exec python3 - "$0" "$@" << 'PY_MUX'
import os, pty, re, select, signal, subprocess, sys, termios, tty

script = sys.argv[1]
args = sys.argv[2:]

SECRET_PREFIX = b"\x1b]777;yubios-secret;"
SECRET_ON = SECRET_PREFIX + b"on\x07"
SECRET_OFF = SECRET_PREFIX + b"off\x07"
FLAG = os.environ.get("YUBIOS_MUX_SECRET_FLAG",
                      os.path.join(os.environ.get("YUBIOS_RUN_DIR", "/run/yubiOS"), "mux-secret-mode"))
MODHEX = b"cbdefghijklnrtuv"
# systemd recovery keys: 8 groups of 8 modhex chars. Redact any started key.
KEY_RE = re.compile(rb"[" + MODHEX + rb"]{8}(?:-[" + MODHEX + rb"]{1,8})+")
KEY_TAIL_RE = re.compile(rb"[" + MODHEX + rb"-]{1,71}$")
# QR code blocks (U+2580..U+259F) as printed by systemd's qrcode helper.
QR_RE = re.compile(rb"(?:\xe2\x96[\x80-\x9f])+")
CLEAR = b"\x1b[H\x1b[2J\x1b[3J"

def read_cmdline():
    try:
        return open(os.environ.get("YUBIOS_PROC_CMDLINE", "/proc/cmdline")).read().split()
    except Exception:
        return []

def is_dev_image():
    ch = os.environ.get("YUBIOS_IMAGE_CHANNEL", "")
    if ch == "dev":
        return True
    if ch == "production":
        return False
    root = os.environ.get("YUBIOS_IMAGE_ROOT", "")
    if os.path.exists(root + "/.yubios-dev-image"):
        return True
    if os.path.exists(root + "/etc/systemd/system/serial-getty@ttyS2.service.d/autologin.conf"):
        return True
    d = root + "/usr/lib/systemd/system/serial-getty@.service.d"
    try:
        for n in os.listdir(d):
            if n.endswith(".conf") and "--autologin" in open(os.path.join(d, n)).read():
                return True
    except Exception:
        pass
    return "plymouth.enable=0" in read_cmdline()

DEV = is_dev_image()
SERIAL_SECRETS = DEV or os.environ.get("YUBIOS_MUX_SERIAL_SECRETS") == "1" \
    or "yubiOS.serial-secrets=1" in read_cmdline()

candidate_ttys = []
for dev in ("/dev/tty1", "/dev/ttyS2", "/dev/ttyAMA0", "/dev/ttyS0"):
    if os.path.exists(dev):
        candidate_ttys.append(dev)
if os.path.exists("/sys/class/tty/console/active"):
    try:
        for name in open("/sys/class/tty/console/active", "r").read().split():
            dev = "/dev/" + name.strip()
            if dev == "/dev/tty0":
                dev = "/dev/tty1"
            if dev not in candidate_ttys and os.path.exists(dev):
                candidate_ttys.append(dev)
    except Exception:
        pass

def is_local_tty(dev):
    return re.match(r"^/dev/tty[0-9]+$", dev) is not None

fds = []
local_fds = []
serial_fds = []
saved_attrs = []
for dev in candidate_ttys:
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        fds.append(fd)
        (local_fds if is_local_tty(dev) else serial_fds).append(fd)
        try:
            attr = termios.tcgetattr(fd)
            saved_attrs.append((fd, attr))
            raw = list(attr)
            raw[0] &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK | termios.ISTRIP | termios.INLCR | termios.IGNCR | termios.ICRNL | termios.IXON)
            raw[1] |= (termios.OPOST | termios.ONLCR)
            raw[2] &= ~(termios.CSIZE | termios.PARENB)
            raw[2] |= termios.CS8
            raw[3] &= ~(termios.ECHO | termios.ECHONL | termios.ICANON | termios.ISIG | termios.IEXTEN)
            if dev.startswith(("/dev/ttyS", "/dev/ttyAMA")):
                raw[4] = termios.B115200
                raw[5] = termios.B115200
            termios.tcsetattr(fd, termios.TCSADRAIN, raw)
        except Exception:
            pass
    except Exception:
        pass

if len(fds) < 2:
    for fd, attr in saved_attrs:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, attr)
        except Exception:
            pass
    for fd in fds:
        try:
            os.close(fd)
        except Exception:
            pass
    os.execv(script, [script] + args)

# With no local display there is nowhere else to show a recovery key.
if not local_fds:
    SERIAL_SECRETS = True

def write_all(targets, data):
    if not data:
        return
    for fd in targets:
        try:
            os.write(fd, data)
        except Exception:
            pass

state = {"marker": False, "flag": False, "active": False, "pending": b"", "serial_buf": b""}

def redact(data):
    data = KEY_RE.sub(b"[recovery key hidden on serial]", data)
    return QR_RE.sub(b"", data)

def flush_serial(final):
    buf = state["serial_buf"]
    if not buf:
        return
    keep = b""
    if not final:
        m = KEY_TAIL_RE.search(buf)
        if m:
            keep = buf[m.start():]
            buf = buf[:m.start()]
    state["serial_buf"] = keep
    write_all(serial_fds, redact(buf))

def set_active(new):
    if new == state["active"]:
        return
    state["active"] = new
    if new:
        if not SERIAL_SECRETS:
            write_all(serial_fds, b"\r\n[yubiOS] Recovery key output is shown on the local display (HDMI) only.\r\n"
                      b"[yubiOS] Production image: serial output of the key is hidden.\r\n")
    else:
        flush_serial(True)
        write_all(local_fds, CLEAR)
        if SERIAL_SECRETS:
            write_all(serial_fds, CLEAR)

def emit(data):
    if not data:
        return
    write_all(local_fds, data)
    if state["active"] and not SERIAL_SECRETS:
        state["serial_buf"] += data
        flush_serial(False)
    else:
        flush_serial(True)
        write_all(serial_fds, data)

def refresh_flag():
    state["flag"] = os.path.exists(FLAG)
    set_active(state["marker"] or state["flag"])

def process(data):
    buf = state["pending"] + data
    state["pending"] = b""
    while buf:
        i = buf.find(b"\x1b]777;")
        if i < 0:
            # Hold back a trailing partial marker (ESC, ESC ], ...).
            k = 0
            for n in range(min(len(buf), len(SECRET_OFF) - 1), 0, -1):
                if SECRET_ON.startswith(buf[-n:]) or SECRET_OFF.startswith(buf[-n:]):
                    k = n
                    break
            if k:
                state["pending"] = buf[-k:]
                buf = buf[:-k]
            emit(buf)
            return
        emit(buf[:i])
        rest = buf[i:]
        if rest.startswith(SECRET_ON):
            state["marker"] = True
            set_active(True)
            buf = rest[len(SECRET_ON):]
        elif rest.startswith(SECRET_OFF):
            state["marker"] = False
            try:
                state["flag"] = os.path.exists(FLAG)
            except Exception:
                state["flag"] = False
            set_active(state["flag"])
            buf = rest[len(SECRET_OFF):]
        elif SECRET_ON.startswith(rest) or SECRET_OFF.startswith(rest):
            state["pending"] = rest
            return
        else:
            emit(rest[:1])
            buf = rest[1:]

master_fd, slave_fd = pty.openpty()

def child_setup():
    os.setsid()
    try:
        import fcntl
        fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
    except Exception:
        pass

child_env = dict(os.environ)
child_env["YUBIOS_MUX_ACTIVE"] = "1"
child_env["YUBIOS_MUX_SECRET_FLAG"] = FLAG
proc = subprocess.Popen(
    [script] + args,
    stdin=slave_fd,
    stdout=slave_fd,
    stderr=slave_fd,
    preexec_fn=child_setup,
    close_fds=True,
    env=child_env,
)
os.close(slave_fd)

rc = 0
try:
    while True:
        rlist = [master_fd] + fds
        try:
            ready, _, _ = select.select(rlist, [], [], 0.2)
        except Exception:
            ready = []
        refresh_flag()
        if master_fd in ready:
            try:
                data = os.read(master_fd, 4096)
            except OSError:
                data = b""
            if not data:
                break
            process(data)
        elif not ready:
            flush_serial(False if state["active"] else True)
        for fd in fds:
            if fd in ready:
                try:
                    inp = os.read(fd, 1024)
                    if inp:
                        os.write(master_fd, inp)
                except Exception:
                    pass
        if proc.poll() is not None and not ready:
            break
    rc = proc.wait()
finally:
    if state["pending"]:
        emit(state["pending"])
    flush_serial(True)
    if state["active"]:
        write_all(local_fds, CLEAR)
    try:
        os.unlink(FLAG)
    except Exception:
        pass
    for fd, attr in saved_attrs:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, attr)
        except Exception:
            pass
    for fd in fds:
        try:
            os.close(fd)
        except Exception:
            pass
    try:
        os.close(master_fd)
    except Exception:
        pass
sys.exit(rc)
PY_MUX
      ;;
  esac
fi

# shellcheck source=lib.sh
source "${YUBIOS_LIB_SH:-/usr/lib/yubiOS/lib.sh}"
LIBEXEC="${YUBIOS_LIBEXEC_DIR:-/usr/lib/yubiOS}"
ENROLL_STATE="${YUBIOS_STATE_DIR}/enroll.state"
SB_BOOT_MARK="${YUBIOS_RUN_DIR:-/run/yubiOS}/sb-enrolled-this-boot"
# OMN-209: wizard step numbers for the UART milestones.
step_number() {
  case "$1" in sb) echo 1 ;; luks) echo 2 ;; homed) echo 3 ;; ssh) echo 4 ;; pam) echo 5 ;; *) echo 0 ;; esac
}
step_milestone() {
  local key="$1" result
  result="$(step_result "$key")"
  if [[ "$result" == ok ]]; then
    yubiOS_milestone "ENROLL_STEP_OK step=$(step_number "$key") name=$key"
  else
    yubiOS_milestone "ENROLL_STEP step=$(step_number "$key") name=$key result=${result:-unknown}"
  fi
}
# Steps that must succeed before the device is marked enrolled (.enrolled). Skipping or
# failing one leaves the wizard pending so it runs again on the next boot.
REQUIRED_STEPS="${YUBIOS_ENROLL_REQUIRED_STEPS:-luks homed pam}"

# Per-step result: <step>=ok|skipped|failed, kept in /var/lib/yubiOS/enroll.state (0644).
record_step() {
  local step="$1" result="$2" tmp
  mkdir -p "$YUBIOS_STATE_DIR"
  tmp="$(mktemp "${YUBIOS_STATE_DIR}/.enroll.state.XXXXXX")"
  if [[ -f "$ENROLL_STATE" ]]; then
    grep -v "^${step}=" "$ENROLL_STATE" > "$tmp" || true
  fi
  printf '%s=%s\n' "$step" "$result" >> "$tmp"
  chmod 0644 "$tmp"
  mv -f "$tmp" "$ENROLL_STATE"
}

step_result() {
  sed -n "s/^${1}=//p" "$ENROLL_STATE" 2>/dev/null | tail -n1
}

# Run a wizard step: $1 state key, $2 human label, rest = command.
run_step() {
  local key="$1" label="$2"
  shift 2
  if run_step_with_retry "$label" "$@"; then
    record_step "$key" ok
  else
    record_step "$key" failed
    yubiOS_warn "Step '${label}' did not complete."
  fi
  step_milestone "$key"
}

# A declined step still counts as done when an earlier run already completed it
# (re-running the wizard must not force re-enrolling LUKS/homed/PAM).
skip_step() {
  local key="$1" done=0
  case "$key" in
    sb)    [[ -e "${YUBIOS_STATE_DIR}/.sb-enrolled" ]] && ! grep -qx enroll-pending "$SB_BOOT_MARK" 2>/dev/null && done=1 ;;
    luks)  [[ -e "${YUBIOS_STATE_DIR}/.luks-enrolled" ]] && done=1 ;;
    homed) [[ -e "${YUBIOS_STATE_DIR}/.homed-enrolled" ]] && done=1 ;;
    ssh)   [[ -e "${YUBIOS_STATE_DIR}/ssh/${ENROLL_USER}/id_ed25519_sk" ]] && done=1 ;;
    pam)   grep -qxF -- "$ENROLL_USER" "${YUBIOS_STATE_DIR}/.pam-u2f-enrolled" 2>/dev/null && done=1 ;;
  esac
  if [[ "$done" -eq 1 ]]; then
    record_step "$key" ok
  else
    record_step "$key" skipped
  fi
  step_milestone "$key"
}

# Give the device a stable, per-board hostname (yubios-<machine-id[0:8]>) when it still
# carries a generic one; it ends up in prompts, logs and SSH key comments (fvf46: "fedora").
set_default_hostname() {
  local cur tag want hostname_file="${YUBIOS_HOSTNAME_FILE:-/etc/hostname}"
  cur="$(hostnamectl hostname 2>/dev/null || hostname 2>/dev/null || true)"
  case "$cur" in
    ""|localhost|localhost.localdomain|fedora|fedora.localdomain) ;;
    *) return 0 ;;
  esac
  tag="$(yubiOS_host_tag)"
  want="yubios-${tag}"
  if ! hostnamectl set-hostname "$want" >/dev/null 2>&1; then
    printf '%s\n' "$want" > "$hostname_file"
    hostname "$want" >/dev/null 2>&1 || true
  fi
  yubiOS_log "Hostname set to $want"
}

clear 2>/dev/null || true
cat << "BRUCE_BANNER"


__/\\\________/\\\________________/\\\____________________/\\\\\__________/\\\\\\\\\\\___                         
 _\///\\\____/\\\/________________\/\\\__________________/\\\///\\\______/\\\/////////\\\_                        
  ___\///\\\/\\\/__________________\/\\\_________/\\\___/\\\/__\///\\\___\//\\\______\///__                       
   _____\///\\\/_______/\\\____/\\\_\/\\\________\///___/\\\______\//\\\___\////\\\_________                      
    _______\/\\\_______\/\\\___\/\\\_\/\\\\\\\\\___/\\\_\/\\\_______\/\\\______\////\\\______                     
     _______\/\\\_______\/\\\___\/\\\_\/\\\////\\\_\/\\\_\//\\\______/\\\__________\////\\\___                    
      _______\/\\\_______\/\\\___\/\\\_\/\\\__\/\\\_\/\\\__\///\\\__/\\\_____/\\\______\//\\\__                   
       _______\/\\\_______\//\\\\\\\\\__\/\\\\\\\\\__\/\\\____\///\\\\\/_____\///\\\\\\\\\\\/___                  
        _______\///_________\/////////___\/////////___\///_______\/////_________\///////////_____                 

          U2F/HSM-First Immutable OS
BRUCE_BANNER

echo ""
echo "This wizard will enroll your U2F/HSM as the root of trust for:"
echo "  1. Secure Boot signing (PIV slot 9a, CCID interface)"
echo "  2. Disk encryption unlock (FIDO2 HMAC-secret, hidraw)"
echo "  3. User home directory (systemd-homed LUKS2 + FIDO2, default user: yubios)"
echo "  4. SSH keys (ed25519-sk resident key, hidraw)"
echo "  5. sudo / login auth (U2F pam_u2f, hidraw)"
echo ""
echo "U2F/HSM firmware >= 5.2.3 required for ed25519-sk."
echo ""
yubiOS_milestone "ENROLL_WIZARD_START channel=$(yubiOS_is_dev_image && echo dev || echo production)"

wait_for_u2f_hsm

echo ""
echo "U2F/HSM detected. Confirm FIDO2 PIN is set before continuing."
echo "  If not: run \"ykman fido access change-pin\" in another terminal."
read -rp "Press Enter when ready, or Ctrl-C to abort..."

set_default_hostname || true

DEFAULT_USER="${YUBIOS_ENROLL_USER:-${SUDO_USER:-yubios}}"
read -rp "Initial username to enroll [${DEFAULT_USER}]: " ENROLL_USER
ENROLL_USER="${ENROLL_USER:-$DEFAULT_USER}"
yubiOS_log "Target username for enrollment: $ENROLL_USER"

# Ensure /sys/firmware/efi/efivars is mounted rw once tee_stmm_efi is loaded
if [ -d /sys/firmware/efi/efivars ]; then
  modprobe tee 2>/dev/null || true
  modprobe optee 2>/dev/null || true
  modprobe tee_stmm_efi 2>/dev/null || true
  modprobe efivarfs 2>/dev/null || true
  mount -o remount,rw /sys/firmware/efi/efivars 2>/dev/null || {
    umount /sys/firmware/efi/efivars 2>/dev/null || true
    mount -t efivarfs -o rw efivarfs /sys/firmware/efi/efivars 2>/dev/null || true
  }
fi

run_step_with_retry() {
  local label="$1"
  shift
  while true; do
    if "$@"; then
      return 0
    fi
    echo ""
    yubiOS_log "Step '${label}' failed (for example, wrong PIN or touch timeout)."
    read -rp "Retry '${label}'? [Y/n]: " retry_ans
    if [[ ! "${retry_ans:-Y}" =~ ^[Yy] ]]; then
      return 1
    fi
  done
}

echo ""
echo "─── Step 1/5: Secure Boot Signing ───"
echo "Uses U2F/HSM PIV slot 9a. Requires PIV PIN (default: 123456)."
read -rp "Enroll Secure Boot key? [Y/n]: " do_sb
if [[ "${do_sb:-Y}" =~ ^[Yy] ]]; then
  run_step sb "Secure Boot Signing" "$LIBEXEC/enroll-sb.sh"
else
  skip_step sb
fi
if grep -qx enroll-pending "$SB_BOOT_MARK" 2>/dev/null; then
  yubiOS_milestone "ENROLL_INCOMPLETE missing=sb-signature"
  echo "Owner keys were written but signing did not finish. Retry yubiOS-enroll before rebooting."
  exit 1
fi

echo ""
echo "─── Step 2/5: Disk Encryption (FIDO2 hidraw) ───"
echo "Enrolls U2F/HSM FIDO2 as LUKS2 unlock key. Touch + PIN required at boot."
read -rp "Enroll disk encryption? [Y/n]: " do_luks
if [[ "${do_luks:-Y}" =~ ^[Yy] ]]; then
  run_step luks "Disk Encryption" "$LIBEXEC/enroll-luks.sh"
else
  skip_step luks
fi

echo ""
echo "─── Step 3/5: User Home Directory (systemd-homed FIDO2) ───"
echo "Creates LUKS2-encrypted home for '${ENROLL_USER}' unlocked by U2F/HSM FIDO2."
read -rp "Create FIDO2 homed user '${ENROLL_USER}'? [Y/n]: " do_homed
if [[ "${do_homed:-Y}" =~ ^[Yy] ]]; then
  run_step homed "User Home Directory" "$LIBEXEC/enroll-homed.sh" "$ENROLL_USER"
else
  skip_step homed
fi

echo ""
echo "─── Step 4/5: SSH Key (ed25519-sk resident) ───"
echo "Private key stays on U2F/HSM. Touch + PIN required per connection."
read -rp "Generate SSH key? [Y/n]: " do_ssh
if [[ "${do_ssh:-Y}" =~ ^[Yy] ]]; then
  run_step ssh "SSH Key" "$LIBEXEC/enroll-ssh.sh" "$ENROLL_USER"
else
  skip_step ssh
fi

echo ""
echo "─── Step 5/5: sudo / Login Auth (U2F pam-u2f) ───"
echo "Adds U2F/HSM touch requirement to sudo and console login for '${ENROLL_USER}'."
read -rp "Enroll PAM U2F? [Y/n]: " do_pam
if [[ "${do_pam:-Y}" =~ ^[Yy] ]]; then
  run_step pam "PAM U2F" "$LIBEXEC/enroll-pam.sh" "$ENROLL_USER"
else
  skip_step pam
fi

echo ""
missing=""
for step in $REQUIRED_STEPS; do
  if [[ "$(step_result "$step")" != ok ]]; then
    missing="${missing:+$missing }${step}=$(step_result "$step" || true)"
  fi
done
if [[ -n "$missing" ]]; then
  echo "─────────────────────────────────────────────────────────────"
  yubiOS_milestone "ENROLL_INCOMPLETE missing=${missing// /,}"
  echo "Enrollment is NOT complete (${missing}). See ${ENROLL_STATE}."
  echo "The wizard will run again on the next boot; or re-run: yubiOS-enroll"
  exit 1
fi
mkdir -p "$YUBIOS_STATE_DIR"
install -m 0644 /dev/null "${YUBIOS_STATE_DIR}/.enrolled"
systemd-machine-id-setup 2>/dev/null || true

yubiOS_milestone "ENROLL_COMPLETE user=${ENROLL_USER}"
echo "─────────────────────────────────────────────────────────────"
echo "Enrollment complete. Your U2F/HSM is now the root of trust for this system."
echo "Enrolled user: ${ENROLL_USER}"
echo ""
if grep -qx enroll-pending-signed "$SB_BOOT_MARK" 2>/dev/null; then
  echo "Secure Boot verification is pending. After SB_RESIGN_OK, reboot and check"
  echo "  journalctl -b -u yubiOS-verify-sb-lockdown.service"
  echo "Require SB_LOCKDOWN_OK with setupmode=0 secureboot=1 before enrolling a backup."
else
  echo "IMPORTANT: Enroll a BACKUP U2F/HSM now while you still have access."
fi
echo "  Run: sudo yubiOS-enroll-backup   (adds the backup key to disk unlock, home,"
echo "                                    SSH, sudo/login and the Secure Boot db)"
echo "  Then: sudo yubiOS-verify-backup  (read-only check of all five boundaries)"
echo ""
echo "See ONBOARDING.md for recovery procedures if your U2F/HSM is lost."
