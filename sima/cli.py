"""The `sima` command."""
from __future__ import annotations

import argparse
import os
import pwd
import socket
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


def ui_helper() -> None:
    """Root side of the setup window, started through pkexec.

    Reads "scan LABEL" lines and relays the daemon's answers. It only ever
    touches the profile of the user who started pkexec.
    """
    user = pwd.getpwuid(int(os.environ["PKEXEC_UID"])).pw_name
    print("READY", flush=True)
    for command in sys.stdin:
        label = command.strip().removeprefix("scan ")
        if label not in ("default", "glasses"):
            continue
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            try:
                s.connect(str(config.load().socket_path))
            except OSError as e:
                print(f"MSG {e.strerror}\nNO", flush=True)
                continue
            s.sendall(f"ENROLL {user} {label} 0 ui\n".encode())
            last = ""
            for last in s.makefile("r", encoding="utf-8"):
                print(last, end="", flush=True)
            if last.strip() not in ("OK", "NO"):
                print("NO", flush=True)


def doctor() -> bool:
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
    from .camera import CameraError, find_camera
    try:
        check(True, f"camera {find_camera(cfg.camera)}")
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
    a = p.parse_args()

    if os.geteuid() != 0:
        sys.exit("Run this with sudo.")
    if a.cmd == "doctor":
        sys.exit(not doctor())
    if a.cmd == "download":
        cfg = config.load()
        for name in models.required(cfg.recognizer):
            fresh = models.fetch(name, Path(cfg.model_dir))
            print(f"{name:<10} {'downloaded' if fresh else 'already present'}  "
                  f"[{models.MODELS[name].license}]")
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
    elif a.cmd == "remove":
        line += f" {a.label}"
    sys.exit(not request(line, live=a.cmd == "test"))


if __name__ == "__main__":
    main()
