"""End-to-end check: real models, real daemon, real PAM stack, recorded people.

Needs root, pamtester, the models and two clips from
https://github.com/intel-iot-devkit/sample-videos (CC BY 4.0).

    sudo python3 tests/e2e_video.py MODEL_DIR VIDEO_DIR

Creates and removes a throwaway user and /etc/pam.d/sima-e2e.
"""
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from sima.config import Config  # noqa: E402
from sima import daemon as daemon_module
from sima.daemon import Daemon  # noqa: E402
from sima.vision import Vision  # noqa: E402

USER, PASSWORD = "simae2e", "correct-horse"
FRONT, LEFT, RIGHT = (300, 340), (1470, 1530), (1340, 1378)
MILD_LEFT, MILD_RIGHT = (1482, 1493), (1346, 1360)
BOTH_SIDES = "both"


class Actor:
    """Plays clips instead of a camera and may react to the daemon's prompts."""

    identity = "usb:test"

    def __init__(self, videos):
        self.videos, self.cache, self.filter = videos, {}, None
        self.cast("female")

    def cast(self, person, obeys=True, filter=None):
        self.person, self.obeys, self.filter, self.pose = person, obeys, filter, FRONT

    def hear(self, key):
        if key.startswith("enroll_"):
            self.pose = {"enroll_left": MILD_LEFT, "enroll_right": MILD_RIGHT,
                         "enroll_again": BOTH_SIDES}.get(key, self.pose)
        elif key == "center" and self.obeys:
            self.pose = FRONT
        elif self.obeys and key in ("left", "right"):
            self.pose = LEFT if key == "left" else RIGHT

    def clip(self, span):
        if span == BOTH_SIDES:
            right, left = self.clip(MILD_RIGHT), self.clip(MILD_LEFT)
            return right + right[::-1] + left + left[::-1]
        key = self.person, span
        if key not in self.cache:
            cap = cv2.VideoCapture(str(self.videos / f"head-pose-face-detection-{self.person}.mp4"))
            cap.set(cv2.CAP_PROP_POS_FRAMES, span[0])
            self.cache[key] = [cap.read()[1] for _ in range(*span)]
        return self.cache[key]

    def __call__(self, _expected=None):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def frames(self):
        now, i, pose = 100.0, 0, self.pose
        while True:
            if pose != self.pose:
                pose, i = self.pose, 0
            clip = self.clip(pose)
            n = i % (2 * len(clip) - 2)  # play back and forth, without a cut
            image = clip[n if n < len(clip) else 2 * len(clip) - 2 - n]
            yield now, self.filter(image) if self.filter else image
            now, i = now + 1 / 12, i + 1


