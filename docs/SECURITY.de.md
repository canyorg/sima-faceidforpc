# Sicherheitsbericht

[English](SECURITY.md) · [Türkçe](SECURITY.tr.md) · **Deutsch** · [Русский](SECURITY.ru.md)

Sima 0.9.0 · Dezember 2026

## Zusammenfassung

Für 0.8.0 wurde der gesamte Code aus Sicht eines Angreifers gelesen. Dabei fanden sich **2 schwere, 3 mittlere und 5 leichte** Schwachstellen. Alle zehn sind behoben. Angriffe, die sich automatisieren lassen, laufen jetzt bei jeder Änderung als Test.

Das war eine Prüfung durch das Projekt selbst, mit Hilfe einer KI (Claude). **Es ist kein unabhängiges Audit.** Sima bleibt im Alpha-Stadium.

**Die Grenze, die kein Code aufhebt:** Eine gewöhnliche Webcam sieht ein flaches Farbbild. Ein sehr gutes Video oder Deepfake, das auf die Anweisungen reagiert, kann sie täuschen. Infrarotsysteme wie Face ID und Windows Hello sind stärker. Nimm Sima, wo es um Bequemlichkeit geht, und ein Passwort oder einen FIDO2-Schlüssel, wo es um Sicherheit geht.

## Schnell oder besonders sicher

Seit 0.9.0 genügt standardmäßig dein Gesicht allein. Das ist schnell, aber weniger sicher als vorher. Mit **zusätzlicher Sicherheit** verlangt Sima auch zwei zufällige Kopfdrehungen, so wie 0.8.0 es immer tat.

| | Schnell (Standard) | Zusätzliche Sicherheit |
|---|---|---|
| Foto auf Papier oder Handy | Prüfung auf Bildschirm und Papier | Dieselbe Prüfung, und ein Foto kann den Kopf nicht drehen |
| Gutes vorbereitetes Video | **Nur die Prüfung auf Bildschirm und Papier** | Müsste auch zwei Richtungen erraten |
| Schadsoftware, die `sudo` aufruft, während du davor sitzt | **Kann Erfolg haben, ohne dass du etwas tust** | Du müsstest den Kopf drehen |

Einschalten kannst du sie im Sima-Fenster oder mit `sudo sima extra on`. Das lohnt sich, wenn andere an deinen Rechner kommen oder du Sima für `sudo` nutzt und Programme startest, denen du nicht ganz vertraust.

## Welche Version ist sicher

| Version | |
|---|---|
| 0.8.0 und neuer | Unterstützt |
| 0.7.0 und älter | **Bitte aktualisieren.** S-01 und S-02 betreffen das Entsperren unter Linux |

Das Windows-Programm meldet niemanden an. S-01 bis S-09 betreffen es deshalb nicht.

## Was geschützt wird und vor wem

Sima schützt deine Sitzung, `sudo` und deine gespeicherten Gesichtsdaten. Root und dem Kernel wird vertraut: Wer sie kontrolliert, hat bereits gewonnen.

| Angreifer | Berücksichtigt |
|---|---|
| Fremde Person an deinem Rechner, mit Fotos oder einem vorbereiteten Video von dir | Ja |
| Dieselbe Person mit eigenem USB-Gerät | Ja, mit Grenzen (siehe unten) |
| Jemand mit Fernzugriff, zum Beispiel über SSH | Ja |
| Andere Benutzer desselben Rechners | Ja |
| Jemand, der deine Festplatte kopiert | Teilweise, nutze Festplattenverschlüsselung |
| Schadsoftware, die bereits unter deinem Konto läuft | Nur sichtbarer gemacht |
| Root, ein veränderter Kernel, jemand mit deinem Passwort | Nein |

## Schwachstellen

Die Einstufung stammt vom Projekt selbst.

