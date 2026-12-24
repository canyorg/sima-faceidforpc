"""V4L2 camera access."""
from __future__ import annotations

import glob
import os
import time
from collections.abc import Iterator

import cv2
import numpy as np


class CameraError(RuntimeError):
    pass


def find_camera(setting: str) -> str:
    if setting != "auto":
        return setting
    found = sorted(glob.glob("/dev/v4l/by-id/*-video-index0")) or sorted(glob.glob("/dev/video*"))
    if not found:
        raise CameraError("no camera found")
    return found[0]


class Camera:
    """Context manager that yields (timestamp, BGR frame)."""

    def __init__(self, device: str, width: int, height: int):
        self._args = device, width, height

    def __enter__(self) -> Camera:
        device, width, height = self._args
        path = os.path.realpath(find_camera(device))
        self._cap = cv2.VideoCapture(path, cv2.CAP_V4L2)
        if not self._cap.isOpened():
            raise CameraError(f"cannot open {path}")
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
