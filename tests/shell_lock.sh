#!/usr/bin/env bash
# Locks a real, headless GNOME Shell through the extension. Run as root in a
# throwaway machine with gnome-shell, dbus-daemon, python3-dbus and PyGObject: tests/shell_lock.sh [EXTENSION_DIR]
set -u
cd "$(dirname "$(readlink -f "$0")")/.." || exit
SRC=$(readlink -f "${1:-ui/extension}")
HOME=$(mktemp -d)
export SRC HOME
cat > "$HOME/gdm.py" <<'IN'
# GNOME only offers its lock screen if GDM and logind are there. This plays both.
import os
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
bus = dbus.SystemBus()
SESSION = "/org/freedesktop/login1/session/_31"
VALUES = {"Version": "46.0", "Id": "1", "Active": True, "LockedHint": False, "Class": "user",
          "Type": "wayland", "State": "active", "Remote": False, "PreparingForSleep": False,
          "Display": dbus.Struct(("1", dbus.ObjectPath(SESSION)), signature="so"),
          "Sessions": dbus.Array([("1", dbus.ObjectPath(SESSION))], signature="(so)")}
LOGIND = "org.freedesktop.login1."


class Everything(dbus.service.Object):
    @dbus.service.method("org.freedesktop.DBus.Properties", in_signature="ss", out_signature="v")
    def Get(self, _interface, name):
        return VALUES[name]

    @dbus.service.method("org.freedesktop.DBus.Properties", in_signature="s", out_signature="a{sv}")
    def GetAll(self, _interface):
        return VALUES

    @dbus.service.method(LOGIND + "Manager", in_signature="s", out_signature="o")
    def GetSession(self, _id):
        return SESSION

    @dbus.service.method(LOGIND + "Manager", in_signature="ssss", out_signature="h")
    def Inhibit(self, _what, _who, _why, _mode):
        return dbus.types.UnixFd(os.pipe()[1])

    @dbus.service.method(LOGIND + "Session", in_signature="b")
    def SetLockedHint(self, _locked):
        pass


names = [dbus.service.BusName(n, bus) for n in ("org.gnome.DisplayManager", LOGIND[:-1])]
objects = [Everything(bus, p) for p in ("/org/gnome/DisplayManager/Manager",
           "/org/freedesktop/login1", "/org/freedesktop/login1/user/self",
           "/org/freedesktop/login1/user/_0", SESSION)]
GLib.MainLoop().run()
IN
cat > "$HOME/run.sh" <<'IN'
export XDG_SESSION_ID=1 XDG_RUNTIME_DIR=$HOME/run XDG_DATA_HOME=$HOME/data LIBGL_ALWAYS_SOFTWARE=1
mkdir -p -m 700 "$XDG_RUNTIME_DIR" "$XDG_DATA_HOME/gnome-shell/extensions" /run/sima
cp -r "$SRC" "$XDG_DATA_HOME/gnome-shell/extensions/sima@canyorg.github.io"
"${PYDBUS:-/usr/bin/python3}" "$HOME/gdm.py" & GDM=$!
gnome-shell --help 2>/dev/null | grep -q -- --no-x11 && NOX=--no-x11
sleep 1
gsettings set org.gnome.shell enabled-extensions "['sima@canyorg.github.io']"
gnome-shell --headless --wayland $NOX --virtual-monitor 1000x600 --unsafe-mode >"$HOME/log" 2>&1 & SHELL_PID=$!
trap 'kill $GDM $SHELL_PID' EXIT
ev() { gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval "$1"; }
move() { X=$((X + 20)); ev "vd.notify_absolute_motion(imports.gi.GLib.get_monotonic_time(),$X,300);1" | grep -v "^(true"; }
nobody() { python3 -c "
import sys; sys.path.insert(0, '.')
from sima.status import Status
Status('/run/sima').show('root', 'away', 'Nobody', test=$1, stay='Stays open', failed='Not locked')"; }
camera() { python3 -c "
import sys; sys.path.insert(0, '.')
from sima.status import Status
Status('/run/sima').show('root', 'away_here', 'I see you', stop=True)"; }
label() { ev "Main.layoutManager._trackedActors.map(a => a.actor).filter(a => a.visible && a.get_children?.()[1]?.text).map(a => a.get_children()[1].text).join()"; }
locked() {
    case $(ev "String(Main.screenShield?.locked)") in *'"true"'*) got=yes ;; *) got=no ;; esac
    [[ $got == "$2" ]] && echo "ok      $1: locked=$got" || { echo "FAILED  $1: locked=$got, expected $2"; BAD=1; }
}
X=100 BAD=0
sleep 14
# Newer versions of GNOME moved the way to the input devices.
ev "Main.overview.hide(); const C=imports.gi.Clutter; const b=global.stage.context?.get_backend?.() ?? C.get_default_backend(); globalThis.vd=b.get_default_seat().create_virtual_device(C.InputDeviceType.POINTER_DEVICE);1"
move; sleep 1; echo "        idle after moving the mouse: $(ev "global.backend.get_core_idle_monitor().get_idletime()") ms"
unlock() { ev "Main.screenShield.deactivate(false);1" >/dev/null; sleep 2; }

locked "before anything" no
note=/run/sima/ui/0.input
mkdir -p /run/sima/ui; touch -d "1 hour ago" $note
age() { echo $(($(date +%s) - $(stat -c %Y $note))); }
move; sleep 22; A=$(age); sleep 22; B=$(age)
if ((A < 25 && B > 40 && B < 50)); then echo "ok      input is noted, silence is not: ${A}s, ${B}s"
else echo "FAILED  input note: ${A}s, ${B}s"; BAD=1; fi
move; sleep 1; nobody True; sleep 3; echo "        on screen: $(label)"; sleep 4
locked "test, 7 seconds in" no; sleep 6
locked "test right after using the mouse" yes; unlock
move; sleep 1; nobody True; sleep 4; move; sleep 2; echo "        on screen: $(label)"; sleep 8
locked "test, mouse moved during the countdown" no
move; sleep 1; nobody True; sleep 4; camera; sleep 1; echo "        on screen: $(label)"; sleep 9
locked "test, somebody came during the countdown" no
move; sleep 20; nobody False; sleep 5; camera; sleep 22
locked "real, somebody came while waiting" no
move; sleep 20; nobody False; sleep 5
locked "real, left 25 seconds ago" no; sleep 20
locked "real, left 45 seconds ago" yes; unlock
camera; sleep 1; echo "        on screen, nothing to stop: $(label)"
move; sleep 5; nobody False; sleep 15; move; sleep 24
locked "real, came back" no
ev "Main.screenShield.lock = () => {};1" >/dev/null  # as with locking switched off
move; sleep 1; nobody True; sleep 13; echo "        on screen: $(label)"
locked "GNOME refuses" no
grep -A4 "JS ERROR.*sima\|sima@canyorg.*rror" "$HOME/log" && BAD=1
(( BAD )) && grep -v "^$\|Clutter-W" "$HOME/log" | tail -40
exit $BAD
IN
mkdir -p /run/systemd/seats  # GNOME looks for it to see whether logind is there
# A private system bus, so that the real one is left alone.
export DBUS_SYSTEM_BUS_ADDRESS=unix:path=$HOME/bus
dbus-daemon --session --nofork --address="$DBUS_SYSTEM_BUS_ADDRESS" 2>/dev/null &
BUS=$!
trap 'kill $BUS' EXIT
sleep 1
dbus-run-session bash "$HOME/run.sh" 2>/dev/null
