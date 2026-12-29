<p align="center"><img src="ui/io.github.canyorg.Sima.svg" width="96" alt=""></p>
<h1 align="center">Sima - faceidforpc</h1>
<p align="center">Gesichtserkennung für Linux mit einer gewöhnlichen Webcam. Automatisches Sperren und Haltungserinnerung für Linux und Windows.</p>

<div align="center">

[English](README.md) · [Türkçe](README.tr.md) · **Deutsch** · [Русский](README.ru.md)

</div>

In die Kamera schauen, und `sudo`, der Sperrbildschirm oder der Anmeldebildschirm öffnet sich. Dein Passwort funktioniert immer weiter. Sima läuft vollständig auf deinem Rechner.

> **Status: Alpha.** Eine gewöhnliche Kamera erreicht nicht die Sicherheit von Infrarotsystemen wie Face ID oder Windows Hello. Sima soll bequemer sein als dein Passwort, nicht stärker. Lies vorher die Seite zur [Sicherheit](docs/SECURITY.de.md).

## Bildschirmfotos

| Einstellungen | Einrichtung | Zweiter Scan mit Brille |
|:---:|:---:|:---:|
| ![Einstellungen](docs/img/settings.de.png) | ![Einrichtung](docs/img/scan.de.png) | ![Zweiter Scan mit Brille](docs/img/glasses.de.png) |

Das sagt die Anzeige oben am Bildschirm:

![Das sagt die Anzeige oben am Bildschirm](docs/img/indicator.de.png)

<sub>Das Gesicht im Bild der Einrichtung ist gezeichnet.</sub>

## Funktionen

- **Lernt dein verändertes Aussehen.** Machen neue Brille, Bart oder Frisur Sima unsicher, fragt es einmal nach dem Passwort. Stimmt es, merkt es sich dieses Aussehen.
- **Zusätzliche Sicherheit, wenn du willst.** Dein Gesicht allein entsperrt in etwa einer Sekunde. Mit zusätzlicher Sicherheit verlangt Sima auch zwei zufällige Kopfdrehungen, was kein Foto kann. Ist eine Drehung falsch, fehlt sie oder brichst du ab, pausiert die Erkennung bis zur Passworteingabe.
- **Nur mit deiner Kamera.** Dein Gesicht ist an die Kamera gebunden, mit der es aufgenommen wurde. Fremde Kameras und Fernzugriffe werden abgelehnt.
- **Geführte Einrichtung.** Stillhalten, dann den Kopf von rechts nach links drehen, während sich der Ring füllt. Ein zweiter Scan erfasst die Brille.
- **Anzeige auf dem Bildschirm.** Ein kleines Gesicht oben auf dem GNOME-Desktop und dem Sperrbildschirm sagt, was zu tun ist. Auf Wunsch auch auf dem Anmeldebildschirm.
- **Sperrt, wenn du weggehst (optional).** Alle 20 Minuten, oder so oft du willst, prüft Sima, ob du da bist. Zuerst zählt, wann Maus oder Tastatur zuletzt benutzt wurden. Erst nach 10 ruhigen Minuten schaut die Kamera. Ist niemand da, zählt es 10 Sekunden herunter und sperrt den Bildschirm.
- **Erinnert ans gerade Sitzen (optional).** Es merkt sich deine aufrechte Haltung und meldet sich, wenn du zusammensackst, zu nah kommst oder den Kopf neigst.
- **Privat.** Es werden keine Bilder gespeichert, und der Dienst hat keinen Netzwerkzugriff. Dein Gesicht liegt als verschlüsselte Zahlen vor. Den Schlüssel schützt das TPM, falls vorhanden.
- **Erst das Passwort.** Nach einem Neustart, nach 72 Stunden und nach fünf Fehlversuchen.
- **Vier Sprachen.** Deutsch, Englisch, Türkisch und Russisch, passend zur Systemsprache.

## So funktioniert es

### Entsperren mit dem Gesicht

1. Du startest `sudo` oder weckst den Sperrbildschirm. Sima schaltet die Kamera ein und zeigt oben auf dem Bildschirm ein kleines Gesicht.
2. Es vergleicht dein Gesicht mit dem gespeicherten und prüft, dass es kein Foto und kein Bildschirm ist.
3. Passt alles, wird nach etwa einer Sekunde entsperrt. Wenn nicht, gibst du wie gewohnt dein Passwort ein.

