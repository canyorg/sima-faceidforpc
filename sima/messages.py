"""User-facing daemon messages."""
from __future__ import annotations

import os
from pathlib import Path

_TEXT = {
    "look": ("Look at the camera", "Kameraya bak", "In die Kamera schauen"),
    "left": ("Turn your head to your LEFT", "Başını SOLUNA çevir", "Kopf nach LINKS drehen"),
    "right": ("Turn your head to your RIGHT", "Başını SAĞINA çevir", "Kopf nach RECHTS drehen"),
    "center": ("Look straight ahead again", "Tekrar düz bak", "Wieder geradeaus schauen"),
    "ok": ("Face recognized", "Yüz tanındı", "Gesicht erkannt"),
    "noface": ("No face seen, use your password", "Yüz görünmüyor, şifreni gir",
               "Kein Gesicht erkannt, bitte Passwort eingeben"),
    "dark": ("Too dark for the camera, use your password",
             "Ortam kamera için çok karanlık, şifreni gir",
             "Zu dunkel für die Kamera, bitte Passwort eingeben"),
    "mismatch": ("Face not recognized, use your password", "Yüz tanınmadı, şifreni gir",
                 "Gesicht nicht erkannt, bitte Passwort eingeben"),
    "learnable": ("Not sure it is you. Enter your password and I will remember this look",
                  "Emin olamadım. Şifreni gir, bu halini öğreneyim",
                  "Nicht sicher. Passwort eingeben, dann merke ich mir dieses Aussehen"),
    "spoof": ("Could not confirm a live face, use your password",
              "Canlı yüz doğrulanamadı, şifreni gir",
              "Kein lebendes Gesicht bestätigt, bitte Passwort eingeben"),
    "wrongway": ("Wrong direction, face unlock is paused until you use your password",
                 "Yanlış yön, şifreni girene kadar yüz tanıma kapalı",
                 "Falsche Richtung, Gesichtserkennung bis zur Passworteingabe pausiert"),
    "timeout": ("Head turn not seen, use your password", "Baş hareketi görülmedi, şifreni gir",
                "Kopfdrehung nicht erkannt, bitte Passwort eingeben"),
    "lost": ("Lost track of your face, use your password", "Yüzün kadrajdan çıktı, şifreni gir",
             "Gesicht verloren, bitte Passwort eingeben"),
    "locked": ("Face unlock is paused, use your password", "Yüz tanıma duraklatıldı, şifreni gir",
               "Gesichtserkennung pausiert, bitte Passwort eingeben"),
    "password_due": ("Password required to enable face unlock",
                     "Yüz tanımayı açmak için önce şifreni gir",
                     "Passwort nötig, um die Gesichtserkennung zu aktivieren"),
    "camera": ("Camera unavailable, use your password", "Kamera açılamadı, şifreni gir",
               "Kamera nicht verfügbar, bitte Passwort eingeben"),
    "enroll_front": ("Look straight at the camera", "Kameraya düz bak",
                     "Gerade in die Kamera schauen"),
    "enroll_left": ("Turn slightly to your left", "Hafifçe soluna dön", "Leicht nach links drehen"),
    "enroll_right": ("Turn slightly to your right", "Hafifçe sağına dön",
                     "Leicht nach rechts drehen"),
    "enroll_tilt": ("Face front and lift or lower your chin a little",
                    "Öne bak, çeneni biraz kaldır ya da indir",
                    "Nach vorn schauen und das Kinn leicht heben oder senken"),
}
LANGUAGES = ("en", "tr", "de")


def detect_language() -> str:
    lang = os.environ.get("LANG", "")
    try:
        for line in Path("/etc/locale.conf").read_text().splitlines():
            if line.startswith("LANG="):
                lang = line[5:].strip("\"' ")
    except OSError:
        pass
    return lang[:2] if lang[:2] in LANGUAGES else "en"


class Messages:
    def __init__(self, language: str = "auto"):
        if language == "auto":
            language = detect_language()
        self._i = LANGUAGES.index(language) if language in LANGUAGES else 0

    def __call__(self, key: str) -> str:
        return _TEXT[key][self._i] if key in _TEXT else key
