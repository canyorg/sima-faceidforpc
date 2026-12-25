"""V4L2 camera access, tied to one physical camera."""
from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

SYSFS = Path("/sys/class/video4linux")


class CameraError(RuntimeError):
    pass


class CameraChanged(CameraError):
    """A camera is there, but not the one the face was recorded with."""


def identify(node: str, sysfs: Path = SYSFS) -> str | None:
    """What a camera is and which socket it sits in, or None if it is not hardware.

    A video fed through a virtual or freshly plugged-in camera would never pass
    a lens, so the texture check could not notice it. Ids and serial number can
    be imitated by a special device, but it would also have to take the place of
    the real camera in the same socket.
    """
    try:
        device = (sysfs / node / "device").resolve(strict=True)
        real = (sysfs / node).resolve(strict=True)
    except OSError:
        return None
    if "/devices/virtual/" in f"{real}/":
        return None

    def read(path: Path) -> str:
        try:
            return path.read_text().strip()
        except OSError:
            return ""
    for parent in (device, *device.parents):
        if (parent / "idVendor").exists():
            ids = ":".join(read(parent / name) for name in ("idVendor", "idProduct", "serial"))
            return f"usb:{ids}@{parent.name}"
    return f"built-in:{device}"


def cameras(sysfs: Path = SYSFS) -> list[tuple[str, str]]:
    """(node, identity) of every hardware camera's picture stream, in a stable order."""
    found = []
    try:
        nodes = sorted(sysfs.iterdir(), key=lambda p: (len(p.name), p.name))
    except OSError:
        return []
    for node in nodes:
        try:
            if (node / "index").read_text().strip() != "0":
                continue  # metadata streams
        except OSError:
            continue
        identity = identify(node.name, sysfs)
        if node.name.startswith("video") and identity:
            found.append((node.name, identity))
    return found


def select(setting: str, expected: str | None, sysfs: Path = SYSFS) -> tuple[str, str]:
    """The camera to use. With `expected`, exactly that one or CameraChanged."""
    found = cameras(sysfs)
    if setting != "auto":
        name = Path(setting).resolve().name
        found = [c for c in found if c[0] == name]
    if not found:
        raise CameraError("no camera found")
    if expected is None:
        return found[0]
    for camera in found:
        if camera[1] == expected:
            return camera
    raise CameraChanged("this is not the camera the face was recorded with")


class Camera:
    """Context manager that yields (timestamp, BGR frame)."""

    def __init__(self, setting: str, width: int, height: int, expected: str | None = None):
        self._size = width, height
        self._setting, self._expected = setting, expected
        self.identity = ""

    def __enter__(self) -> Camera:
        node, self.identity = select(self._setting, self._expected)
        width, height = self._size
        self._cap = cv2.VideoCapture(f"/dev/{node}", cv2.CAP_V4L2)
        if not self._cap.isOpened():
            raise CameraError(f"cannot open /dev/{node}")
        if identify(node) != self.identity:  # swapped while it was being opened
            self._cap.release()
            raise CameraChanged("the camera changed")
        self._cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return self

    def __exit__(self, *_: object) -> None:
        self._cap.release()

    def frames(self) -> Iterator[tuple[float, np.ndarray]]:
        misses = 0
        while misses < 10:
            ok, frame = self._cap.read()
            if not ok:
                misses += 1
                time.sleep(0.03)
                continue
            misses = 0
            yield time.monotonic(), frame
        raise CameraError("camera stopped delivering frames")
