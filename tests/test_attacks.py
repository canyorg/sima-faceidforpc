"""Attacks on the service itself, one per finding of the audit in docs/SECURITY.md."""
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from test_engine import ME, FakeVision, Shot, film

from sima import daemon as daemon_module
from sima.camera import CameraChanged, CameraError, cameras, identify, select
from sima.config import Config
from sima.daemon import Daemon
from sima.presence import at_the_console
from sima.store import Lockout, Profile, Template

ROOT = Path(__file__).parents[1]


class Player:
    """A camera that plays whatever pose is set and can be unplugged."""

    identity = "usb:real"

    def __init__(self):
        self.turn, self.unplugged, self.crash = 0, False, False
        self.live = 0.95

    def __call__(self, expected=None):
        if expected not in (None, self.identity):
            raise CameraChanged("other camera")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def frames(self):
        pose, since, i = 0, 0, 0
        while True:
            time.sleep(0.002)
            if self.unplugged:
                raise CameraError("unplugged")
            if self.crash:
                raise ValueError("unexpected")
            if pose != self.turn:
                pose, since = self.turn, i
            yaw = 0.35 * pose if i - since > 6 else 0
            yield 100 + i * 0.05, next(film([Shot(yaw=yaw, live=self.live)]))[1]
            i += 1


@pytest.fixture
def rig(tmp_path, monkeypatch):
    if os.getuid() != 0:
        pytest.skip("the service only talks to root")
    monkeypatch.setattr(daemon_module, "at_the_console", lambda *_: True)
    cam = Player()
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, FakeVision(), b"k" * 32, cam)
    d.store.save(Profile("root", "arcface", [Template(ME, "default", 1.0)], camera="usb:real",
                         extra=True))
    d.lockout.password_ok("root")
    threading.Thread(target=d.run, daemon=True).start()
    while not (tmp_path / "sima.sock").exists():
        time.sleep(0.01)
    time.sleep(0.1)
    return d, cam


def ask(d, line):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(20)
    s.connect(str(d.cfg.socket_path))
    s.sendall(line)
    return s


def attempt(d, cam, on_direction):
    """One login. on_direction(connection, "left" or "right") plays the attacker."""
    cam.turn = 0
    s = ask(d, b"AUTH root sudo\n")
    try:
        for line in s.makefile():
            for side in ("LEFT", "RIGHT"):
                if side in line.upper() and on_direction(s, side.lower()) == "stop":
                    return "stopped"
            if "straight" in line:
                cam.turn = 0
            if line.startswith(("OK", "NO")):
                return line[:2]
    finally:
        s.close()


def follow(cam):
    def turn(_s, side):
        cam.turn = 1 if side == "left" else -1
    return turn


def test_the_owner_gets_in(rig):
    d, cam = rig
    assert attempt(d, cam, follow(cam)) == "OK"
    assert d.lockout.reason("root") is None


@pytest.mark.parametrize("trick", ["hang up", "unplug", "crash"])
def test_a_direction_cannot_be_declined(rig, trick):
    d, cam = rig

    def dodge(_s, _side):
        cam.unplugged, cam.crash = trick == "unplug", trick == "crash"
        return "stop" if trick == "hang up" else None
    attempt(d, cam, dodge)
    for _ in range(100):
        if d.lockout.reason("root") == "locked":
            break
        time.sleep(0.02)
    cam.unplugged = cam.crash = False
    assert d.lockout.reason("root") == "locked"
    assert attempt(d, cam, follow(cam)) == "NO"


def test_a_crash_after_the_direction_locks(tmp_path):
    before = Lockout(tmp_path, 5, True, 72)
    before.password_ok("u")
    before.challenged("u")
    assert before.reason("u") is None
    assert Lockout(tmp_path, 5, True, 72).reason("u") == "locked"
    before.succeeded("u")
    assert Lockout(tmp_path, 5, True, 72).reason("u") is None


def test_another_camera_is_refused(rig):
    d, cam = rig
    cam.identity = "usb:fake"
    assert attempt(d, cam, follow(cam)) == "NO"


def test_profile_without_a_camera_needs_the_password(rig, monkeypatch):
    d, cam = rig
    p = d.store.load("root")
    p.camera = None
    d.store.save(p)
    s = ask(d, b"AUTH root sudo\n")
    token = s.makefile().read().split("NO ")[1].strip()
    monkeypatch.setattr(daemon_module, "select_camera", lambda *_: ("video0", "usb:real"))
    assert ask(d, f"CONFIRM root {token}\n".encode()).makefile().read() == "OK\n"
    assert d.store.load("root").camera == "usb:real"
    assert attempt(d, cam, follow(cam)) == "OK"


