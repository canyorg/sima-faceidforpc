#!/usr/bin/env bash
# Real installation test. Runs as root inside a disposable machine with systemd.
#   tests/distro.sh [OUTPUT_DIR]
set -Eeuo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
OUT=${1:-/tmp/sima-out}
mkdir -p "$OUT"
step() { echo; echo "##### $*"; }
fail() { echo "FAILED: $*"; sleep 1; head -50 /run/systemd/sessions/* || true; journalctl -u sima -n 40 --no-pager || true; exit 1; }
trap 'echo "line $LINENO failed"; set +e; journalctl -u sima -n 30 --no-pager | cut -c1-300' ERR
as_demo() { su demo -c "$1" 2>&1 | tee /tmp/last || true; }
state() { sima -u demo status | tail -1; }

. /etc/os-release
step "Install on $PRETTY_NAME"
useradd -m -s /bin/bash demo
echo demo:pw12345 | chpasswd
echo 'demo ALL=(ALL:ALL) ALL' > /etc/sudoers.d/demo
chmod 0440 /etc/sudoers.d/demo
./install.sh
systemctl is-active sima || fail "service"
[[ -s /etc/credstore.encrypted/sima.key ]] || fail "key"

step "A profile, written with the real key"
systemd-run --quiet --wait --pipe -p LoadCredentialEncrypted=sima.key:/etc/credstore.encrypted/sima.key \
    /opt/sima/venv/bin/python -I -c '
import numpy as np
from sima.store import Profile, Store, Template, load_key
v = np.zeros(512, np.float32); v[0] = 1
Store("/var/lib/sima", load_key(), "arcface").save(Profile("demo", "arcface", [Template(v, "default", 1.0)], camera="usb:test@1"))'
sima -u demo list | grep -q default || fail "profile"

step "How closed the service is"
systemd-analyze security sima.service --no-pager | tail -1

step "sudo through PAM"
# Nobody sits at this machine, so say so to the service.
session() { printf 'UID=%s\nREMOTE=%s\nACTIVE=1\nCLASS=user\n' "$(id -u demo)" "$2" > "/run/systemd/sessions/$1"; }
mkdir -p /run/systemd/sessions
su demo -c true    # wakes logind, which clears out sessions it does not know
sleep 2
session test1 0
cp /etc/pam.d/sudo /tmp/sudo.before
sima pam enable sudo
cat /etc/pam.d/sudo
as_demo "sudo -k; printf 'bad\nbad\nbad\n' | sudo -S id"
grep -q 'uid=0' /tmp/last && fail "wrong password accepted"
sleep 1; journalctl -u sima --no-pager | tail -20 | cut -c1-300
state | grep -q ready && fail "wrong password counted as confirmed"
as_demo "sudo -k; printf 'pw12345\n' | sudo -S id"
grep -q 'uid=0' /tmp/last || fail "right password refused"
state | grep -q ready || fail "password not noticed"
as_demo "sudo -k; printf 'pw12345\n' | sudo -S id"   # no camera here
grep -q 'uid=0' /tmp/last || fail "password fallback without a camera"
sleep 1
journalctl -u sima --no-pager | grep -q "service=sudo result=camera" || fail "sudo did not ask for the face"
session test2 1
as_demo "sudo -k; printf 'pw12345\n' | sudo -S id"
grep -q 'uid=0' /tmp/last || fail "password with a remote session"
sleep 1
journalctl -u sima --no-pager | grep -q "service=sudo refused: not at the console" || fail "remote login"
rm /run/systemd/sessions/test[12]
systemctl stop sima
as_demo "sudo -k; printf 'pw12345\n' | sudo -S id"
grep -q 'uid=0' /tmp/last || fail "password fallback without the service"
systemctl start sima
sima pam disable sudo
cmp /etc/pam.d/sudo /tmp/sudo.before || fail "sudo file not restored"

if command -v gnome-shell >/dev/null; then
    step "$(gnome-shell --version)"
    if [[ -e /etc/pam.d/gdm-password ]]; then
        cp /etc/pam.d/gdm-password /tmp/gdm.before
        sima pam enable gdm-password
        grep -B3 -A1 pam_sima /etc/pam.d/gdm-password
        sima pam disable gdm-password
        cmp /etc/pam.d/gdm-password /tmp/gdm.before || fail "gdm file not restored"
        sima login-indicator enable
        DCONF_PROFILE=gdm dconf read /org/gnome/shell/enabled-extensions 2>/dev/null | grep -q sima@ ||
            fail "login indicator setting"
        sima login-indicator disable
    fi
    cat > /tmp/shell.sh <<'IN'
export XDG_RUNTIME_DIR=/tmp/run; mkdir -p -m 700 $XDG_RUNTIME_DIR
gsettings set org.gnome.shell enabled-extensions "['sima@canyorg.github.io']"
gsettings set org.gnome.desktop.notifications show-banners false
gnome-shell --headless --wayland --virtual-monitor 1000x600 --unsafe-mode > "$1/shell.log" 2>&1 &
sleep 40
/opt/sima/venv/bin/python docs/tools/publish_state.py look en; sleep 1.5
gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval \
    "'state ' + Main.extensionManager.lookup('sima@canyorg.github.io').state" > "$1/extension.txt"
gdbus call --session -d org.gnome.Shell.Screenshot -o /org/gnome/Shell/Screenshot \
    -m org.gnome.Shell.Screenshot.Screenshot false false "$1/shell.png"
IN
    HOME=$(mktemp -d) timeout 120 dbus-run-session bash /tmp/shell.sh "$OUT" >/dev/null 2>&1 || true
    cat "$OUT/extension.txt" || true
    grep -A6 "JS ERROR" "$OUT/shell.log" || true
    grep -q "state 1\b" "$OUT/extension.txt" || { tail -20 "$OUT/shell.log"; fail "extension"; }

    step "Locking when nobody is there, with the lock screen of GNOME"
    timeout 300 tests/shell_lock.sh || fail "automatic locking"

    step "Sima window"
    cat > /tmp/window.sh <<'IN'
gjs -m /usr/local/bin/sima-setup 2> "$1/window.log" &
sleep 6; import -window root "$1/window.png"
IN
    SIMA_HELPER=true GSK_RENDERER=cairo LANG=C.UTF-8 dbus-run-session \
        xvfb-run -a -s "-screen 0 540x720x24" bash /tmp/window.sh "$OUT" || true
    grep -iE "error|exception" "$OUT/window.log" | grep -viE "dbus|portal|egl|bus" && fail "window"
fi

step "Doctor and uninstall"
sima -u demo doctor || true
./uninstall.sh
[[ ! -e /opt/sima && ! -e /var/lib/sima ]] || fail "left files behind"
echo; echo "ALL GOOD on $PRETTY_NAME"
