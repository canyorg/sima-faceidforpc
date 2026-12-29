"""The `sima` command."""
from __future__ import annotations

import argparse
import ast
import os
import pwd
import re
import signal
import socket
import subprocess
import sys
from pathlib import Path

from . import __version__, config, models, pamconf


def request(line: str, live: bool = False) -> bool:
    path = config.load().socket_path
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        try:
            s.connect(str(path))
        except OSError as e:
            sys.exit(f"Cannot reach the daemon ({e.strerror}). Try: systemctl status sima")
        s.sendall(line.encode() + b"\n")
        for reply in s.makefile("r", encoding="utf-8"):
            if reply.startswith("MSG "):
                print(("\r\033[K" if live else "") + reply[4:].rstrip(),
                      end="" if live else "\n", flush=True)
            elif not reply.startswith("EVT "):
                if live:
                    print()
                return reply.strip() == "OK"
    return False


UI_COMMAND = re.compile(r"scan (?P<label>default|glasses)"
                        r"|(?P<what>posture|away) (?P<value>off|on \d{1,3})"
                        r"|(?P<extra>extra (on|off))")

UI_IDLE = 300  # seconds until the window has to ask for the password again


def ui_helper() -> None:
    """Root side of the Sima window, started through pkexec.

    Reads one command per line and relays the daemon's answers. It only ever
    touches the profile of the user who started pkexec.
    """
    user = pwd.getpwuid(int(os.environ["PKEXEC_UID"])).pw_name
    print("READY", flush=True)
    signal.alarm(UI_IDLE)
    for command in sys.stdin:
        signal.alarm(0)
        m = UI_COMMAND.fullmatch(command.strip())
        if not m:
            print("NO", flush=True)
            signal.alarm(UI_IDLE)
            continue
        if m["label"]:
            line = f"ENROLL {user} {m['label']} 0 ui"
        elif m["extra"]:
            line = f"EXTRA {user} {m['extra'].split()[1]}"
        else:
            line = f"{m['what'].upper()} {user} {m['value']}"
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            try:
                s.connect(str(config.load().socket_path))
            except OSError as e:
                print(f"MSG {e.strerror}\nNO", flush=True)
                signal.alarm(UI_IDLE)
                continue
            s.sendall(line.encode() + b"\n")
            last = ""
            try:
                for last in s.makefile("r", encoding="utf-8"):
                    print(last, end="", flush=True)
            except BrokenPipeError:  # the window was closed; hanging up cancels the scan
                os._exit(0)
            if last.strip() not in ("OK", "NO"):
                print("NO", flush=True)
        signal.alarm(UI_IDLE)


EXTENSION = "sima@canyorg.github.io"
DCONF = Path("/etc/dconf")
STOCK_PROFILE = Path("/usr/share/dconf/profile/gdm")
MARK = "# Written by sima. Same as the stock profile plus system-db:gdm.\n"


def set_login_indicator(enable: bool, dconf: Path = DCONF, stock: Path = STOCK_PROFILE) -> None:
    """Turn the indicator on or off for GDM, which has its own dconf database.

    A dconf profile that misses an entry can leave GDM without a login screen,
    so the stock profile is used as it is whenever it reads the gdm database.
    Otherwise it is copied with that one line added.
    """
    keys, profile = dconf / "db/gdm.d/90-sima", dconf / "profile/gdm"
    if not enable:
        keys.unlink(missing_ok=True)
        if profile.exists() and profile.read_text().startswith(MARK):
            profile.unlink()
        return
    for other in keys.parent.glob("*"):
        if other != keys and other.is_file() and "enabled-extensions" in other.read_text():
            raise ValueError(f"{other} already sets enabled-extensions. Add '{EXTENSION}' "
                             "there, then run: sudo dconf update")
    active = profile if profile.exists() else stock
    if not active.exists():
        raise ValueError("GDM's dconf profile was not found")
    lines = active.read_text().splitlines()
    if "system-db:gdm" not in lines:
        if active == profile:
            raise ValueError(f"{profile} was customized. Add the line 'system-db:gdm' to it first")
        at = next((i + 1 for i, x in enumerate(lines) if x.startswith("user-db:")), 0)
        lines.insert(at, "system-db:gdm")
        profile.parent.mkdir(parents=True, exist_ok=True)
        profile.write_text(MARK + "\n".join(lines) + "\n")
        profile.chmod(0o644)
    keys.parent.mkdir(parents=True, exist_ok=True)
    keys.write_text(f"[org/gnome/shell]\nenabled-extensions=['{EXTENSION}']\n"
                    "disable-user-extensions=false\n")
    keys.chmod(0o644)


