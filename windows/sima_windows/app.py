"""Sima for Windows: locks the screen when nobody is there, and watches posture.

It does not sign anyone in. See README.md in this folder.
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import cv2
import pystray
from PIL import ImageTk

from sima import posture
from sima.config import Config
from sima.messages import Messages
from sima.view import View
from sima.vision import Detector

from . import system
from .checks import Reminder, Settings
from .drawing import mark, pill
from .texts import TEXT

KEY_COLOR = "#010203"  # transparent on screen
BUSY = 30              # seconds since the last input that count as "somebody is here"
COUNTDOWN = 10
STAYS_OPEN = {"here": "away_here", "moved": "away_moved", "unclear": "away_unclear"}
SETTINGS = Path(os.environ.get("APPDATA", ".")) / "Sima" / "settings.json"


def resource(name: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) / name if base else Path(__file__).parents[1] / "build" / name


class CameraError(RuntimeError):
    pass


def frames(index: int):
    camera = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    try:
        if not camera.isOpened():
            raise CameraError
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        misses = 0
        started = time.monotonic()
        while misses < 10:
            ok, image = camera.read()
            if not ok:
                misses += 1
                time.sleep(0.03)
            elif time.monotonic() - started > 0.7:  # let the exposure settle
                misses = 0
                yield time.monotonic(), image
    finally:
        camera.release()


class Overlay:
    """The pill at the top of the screen."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.window = tk.Toplevel(root, bg=KEY_COLOR)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True, "-transparentcolor", KEY_COLOR)
        self.label = tk.Label(self.window, bg=KEY_COLOR, bd=0)
        self.label.pack()
        self.scale = root.winfo_fpixels("1i") / 96
        self.job = None

    def show(self, text: str, state: str, seconds: float = 6) -> None:
        self.text, self.state = text, state
        self.start = time.monotonic()
        self.until = self.start + seconds
        self._draw()
        self.window.deiconify()

    def hide(self) -> None:
        self.until = 0

    def _draw(self) -> None:
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        now = time.monotonic()
        if now > self.until:
            self.window.withdraw()
            return
        image = pill(self.text, self.state, now - self.start, self.scale)
        # Windows allows one see-through color only, so the outline has hard edges.
        alpha = image.getchannel("A").point(lambda a: 255 if a > 127 else 0)
        flat = pill_background(image.size)
        flat.paste(image.convert("RGB"), mask=alpha)
        self.photo = ImageTk.PhotoImage(flat)
        self.label.configure(image=self.photo)
        x = (self.window.winfo_screenwidth() - image.width) // 2
        self.window.geometry(f"{image.width}x{image.height}+{x}+{round(24 * self.scale)}")
        self.job = self.root.after(50, self._draw)


def pill_background(size):
    from PIL import Image
    return Image.new("RGB", size, KEY_COLOR)


