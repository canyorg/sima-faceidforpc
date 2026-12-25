"""Face detection, alignment, embedding, liveness and head-pose measurement.

Everything here is a pure function of the image; no policy decisions are made
in this module.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .models import MODELS, ModelError

# Canonical ArcFace landmark positions for a 112x112 crop. Order matches YuNet:
# subject's right eye, left eye, nose tip, right mouth corner, left mouth corner.
_TEMPLATE = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
     [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float64)


@dataclass
class Face:
    box: tuple[float, float, float, float]  # x, y, w, h
    landmarks: np.ndarray                   # (5, 2)
    score: float

    @property
    def center(self) -> np.ndarray:
        x, y, w, h = self.box
        return np.array([x + w / 2, y + h / 2])

    @property
    def yaw(self) -> float:
        """Signed head turn, positive when the subject turns to their own left.

        This is the nose tip's position along the eye axis, solved in the affine
        frame spanned by the eyes and the mouth. Affine maps preserve it, so
        tilting, swinging, scaling or shearing a flat photo barely moves it. A
        real head turn moves it a lot because the nose sticks out of the plane.
        """
        re, le, nose, rm, lm = self.landmarks
        eyes, mouth = (re + le) / 2, (rm + lm) / 2
        basis = np.column_stack([le - re, mouth - eyes])
        if abs(np.linalg.det(basis)) < 1e-6:
            return 0.0
        return float(np.linalg.solve(basis, nose - eyes)[0])


def similarity_transform(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Least-squares similarity transform (Umeyama), returned as 2x3."""
    sm, dm = src.mean(0), dst.mean(0)
    s, d = src - sm, dst - dm
    u, sv, vt = np.linalg.svd(d.T @ s / len(src))
    sign = np.array([1.0, np.sign(np.linalg.det(u @ vt)) or 1.0])
    rot = u @ np.diag(sign) @ vt
    scale = (sv * sign).sum() / max(s.var(0).sum(), 1e-9)
    return np.column_stack([scale * rot, dm - scale * rot @ sm])


def align(image: np.ndarray, landmarks: np.ndarray) -> np.ndarray:
    m = similarity_transform(landmarks.astype(np.float64), _TEMPLATE)
    return cv2.warpAffine(image, m, (112, 112), flags=cv2.INTER_LINEAR)


def normalize_light(crop: np.ndarray) -> np.ndarray:
    """Lift dark crops with a gamma curve; leave well-lit ones untouched."""
    luma = float(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).mean())
    if luma >= 80 or luma < 1:
        return crop
    gamma = max(0.45, np.log(110 / 255) / np.log(luma / 255))
    lut = (255 * (np.arange(256) / 255) ** gamma).astype(np.uint8)
    return cv2.LUT(crop, lut)


def quality(crop: np.ndarray) -> tuple[float, float]:
    """(brightness 0-255, sharpness) of an aligned crop."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    return float(gray.mean()), float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _load(directory: Path, name: str) -> bytes:
    """Read a model and refuse it unless its SHA-256 matches the pinned one."""
    path = directory / MODELS[name].filename
    try:
        blob = path.read_bytes()
    except OSError as e:
        raise ModelError(f"cannot read {path}: {e.strerror}") from e
    if hashlib.sha256(blob).hexdigest() != MODELS[name].sha256:
        raise ModelError(f"{path} failed its SHA-256 check")
    return blob


def _session(blob: bytes, threads: int):
    import onnxruntime as ort  # not needed for detection alone
    ort.disable_telemetry_events()

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    opts.inter_op_num_threads = 1
    # Do not burn CPU while the daemon is idle between requests.
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    opts.log_severity_level = 3
    return ort.InferenceSession(blob, opts, providers=["CPUExecutionProvider"])


class Detector:
    """Finds faces. All the helpers need."""

    def __init__(self, model_dir: str | Path):
        blob = np.frombuffer(_load(Path(model_dir), "yunet"), np.uint8)
        self._det = cv2.FaceDetectorYN.create(
            "onnx", blob, np.empty(0, np.uint8), (320, 320), 0.7, 0.3, 50)

    def detect(self, image: np.ndarray, max_width: int = 640) -> list[Face]:
        """All faces, largest first."""
        h, w = image.shape[:2]
        scale = min(1.0, max_width / w)
        small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
        self._det.setInputSize((small.shape[1], small.shape[0]))
        _, rows = self._det.detect(small)
        faces = []
        for r in rows if rows is not None else []:
            r = r.astype(np.float64)
            faces.append(Face(tuple(r[:4] / scale), r[4:14].reshape(5, 2) / scale, float(r[14])))
        return sorted(faces, key=lambda f: -f.box[2] * f.box[3])


class Vision(Detector):
    """Finds, recognizes and checks faces."""

    def __init__(self, model_dir: str | Path, recognizer: str, threads: int = 4):
        super().__init__(model_dir)
        d = Path(model_dir)
        self.recognizer = recognizer
        self._rec = _session(_load(d, recognizer), threads)
        self._rec_in = self._rec.get_inputs()[0].name
        self._fas = [(_session(_load(d, n), threads), s)
                     for n, s in (("fas_v2", 2.7), ("fas_v1se", 4.0))]

    def warm_up(self) -> None:
        """Run every model once, so that a broken setup shows at start and not at a login."""
        blank = np.full((480, 640, 3), 128, np.uint8)
        self.detect(blank)
        self.embed(blank[:112, :112])
        self.liveness(blank, Face((200, 100, 200, 240), _TEMPLATE, 1.0))

    def embed(self, crop: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(normalize_light(crop), cv2.COLOR_BGR2RGB).astype(np.float32)
        if self.recognizer != "sface":  # SFace normalises inside its graph
            rgb = (rgb - 127.5) / 127.5
        x = rgb.transpose(2, 0, 1)[None]
        out = self._rec.run(None, {self._rec_in: x})[0][0]
        return (out / np.linalg.norm(out)).astype(np.float32)

    def liveness(self, image: np.ndarray, face: Face) -> float:
        """Probability that the texture is a real face, not a print or a screen."""
        H, W = image.shape[:2]
        x, y, w, h = face.box
        total = 0.0
        for sess, want in self._fas:
            s = min((H - 1) / h, (W - 1) / w, want)
            cx, cy = x + w / 2, y + h / 2
            x1, y1 = max(0, int(cx - w * s / 2)), max(0, int(cy - h * s / 2))
            x2, y2 = min(W - 1, int(cx + w * s / 2)), min(H - 1, int(cy + h * s / 2))
            patch = cv2.resize(image[y1:y2 + 1, x1:x2 + 1], (80, 80))
            logits = sess.run(None, {sess.get_inputs()[0].name:
                                     patch.astype(np.float32).transpose(2, 0, 1)[None]})[0][0]
            p = np.exp(logits - logits.max())
            total += float(p[1] / p.sum())
        return total / len(self._fas)