SAFE_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"


def as_user(user: str, *command: str) -> str:
    """Run a command inside the user's desktop session."""
    uid = pwd.getpwnam(user).pw_uid
    r = subprocess.run(
        ["runuser", "-u", user, "--", "env", f"XDG_RUNTIME_DIR=/run/user/{uid}",
         f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus", "LC_ALL=C", *command],
        capture_output=True, text=True, timeout=10, cwd="/", env={"PATH": SAFE_PATH},
        # Own session, no terminal: the user's side must not reach root's keyboard.
        stdin=subprocess.DEVNULL, start_new_session=True)
    if r.returncode:
        raise OSError(r.stderr.strip() or f"{command[0]} failed")
    return r.stdout.strip()


def set_indicator(user: str, enable: bool) -> None:
    """Edits the setting directly, which also works before GNOME has seen the extension."""
    for key, wanted in (("enabled-extensions", enable), ("disabled-extensions", False)):
        raw = as_user(user, "gsettings", "get", "org.gnome.shell", key).removeprefix("@as ")
        names = ast.literal_eval(raw)
        new = [n for n in names if n != EXTENSION] + ([EXTENSION] if wanted else [])
        if new != names:
            as_user(user, "gsettings", "set", "org.gnome.shell", key, str(new))


def indicator_state(user: str) -> str:
    try:
        off = as_user(user, "gsettings", "get", "org.gnome.shell", "disable-user-extensions")
        if off == "true":
            return "all extensions are switched off in GNOME (Extensions app)"
        info = as_user(user, "gnome-extensions", "info", EXTENSION)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"not loaded, log out and in ({e})"
    lines = [x.strip() for x in info.splitlines()]
    return ", ".join(x for x in lines if x.startswith(("Enabled", "State")))


def doctor(user: str) -> bool:
    good = True

    def check(ok: bool, text: str, hint: str = "") -> None:
        nonlocal good
        good &= ok
        print(("ok    " if ok else "FAIL  ") + text)
        if hint and not ok:
            print("      " + hint)

    try:
        cfg = config.load()
        check(True, "configuration")
    except (ValueError, OSError) as e:
        check(False, f"configuration: {e}")
        return False
    check(cfg.socket_path.exists(), "daemon running", "journalctl -u sima -n 30")
    from .camera import CameraError, select
    try:
        node, identity = select(cfg.camera, None)
        check(True, f"camera /dev/{node} {identity}")
    except CameraError as e:
        check(False, str(e))
    for name in models.required(cfg.recognizer):
        check((Path(cfg.model_dir) / models.MODELS[name].filename).exists(), f"model {name}",
              "sudo sima download")
    if not Path("/dev/tpmrm0").exists():
        print("note  no TPM 2.0: templates are encrypted with a key stored on this disk")
    for service in pamconf.ALLOWED:
        path = pamconf.PAM_DIR / service
        if path.exists():
            text = path.read_text()
            print(f"--    {service}: {'enabled' if pamconf.enabled(text) else 'not enabled'}")
            check(not any(pamconf._HOWDY.match(x) for x in text.splitlines()),
                  f"{service}: no active howdy line", f"sudo sima pam enable {service}")
    if Path("/usr/bin/gnome-extensions").exists():
        print(f"--    indicator for {user}: {indicator_state(user)}")
    if cfg.socket_path.exists():
        print(f"--    {user}:")
        try:
            request(f"STATUS {user}")
        except SystemExit as e:  # still show the log below
            check(False, str(e))
    print("--    last attempts:")
    subprocess.run(["journalctl", "-u", "sima", "-n", "15", "--no-pager", "-o", "cat"], check=False)
    return good


def main() -> None:
    p = argparse.ArgumentParser(prog="sima", description="Face unlock for Linux")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("-u", "--user", default=os.environ.get("SUDO_USER") or os.environ.get("USER"))
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enroll", help="record your face")
    e.add_argument("label", nargs="?", default="default", help="e.g. default, glasses")
    e.add_argument("--force", action="store_true", help="accept a very different face")
    sub.add_parser("list", help="show recorded and learned looks")
    r = sub.add_parser("remove", help="delete one enrollment")
    r.add_argument("label")
    sub.add_parser("forget", help="delete everything learned automatically")
    sub.add_parser("wipe", help="delete all face data of the user")
    sub.add_parser("test", help="show live measurements for 15 seconds")
    sub.add_parser("status", help="show whether face unlock is ready")
    sub.add_parser("doctor", help="check the installation")
    sub.add_parser("download", help="download and verify the models")
    c = sub.add_parser("pam", help="turn face unlock on or off for a service")
    c.add_argument("action", choices=("enable", "disable"))
    c.add_argument("service", nargs="+", choices=pamconf.ALLOWED)
    i = sub.add_parser("camera", help="which camera face unlock accepts")
    i.add_argument("action", choices=("show", "trust"),
                   help="trust: use the current one from now on")
    i = sub.add_parser("extra", help="extra security: also ask for random head turns")
    i.add_argument("action", choices=("on", "off"))
    i = sub.add_parser("posture", help="remind you to sit up straight")
    i.add_argument("action", choices=("on", "off", "now"))
    i.add_argument("minutes", nargs="?", type=float, default=5, help="1 to 120, default 5")
    i = sub.add_parser("away", help="lock the screen when nobody sits in front of it")
    i.add_argument("action", choices=("on", "off", "now"))
    i.add_argument("minutes", nargs="?", type=float, default=20, help="1 to 120, default 20")
    i = sub.add_parser("indicator", help="show the indicator on the desktop and lock screen")
    i.add_argument("action", choices=("enable", "disable"))
    i = sub.add_parser("login-indicator", help="show the indicator on the GDM login screen")
    i.add_argument("action", choices=("enable", "disable"))
    a = p.parse_args()

    if os.geteuid() != 0:
        sys.exit("Run this with sudo.")
    if a.cmd == "doctor":
        sys.exit(not doctor(a.user))
    if a.cmd == "download":
        cfg = config.load()
        for name in models.required(cfg.recognizer):
            fresh = models.fetch(name, Path(cfg.model_dir))
            print(f"{name:<10} {'downloaded' if fresh else 'already present'}  "
                  f"[{models.MODELS[name].license}]")
        return
    if a.cmd == "indicator":
        try:
            set_indicator(a.user, a.action == "enable")
        except (OSError, KeyError, subprocess.TimeoutExpired) as e:
            sys.exit(f"Not changed: {e}")
        print(f"Indicator {a.action}d for {a.user}. Log out and in once.")
        return
    if a.cmd == "login-indicator":
        try:
            set_login_indicator(a.action == "enable")
            subprocess.run(["/usr/bin/dconf", "update"], check=True)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            sys.exit(f"Not changed: {e}" if isinstance(e, ValueError) else str(e))
        print(f"Login screen indicator {a.action}d. Takes effect at the next login screen.")
        return
    if a.cmd == "pam":
        for service in a.service:
            try:
                changed = pamconf.edit(service, a.action == "enable")
            except (OSError, ValueError) as e:
                sys.exit(f"{service}: left unchanged, {e}")
            print(f"{service}: {a.action + 'd' if changed else 'nothing to change'}")
        return
    try:
        pwd.getpwnam(a.user or "")
    except KeyError:
        sys.exit(f"No such user: {a.user}")
    line = f"{a.cmd.upper()} {a.user}"
    if a.cmd == "enroll":
        line += f" {a.label} {int(a.force)}"
    elif a.cmd in ("camera", "extra"):
        line += f" {a.action}"
    elif a.cmd in ("posture", "away"):
        line += f" {a.action}" + (f" {a.minutes}" if a.action == "on" else "")
    elif a.cmd == "remove":
        line += f" {a.label}"
    sys.exit(not request(line, live=a.cmd == "test"))


if __name__ == "__main__":
    main()