**Mit zusätzlicher Sicherheit** sollst du auch zweimal den Kopf drehen, jedes Mal in eine zufällige Richtung. Ein Foto kann das nicht, und ein vorbereitetes Video müsste die Richtung erraten. Einschalten kannst du sie im Sima-Fenster oder mit `sudo sima extra on`.

Nach einem Neustart, nach 72 Stunden und nach fünf Fehlversuchen fragt Sima zuerst nach dem Passwort. Ist eine verlangte Drehung falsch, fehlt sie oder brichst du ab, fragt es sofort danach.

Siehst du anders aus, zum Beispiel mit neuer Brille, ist Sima vielleicht unsicher und fragt nach dem Passwort. War es richtig, merkt es sich dieses Aussehen.

### Sperren, wenn du weggehst

```mermaid
flowchart TD
    A[Zeit für eine Prüfung] --> B{Maus oder Tastatur in den<br>letzten 10 Minuten benutzt?}
    B -- ja --> O[Bildschirm bleibt offen,<br>Kamera bleibt aus]
    B -- nein --> C{Sieht die Kamera<br>jemanden?}
    C -- ja --> P[Bildschirm bleibt offen]
    C -- "nein, zweimal hintereinander" --> D[10 Sekunden Countdown]
    D -- "jemand kommt oder<br>die Maus bewegt sich" --> P
    D -- niemand --> L[Bildschirm wird gesperrt]
```

Liest du oder schaust du einen Film, ohne etwas anzufassen, sieht dich die Kamera und der Bildschirm bleibt offen. Er bleibt auch offen, wenn es dunkel ist oder die Kamera woanders hin gedreht wurde. Das erkennt Sima am Hintergrund hinter dir.

### Gerade sitzen

Beim Einschalten merkt sich Sima, wie hoch und wie groß dein Gesicht im Bild ist. Später vergleicht es und meldet sich, wenn du zweimal hintereinander zusammengesunken sitzt, zu nah bist oder den Kopf schief hältst.

### Was gespeichert wird

| | |
|---|---|
| Dein Gesicht | Als verschlüsselte Zahlen, nur auf diesem Computer |
| Deine gerade Haltung | Drei Zahlen |
| Der Hintergrund hinter dir | Einige hundert Punkte, nur im Arbeitsspeicher, nach einem Neustart weg |
| Maus und Tastatur | Nur wann sie zuletzt benutzt wurden, nie was du tippst |
| Bilder und Videos | Nie |

## Voraussetzungen

- Fedora 43 und 44, Ubuntu 24.04, 26.04 und 26.10 oder Debian 13. Die Installation wird auf allen getestet.
- Python 3.12 oder neuer und systemd
- Eine Webcam
- GNOME 46 bis 51 für Fenster und Anzeige. Ohne GNOME funktioniert alles Übrige im Terminal.

## Installation

**1.** Installieren. Lädt etwa 200 MB und ändert nichts an der Anmeldung:

```bash
git clone https://github.com/canyorg/sima-faceidforpc sima
cd sima
sudo ./install.sh
```

**2.** Einmal ab- und wieder anmelden, **Sima** im App-Menü öffnen (oder `sima-setup` starten) und das Gesicht einrichten. Ohne Desktop: `sudo sima enroll`. Danach die Werte prüfen:

```bash
sudo sima test
```

**3.** `match` sollte über 0,38 und `live` über 0,70 liegen. Lass in einem zweiten Terminal eine Root-Shell offen (`sudo -i`) und schalte es für `sudo` ein:

```bash
sudo sima pam enable sudo
sudo -k; sudo ls
sudo -k; sudo ls
```

**4.** Das erste `sudo` nach einem Neustart fragt nach dem Passwort, das nächste nach deinem Gesicht. Klappt das, auch für Sperr- und Anmeldebildschirm einschalten:

```bash
sudo sima pam enable gdm-password
```

**5.** Optional: Anzeige auch auf dem Anmeldebildschirm.

```bash
sudo sima login-indicator enable
```