def main():
    models, videos = sys.argv[1:3]
    tmp = Path(tempfile.mkdtemp())
    cfg = Config(model_dir=models, state_dir=str(tmp), run_dir=str(tmp), language="en")
    daemon_module.at_the_console = lambda *_: True  # no logind here, see test_attacks.py
    actor = Actor(Path(videos))
    daemon = Daemon(cfg, Vision(models, cfg.recognizer), os.urandom(32), actor)
    text = daemon.text
    daemon.text = lambda key: (actor.hear(key), text(key))[1]
    threading.Thread(target=daemon.run, daemon=True).start()
    time.sleep(0.5)

    module = tmp / "pam_sima.so"
    subprocess.run(["cc", "-shared", "-fPIC", f'-DSIMA_SOCKET="{cfg.socket_path}"', "-o", module,
                    ROOT / "pam/pam_sima.c", "-lpam"], check=True)
    service = Path("/etc/pam.d/sima-e2e")
    service.write_text(f"auth sufficient {module}\nauth required pam_unix.so\n"
                       f"account optional {module}\naccount required pam_unix.so\n")
    subprocess.run(["useradd", "-M", USER], check=True)
    failures = []

    def login(password):
        r = subprocess.run(["pamtester", "sima-e2e", USER, "authenticate", "acct_mgmt", "setcred"],
                           input=password + "\n", capture_output=True, text=True,
                           start_new_session=True)
        out = r.stdout + r.stderr
        asked = "assword:" in out
        return r.returncode == 0, asked, " | ".join(
            x for x in re.split(r"[\n]", out) if x and "pamtester" not in x)

    def expect(name, want_ok, want_password, password="", why=""):
        ok, asked, out = login(password)
        good = ok == want_ok and asked == want_password and why in out
        failures.append(name) if not good else None
        print(f"{'PASS' if good else 'FAIL'}  {name}\n      {out}", flush=True)

    def reset():
        daemon.lockout.password_ok(USER)

    class Console:
        uid, pid = 0, os.getpid()

        def send(self, line):
            self.last = line

        def say(self, line):
            print("      " + line)

        def event(self, **_):
            pass

        def gone(self):
            return False

    try:
        subprocess.run(["chpasswd"], input=f"{USER}:{PASSWORD}", text=True, check=True)
        console = Console()
        daemon.do_enroll(console, USER, "default", "0")
        assert console.last == "OK", "enrollment failed"

        expect("after boot the password is required", True, True, PASSWORD)
        actor.cast("female")
        begin = time.monotonic()
        expect("face alone, no turns", True, False)
        print(f"      {time.monotonic() - begin:.1f} s")
        actor.cast("male")
        expect("face alone, another person", False, True, why="not recognized")

        def screen(image):
            """The owner on a phone that is held up: smaller, soft, with a pixel grid."""
            h, w = image.shape[:2]
            small = cv2.resize(image, None, fx=0.75, fy=0.75).astype(np.float32)
            y, x = np.mgrid[:small.shape[0], :small.shape[1]]
            small *= (1.1 + 0.05 * np.sin(2.1 * x) + 0.05 * np.sin(1.9 * y))[..., None]
            out = np.full_like(image, 50)
            t, s = (h - small.shape[0]) // 2, (w - small.shape[1]) // 2
            out[t:t + small.shape[0], s:s + small.shape[1]] = np.clip(small, 0, 255)
            return out
        reset()
        actor.cast("female", filter=screen)
        expect("face alone, video of the owner on a phone", False, True, why="")
        reset()
        daemon.do_extra(console, USER, "on")
        for i in range(4):
            actor.cast("female")
            expect(f"owner turns as asked ({i + 1})", True, False)
        reset()
        actor.cast("male")
        expect("another person", False, True, why="not recognized")
        reset()
        actor.cast("female")
        still = actor.clip(FRONT)[0]
        actor.cast("female", obeys=False, filter=lambda _: still)
        expect("frozen picture of the owner", False, True, why="Head turn not seen")
        reset()

        t = [0]

        def swing(_):
            t[0] += 1
            h, w = still.shape[:2]
            a = np.radians(45 * np.sin(t[0] / 8)) if t[0] > 8 else 0.0
            f, pts = 2.0 * w, []
            for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
                z = f + x * np.sin(a)
                pts.append([f * x * np.cos(a) / z + w / 2, f * y / z + h / 2])
            m = cv2.getPerspectiveTransform(
                np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(pts))
            return cv2.warpPerspective(still, m, (w, h))
        actor.cast("female", obeys=False, filter=swing)
        expect("flat picture swung left and right", False, True, why="Head turn not seen")

        # A look the templates do not cover: pull them away from the live face.
        reset()
        actor.cast("female")
        profile = daemon.store.load(USER)
        rng = np.random.default_rng(3)
        for tpl in profile.enrolled:
            noise = rng.normal(size=512)
            noise -= (noise @ tpl.vector) * tpl.vector
            v = 0.37 * tpl.vector + 0.929 * noise / np.linalg.norm(noise)
            tpl.vector = (v / np.linalg.norm(v)).astype(np.float32)
        daemon.store.save(profile)
        expect("changed look, wrong password: refused", False, True, "wrong")
        expect("  ... nothing was learned", False, True, "wrong")
        assert not daemon.store.load(USER).learned
        reset()
        expect("changed look, right password", True, True, PASSWORD)
        assert len(daemon.store.load(USER).learned) == 1
        actor.cast("female")
        expect("  ... recognized from now on", True, False)
        actor.cast("male")
        expect("  ... another person still refused", False, True)

        reset()
        for _ in range(cfg.max_failures):
            actor.cast("male")
            login("")
        actor.cast("female")
        expect("locked after repeated failures", False, True, why="paused")
        expect("password unlocks it", True, True, PASSWORD)
        actor.cast("female")
        expect("  ... face works again", True, False)
    finally:
        service.unlink()
        subprocess.run(["userdel", USER])
    print("\nFAILED: " + ", ".join(failures) if failures else "\nAll scenarios passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
