"""simad: owns the camera, the models and the templates.

Protocol (one request per connection, UTF-8 lines, root peers only):

    AUTH <user> <service>  -> MSG <text>* then OK | NO <token>
    CONFIRM <user> <token> -> OK | NO       password was correct, sent by pam_sima
    ENROLL <user> <label> <force 0|1> [ui]  also sends EVT <json> when ui is given
    TEST <user>, LIST <user>,
    POSTURE <user> on <minutes> | off | now
    AWAY <user> on <minutes> | off | now
    CAMERA <user> trust | show
    EXTRA <user> on | off
    REMOVE <user> <label>, FORGET <user>, WIPE <user>, STATUS <user>
"""
from __future__ import annotations

import base64
import json
import logging
import os
import pwd
import re
import secrets
import select
import signal
import socket
import struct
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from . import config, engine, posture
from .camera import Camera, CameraChanged, CameraError
from .camera import select as select_camera
from .files import USER_RE, write_atomic
from .messages import Messages
from .presence import SCREENS, at_the_console
from .status import LOCK_IN, Status
from .store import Lockout, Profile, Store, StoreError, Template, load_key
from .view import View

log = logging.getLogger("simad")
TOKEN_LIFETIME = 180.0
SERVICE_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")
# What the camera saw, and what is shown instead of locking.
STAYS_OPEN = {"here": "away_here", "moved": "away_moved", "unclear": "away_unclear"}
QUIET = 31  # seconds without input the extension waits for, see BUSY in extension.js
COMMANDS = ("auth", "confirm", "enroll", "test", "list", "remove", "forget", "wipe", "status",
            "posture", "away", "camera", "extra")
LABEL_RE = re.compile(r"[\w.-]{1,32}")


def notify(state: str) -> None:
    address = os.environ.get("NOTIFY_SOCKET")
    if address:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.connect("\0" + address[1:] if address[0] == "@" else address)
            s.send(state.encode())