## Windows

Die Windows-Version prüft alle 10 Minuten, ob jemand da ist, und sperrt sonst den Bildschirm wie mit Windows+L. Alle 5 Minuten prüft sie deine Haltung und erinnert ans gerade Sitzen. Beides ist ab dem ersten Start **an** und lässt sich im Fenster ausschalten oder ändern. Die Kamera leuchtet bei jeder Prüfung etwa zwei Sekunden und während des Countdowns vor dem Sperren. Nichts wird aufgezeichnet.

[Sima.exe herunterladen](https://github.com/canyorg/sima-faceidforpc/releases/latest) und starten. Keine Installation nötig. Die Datei ist nicht signiert, deshalb warnt Windows beim ersten Mal.

**Sie meldet dich nicht mit dem Gesicht an.** Dafür müsste dein Passwort gespeichert und dem Anmeldebildschirm übergeben werden, was mit einer gewöhnlichen Webcam nicht sicher ist. Nutze dafür Windows Hello. Mehr dazu: [windows/README.md](windows/README.md) (Englisch).

<img src="docs/img/windows.de.png" width="420" alt="Sima unter Windows">

## Automatisches Sperren und Haltungserinnerung

Unter Linux ist beides **aus**, bis du es einschaltest, im Sima-Fenster oder im Terminal:

```bash
sudo sima away on 20
sudo sima posture on 5
sudo sima away off
sudo sima posture off
```

- Die Kamera leuchtet bei jeder Prüfung etwa zwei Sekunden und während des Countdowns vor dem Sperren. Nichts wird aufgezeichnet.
- Wurden Maus oder Tastatur in den letzten 10 Minuten benutzt, bleibt die Kamera aus und der Bildschirm offen. Prüfst du öfter als alle 10 Minuten, gilt diese kürzere Zeit. Sima erfährt nur, wann sie zuletzt benutzt wurden, nie was du tippst.
- Ist auch die Haltungserinnerung an, sperrt auch deren Prüfung, wenn sie niemanden findet und Maus und Tastatur für die Dauer ihres Intervalls geruht haben. Mit den voreingestellten 5 Minuten ist das etwa 5 Minuten, nachdem du gegangen bist. Diese Prüfung schaltet die Kamera auch ein, während du tippst, denn sie muss sehen, wie du sitzt.
- Der Bildschirm wird nicht gesperrt, wenn es dunkel ist, die Kamera woanders hin zeigt oder ein anderes Programm die Kamera nutzt.
- Das automatische Sperren braucht die GNOME-Anzeige. Lass auch die Bildschirmsperre von GNOME eingeschaltet.
- Nach dem Verschieben der Kamera oder einem Stuhlwechsel `sima posture on` erneut ausführen. Das ist eine Erinnerung, kein medizinischer Rat.

## Befehle

| | |
|---|---|
| `sima-setup` | Das Sima-Fenster (ohne `sudo`) |
| `sima enroll [NAME]` | Aussehen im Terminal aufnehmen, zum Beispiel `sudo sima enroll glasses` |
| `sima test` | 15 Sekunden lang Werte für Übereinstimmung, Lebenderkennung und Licht |
| `sima list` / `sima remove NAME` | Gespeichertes Aussehen anzeigen oder löschen |
| `sima forget` / `sima wipe` | Automatisch Gelerntes / alle Gesichtsdaten löschen |
| `sima doctor` | Installation prüfen und letzte Versuche zeigen |
| `sima away on [MIN]` / `off` / `now` | Sperren, wenn niemand da ist, Standard 20 Minuten |
| `sima posture on [MIN]` / `off` / `now` | Haltungserinnerung, Standard 5 Minuten |
| `sima pam enable\|disable SERVICE` | Für `sudo`, `gdm-password`, `sddm` oder `lightdm` ein- oder ausschalten |
| `sima indicator enable\|disable` / `sima login-indicator enable\|disable` | Anzeige auf Desktop und Sperrbildschirm / auf dem Anmeldebildschirm |
| `sima camera show` / `sima camera trust` | Zeigt die akzeptierte Kamera / akzeptiert die aktuelle |
| `sima extra on` / `off` | Zusätzliche Sicherheit: auch Kopfdrehungen verlangen, standardmäßig aus |

Alle Befehle außer `sima-setup` brauchen `sudo`. Die Einstellungen stehen in `/etc/sima/config.toml`.

## Problemlösung

- **"Das ist nicht die Kamera, mit der dein Gesicht aufgenommen wurde":** Die Kamera ist neu oder steckt in einem anderen USB-Anschluss. Führe `sudo sima camera trust` aus.
- **Ich werde nicht erkannt:** `sudo sima doctor` zeigt die letzten Versuche und den Grund. Am meisten hilft eine neue Aufnahme im aktuellen Licht: `sudo sima enroll abend`.
- **Keine Anzeige:** Einmal ab- und anmelden, dann die Zeile `indicator` in `sudo sima doctor` ansehen.
- **Der Anmeldebildschirm ist defekt:** Strg+Alt+F3 drücken, mit Passwort anmelden und nacheinander ausführen: `sudo sima login-indicator disable`, `sudo sima pam disable gdm-password`, `sudo reboot`.
- **Chrome oder WLAN fragt nach einem Passwort:** Die Gesichtserkennung kann den GNOME-Schlüsselbund nicht öffnen. Eine Anmeldung mit Passwort schon.

## Änderungen

**0.9.0**

- **Dein Gesicht allein entsperrt jetzt, in etwa einer Sekunde.** Die Kopfdrehungen sind zur Option namens zusätzliche Sicherheit geworden, und die ist nach dem Update aus. Wenn du den Schutz von 0.8 willst, schalte sie im Sima-Fenster oder mit `sudo sima extra on` ein. Was das für die Sicherheit heißt: [Sicherheitsbericht](docs/SECURITY.de.md).
- Dafür prüft der schnelle Modus mehr Bilder und lehnt ab, wenn auch nur eines nach Bildschirm aussieht.

**0.8.4**

- Neu: Findet die Haltungsprüfung einen leeren Stuhl, zählt sie 10 Sekunden herunter und sperrt, genau wie das automatische Sperren. Dafür muss das automatische Sperren eingeschaltet sein, und Maus und Tastatur müssen für das Intervall der Haltungsprüfung geruht haben, normalerweise 5 Minuten.

<details>
<summary>Frühere Versionen</summary>

**0.8.3**

- Neu: Das automatische Sperren achtet zuerst auf Maus und Tastatur. Wurden sie in den letzten 10 Minuten benutzt, bleibt die Kamera aus. Erst danach schaut die Kamera, und ist niemand da, wird gesperrt.
- Wenn du weggehst, sperrt der Bildschirm jetzt etwa 10 Minuten nach der letzten Eingabe und wartet nicht mehr das nächste volle Intervall ab.

**0.8.2**

- Neu: Während des Countdowns schaut die Kamera weiter. Kommt jemand, bleibt der Bildschirm offen.
- Neu: Zeigt die Kamera woanders hin, merkt Sima das und sperrt nicht. Dafür behält es den Hintergrund hinter dir als einige hundert Punkte, nur im Arbeitsspeicher. Vor einer leeren Wand kann es das nicht erkennen.

**0.8.1**

- Behoben: automatisches Sperren. `sudo sima away now` kündigte die Sperre an, sperrte aber nie. Jetzt zählt es 10 Sekunden herunter und sperrt.
- Behoben: Wer kurz vor einer Prüfung wegging, ließ den Bildschirm bis zur nächsten offen. Sima wartet jetzt, bis 30 Sekunden lang keine Eingabe kam, und zählt dann herunter.
- Bewegst du beim Countdown die Maus oder verweigert GNOME die Sperre, sagt die Anzeige das.

**0.8.0**

- **Sicherheitsupdate, bitte installieren.** Eine Prüfung des gesamten Codes fand zehn Schwachstellen. Alle sind behoben. Details: [Sicherheitsbericht](docs/SECURITY.de.md).
- Zwei zufällige Kopfdrehungen statt einer. Nach einer falschen, fehlenden oder abgebrochenen Drehung wird das Passwort verlangt.
- Dein Gesicht ist an deine Kamera gebunden. Gib nach dem Update einmal dein Passwort ein. Bei neuer Kamera oder anderem USB-Anschluss: `sudo sima camera trust`.
- Ohne Passwort wird nichts mehr gelernt, auch kein langsam wachsender Bart.
- Die Anzeige sagt, wer fragt, zum Beispiel sudo.

**0.7.0**

- Das Projekt heißt jetzt sima-faceidforpc, weil es nicht mehr nur unter Linux läuft.
- Windows: Beide Helfer sind ab dem ersten Start an, automatisches Sperren alle 10 Minuten und Haltungserinnerung alle 5. Beides lässt sich im Fenster ausschalten.
- Windows: Beim ersten Start bittet Sima dich, gerade zu sitzen, und merkt sich diese Haltung. Sieht es dich nicht, versucht es das später erneut.

**0.6.0**

- Neu: Sima für Windows, eine Datei ohne Installation, mit automatischem Sperren und Haltungserinnerung.
- Ubuntu 24.04, 26.04 und 26.10 sowie Debian 13 werden unterstützt. Jede Änderung wird dort und auf Fedora 43 und 44 installiert und getestet.
- GNOME 51 wird unterstützt, ein Fehler unter GNOME 50 ist behoben.
- Auf dem Anmeldebildschirm kommt die Gesichtserkennung jetzt nach den Prüfungen des Systems, etwa der Sperre für root.

**0.5.0**

- Neu: Sperrt den Bildschirm, wenn niemand da ist, nach 10 Sekunden Countdown. Eine Mausbewegung bricht ab.
- Neu: Das Sima-Fenster mit allen Einstellungen an einem Ort.
- Russisch ist dabei, und diese Seite gibt es in vier Sprachen mit eigenen Bildschirmfotos.

**0.4.0**

- Neu: Haltungserinnerung. Sie merkt sich deine aufrechte Haltung und meldet sich, wenn du zusammensackst, zu nah kommst oder den Kopf neigst.

**0.3.0**

- Erkennt dich leichter: niedrigere Schwelle (0,38 statt 0,42), mehr Zeit (6 statt 4 Sekunden) und eine kleinere Kopfdrehung.
- Pausiert erst nach fünf statt drei Fehlversuchen.
- Folgt langsamen Veränderungen, etwa einem wachsenden Bart, von selbst.
- `sima doctor` zeigt auch die Anzeige und die letzten Versuche mit Grund.

**0.2.0**

- Geführte Einrichtung: stillhalten, dann den Kopf von rechts nach links drehen, während sich ein Ring füllt.
- Anzeige mit grünem Gesicht auf Desktop, Sperrbildschirm und auf Wunsch dem Anmeldebildschirm.
- Hinweise beim Scannen, etwa stillhalten, näher kommen oder Brille abnehmen.

**0.1.0**

- Erste Version: Gesichtserkennung für `sudo`, Sperr- und Anmeldebildschirm als Ersatz für Howdy.
- Lernt verändertes Aussehen nach dem richtigen Passwort und verlangt gegen Fotos eine zufällige Kopfdrehung.
- Verschlüsselte Gesichtsdaten, ein eigener geschützter Dienst, nach dem Neustart erst das Passwort.

</details>

## Deinstallieren

```bash
sudo ./uninstall.sh
```

Entfernt alles, auch deine Gesichtsdaten.

## Sicherheit

Wie Angriffe abgewehrt werden, was gefunden und behoben wurde und wovor Sima **nicht** schützt: [Sicherheitsbericht](docs/SECURITY.de.md).

## Lizenzen

Der Code steht unter MIT. Die Modelle werden bei der Installation geladen und haben eigene Lizenzen:

| | | |
|---|---|---|
| YuNet | Findet das Gesicht | MIT |
| MiniFASNet | Erkennt Ausdrucke und Bildschirme | Apache-2.0 |
| ArcFace R50 | Erkennt die Person (Standard) | InsightFace, **nur nichtkommerzielle Forschung** |
| SFace (`./install.sh --sface`) | Erkennt die Person | Apache-2.0 |

---

<sub>Sima ist ein unabhängiges Projekt, nicht mit Apple verbunden und nicht von Apple unterstützt. Face ID ist eine Marke von Apple Inc.</sub>
