import numpy as np
import pytest

from sima import cli, pamconf
from sima.store import Lockout, Profile, Store, StoreError, Template

V = np.full(512, 512 ** -0.5, np.float32)
GDM = """auth     [success=done ignore=ignore default=bad] pam_selinux_permit.so
auth        sufficient    pam_howdy.so
auth        substack      password-auth
auth        optional      pam_gnome_keyring.so
account     required      pam_nologin.so
account     include       password-auth
"""


def test_roundtrip_and_tamper(tmp_path):
    s = Store(tmp_path, b"k" * 32, "arcface")
    s.save(Profile("can", "arcface", [Template(V, "default", 1.0)]))
    assert np.array_equal(s.load("can").enrolled[0].vector, V)
    f = tmp_path / "can.face"
    assert f.stat().st_mode & 0o777 == 0o600 and V.tobytes() not in f.read_bytes()
    (tmp_path / "root.face").write_bytes(f.read_bytes())  # someone else's face as root's
    with pytest.raises(StoreError):
        s.load("root")
    with pytest.raises(StoreError):
        Store(tmp_path, b"x" * 32, "arcface").load("can")
    for bad in ("../x", "a/b", "", "a b"):
        with pytest.raises(StoreError):
            s.load(bad)


def test_lockout(tmp_path):
    lo = Lockout(tmp_path, 3, True, 72)
    assert lo.reason("u") == "password_due"
    lo.password_ok("u")
    assert lo.reason("u") is None
    for _ in range(3):
        lo.failed("u")
    assert Lockout(tmp_path, 3, True, 72).reason("u") == "locked"  # survives a restart
    lo.password_ok("u")
    lo.failed("u", lock=True)
    assert lo.reason("u") == "locked"
    lo.password_ok("u")
    lo._now = lambda: Lockout._now() + 73 * 3600
    assert lo.reason("u") == "password_due"


def test_pam_edit_is_reversible(tmp_path):
    f = tmp_path / "gdm-password"
    f.write_text(GDM)
    assert pamconf.edit("gdm-password", True, tmp_path)
    lines = f.read_text().splitlines()
    assert "pam_selinux_permit" in lines[0] and lines[1].startswith(pamconf.OFF)
    assert lines[2] == pamconf.AUTH
    assert lines[5] == pamconf.ACCOUNT
    assert not pamconf.edit("gdm-password", True, tmp_path)  # idempotent
    assert pamconf.edit("gdm-password", False, tmp_path)
    assert f.read_text() == GDM


def test_debian_includes():
    lines = pamconf.add("#%PAM-1.0\n@include common-auth\n@include common-account\n").splitlines()
    assert lines[1:] == [pamconf.AUTH, "@include common-auth",
                         pamconf.ACCOUNT, "@include common-account"]


def test_login_indicator_keeps_the_stock_profile(tmp_path):
    stock, dconf = tmp_path / "stock", tmp_path / "dconf"
    keys, profile = dconf / "db/gdm.d/90-sima", dconf / "profile/gdm"
    stock.write_text("user-db:user\nsystem-db:gdm\nfile-db:/x\n")
    cli.set_login_indicator(True, dconf, stock)
    assert keys.exists() and not profile.exists()
    stock.write_text("user-db:user\nfile-db:/x\n")
    cli.set_login_indicator(True, dconf, stock)
    assert profile.read_text() == cli.MARK + "user-db:user\nsystem-db:gdm\nfile-db:/x\n"
    cli.set_login_indicator(False, dconf, stock)
    assert not keys.exists() and not profile.exists()
    profile.write_text("user-db:user\n")
    with pytest.raises(ValueError):
        cli.set_login_indicator(True, dconf, stock)
    assert profile.read_text() == "user-db:user\n"


def test_debian_gdm_keeps_its_checks():
    text = ("#%PAM-1.0\nauth requisite pam_nologin.so\n"
            "auth required pam_succeed_if.so user != root quiet_success\n"
            "@include common-auth\nauth optional pam_gnome_keyring.so\n@include common-account\n")
    lines = pamconf.add(text).splitlines()
    assert lines.index(pamconf.AUTH) == 3 and lines[4] == "@include common-auth"
    assert pamconf.remove("\n".join(lines)) == text
