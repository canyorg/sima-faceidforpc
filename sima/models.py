"""Pinned model files. Weights are downloaded at install time, never shipped."""
from __future__ import annotations

import hashlib
import os
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path


class ModelError(RuntimeError):
    pass


@dataclass(frozen=True)
class Model:
    filename: str
    url: str
    sha256: str
    license: str


_ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
_YK = "https://github.com/yakhyo/"

MODELS = {
    "yunet": Model(
        "yunet.onnx", _ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", "MIT"),
    "fas_v2": Model(
        "fas_v2.onnx", _YK + "face-anti-spoofing/releases/download/weights/MiniFASNetV2.onnx",
        "b32929adc2d9c34b9486f8c4c7bc97c1b69bc0ea9befefc380e4faae4e463907", "Apache-2.0"),
    "fas_v1se": Model(
        "fas_v1se.onnx", _YK + "face-anti-spoofing/releases/download/weights/MiniFASNetV1SE.onnx",
        "ebab7f90c7833fbccd46d3a555410e78d969db5438e169b6524be444862b3676", "Apache-2.0"),
    "arcface": Model(
        "arcface.onnx", _YK + "face-reidentification/releases/download/v0.0.1/w600k_r50.onnx",
        "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43",
        "InsightFace: non-commercial research use only"),
    "sface": Model(
        "sface.onnx", _ZOO + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", "Apache-2.0"),
}


def required(recognizer: str) -> list[str]:
    return ["yunet", "fas_v2", "fas_v1se", recognizer]


def fetch(name: str, directory: Path) -> bool:
    """Download one model if missing or damaged. Returns True if it downloaded."""
    m = MODELS[name]
    dest = directory / m.filename
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == m.sha256:
        return False
    directory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    fd, tmp = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(m.url, timeout=60) as r:  # noqa: S310
            while chunk := r.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != m.sha256:
            raise ModelError(f"{name}: downloaded file failed its SHA-256 check")
        os.chmod(tmp, 0o644)
        os.replace(tmp, dest)
    except BaseException:
        os.unlink(tmp)
        raise
    return True