class Client:
    def __init__(self, conn: socket.socket):
        self.conn = conn
        self.pid, self.uid, _ = struct.unpack(
            "3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))

    def send(self, line: str) -> None:
        self.conn.sendall(line.replace("\n", " ").encode() + b"\n")

    def say(self, text: str) -> None:
        self.send("MSG " + text)

    def event(self, **data: object) -> None:
        self.send("EVT " + json.dumps(data))

    def gone(self) -> bool:
        # poll() rather than MSG_DONTWAIT: Python waits out the socket timeout first.
        p = select.poll()
        p.register(self.conn, select.POLLIN | select.POLLHUP)
        return bool(p.poll(0))  # clients send nothing after the request


class Daemon:
    def __init__(self, cfg: config.Config, vision, key: bytes, camera=None):
        self.cfg, self.vision = cfg, vision
        self.store = Store(cfg.state_dir, key, cfg.recognizer)
        self.lockout = Lockout(cfg.run_dir, cfg.max_failures, cfg.password_after_boot,
                               cfg.password_max_age_hours)
        self.text = Messages(cfg.language)
        self.status = Status(cfg.run_dir)
        self.camera = camera or (
            lambda expected=None: Camera(cfg.camera, cfg.width, cfg.height, expected))
        self._camera_lock = threading.Lock()
        self._camera_wanted = 0  # requests waiting while the posture check looks
        self._posture_due: dict[str, float] = {}
        self._posture_bad: dict[str, int] = {}
        self._away_due: dict[str, float] = {}
        self._away_missing: dict[str, int] = {}
        self._views: dict[str, View] = {}  # what the camera sees behind each user
        self._lock = threading.RLock()  # guards store, lockout and tokens
        self._tokens: dict[str, tuple[str, float, np.ndarray | None]] = {}

    # -- requests ---------------------------------------------------------

    def handle(self, client: Client) -> None:
        if client.uid != 0:
            return client.send("NO")
        client.conn.settimeout(5)
        parts = client.conn.makefile("r", encoding="utf-8").readline(512).split()
        if len(parts) < 2 or not USER_RE.fullmatch(parts[1]):
            return client.send("NO")
        command = parts[0].lower()
        if command not in COMMANDS:
            return client.send("NO")
        handler = getattr(self, "do_" + command)
        try:
            handler(client, *parts[1:])
        except TypeError:
            log.exception("bad request")
            client.send("NO")
        except StoreError as e:
            log.error("%s", e)
            client.say(str(e))
            client.send("NO")

    def _frames(self, client: Client, expected: str | None = None,
                used: Callable[[str], None] = lambda _identity: None):
        """Camera frames that stop as soon as the client hangs up."""
        self._camera_wanted += 1
        try:
            if not self._camera_lock.acquire(timeout=4):
                raise CameraError("camera is busy")
        finally:
            self._camera_wanted -= 1
        try:
            with self.camera(expected) as cam:
                used(cam.identity)
                for item in cam.frames():
                    if client.gone():
                        raise engine.Cancelled
                    yield item
        finally:
            self._camera_lock.release()

    def do_auth(self, client: Client, user: str, service: str) -> None:
        if not SERVICE_RE.fullmatch(service):
            return client.send("NO")
        with self._lock:
            profile = self.store.load(user)
            blocked = self.lockout.reason(user)
        if not profile.enrolled:
            return client.send("NO")
        if not at_the_console(service, pwd.getpwnam(user).pw_uid, client.pid):
            log.info("auth user=%s service=%s refused: not at the console", user, service)
            return client.send("NO")
        login = service.startswith(SCREENS)
        challenged = False

        def tell(key: str) -> None:
            nonlocal challenged
            if key in ("left", "right") and not challenged:
                challenged = True
                with self._lock:
                    self.lockout.challenged(user)
            # Say who is asking, so that an unexpected request stands out.
            text = self.text(key) if login else f"{service}: {self.text(key)}"
            self.status.show(user, key, text, login)
            client.say(self.text(key))

        # Profiles from before cameras were tied to them need the password once.
        blocked = blocked or (None if profile.camera else "password_due")
        if blocked:
            log.info("auth user=%s service=%s result=%s", user, service, blocked)
            tell(blocked)
            return client.send("NO " + self._issue(user, None))

        frames = self._frames(client, profile.camera)
        gone = False
        try:
            tell("look")
            r = engine.authenticate(frames, self.vision, profile, self.cfg, tell)
        except CameraChanged:
            r = engine.Result(False, "camera_changed")
        except CameraError as e:
            log.warning("%s", e)
            r = engine.Result(False, "camera", counts=getattr(e, "spoofed", False))
        except (engine.Cancelled, OSError) as e:
            r = engine.Result(False, "cancelled", counts=getattr(e, "spoofed", False))
            gone = True
        except Exception:
            log.exception("face unlock failed")
            r = engine.Result(False, "camera")
        finally:
            frames.close()
        if challenged and not r.ok:
            # Hanging up or unplugging the camera must not buy another direction.
            r.counts = r.lock = True
        log.info("auth user=%s service=%s result=%s score=%.3f liveness=%.3f",
                 user, service, r.reason, r.score, r.liveness)
        with self._lock:
            # Another request may have locked the account while this one ran.
            if r.ok and not self.lockout.reason(user):
                self.lockout.succeeded(user)
                if r.template is not None and r.template.label == "learned":
                    self._touch(user, r.template)
                self.status.show(user, "ok", self.text("ok"), login)
                return client.send("OK")
            if r.counts:
                self.lockout.failed(user, r.lock)
        if gone:
            return self.status.show(user, "cancelled", "", login)
        tell("locked" if r.ok else r.reason)
        client.send("NO " + self._issue(user, r.candidate if self.cfg.learn else None))

    def _touch(self, user: str, used: Template) -> None:
        profile = self.store.load(user)
        for t in profile.learned:
            if np.array_equal(t.vector, used.vector):
                t.used = time.time()
                self.store.save(profile)

    def _issue(self, user: str, candidate: np.ndarray | None) -> str:
        now = time.monotonic()
        with self._lock:
            self._tokens = {k: v for k, v in self._tokens.items() if v[1] > now}
            while len(self._tokens) >= 32:
                del self._tokens[next(iter(self._tokens))]
            token = secrets.token_hex(16)
            self._tokens[token] = user, now + TOKEN_LIFETIME, candidate
        return token

    def do_confirm(self, client: Client, user: str, token: str) -> None:
        with self._lock:
            owner, expires, candidate = self._tokens.pop(token, ("", 0.0, None))
            if owner != user or expires < time.monotonic():
                return client.send("NO")
            self.lockout.password_ok(user)
            profile = self.store.load(user)
            if profile.enrolled and not profile.camera:
                self._trust_camera(profile)
            if candidate is not None:
                if profile.learn(candidate, self.cfg.learn_floor, self.cfg.max_learned):
                    self.store.save(profile)
                    log.info("learned a new look for user=%s", user)
        client.send("OK")

    def _trust_camera(self, profile: Profile) -> bool:
        try:
            profile.camera = select_camera(self.cfg.camera, None)[1]
        except CameraError:
            return False
        self.store.save(profile)
        log.info("user=%s now uses camera %s", profile.user, profile.camera)
        return True

    def do_camera(self, client: Client, user: str, action: str) -> None:
        with self._lock:
            profile = self.store.load(user)
            if not profile.enrolled or action not in ("trust", "show"):
                return client.send("NO")
            if action == "trust" and not self._trust_camera(profile):
                client.say("No camera found")
                return client.send("NO")
        client.say(profile.camera or "No camera is tied to this profile yet")
        client.send("OK")

    @staticmethod
    def _preview(frames, client: Client):
        """Pass frames through and send a small mirrored copy of each."""
        sent = 0.0
        for now, image in frames:
            if now - sent >= 0.07:
                sent = now
                h, w = image.shape[:2]
                side = min(h, w)
                square = image[(h - side) // 2:, (w - side) // 2:][:side, :side]
                small = cv2.flip(cv2.resize(square, (320, 320), interpolation=cv2.INTER_AREA), 1)
                _, jpeg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])
                client.event(frame=base64.b64encode(jpeg).decode())
            yield now, image

    def do_enroll(self, client: Client, user: str, label: str, force: str, ui: str = "") -> None:
        if not LABEL_RE.fullmatch(label) or label == "learned":
            client.say("Labels use letters, digits, '.', '_' or '-'; 'learned' is reserved")
            return client.send("NO")
        with self._lock:
            expected = self.store.load(user).camera
        identity = ""

        def used(camera: str) -> None:
            nonlocal identity
            identity = camera
        frames = self._frames(client, expected, used)
        source = self._preview(frames, client) if ui else frames

        def progress(done: list[float]) -> None:
            if ui:
                client.event(progress=done)

        try:
            e = engine.enroll(source, self.vision, lambda key: client.say(self.text(key)), progress)
        except CameraChanged:
            client.say(self.text("camera_changed"))
            client.say("sudo sima camera trust")
            return client.send("NO")
        except CameraError as err:
            client.say(str(err))
            return client.send("NO")
        except (engine.Cancelled, OSError):
            return None
        finally:
            source.close()
            frames.close()
        if isinstance(e, str):
            client.say(self.text("enroll_lost" if e == "lost" else "enroll_failed"))
            return client.send("NO")
        with self._lock:
            p = self.store.load(user)
            score = p.anchor_score(e.vectors[0])
            if p.enrolled and score < self.cfg.learn_floor and force != "1":
                client.say(self.text("enroll_other"))
                return client.send("NO")
            p.enrolled = [t for t in p.enrolled if t.label != label]
            now = time.time()
            p.enrolled += [Template(v, label, now, now) for v in e.vectors]
            p.camera = p.camera or identity
            self.store.save(p)
        self.publish(user)
        if not ui:
            client.say(f"{label}: liveness {e.liveness:.2f}, light {e.light:.0f}/255")
        if e.liveness < self.cfg.liveness_threshold:
            client.say(self.text("enroll_weak"))
        client.send("OK")

    def do_test(self, client: Client, user: str) -> None:
        """Stream measurements for 15 seconds. Never grants anything."""
        with self._lock:
            profile = self.store.load(user)
        frames = self._frames(client)
        start = time.monotonic()
        try:
            for now, image in frames:
                if now - start > 15:
                    break
                faces = self.vision.detect(image)
                if not faces:
                    client.say("no face")
                    continue
                f = faces[0]
                crop = engine.align(image, f.landmarks)
                score, t = profile.match(self.vision.embed(crop))
                light, sharp = engine.quality(crop)
                client.say(f"match {score:5.2f} (needs {self.cfg.match_threshold:.2f}, "
                           f"{t.label if t else '-'})  "
                           f"live {self.vision.liveness(image, f):4.2f}  turn {f.yaw:+5.2f}  "
                           f"light {light:3.0f}  sharp {sharp:4.0f}  "
                           f"{engine.usable(f, crop) or 'good'}")
        except CameraError as e:
            client.say(str(e))
            return client.send("NO")
        except engine.Cancelled:
            return None
        finally:
            frames.close()
        client.send("OK")

    def do_list(self, client: Client, user: str) -> None:
        with self._lock:
            p = self.store.load(user)
        for label in dict.fromkeys(t.label for t in p.enrolled):
            ts = [t for t in p.enrolled if t.label == label]
            day = time.strftime("%Y-%m-%d", time.localtime(ts[0].added))
            client.say(f"{label:<20} enrolled {day}, {len(ts)} poses")
        for t in p.learned:
            client.say(f"{'(learned)':<20} added    "
                       f"{time.strftime('%Y-%m-%d', time.localtime(t.added))}")
        client.send("OK")

    def do_remove(self, client: Client, user: str, label: str) -> None:
        with self._lock:
            p = self.store.load(user)
            keep = [t for t in p.enrolled if t.label != label]
            if len(keep) == len(p.enrolled):
                client.say(f"No enrollment called '{label}'")
                return client.send("NO")
            # Looks learned from a removed enrollment must not outlive it.
            p.enrolled = keep
            p.learned = [t for t in p.learned
                         if p.anchor_score(t.vector) >= self.cfg.learn_floor]
            self.store.save(p) if keep else self.store.delete(user)
        self.publish(user)
        client.send("OK")

    def do_forget(self, client: Client, user: str) -> None:
        with self._lock:
            p = self.store.load(user)
            p.learned = []
            if p.enrolled:
                self.store.save(p)
        client.send("OK")

    def do_wipe(self, client: Client, user: str) -> None:
        with self._lock:
            self.store.delete(user)
            posture.path(self.cfg, user).unlink(missing_ok=True)
            posture.away_path(self.cfg, user).unlink(missing_ok=True)
        self.publish(user)
        client.send("OK")

    def do_status(self, client: Client, user: str) -> None:
        with self._lock:
            p, reason = self.store.load(user), self.lockout.reason(user)
        client.say(f"recognizer {self.cfg.recognizer}, {len(p.enrolled)} enrolled and "
                   f"{len(p.learned)} learned templates")
        try:
            camera = select_camera(self.cfg.camera, p.camera)[1]
            client.say(f"camera {camera}" + ("" if p.camera else " (used after the next password)"))
        except CameraChanged:
            client.say(f"camera missing: {p.camera}. For a new one: sudo sima camera trust")
        except CameraError as e:
            client.say(str(e))
        idle = self.status.idle(user)
        if idle is not None and posture.load_away(self.cfg, user):
            client.say(f"mouse or keyboard last used {idle / 60:.0f} min ago")
        client.say("extra security (head turns) " + ("on" if p.extra else "off"))
        client.say("face unlock " + ("ready" if not reason else self.text(reason)))
        client.send("OK")

    def do_extra(self, client: Client, user: str, action: str) -> None:
        """Whether a random head turn is asked for on top of the face."""
        with self._lock:
            profile = self.store.load(user)
            if action not in ("on", "off") or not profile.enrolled:
                client.say(self.text("extra_no_face"))
                return client.send("NO")
            profile.extra = action == "on"
            self.store.save(profile)
        log.info("extra security %s for user=%s", action, user)
        self.publish(user)
        client.say(self.text("extra_" + action))
        client.send("OK")

    # -- helpers that look now and then ----------------------------------

    def publish(self, user: str) -> None:
        saved = posture.load(self.cfg, user)
        try:
            profile = self.store.load(user)
        except StoreError:
            profile = Profile(user, "")
        enrolled = len({t.label for t in profile.enrolled})
        self.status.settings(user, enrolled=enrolled, extra=profile.extra,
                             posture=saved and saved.minutes,
                             away=posture.load_away(self.cfg, user))
        self.status.watch_input(user)

    @staticmethod
    def _minutes(text: str) -> float:
        return min(120.0, max(1.0, float(text)))

    def _somebody(self, user: str) -> str:
        return self._watch(user, lambda frames, view, stop: posture.presence(
            frames, self.vision, stop, view), "unclear")

    def _watch(self, user: str, look: Callable, busy: str) -> str:
        """`busy` is the answer if the camera is in use, for example in a video call."""
        with self._lock:
            expected = self.store.load(user).camera
        if not self._camera_lock.acquire(blocking=False):
            return busy
        try:
            with self.camera(expected) as cam:
                return look(cam.frames(), self._views.setdefault(user, View()),
                            lambda: self._camera_wanted > 0)
        except CameraError:
            return busy
        finally:
            self._camera_lock.release()

    def do_away(self, client: Client, user: str, action: str, minutes: str = "20") -> None:
        path = posture.away_path(self.cfg, user)
        if action == "on":
            every = self._minutes(minutes)
            write_atomic(path, str(every).encode())
            self._away_due[user] = time.monotonic() + every * 60
        elif action == "off":
            path.unlink(missing_ok=True)
        elif action == "now":
            key = STAYS_OPEN.get(self._somebody(user), "away")
            if key == "away":
                client.say(self.text(key))
                client.say(self.text("away_test"))
                if key := self._lock_unless_somebody_comes(user, test=True):
                    client.say(self.text(key))
            else:
                self.status.show(user, key, self.text(key))
                client.say(self.text(key))
        else:
            return client.send("NO")
        self.publish(user)
        return client.send("OK")

    def _lock_unless_somebody_comes(self, user: str, test: bool = False) -> str | None:
        """The extension counts down and locks. The camera keeps looking until then.

        `test`: count down although a key was just pressed. Returns why it was stopped.
        """
        self.status.show(user, "away", self.text("away"), test=test,
                         stay=self.text("away_stay"), failed=self.text("away_failed"))
        # The extension may first wait for the mouse and keyboard to be quiet.
        seconds = LOCK_IN if test else QUIET + LOCK_IN
        asked = 0.0

        def look(frames, view, stop):
            def done() -> bool:
                nonlocal asked
                if time.monotonic() - asked > 1:
                    asked = time.monotonic()
                    if user not in posture.present_users():
                        return True  # locked
                return stop()
            return posture.guard(frames, self.vision, view, seconds, done)
        key = STAYS_OPEN.get(self._watch(user, look, "nobody"))
        if key:
            log.info("countdown stopped user=%s reason=%s", user, key)
            self.status.show(user, key, self.text(key), stop=True)
        return key

    def away_step(self, now: float, present: set[str]) -> None:
        """No mouse or keyboard, then two empty looks 20 seconds apart, then lock."""
        for user in set(self._away_due) - present:
            del self._away_due[user]  # locked or logged out: start over afterwards
        for user in present:
            minutes = posture.load_away(self.cfg, user)
            if minutes is None:
                self._away_due.pop(user, None)
                continue
            if user not in self._views:
                # Learn what the camera normally sees while somebody is still there.
                self._somebody(user)
                self._views.setdefault(user, View())
            if now < self._away_due.setdefault(user, now + minutes * 60):
                continue
            if wait := posture.input_wait(self.status.idle(user), minutes):
                self._away_due[user] = now + wait  # in use, no need for the camera
                self._away_missing[user] = 0
                continue
            self._away_due[user] = now + minutes * 60
            seen = self._somebody(user)
            if seen != "nobody":
                self._away_missing[user] = 0
                if seen == "moved":
                    self.status.show(user, "away_moved", self.text("away_moved"))
                continue
            self._away_missing[user] = self._away_missing.get(user, 0) + 1
            if self._away_missing[user] < 2:
                self._away_due[user] = now + 20
                continue
            self._away_missing[user] = 0
            log.info("nobody in front of the screen of user=%s", user)
            self._lock_unless_somebody_comes(user)

    def _look(self, user: str) -> posture.Pose | None:
        """One short look. Gives way at once when a login needs the camera."""
        if not self._camera_lock.acquire(blocking=False):
            return None
        try:
            with self._lock:
                profile = self.store.load(user)

            def is_user(image, face) -> bool:
                if not profile.enrolled:
                    return True
                v = self.vision.embed(engine.align(image, face.landmarks))
                return profile.match(v)[0] >= self.cfg.learn_floor
            with self.camera(profile.camera) as cam:
                return posture.look(cam.frames(), self.vision, is_user,
                                    lambda: self._camera_wanted > 0)
        finally:
            self._camera_lock.release()

    def do_posture(self, client: Client, user: str, action: str, minutes: str = "5") -> None:
        if action == "off":
            posture.path(self.cfg, user).unlink(missing_ok=True)
            self.publish(user)
            return client.send("OK")
        saved = posture.load(self.cfg, user)
        if action == "now" and saved is None:
            client.say(self.text("posture_off"))
            return client.send("NO")
        if action == "on":
            client.say(self.text("posture_learn"))
            self.status.show(user, "posture_learn", self.text("posture_learn"))
            time.sleep(3)  # time to actually do it
        try:
            pose = self._look(user)
        except CameraError as e:
            client.say(str(e))
            return client.send("NO")
        if (pose is None and action == "now" and posture.load_away(self.cfg, user) is not None
                and self._somebody(user) == "nobody"):
            client.say(self.text("away"))
            client.say(self.text("away_test"))
            if key := self._lock_unless_somebody_comes(user, test=True):
                client.say(self.text(key))
            return client.send("OK")
        if pose is None:
            client.say(self.text("posture_unseen"))
            self.status.show(user, "posture_unseen", self.text("posture_unseen"))
            return client.send("NO")
        if action == "on":
            every = self._minutes(minutes)
            saved = posture.Settings(pose, every)
            posture.save(self.cfg, user, saved)
            self._posture_due[user] = time.monotonic() + every * 60
            self.publish(user)
        key = posture.judge(pose, saved.upright, self.cfg) or "posture_good"
        self.status.show(user, key, self.text(key))
        u = saved.upright
        client.say(f"{self.text(key)}  (sunk {(pose.y - u.y) / u.size:+.2f}, "
                   f"closer {pose.size / u.size - 1:+.2f}, tilt {pose.roll - u.roll:+.0f})")
        return client.send("OK")

    def _empty_chair(self, user: str, minutes: float) -> bool:
        """The posture check saw nobody. Is that a reason to lock, too?"""
        return (posture.load_away(self.cfg, user) is not None
                and not posture.input_wait(self.status.idle(user), minutes)
                and self._somebody(user) == "nobody")

    def posture_step(self, now: float, present: set[str],
                     idle: frozenset[str] | set[str] = frozenset()) -> None:
        """Check whoever is due. One bad look is checked again before warning.

        If nobody is there and automatic locking is on, count down right away. For
        `idle` sessions that is all that is done, reminders are for those who work.
        """
        for user in present | idle:
            settings = posture.load(self.cfg, user)
            if settings is None:
                self._posture_due.pop(user, None)
                continue
            pause = settings.minutes * 60
            if now < self._posture_due.setdefault(user, now + pause):
                continue
            self._posture_due[user] = now + pause
            try:
                pose = self._look(user) if user in present else None
            except CameraError:
                continue  # in a video call, for example
            if pose is None and self._empty_chair(user, settings.minutes):
                log.info("nobody seen by the posture check of user=%s", user)
                self._lock_unless_somebody_comes(user)
                self._away_due.pop(user, None)
                self._away_missing[user] = 0
            key = pose and posture.judge(pose, settings.upright, self.cfg)
            if not key:
                self._posture_bad[user] = 0
                continue
            self._posture_bad[user] = self._posture_bad.get(user, 0) + 1
            if self._posture_bad[user] < 2:
                self._posture_due[user] = now + 20
                continue
            self._posture_bad[user] = 0
            self.status.show(user, key, self.text(key))
            log.info("posture reminder for user=%s: %s", user, key)

    def _helper_loop(self) -> None:
        state = Path(self.cfg.state_dir)
        for user in {p.stem for p in state.iterdir() if p.suffix in (".face", ".posture", ".away")}:
            self.publish(user)
        while True:
            time.sleep(5)
            try:
                # Ask logind only if somebody uses this at all.
                if not any(state.glob("*.posture")) and not any(state.glob("*.away")):
                    continue
                present = posture.present_users()
                now = time.monotonic()
                resting = {u for u, idle in present.items() if idle}
                self.posture_step(now, set(present) - resting, resting)
                self.away_step(now, set(present))
            except Exception:
                log.exception("periodic check failed")

    # -- server -----------------------------------------------------------

    def _serve(self, conn: socket.socket, slots: threading.Semaphore) -> None:
        try:
            with conn:
                self.handle(Client(conn))
        except (BrokenPipeError, ConnectionResetError, TimeoutError, UnicodeDecodeError):
            pass  # hung up, or not talking our language
        except Exception:
            log.exception("request failed")  # the client sees EOF, which means no
        finally:
            slots.release()

    def run(self) -> None:
        path = self.cfg.socket_path
        path.unlink(missing_ok=True)
        slots = threading.Semaphore(8)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            old = os.umask(0o177)
            server.bind(str(path))
            os.umask(old)
            server.listen(8)
            notify("READY=1")
            threading.Thread(target=self._helper_loop, daemon=True).start()
            while True:
                conn, _ = server.accept()
                slots.acquire()
                threading.Thread(target=self._serve, args=(conn, slots), daemon=True).start()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    from .vision import Vision
    cfg = config.load()
    vision = Vision(cfg.model_dir, cfg.recognizer, cfg.threads)
    vision.warm_up()
    Daemon(cfg, vision, load_key()).run()


if __name__ == "__main__":
    main()
