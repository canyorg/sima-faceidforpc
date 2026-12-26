"""Notices that the camera has been turned to look somewhere else.

Remembers what the background looks like while somebody sits there: a few
hundred corner points, in memory only. No picture can be made from them.
"""
from __future__ import annotations

import cv2
import numpy as np

WIDTH = 320
FEW = 300       # with fewer points the background is too plain to tell
MATCHES = 8     # points that have to agree
SHIFT = 0.25    # how far the picture may have moved, as a fraction of its width


def points(image: np.ndarray, faces=()) -> tuple[np.ndarray, np.ndarray | None]:
    """Corner points of the background. People are left out, because they come and go."""
    scale = WIDTH / image.shape[1]
    gray = cv2.cvtColor(cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA),
                        cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(3.0, (8, 8)).apply(gray)
    mask = np.full(gray.shape, 255, np.uint8)
    for face in faces:
        x, y, w, h = (v * scale for v in face.box)
        left, right = max(0, int(x - w)), max(0, int(x + 2 * w))
        mask[max(0, int(y - h / 2)):, left:right] = 0
    found, codes = cv2.ORB_create(1000, fastThreshold=8).detectAndCompute(gray, mask)
    return np.array([k.pt for k in found], np.float32).reshape(-1, 2), codes


def agree(a, b) -> int:
    """How many points of two pictures fit together without the camera having moved far."""
    (pa, ca), (pb, cb) = a, b
    if ca is None or cb is None or len(pa) < 4 or len(pb) < 4:
        return 0
    pairs = [m for m, *n in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(ca, cb, k=2)
             if n and m.distance < 0.8 * n[0].distance]
    if len(pairs) < 4:
        return 0
    src = pa[[m.queryIdx for m in pairs]]
    dst = pb[[m.trainIdx for m in pairs]]
    moved, inside = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=5)
    if moved is None:
        return 0
    centre = np.array([WIDTH / 2, WIDTH * 0.375, 1])
    zoom = float(np.hypot(moved[0, 0], moved[1, 0]))
    if np.linalg.norm(moved @ centre - centre[:2]) > SHIFT * WIDTH or not 0.7 < zoom < 1.4:
        return 0
    return int(inside.sum())


class View:
    def __init__(self):
        self._usual = None

    def remember(self, image: np.ndarray, faces=()) -> None:
        now = points(image, faces)
        if len(now[0]) >= FEW:
            self._usual = now

    def known(self) -> bool:
        return self._usual is not None

    def moved(self, image: np.ndarray) -> bool:
        """True only if there is something to compare with and it does not fit."""
        return self._usual is not None and agree(self._usual, points(image)) < MATCHES
