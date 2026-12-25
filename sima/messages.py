"""User-facing daemon messages."""
from __future__ import annotations

import os
from pathlib import Path

_TEXT = {
    "look": ("Look at the camera and hold still", "Kameraya bak, hareket etme",
             "In die Kamera schauen und stillhalten"),
    "glasses_off": ("Not sure it is you. If you wear glasses, take them off",
                    "Emin olamadım. Gözlüğün varsa çıkar",
                    "Nicht sicher. Falls du eine Brille trägst, nimm sie ab"),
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
    "hold_still": ("Hold still", "Hareket etme", "Stillhalten"),
    "enroll_right": ("Slowly turn your head to your right", "Başını yavaşça sağına çevir",
                     "Kopf langsam nach rechts drehen"),
    "enroll_left": ("Now slowly turn all the way to your left", "Şimdi yavaşça soluna kadar çevir",
                    "Jetzt langsam ganz nach links drehen"),
    "enroll_again": ("Almost done. Move from side to side, more slowly",
                     "Az kaldı. Bir yandan öbürüne daha yavaş çevir",
                     "Fast fertig. Noch einmal langsamer hin und her drehen"),
    "enroll_failed": ("Could not get enough clear pictures. Try again with more light",
                      "Yeterince net görüntü alınamadı. Daha aydınlık bir yerde tekrar dene",
                      "Nicht genug klare Bilder. Bitte mit mehr Licht wiederholen"),
    "enroll_lost": ("The face changed during the scan. Try again",
                    "Tarama sırasında yüz değişti. Tekrar dene",
                    "Das Gesicht hat während des Scans gewechselt. Bitte wiederholen"),
    "enroll_other": ("This does not look like the enrolled person. If it is you, use "
                     "'sima enroll LABEL --force' in a terminal",
                     "Kayıtlı kişiye benzemiyor. Bu sensen terminalde "
                     "'sima enroll ETİKET --force' kullan",
                     "Das sieht nicht nach der registrierten Person aus. Falls doch: "
                     "'sima enroll NAME --force' im Terminal"),
    "enroll_weak": ("Saved, but the live-face check is weak in this light. Put a light in front "
                    "of you, or unlocking will often fail",
                    "Kaydedildi ama bu ışıkta canlılık kontrolü zayıf. Önünden ışık al, "
                    "yoksa kilit çoğu zaman açılmaz",
                    "Gespeichert, aber die Lebenderkennung ist bei diesem Licht schwach. "
                    "Bitte Licht von vorn"),
    "enroll_done": ("Done", "Tamamlandı", "Fertig"),
    "hint_noface": ("Move your face into the circle", "Yüzünü çemberin içine getir",
                    "Gesicht in den Kreis bewegen"),
    "hint_closer": ("Move closer", "Biraz yaklaş", "Näher kommen"),
    "hint_farther": ("Move back a little", "Biraz uzaklaş", "Etwas zurückgehen"),
    "hint_dark": ("Too dark. Turn on a light in front of you", "Çok karanlık. Önünden ışık aç",
                  "Zu dunkel. Licht vor dir einschalten"),
    "hint_blur": ("Move more slowly", "Daha yavaş hareket et", "Langsamer bewegen"),
    "hint_level": ("Keep your head upright", "Başını dik tut", "Kopf gerade halten"),
    "posture_low": ("Sit up straight", "Dik otur", "Gerade sitzen"),
    "posture_close": ("You are close to the screen, lean back",
                      "Ekrana çok yaklaştın, arkana yaslan",
                      "Zu nah am Bildschirm, lehn dich zurück"),
    "posture_tilt": ("Your head is tilted, sit up straight", "Başın yana eğik, dik otur",
                     "Dein Kopf ist geneigt, sitz gerade"),
    "posture_learn": ("Sit up straight and look at the screen",
                      "Dik otur ve ekrana bak",
                      "Setz dich gerade hin und schau auf den Bildschirm"),
    "posture_good": ("You are sitting well", "Dik oturuyorsun", "Du sitzt gut"),
    "posture_unseen": ("Could not see your face clearly", "Yüzünü net göremedim",
                       "Dein Gesicht war nicht klar zu sehen"),
    "posture_off": ("The posture reminder is off", "Duruş uyarısı kapalı",
                    "Die Haltungserinnerung ist aus"),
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
