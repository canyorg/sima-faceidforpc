"""Exercises the packaged program on a real Windows desktop: --selftest OUT VIDEO.

Uses a recorded clip in place of the camera and stops short of locking.
"""
from __future__ import annotations

import time
import tkinter as tk
import traceback
from pathlib import Path

import cv2
import numpy as np
from PIL import ImageGrab

from sima.vision import Detector

from . import app as app_module
from . import system
from .texts import TEXT


def run(args: list[str]) -> int:
    out, video = Path(args[0]), args[1]
    out.mkdir(parents=True, exist_ok=True)
    log = (out / "log.txt").open("w", encoding="utf-8")

    def note(name: str, good: bool, detail: object = "") -> None:
        failures.append(name) if not good else None
        print("ok  " if good else "FAIL", name, detail, file=log, flush=True)
    failures: list[str] = []
    try:
        _run(out, video, note)
    except Exception:
        traceback.print_exc(file=log)
        failures.append("crash")
    print("RESULT", failures or "ALL GOOD", file=log, flush=True)
    return bool(failures)


def _run(out: Path, video: str, note) -> None:
    clip = cv2.VideoCapture(video)
    clip.set(cv2.CAP_PROP_POS_FRAMES, 300)
    people = [clip.read()[1] for _ in range(20)]
    # The clip has a plain wall. Put a pattern around the person, then take the person away.
    x, y, w, h = Detector(app_module.resource("models")).detect(people[0])[0].box
    left, right = max(0, int(x - w)), int(x + 2 * w)

    def pattern(seed: int):
        blocks = np.random.default_rng(seed).integers(0, 255, (60, 80, 3), np.uint8)
        return cv2.resize(blocks, people[0].shape[1::-1], interpolation=cv2.INTER_NEAREST)
    room = pattern(1)
    for image in people:
        image[:, :left], image[:, right:] = room[:, :left], room[:, right:]
    room[:, left:right] = 120
    empty = [room] * 40
    elsewhere = [pattern(2)] * 40
    scene = people
    then: list = []  # what the camera shows after the next look

    opened = [0]

    def fake(_index):
        nonlocal scene
        opened[0] += 1
        now, scene = scene, then.pop() if then else scene
        for i, image in enumerate(now * 4):
            yield 100 + i / 12, image
    app_module.frames = fake

    note("idle time", system.idle_seconds() >= 0, system.idle_seconds())
    note("desktop is open", not system.is_locked())
    note("lock function", bool(system.user32.LockWorkStation))
    note("language", system.language() in TEXT, system.language())
    system.set_autostart(True)
    note("autostart on", system.autostart())
    system.set_autostart(False)
    note("autostart off", not system.autostart())

    locked: list[float] = []
    system.lock = lambda: locked.append(time.monotonic())
    idle = [1000.0]
    system.idle_seconds = lambda: idle[0]
    for language in TEXT:
        path = out / f"settings.{language}.json"
        path.unlink(missing_ok=True)
        a = app_module.App(language, path)

        def spin(seconds: float, a=a) -> None:
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                a.root.update()
                time.sleep(0.02)

        def shot(name: str, whole: bool = False, a=a, language=language) -> None:
            (a.overlay.window if whole else a.root).lift()
            a.root.update()
            time.sleep(0.2)
            if whole:
                w = a.root.winfo_screenwidth()
                box = (w // 2 - 280, 10, w // 2 + 280, 110)
            else:
                x, y = a.root.winfo_rootx(), a.root.winfo_rooty()
                right, bottom = x + a.root.winfo_width(), y + a.root.winfo_height()
                box = (x - 14, y - 44, right + 14, bottom + 14)
            ImageGrab.grab(box).save(out / f"{name}.{language}.png")
        backdrop = tk.Toplevel(a.root, bg="#0a4a8a")
        backdrop.overrideredirect(True)
        backdrop.geometry(f"{a.root.winfo_screenwidth()}x{a.root.winfo_screenheight()}+0+0")
        backdrop.attributes("-topmost", True)
        a.root.geometry("+120+160")
        a.root.attributes("-topmost", True)
        a.root.lift()
        a.overlay.window.lift()
        spin(1)
        if language == "en":
            s = a.settings
            note("both on at first", s.away_on and s.away_minutes == 10
                 and s.posture_on and s.posture_minutes == 5)
            a.vars["posture"][0].set(False)
            a.set_posture()
            a.vars["away"][0].set(False)
            a.set_away()
            saved = app_module.Settings.load(path)
            note("both can be switched off", not saved.away_on and not saved.posture_on)
            for now in (0, 99999, 100030):
                a.step(now)
            note("off means no camera", a.settings.upright is None and not locked)
            a.vars["posture"][0].set(True)
            a.settings.posture_on = True
            scene = people
            note("sees somebody", a.presence() == "here")
            scene = empty
            note("sees nobody", a.presence() == "nobody")
            scene = people
            a.first_run()
            spin(8)
            note("posture learned", a.settings.posture_on and a.settings.upright is not None,
                 a.settings.upright)
            lower = np.float32([[1, 0, 0], [0, 1, 90]])
            scene = [cv2.warpAffine(i, lower, (i.shape[1], i.shape[0]),
                                    borderMode=cv2.BORDER_REPLICATE) for i in people]
            shown: list = []
            real = a.overlay.show

            def spy(*x, shown=shown, real=real) -> None:
                shown.append(x)
                real(*x)
            a.overlay.show = spy
            for now in (0, 299, 301, 322):
                a.step(now)
            spin(0.5)
            note("slump is reported once", len(shown) == 1 and shown[0][1] == "posture", shown)
            a.overlay.show = real
            a.settings.posture_on = False

            a.settings.away_on, a.settings.away_minutes, scene = True, 20, empty
            a.away.reset()
            for now in (1000, 2199, 2201):
                a.step(now)
            spin(0.3)
            note("one empty look is not enough", not a.overlay.window.winfo_viewable()
                 or a.overlay.state != "away")
            a.step(2222)
            spin(9)
            note("still open during the countdown", not locked)
            spin(2.5)
            note("locks after the countdown", len(locked) == 1)
            a.step(9000)
            a.step(9021)
            spin(3)
            idle[0] = 0.0
            spin(10)
            note("moving the mouse stops it", len(locked) == 1)
            idle[0], before = 5.0, opened[0]
            for now in (19000, 19021, 19590):
                a.step(now)
            spin(12)
            note("recent input prevents it", len(locked) == 1)
            note("and keeps the camera off", opened[0] == before)
            # The posture check finds an empty chair. Automatic locking alone would be due later.
            a.settings.posture_on, idle[0], scene = True, 5.0, empty
            a.away.reset()
            a.posture.reset()
            for now in (30000, 30301):
                a.step(now)
            spin(12)
            note("posture check: typing prevents locking", len(locked) == 1)
            idle[0] = 1000.0
            a.step(30602)
            spin(12)
            note("posture check: an empty chair locks", len(locked) == 2)
            a.settings.away_on = False
            a.step(30903)
            spin(12)
            note("but not if locking is switched off", len(locked) == 2)
            a.settings.away_on, a.settings.posture_on = True, False
            locked.pop()
            for what, comes, text in (("somebody coming", people, "away_here"),
                                      ("turning the camera", elsewhere, "away_moved")):
                scene = empty
                then.append(comes)
                a.try_away()
                spin(5)
                note(f"{what} stops the countdown", a.overlay.text == a.message(text),
                     a.overlay.text)
                spin(8)
                note(f"no lock after {what}", len(locked) == 1)
            saved = app_module.Settings.load(path)
            note("settings survive", saved.upright is not None, saved)
        a.vars["away"][0].set(True)
        a.vars["away"][1].set(10)
        a.vars["posture"][0].set(True)
        a.overlay.hide()
        spin(0.5)
        shot("windows")
        a.overlay.show(f"{a.message('away')} (9)", "away")
        spin(0.4)
        shot("away", whole=True)
        a.overlay.show(a.message("posture_low"), "posture")
        spin(1.2)
        shot("posture", whole=True)
        a.root.destroy()
