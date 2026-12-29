"""Configuration: defaults, overridden by /etc/sima/config.toml."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_PATH = Path("/etc/sima/config.toml")

# (match, learn floor) per recognizer. See "Thresholds" in docs/SECURITY.md.
THRESHOLDS = {"arcface": (0.38, 0.30), "sface": (0.50, 0.42)}


@dataclass
class Config:
    camera: str = "auto"
    width: int = 640
    height: int = 480
    recognizer: str = "arcface"
    language: str = "auto"
    threads: int = 4

    match_threshold: float = 0.0  # 0 = the recognizer's default
    learn_floor: float = 0.0      # 0 = the recognizer's default
    liveness_threshold: float = 0.70
    challenge_steps: int = 2      # random head turns with extra security on
    turn_threshold: float = 0.18

    max_failures: int = 5
    password_after_boot: bool = True
    password_max_age_hours: float = 72.0
    learn: bool = True
    max_learned: int = 8

    no_face_timeout: float = 3.0
    scan_timeout: float = 6.0
    challenge_timeout: float = 7.0

    posture_drop: float = 0.35    # how far the face may sink, in face heights
    posture_closer: float = 0.30  # how much larger it may get by leaning in
    posture_tilt: float = 7.0     # as measured; the detector sees about half the real angle

    model_dir: str = "/var/lib/sima-models"
    state_dir: str = "/var/lib/sima"
    run_dir: str = "/run/sima"

    def __post_init__(self) -> None:
        for f in fields(self):
            value, default = getattr(self, f.name), f.default
            if isinstance(default, float) and type(value) is int:
                setattr(self, f.name, float(value))
            elif type(value) is not type(default):
                raise ValueError(f"{f.name}: expected {type(default).__name__}")
        if self.recognizer not in THRESHOLDS:
            raise ValueError(f"recognizer: choose one of {', '.join(THRESHOLDS)}")
        match, floor = THRESHOLDS[self.recognizer]
        self.match_threshold = self.match_threshold or match
        self.learn_floor = self.learn_floor or floor
        if not floor - 0.05 <= self.learn_floor <= self.match_threshold <= 1:
            raise ValueError("learn_floor is unsafely low or above match_threshold")
        if self.match_threshold < match - 0.03:
            raise ValueError("match_threshold is unsafely low for this recognizer")
        if self.max_failures < 1 or not 1 <= self.challenge_steps <= 5:
            raise ValueError("max_failures must be >= 1 and challenge_steps 1-5")
        if self.liveness_threshold < 0.5:
            raise ValueError("liveness_threshold below 0.5 lets screens and prints pass")
        if self.max_failures > 10:
            raise ValueError("max_failures must be 10 or less")
        if min(self.posture_drop, self.posture_closer, self.posture_tilt) <= 0:
            raise ValueError("the posture limits must be positive")
        if self.turn_threshold < 0.15:
            raise ValueError("turn_threshold below 0.15 lets a swung photo pass")

    @property
    def socket_path(self) -> Path:
        return Path(self.run_dir) / "sima.sock"


def load(path: Path = CONFIG_PATH) -> Config:
    data = tomllib.loads(path.read_text()) if path.exists() else {}
    unknown = set(data) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown setting(s): {', '.join(sorted(unknown))}")
    return Config(**data)