class App:
    def __init__(self, language: str, settings_path: Path = SETTINGS):
        self.t = TEXT[language]
        self.message = Messages(language)
        self.path = settings_path
        self.first = not settings_path.exists()
        self.settings = Settings.load(settings_path)
        self.learn_due: float | None = None
        self.config = Config()
        self.detector = Detector(resource("models"))
        self.camera_lock = threading.Lock()
        self.view = View()  # what the camera sees behind the user
        self.looked = False
        self.stopped = threading.Event()  # the countdown is over, one way or the other
        self.stopped.set()
        self.calls: queue.Queue = queue.Queue()
        self.away, self.posture = Reminder(), Reminder()
        self.stopping = threading.Event()

        self.root = tk.Tk()
        self.overlay = Overlay(self.root)
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._to_tray)
        self.root.after(100, self._pump)

    # -- window -----------------------------------------------------------

    def _build(self) -> None:
        t, s, root = self.t, self.settings, self.root
        root.title("Sima")
        root.resizable(False, False)
        self.icon = ImageTk.PhotoImage(mark(64))
        root.iconphoto(True, self.icon)
        ttk.Style().configure("Title.TLabel", font=("Segoe UI Semibold", 11))
        ttk.Style().configure("Sub.TLabel", foreground="#666")
        page = ttk.Frame(root, padding=22)
        page.grid()
        head = ttk.Frame(page)
        head.grid(sticky="w", pady=(0, 14))
        ttk.Label(head, image=self.icon).grid(row=0, column=0, rowspan=2, padx=(0, 14))
        ttk.Label(head, text="Sima", font=("Segoe UI Semibold", 18)).grid(
            row=0, column=1, sticky="w")
        ttk.Label(head, text=t["helpers"], style="Sub.TLabel", wraplength=360).grid(
            row=1, column=1, sticky="w")
        if self.first:
            ttk.Label(page, text=t["first"], style="Title.TLabel", wraplength=420).grid(
                sticky="w", pady=(0, 6))
        self.vars = {}
        for name, on, minutes, test in (
                ("away", s.away_on, s.away_minutes, self.try_away),
                ("posture", s.posture_on, s.posture_minutes, self.try_posture)):
            box = ttk.LabelFrame(page, padding=14)
            box.grid(sticky="ew", pady=6)
            switch, number = tk.BooleanVar(value=on), tk.IntVar(value=minutes)
            self.vars[name] = switch, number
            ttk.Checkbutton(box, text=t[name], variable=switch, command=getattr(self, f"set_{name}")
                            ).grid(row=0, column=0, columnspan=4, sticky="w")
            ttk.Label(box, text=t[name + "_sub"], style="Sub.TLabel", wraplength=420).grid(
                row=1, column=0, columnspan=4, sticky="w", pady=(2, 8))
            ttk.Label(box, text=t["every"]).grid(row=2, column=0, sticky="w")
            spin = ttk.Spinbox(box, from_=1, to=120, width=5, textvariable=number,
                               command=self.set_minutes)
            spin.grid(row=2, column=1, padx=6)
            spin.bind("<FocusOut>", lambda _: self.set_minutes())
            spin.bind("<Return>", lambda _: self.set_minutes())
            ttk.Label(box, text=t["minutes"]).grid(row=2, column=2, sticky="w")
            ttk.Button(box, text=t["try"], command=test).grid(row=2, column=3, padx=(24, 0))
        foot = ttk.Frame(page)
        foot.grid(sticky="ew", pady=(10, 0))
        self.auto = tk.BooleanVar(value=system.autostart())
        ttk.Checkbutton(foot, text=t["autostart"], variable=self.auto,
                        command=lambda: system.set_autostart(self.auto.get())).grid(sticky="w")
        pick = ttk.Frame(foot)
        pick.grid(sticky="w", pady=(6, 0))
        self.camera = tk.IntVar(value=s.camera + 1)
        ttk.Label(pick, text=t["camera"]).grid(row=0, column=0)
        ttk.Spinbox(pick, from_=1, to=9, width=4, textvariable=self.camera,
                    command=self.set_camera).grid(row=0, column=1, padx=6)
        ttk.Label(foot, text=t["tray"], style="Sub.TLabel").grid(sticky="w", pady=(8, 0))

    def _to_tray(self) -> None:
        self.root.withdraw()

    def _pump(self) -> None:
        while True:
            try:
                self.calls.get_nowait()()
            except queue.Empty:
                break
        self.root.after(100, self._pump)

    def ui(self, call) -> None:
        """Run something on the window's thread."""
        self.calls.put(call)

    def save(self) -> None:
        self.settings.save(self.path)

    def set_minutes(self) -> None:
        for name in ("away", "posture"):
            try:
                value = min(120, max(1, self.vars[name][1].get()))
            except tk.TclError:
                value = getattr(self.settings, name + "_minutes")
            self.vars[name][1].set(value)
            if value != getattr(self.settings, name + "_minutes"):
                setattr(self.settings, name + "_minutes", value)
                getattr(self, name).reset()
        self.save()

    def set_camera(self) -> None:
        self.settings.camera = self.camera.get() - 1
        self.save()

    def set_away(self) -> None:
        self.settings.away_on = self.vars["away"][0].get()
        self.away.reset()
        self.save()

    def set_posture(self) -> None:
        self.settings.posture_on = self.vars["posture"][0].get()
        self.settings.upright, self.learn_due = None, None
        self.posture.reset()
        self.save()
        if self.settings.posture_on:
            self._background(self._learn_posture)

    def first_run(self) -> None:
        """Both helpers start switched on, so say so and save the upright position."""
        self.save()
        self._background(self._learn_posture, delay=2)

    # -- looking ----------------------------------------------------------

    def _background(self, work, delay: float = 0) -> None:
        def run() -> None:
            time.sleep(delay)
            with self.camera_lock:
                work()
        threading.Thread(target=run, daemon=True).start()

    def presence(self) -> str:
        try:
            return posture.presence(frames(self.settings.camera), self.detector, view=self.view)
        except CameraError:
            return "unclear"  # in a video call, for example

    def pose(self) -> posture.Pose | None:
        return posture.look(frames(self.settings.camera), self.detector)

    def _learn_posture(self) -> None:
        self.ui(lambda: self.overlay.show(self.message("posture_learn"), "smile", 8))
        time.sleep(3)  # time to actually do it
        text, state = self.message("posture_unseen"), "posture"
        try:
            pose = self.pose()
        except CameraError:
            pose, text = None, self.t["camera_error"]
        if pose and self.settings.posture_on:
            self.settings.upright = pose
            self.save()
            text, state = self.message("posture_good"), "ok"
        self.ui(lambda: self.overlay.show(text, state, 4))

    def try_posture(self) -> None:
        if self.settings.upright is None:
            return self.overlay.show(self.message("posture_off"), "posture", 3)
        self.overlay.show(self.t["wait"], "smile", 8)

        def work() -> None:
            try:
                pose = self.pose()
            except CameraError:
                return self.ui(lambda: self.overlay.show(self.t["camera_error"], "posture", 4))
            if pose is None and self.settings.away_on and self.presence() == "nobody":
                return self.lock_unless_somebody_comes(force=True)
            if pose is None:
                key = "posture_unseen"
            else:
                key = posture.judge(pose, self.settings.upright, self.config) or "posture_good"
            state = "ok" if key == "posture_good" else "posture"
            return self.ui(lambda: self.overlay.show(self.message(key), state, 4))
        return self._background(work)

    def try_away(self) -> None:
        self.overlay.show(self.t["wait"], "smile", 8)

        def work() -> None:
            seen = self.presence()
            if seen == "nobody":
                self.lock_unless_somebody_comes(force=True)
            else:
                self.ui(lambda: self.explain(seen))
        self._background(work)

    def explain(self, seen: str) -> None:
        self.overlay.show(self.message(STAYS_OPEN[seen]), "ok" if seen == "here" else "away", 4)

    def lock_unless_somebody_comes(self, force: bool = False) -> None:
        """Counts down while the camera keeps looking. Runs on a background thread."""
        self.stopped.clear()
        self.ui(lambda: self.count_down(force))
        try:
            seen = posture.guard(frames(self.settings.camera), self.detector, self.view,
                                 COUNTDOWN, self.stopped.is_set)
        except CameraError:
            return
        if seen != "nobody" and not self.stopped.is_set():
            self.stopped.set()
            self.ui(lambda: self.explain(seen))

    def count_down(self, force: bool = False, left: int = COUNTDOWN, start: float = 0) -> None:
        if self.stopped.is_set():
            return  # the camera saw somebody
        start = start or time.monotonic()
        idle, passed = system.idle_seconds(), time.monotonic() - start
        if ((not force and not self.settings.away_on)  # switched off in the meantime
                or (not force and passed < 0.5 and idle < BUSY)
                or (passed > 0.5 and idle < passed - 0.3)):  # somebody is here after all
            self.stopped.set()
            self.overlay.hide()
        elif left == 0:
            self.stopped.set()
            self.overlay.hide()
            system.lock()
        else:
            self.overlay.show(f"{self.message('away')} ({left})", "away", 2)
            self.root.after(1000, lambda: self.count_down(force, left - 1, start))

    def step(self, now: float) -> None:
        """One pass of the background loop."""
        s = self.settings
        if system.is_locked():
            self.away.reset()
            self.posture.reset()
            return
        if s.away_on and not self.looked:
            # Learn what the camera normally sees while somebody is still there.
            self.looked = True
            self.presence()
        if s.away_on and self.away.step(now, s.away_minutes, lambda: self.presence() == "nobody",
                                       lambda: posture.input_wait(system.idle_seconds(),
                                                                  s.away_minutes)):
            self.lock_unless_somebody_comes()
        if s.posture_on and not s.upright:
            # The upright position could not be saved. Try again later, with somebody there.
            if self.learn_due is None:
                self.learn_due = now + s.posture_minutes * 60
            elif now >= self.learn_due and system.idle_seconds() < 60:
                self.learn_due = None
                self._learn_posture()
        elif s.posture_on:
            key, empty = None, False

            def slumped() -> bool:
                nonlocal key, empty
                try:
                    pose = self.pose()
                except CameraError:
                    return False
                key = pose and posture.judge(pose, s.upright, self.config)
                # The camera is on anyway: if the chair is empty, that is a reason to lock.
                empty = (pose is None and s.away_on
                         and not posture.input_wait(system.idle_seconds(), s.posture_minutes)
                         and self.presence() == "nobody")
                return bool(key)
            if self.posture.step(now, s.posture_minutes, slumped) and s.posture_on:
                self.ui(lambda: self.overlay.show(self.message(key), "posture"))
            if empty:
                self.lock_unless_somebody_comes()
                self.away.reset()

    def loop(self) -> None:
        while not self.stopping.wait(5):
            try:
                with self.camera_lock:
                    self.step(time.monotonic())
            except Exception as e:  # keep checking after a camera hiccup
                print(f"check failed: {e!r}", file=sys.stderr or open(os.devnull, "w"))

    def run(self, hidden: bool) -> None:
        def show(*_) -> None:
            self.ui(lambda: (self.root.deiconify(), self.root.lift()))

        def quit_(*_) -> None:
            self.stopping.set()
            self.ui(self.root.destroy)
        tray = pystray.Icon("Sima", mark(64), "Sima", pystray.Menu(
            pystray.MenuItem(self.t["open"], show, default=True),
            pystray.MenuItem(self.t["quit"], quit_)))
        tray.run_detached()
        threading.Thread(target=self.loop, daemon=True).start()
        if hidden:
            self.root.withdraw()
        if self.first:
            self.first_run()
        self.root.mainloop()
        tray.stop()


def main() -> None:
    system.sharp_text()
    if "--selftest" in sys.argv:
        from .selftest import run
        sys.exit(run(sys.argv[sys.argv.index("--selftest") + 1:]))
    if not system.first_instance():
        return
    App(system.language()).run("--hidden" in sys.argv)


if __name__ == "__main__":
    main()