| Nr. | Schwere | Was ein Angreifer tun konnte | Jetzt |
|---|---|---|---|
| S-01 | Hoch | Abbrechen (Strg+C) oder die Kamera abziehen, wenn die Richtung nicht zum vorbereiteten Video passte, und unbegrenzt neu versuchen | Eine nicht befolgte Richtung sperrt die Erkennung bis zur Passworteingabe, selbst nach einem Absturz. Zwei Drehungen statt einer. Gilt mit zusätzlicher Sicherheit. Im schnellen Modus zählt ein Abbruch, während ein Bild gezeigt wird, als Fehlversuch |
| S-02 | Hoch | Eine falsche Kamera anschließen, die ein Video direkt einspeist | Das Profil gehört zu einer bestimmten Kamera: Modell, Seriennummer und Anschluss. Virtuelle Kameras werden immer abgelehnt |
| S-03 | Mittel | Eine Anfrage über SSH lokal aussehen lassen und warten, bis du den Kopf drehst | Abgelehnt, solange dieser Benutzer eine Fernsitzung hat oder die Herkunft unklar ist |
| S-04 | Mittel | Die Bildschirmprüfung mit dem geraden Gesicht bestehen und bei der Drehung etwas anderes zeigen | Auch das gedrehte Gesicht wird geprüft. Ein Kopf, der sich bei der Anweisung schon dreht, gilt als Aufnahme. Gilt mit zusätzlicher Sicherheit |
| S-05 | Mittel | Ein Doppelgänger, der einmal hineinkam, konnte das gemerkte Aussehen langsam verschieben | Ohne Passwort wird nichts mehr gelernt |
| S-06 | Niedrig | Ein Programm deines Kontos konnte das Terminal eines `sudo sima`-Befehls erreichen | Hilfsbefehle laufen ohne Terminal und mit festen Pfaden |
| S-07 | Niedrig | Das Einstellungsfenster behielt seine Administratorrechte, solange es offen war | Sie enden nach 5 Minuten ohne Benutzung |
| S-08 | Niedrig | Die Einstellungsdatei konnte die Bildschirmprüfung abschalten | Solche Werte werden abgelehnt. Die Kopfdrehung ist seit 0.9.0 eine sichtbare Wahl |
| S-09 | Niedrig | Ein verstecktes Programm konnte nach deinem Gesicht fragen, ohne sich zu nennen | Die Anzeige nennt den Dienst, zum Beispiel "sudo: ..." |
| S-10 | Niedrig | Ein manipuliertes Bauwerkzeug hätte ins Programm gelangen können | Alle Bauschritte und Pakete sind auf genaue Prüfsummen festgelegt |

### S-01 in Zahlen

Hier geht es um die zusätzliche Sicherheit. Ohne Kopfdrehungen kommt ein Video hinein, das die Bildschirmprüfung besteht.

Der Test spielt einen Angreifer mit einem vorbereiteten Video durch, das nicht als Bildschirm erkannt wird. Also den schlimmsten Fall.

| | Kommt hinein |
|---|---|
| 0.7.0 | 20 von 20 |
| 0.8.0 oder 0.9.0 mit zusätzlicher Sicherheit | 87 von 300 (29 %, erwartet 25 %), danach ist das Passwort nötig |

Jedes richtige Passwort erlaubt einen neuen Versuch. `challenge_steps = 3` in `/etc/sima/config.toml` halbiert die Chance noch einmal. Wer passend zur Anweisung zwischen Videos wechseln kann, wird von den Drehungen **nicht** aufgehalten, nur von der Bildschirmprüfung.

## Was wogegen hilft

| Versuch | Schutz |
|---|---|
| Andere Person | Übereinstimmung in 5 Bildern eines durchgehend verfolgten Gesichts, 3 mit zusätzlicher Sicherheit |
| Foto auf Papier oder Handy | Prüfung auf Bildschirm und Papier. Mit zusätzlicher Sicherheit auch zwei zufällige Kopfdrehungen |
| Foto hin und her drehen | Mit zusätzlicher Sicherheit: Die Drehung wird im Gesicht selbst gemessen, wo sich ein flaches Bild kaum verändert |
| Gesicht zwischendurch wechseln | Durchgehende Verfolgung. Mit zusätzlicher Sicherheit muss das gedrehte Gesicht zum geraden passen |
| Immer wieder probieren | Pause nach 5 Fehlversuchen, nach einer nicht befolgten Richtung sofort |
| Kopierte Gesichtsdaten | AES-256-GCM, an den Benutzernamen gebunden, Schlüssel im TPM versiegelt, falls vorhanden |
| Ausgetauschte Modelle | SHA-256-Prüfung bei jedem Start |
| Eine Lücke im Dienst selbst | Kein Netzwerk, kein Zugriff auf Home-Ordner, kurze Liste erlaubter Systemaufrufe, ein einziges Sonderrecht (chown). `systemd-analyze security` bewertet ihn mit 1.5 (0 ist am besten, 10 am schlechtesten) |

## Was übrig bleibt

