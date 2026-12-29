"""User-facing daemon messages, in the order of LANGUAGES."""
from __future__ import annotations

import os
from pathlib import Path

LANGUAGES = ("en", "tr", "de", "ru")

_TEXT = {
    "look": (
        "Look at the camera and hold still",
        "Kameraya bak, hareket etme",
        "In die Kamera schauen und stillhalten",
        "Смотрите в камеру и не двигайтесь",
    ),
    "glasses_off": (
        "Not sure it is you. If you wear glasses, take them off",
        "Emin olamadım. Gözlüğün varsa çıkar",
        "Nicht sicher. Falls du eine Brille trägst, nimm sie ab",
        "Не уверен, что это вы. Если вы в очках, снимите их",
    ),
    "left": (
        "Turn your head to your LEFT",
        "Başını SOLUNA çevir",
        "Kopf nach LINKS drehen",
        "Поверните голову ВЛЕВО",
    ),
    "right": (
        "Turn your head to your RIGHT",
        "Başını SAĞINA çevir",
        "Kopf nach RECHTS drehen",
        "Поверните голову ВПРАВО",
    ),
    "center": (
        "Look straight ahead again",
        "Tekrar düz bak",
        "Wieder geradeaus schauen",
        "Снова посмотрите прямо",
    ),
    "ok": (
        "Face recognized",
        "Yüz tanındı",
        "Gesicht erkannt",
        "Лицо распознано",
    ),
    "noface": (
        "No face seen, use your password",
        "Yüz görünmüyor, şifreni gir",
        "Kein Gesicht erkannt, bitte Passwort eingeben",
        "Лицо не видно, введите пароль",
    ),
    "dark": (
        "Too dark for the camera, use your password",
        "Ortam kamera için çok karanlık, şifreni gir",
        "Zu dunkel für die Kamera, bitte Passwort eingeben",
        "Слишком темно для камеры, введите пароль",
    ),
    "mismatch": (
        "Face not recognized, use your password",
        "Yüz tanınmadı, şifreni gir",
        "Gesicht nicht erkannt, bitte Passwort eingeben",
        "Лицо не распознано, введите пароль",
    ),
    "learnable": (
        "Not sure it is you. Enter your password and I will remember this look",
        "Emin olamadım. Şifreni gir, bu halini öğreneyim",
        "Nicht sicher. Passwort eingeben, dann merke ich mir dieses Aussehen",
        "Не уверен, что это вы. Введите пароль, и я запомню этот облик",
    ),
    "spoof": (
        "Could not confirm a live face, use your password",
        "Canlı yüz doğrulanamadı, şifreni gir",
        "Kein lebendes Gesicht bestätigt, bitte Passwort eingeben",
        "Не удалось подтвердить живое лицо, введите пароль",
    ),
    "wrongway": (
        "Wrong direction, face unlock is paused until you use your password",
        "Yanlış yön, şifreni girene kadar yüz tanıma kapalı",
        "Falsche Richtung, Gesichtserkennung bis zur Passworteingabe pausiert",
        "Не та сторона. Вход по лицу отключён до ввода пароля",
    ),
    "timeout": (
        "Head turn not seen, use your password",
        "Baş hareketi görülmedi, şifreni gir",
        "Kopfdrehung nicht erkannt, bitte Passwort eingeben",
        "Поворот головы не замечен, введите пароль",
    ),
    "lost": (
        "Lost track of your face, use your password",
        "Yüzün kadrajdan çıktı, şifreni gir",
        "Gesicht verloren, bitte Passwort eingeben",
        "Лицо пропало из кадра, введите пароль",
    ),
    "locked": (
        "Face unlock is paused, use your password",
        "Yüz tanıma duraklatıldı, şifreni gir",
        "Gesichtserkennung pausiert, bitte Passwort eingeben",
        "Вход по лицу приостановлен, введите пароль",
    ),
    "password_due": (
        "Password required to enable face unlock",
        "Yüz tanımayı açmak için önce şifreni gir",
        "Passwort nötig, um die Gesichtserkennung zu aktivieren",
        "Чтобы включить вход по лицу, сначала введите пароль",
    ),
    "camera": (
        "Camera unavailable, use your password",
        "Kamera açılamadı, şifreni gir",
        "Kamera nicht verfügbar, bitte Passwort eingeben",
        "Камера недоступна, введите пароль",
    ),
    "enroll_front": (
        "Look straight at the camera",
        "Kameraya düz bak",
        "Gerade in die Kamera schauen",
        "Смотрите прямо в камеру",
    ),
    "hold_still": (
        "Hold still",
        "Hareket etme",
        "Stillhalten",
        "Не двигайтесь",
    ),
    "enroll_right": (
        "Slowly turn your head to your right",
        "Başını yavaşça sağına çevir",
        "Kopf langsam nach rechts drehen",
        "Медленно поверните голову вправо",
    ),
    "enroll_left": (
        "Now slowly turn all the way to your left",
        "Şimdi yavaşça soluna kadar çevir",
        "Jetzt langsam ganz nach links drehen",
        "Теперь медленно поверните до конца влево",
    ),
    "enroll_again": (
        "Almost done. Move from side to side, more slowly",
        "Az kaldı. Bir yandan öbürüne daha yavaş çevir",
        "Fast fertig. Noch einmal langsamer hin und her drehen",
        "Почти готово. Поворачивайте из стороны в сторону медленнее",
    ),
    "enroll_failed": (
        "Could not get enough clear pictures. Try again with more light",
        "Yeterince net görüntü alınamadı. Daha aydınlık bir yerde tekrar dene",
        "Nicht genug klare Bilder. Bitte mit mehr Licht wiederholen",
        "Не хватило чётких кадров. Попробуйте ещё раз при хорошем свете",
    ),
    "enroll_lost": (
        "The face changed during the scan. Try again",
        "Tarama sırasında yüz değişti. Tekrar dene",
        "Das Gesicht hat während des Scans gewechselt. Bitte wiederholen",
        "Во время сканирования лицо сменилось. Попробуйте ещё раз",
    ),
    "enroll_other": (
        "This does not look like the enrolled person. If it is you, use 'sima enroll "
        "LABEL --force' in a terminal",
        "Kayıtlı kişiye benzemiyor. Bu sensen terminalde 'sima enroll ETİKET --force' "
        "kullan",
        "Das sieht nicht nach der registrierten Person aus. Falls doch: 'sima enroll "
        "NAME --force' im Terminal",
        "Не похоже на сохранённого человека. Если это вы, выполните в терминале 'sima "
        "enroll ИМЯ --force'",
    ),
    "enroll_weak": (
        "Saved, but the live-face check is weak in this light. Put a light in front of "
        "you, or unlocking will often fail",
        "Kaydedildi ama bu ışıkta canlılık kontrolü zayıf. Önünden ışık al, yoksa kilit "
        "çoğu zaman açılmaz",
        "Gespeichert, aber die Lebenderkennung ist bei diesem Licht schwach. Bitte "
        "Licht von vorn",
        "Сохранено, но при таком свете проверка живого лица ненадёжна. Поставьте свет "
        "перед собой, иначе вход часто не сработает",
    ),
    "enroll_done": (
        "Done",
        "Tamamlandı",
        "Fertig",
        "Готово",
    ),
    "hint_noface": (
        "Move your face into the circle",
        "Yüzünü çemberin içine getir",
        "Gesicht in den Kreis bewegen",
        "Поместите лицо в круг",
    ),
    "hint_closer": (
        "Move closer",
        "Biraz yaklaş",
        "Näher kommen",
        "Подвиньтесь ближе",
    ),
    "hint_farther": (
        "Move back a little",
        "Biraz uzaklaş",
        "Etwas zurückgehen",
        "Немного отодвиньтесь",
    ),
    "hint_dark": (
        "Too dark. Turn on a light in front of you",
        "Çok karanlık. Önünden ışık aç",
        "Zu dunkel. Licht vor dir einschalten",
        "Слишком темно. Включите свет перед собой",
    ),
    "hint_blur": (
        "Move more slowly",
        "Daha yavaş hareket et",
        "Langsamer bewegen",
        "Двигайтесь медленнее",
    ),
    "hint_level": (
        "Keep your head upright",
        "Başını dik tut",
        "Kopf gerade halten",
        "Держите голову прямо",
    ),
    "posture_low": (
        "Sit up straight",
        "Dik otur",
        "Gerade sitzen",
        "Сядьте прямо",
    ),
    "posture_close": (
        "You are close to the screen, lean back",
        "Ekrana çok yaklaştın, arkana yaslan",
        "Zu nah am Bildschirm, lehn dich zurück",
        "Вы слишком близко к экрану, откиньтесь назад",
    ),
    "posture_tilt": (
        "Your head is tilted, sit up straight",
        "Başın yana eğik, dik otur",
        "Dein Kopf ist geneigt, sitz gerade",
        "Голова наклонена, сядьте прямо",
    ),
    "posture_learn": (
        "Sit up straight and look at the screen",
        "Dik otur ve ekrana bak",
        "Setz dich gerade hin und schau auf den Bildschirm",
        "Сядьте прямо и смотрите на экран",
    ),
    "posture_good": (
        "You are sitting well",
        "Dik oturuyorsun",
        "Du sitzt gut",
        "Вы сидите ровно",
    ),
    "posture_unseen": (
        "Could not see your face clearly",
        "Yüzünü net göremedim",
        "Dein Gesicht war nicht klar zu sehen",
        "Не удалось чётко увидеть лицо",
    ),
    "posture_off": (
        "The posture reminder is off",
        "Duruş uyarısı kapalı",
        "Die Haltungserinnerung ist aus",
        "Напоминание об осанке выключено",
    ),
    "away": (
        "Nobody here, locking the screen",
        "Kimse yok, ekran kilitleniyor",
        "Niemand da, Bildschirm wird gesperrt",
        "Никого нет, экран блокируется",
    ),
    "extra_on": (
        "Extra security is on: Sima also asks you to turn your head",
        "Ekstra güvenlik açık: Sima başını çevirmeni de isteyecek",
        "Zusätzliche Sicherheit ist an: Sima bittet dich auch, den Kopf zu drehen",
        "Дополнительная защита включена: Sima попросит и повернуть голову",
    ),
    "extra_off": (
        "Extra security is off: your face alone is enough",
        "Ekstra güvenlik kapalı: yüzün tek başına yeterli",
        "Zusätzliche Sicherheit ist aus: Dein Gesicht allein genügt",
        "Дополнительная защита выключена: достаточно одного лица",
    ),
    "extra_no_face": (
        "Set up your face first",
        "Önce yüzünü ayarla",
        "Richte zuerst dein Gesicht ein",
        "Сначала настройте лицо",
    ),
    "away_moved": (
        "The camera looks somewhere else, the screen stays open",
        "Kamera başka yere bakıyor, ekran açık kalıyor",
        "Die Kamera zeigt woanders hin, der Bildschirm bleibt offen",
        "Камера смотрит в другую сторону, экран остаётся открытым",
    ),
    "away_stay": (
        "You moved, the screen stays open",
        "Hareket var, ekran açık kalıyor",
        "Bewegung erkannt, der Bildschirm bleibt offen",
        "Есть движение, экран остаётся открытым",
    ),
    "away_failed": (
        "GNOME did not lock the screen. Is locking switched off in its settings?",
        "GNOME ekranı kilitlemedi. Ayarlarında ekran kilidi kapalı olabilir",
        "GNOME hat nicht gesperrt. Ist die Sperre in den Einstellungen aus?",
        "GNOME не заблокировал экран. Возможно, блокировка отключена в настройках",
    ),
    "away_test": (
        "Counting down 10 seconds. Do not touch the mouse or keyboard. "
        "Nothing on screen? Then the Sima indicator is not running, see: sudo sima doctor",
        "10 saniye geri sayılıyor. Fareye ve klavyeye dokunma. "
        "Ekranda bir şey çıkmıyorsa Sima göstergesi çalışmıyordur, şuna bak: sudo sima doctor",
        "Countdown von 10 Sekunden läuft. Maus und Tastatur nicht berühren. "
        "Nichts zu sehen? Dann läuft die Sima-Anzeige nicht, siehe: sudo sima doctor",
        "Идёт отсчёт 10 секунд. Не трогайте мышь и клавиатуру. "
        "На экране ничего нет? Значит, индикатор Sima не работает, см.: sudo sima doctor",
    ),
    "away_here": (
        "I can see you, the screen stays open",
        "Seni görüyorum, ekran açık kalır",
        "Ich sehe dich, der Bildschirm bleibt offen",
        "Я вас вижу, экран останется открытым",
    ),
    "away_unclear": (
        "Too dark or no picture, so the screen would not be locked",
        "Karanlık ya da görüntü yok, bu durumda ekran kilitlenmez",
        "Zu dunkel oder kein Bild, der Bildschirm würde nicht gesperrt",
        "Темно или нет изображения, экран не будет заблокирован",
    ),
    "camera_changed": (
        "This is not the camera your face was recorded with, use your password",
        "Bu, yüzünün kaydedildiği kamera değil, şifreni gir",
        "Das ist nicht die Kamera, mit der dein Gesicht aufgenommen wurde. Bitte "
        "Passwort eingeben",
        "Это не та камера, с которой записано ваше лицо. Введите пароль",
    ),
}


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