def test_nothing_is_learned_without_the_password(rig):
    d, cam = rig
    assert attempt(d, cam, follow(cam)) == "OK"
    assert not d.store.load("root").learned


def test_garbage_does_not_stop_the_service(rig):
    d, cam = rig
    rng = np.random.default_rng(5)
    lines = [b"\n", b"AUTH\n", b"AUTH root\n", b"AUTH ../x sudo\n", b"AUTH root a/b\n",
             b"__INIT__ root\n", b"HANDLE root\n", b"CONFIRM root x\n", b"AUTH root sudo x y\n",
             b"CONFIRM root " + b"0" * 600 + b"\n", b"\xff\xfe\n", b"ENROLL root learned 0\n"]
    lines += [rng.bytes(int(rng.integers(1, 700))) + b"\n" for _ in range(200)]
    for line in lines:
        s = ask(d, line)
        s.shutdown(socket.SHUT_WR)
        try:
            assert not s.recv(100).startswith(b"OK")
        except ConnectionResetError:
            pass  # closed with unread bytes
        s.close()
    assert attempt(d, cam, follow(cam)) == "OK"


def test_extra_security_is_a_choice(rig):
    d, cam = rig
    sides = []
    assert ask(d, b"EXTRA root off\n").makefile().read().endswith("OK\n")
    assert attempt(d, cam, lambda _s, side: sides.append(side)) == "OK" and not sides
    assert ask(d, b"EXTRA root maybe\n").makefile().read().endswith("NO\n")
    assert ask(d, b"EXTRA nobody on\n").makefile().read().endswith("NO\n")
    assert ask(d, b"EXTRA root on\n").makefile().read().endswith("OK\n")
    assert d.store.load("root").extra
    assert attempt(d, cam, lambda s, side: sides.append(side) or follow(cam)(s, side)) == "OK"
    assert len(sides) == 2


def test_a_picture_and_hanging_up_locks_in_the_end(rig):
    d, cam = rig
    ask(d, b"EXTRA root off\n").makefile().read()
    cam.live = 0.1
    tries = 0
    # A slow machine may not have seen enough yet when we hang up.
    while tries < 40 and d.lockout.reason("root") != "locked":
        tries += 1
        s = ask(d, b"AUTH root sudo\n")
        time.sleep(0.4)
        s.close()
        time.sleep(0.3)
    assert d.lockout.reason("root") == "locked" and tries >= d.cfg.max_failures


# -- cameras --------------------------------------------------------------

def fake_sysfs(tmp_path, *devices):
    links = tmp_path / "class"
    links.mkdir()
    for i, (kind, serial, port) in enumerate(devices):
        if kind == "virtual":
            node = tmp_path / f"devices/virtual/video4linux/video{i}"
            node.mkdir(parents=True)
            (node / "device").symlink_to(tmp_path)
        else:
            usb = tmp_path / f"devices/pci0/usb1/{port}"
            node = usb / f"{port}:1.0/video4linux/video{i}"
            node.mkdir(parents=True)
            for name, text in (("idVendor", "046d"), ("idProduct", "082d"), ("serial", serial)):
                (usb / name).write_text(text + "\n")
            (node / "device").symlink_to(usb / f"{port}:1.0")
        (node / "index").write_text("0\n")
        (links / f"video{i}").symlink_to(node)
    return links


def test_camera_identity(tmp_path):
    s = fake_sysfs(tmp_path, ("virtual", "", ""), ("usb", "AAA", "1-4"), ("usb", "AAA", "1-2"),
                   ("usb", "BBB", "1-3"))
    assert identify("video0", s) is None  # v4l2loopback
    assert [c[0] for c in cameras(s)] == ["video1", "video2", "video3"]
    mine = "usb:046d:082d:AAA@1-4"
    assert select("auto", None, s) == ("video1", mine)
    assert select("auto", mine, s) == ("video1", mine)
    with pytest.raises(CameraChanged):  # same model and serial, other socket
        select("/dev/video2", mine, s)
    with pytest.raises(CameraChanged):
        select("auto", "usb:046d:082d:CCC@1-4", s)
    with pytest.raises(CameraError):
        select("/dev/video0", None, s)