- **Gute Videos, Deepfakes und 3D-Masken.** Im schnellen Modus müssen sie nur die Bildschirmprüfung bestehen. Mit zusätzlicher Sicherheit müssen sie auch auf die Anweisungen reagieren.
- **Eineiige Zwillinge** oder sehr ähnliche Personen.
- **Zwang, in die Kamera zu sehen.**
- **Schadsoftware unter deinem Konto.** Sie kann `sudo` aufrufen, während du davor sitzt. Im schnellen Modus genügt das, mit zusätzlicher Sicherheit müsstest du den Kopf drehen. Erscheint die Anzeige, ohne dass du etwas gestartet hast, sieh weg und drücke Strg+C.
- **Ein spezielles USB-Gerät**, das die Seriennummer deiner Kamera nachahmt und im selben Anschluss steckt.
- **Eine kopierte, unverschlüsselte Festplatte.** Ohne TPM liegt der Schlüssel auf derselben Platte. Auch mit TPM kann ihn jemand erreichen, der deinen Rechner mit einem eigenen System startet. Nutze LUKS und Secure Boot.
- **Zurückgespielte alte Daten.** Wer Root-Rechte hat, kann ein älteres Profil wiederherstellen.
- **SELinux (Fedora).** Die Regel, über die der Anmeldebildschirm Sima erreicht, ist weiter als nötig, weil Sima keinen eigenen SELinux-Typ hat.
- **Automatisches Sperren ist eine Bequemlichkeit.** Bei verdeckter, weggedrehter oder belegter Kamera, im Dunkeln oder wenn irgendein Gesicht zu sehen ist, sperrt es nicht.
- **Sima.exe ist nicht signiert.** Jede Version hat eine Prüfsumme, ab 0.8.0 auch einen Nachweis von GitHub, wo sie gebaut wurde.
- **Pillow (Windows)** hat eine veröffentlichte Lücke ohne Korrektur (CVE-2026-137940). Sie betrifft manipulierte Bilddateien. Sima öffnet keine.

## Wie getestet wurde

- 91 automatische Tests, darunter Angriffe auf den Dienst, ein bösartiger Dienst gegen das Anmeldemodul (mit Erkennung von Speicherfehlern) und zufällige Eingaben.
- Echte Anmeldung mit echten Modellen an Testvideos, in beiden Modi: Besitzer, dessen Video auf einem simulierten Handy, andere Person, Standbild, geschwenktes Bild, verändertes Aussehen.
- Installation, `sudo` und Entfernen auf Fedora 43 und 44, Ubuntu 24.04, 26.04 und 26.10 sowie Debian 13.
- CodeQL: 0 Funde. Paketprüfung: nichts bekannt außer der Pillow-Lücke oben.

**Nicht getestet:** echte Ausdrucke, Handys, Masken und Deepfakes vor einer echten Kamera in einer Menge, aus der sich eine Fehlerquote ableiten ließe. Die folgenden Zahlen sind eine grobe Kontrolle, kein Benchmark.

| Ähnlichkeit (300 Paare aus 25 Bildern) | ArcFace R50 | SFace |
|---|---|---|
| Gleiche Person, niedrigster Wert | 0.52 | 0.60 |
| Gleiche Person mit gezeichneter Brille und Bart, niedrigster Wert | 0.40 | 0.41 |
| Verschiedene Personen, höchster Wert | 0.20 | 0.34 |
| **Nötig zum Entsperren** | **0.38** | **0.50** |
| **Nötig zum Lernen, mit Passwort** | **0.30** | **0.42** |

Ein bis zu 50 Grad gekipptes Foto veränderte den Drehwert um höchstens 0.09. Nötig sind 0.18.

## Empfohlene Einstellungen

1. Festplatte verschlüsseln (LUKS) und Secure Boot eingeschaltet lassen.
2. Sima für den Sperrbildschirm nutzen. Wenn du oft unbekannte Programme startest, schalte es für `sudo` ab: `sudo sima pam disable sudo`.
3. Zusätzliche Sicherheit einschalten: `sudo sima extra on`. Für noch mehr `challenge_steps = 3` setzen.
4. Neue Kamera oder anderer USB-Anschluss: `sudo sima camera trust`.
5. Ab und zu `sudo sima doctor` ansehen. Dort stehen die letzten Versuche.

## Wie das Passwort bemerkt wird

Wird das Gesicht abgelehnt, gibt der Dienst dem Anmeldemodul ein Einmal-Token. Programme erreichen den nächsten Anmeldeschritt nur mit richtigem Passwort. Kommt das Token von dort zurück, war es richtig. Es gilt einmal und drei Minuten lang. Ohne das Token wird nichts gelernt und keine Sperre aufgehoben.

## Eine Lücke melden

Bitte kein öffentliches Issue anlegen. [Melde sie vertraulich](https://github.com/canyorg/sima-faceidforpc/security/advisories/new) und beschreibe, wie sie sich nachstellen lässt.
