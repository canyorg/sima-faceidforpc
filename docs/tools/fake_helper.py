"""Stands in for the root helper while taking screenshots. The face is drawn, not a person."""
import base64
import json
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parents[2]))
from sima.messages import Messages  # noqa: E402

S = 960


def avatar(yaw):
    """A simple cartoon head; yaw from -1 (left in the picture) to 1."""
    im = np.zeros((S, S, 3), np.uint8)
    for y in range(S):
        im[y] = (150 - y // 16, 120 - y // 20, 96 - y // 24)
    skin, shade, hair, shirt = (150, 188, 236), (128, 164, 216), (44, 52, 70), (120, 96, 52)

    def oval(x, y, a, b, color, start=0, end=360, thick=-1, angle=0):
        cv2.ellipse(im, (int(x), int(y)), (int(a), int(b)), angle, start, end, color, thick,
                    cv2.LINE_AA)
    c, d = S / 2, 62 * yaw
    oval(c, 1010, 360, 260, shirt)
    cv2.rectangle(im, (int(c - 62), 640), (int(c + 62), 800), shade, -1, cv2.LINE_AA)
    oval(c, 800, 62, 34, shade)
    oval(c - d * .3, 395, 222, 250, hair)
    for side in (-1, 1):
        oval(c + side * 196 - d * 1.1, 465, 30, 48, shade)
    oval(c, 455, 190, 240, skin)
    oval(c - d * .5, 292, 196, 98, hair, 180, 360)
    oval(c - d * .5 - 60, 292, 150, 52, hair)
    for side in (-1, 1):
        x = c + d + side * 74 * (1 - .22 * abs(yaw))
        oval(x, 448, 30, 21, (250, 250, 250))
        oval(x + d * .1, 448, 14, 16, (60, 52, 44))
        oval(x, 408, 40, 14, hair, 190, 350, 11)
    oval(c + d * 1.45, 512, 20, 34, shade)
    oval(c + d * 1.05, 584, 58 * (1 - .2 * abs(yaw)), 30, (92, 92, 196), 15, 165, 11)
    return cv2.resize(im, (320, 320), interpolation=cv2.INTER_AREA)


def send(line):
    print(line, flush=True)


def main():
    text = Messages(os.environ["SHOT_LANG"])
    send("READY")
    for command in sys.stdin:
        if os.environ.get("SHOT") == "scan" and command.startswith("scan"):
            _, png = cv2.imencode(".png", avatar(0.85))  # mirrored: the user's own right
            send("MSG " + text("enroll_right"))
            send("EVT " + json.dumps({"progress": [0.5, 1, 1, 1, 0, 0, 0]}))
            send("EVT " + json.dumps({"frame": base64.b64encode(png).decode()}))
            time.sleep(600)
        send("EVT " + json.dumps({"progress": [1] * 7}))
        send("OK")


if __name__ == "__main__":
    main()