# -- remote logins --------------------------------------------------------

LOCAL = "UID=1000\nREMOTE=0\nACTIVE=1\nCLASS=user\n"
SSH = "UID=1000\nREMOTE=1\nACTIVE=1\nCLASS=user\n"
MANAGER = "UID=1000\nREMOTE=0\nACTIVE=1\nCLASS=manager\n"


@pytest.mark.parametrize("sessions, own, service, allowed", [
    ({"2": LOCAL}, "2", "sudo", True),
    ({"2": LOCAL}, "4294967295", "sudo", True),        # terminal started by the desktop
    ({"2": LOCAL, "3": MANAGER}, "3", "sudo", True),
    ({"2": LOCAL, "5": SSH}, "2", "sudo", True),
    ({"2": LOCAL, "5": SSH}, "5", "sudo", False),
    ({"2": LOCAL, "5": SSH}, "4294967295", "sudo", False),  # systemd-run --user over ssh
    ({"2": LOCAL, "3": MANAGER, "5": SSH}, "3", "sudo", False),
    ({"5": SSH}, "5", "sudo", False),
    ({}, "4294967295", "sudo", False),
    ({"2": LOCAL.replace("ACTIVE=1", "ACTIVE=0")}, "2", "sudo", False),
    ({"2": LOCAL.replace("1000", "1001")}, "2", "sudo", False),
    ({}, "4294967295", "gdm-password", True),
])
def test_only_from_the_console(tmp_path, sessions, own, service, allowed):
    for name, text in sessions.items():
        (tmp_path / name).write_text(text)
    os.mkfifo(tmp_path / "2.ref")  # Ubuntu 24.04 and Debian 13 have these
    proc = tmp_path / "proc/77"
    proc.mkdir(parents=True)
    (proc / "sessionid").write_text(own)
    assert at_the_console(service, 1000, 77, tmp_path / "proc", tmp_path) is allowed


def test_missing_information_means_no(tmp_path):
    assert not at_the_console("sudo", 1000, 77, tmp_path, tmp_path / "nothing")


# -- the PAM module against a hostile service -----------------------------

@pytest.mark.skipif(not shutil.which("cc") or os.getuid() != 0, reason="needs cc and root")
def test_pam_module_against_a_hostile_service(tmp_path):
    exe, path = tmp_path / "harness", tmp_path / "s"
    subprocess.run(["cc", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    f'-DSIMA_SOCKET="{path}"', "-o", exe, ROOT / "tests/pam_harness.c"], check=True)
    rng = np.random.default_rng(9)
    say = [b"", b"\n", b"OK", b"ok\n", b"OK \n", b" OK\n", b"NO\n", b"NO \n", b"MSG\n",
           b"MSG %s%n%x\nNO x\n", b"MSG " + b"A" * 5000, b"NO " + b"B" * 508 + b"\n",
           b"NO " + b"C" * 507 + b"\n", b"MSG a\n" * 2000 + b"NO y\n"]
    say += [rng.bytes(int(rng.integers(1, 1200))) for _ in range(150)]
    say.append(b"OK\n")
    current = [b""]
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(path))
    server.listen(8)

    def serve():
        while True:
            with server.accept()[0] as c:
                login = c.recv(600).startswith(b"AUTH")
                try:
                    c.sendall(current[0] if login else b"OK\n")
                except OSError:
                    pass  # the module has heard enough
    threading.Thread(target=serve, daemon=True).start()
    for answer in say:
        current[0] = answer
        r = subprocess.run([exe], capture_output=True, text=True, timeout=20)
        assert r.returncode in (0, 1), r.stderr[-800:]
        assert (r.returncode == 0) == (answer == b"OK\n"), answer[:40]


@pytest.mark.skipif(not shutil.which("cc"), reason="needs cc")
def test_pam_module_ignores_other_computers(tmp_path):
    exe = tmp_path / "harness"
    subprocess.run(["cc", '-DSIMA_SOCKET="/nonexistent"', "-DPRINT_LOCAL", "-o", exe,
                    ROOT / "tests/pam_harness.c"], check=True)

    def local(host, service="sudo"):
        return subprocess.run([exe], env={"RHOST": host, "SERVICE": service}).returncode == 0
    assert local("") and local("localhost") and local(socket.gethostname())
    assert not local("evil.example") and not local("192.0.2.7")
    assert not local("", "a b") and not local("", "x" * 40) and not local("", "")
