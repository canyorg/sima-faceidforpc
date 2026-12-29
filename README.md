<p align="center"><img src="ui/io.github.canyorg.Sima.svg" width="96" alt=""></p>
<h1 align="center">Sima - faceidforpc</h1>
<p align="center">Face unlock for Linux with an ordinary webcam. Automatic locking and posture reminder for Linux and Windows.</p>

<div align="center">

**English** · [Türkçe](README.tr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md)

</div>

Look at the camera and `sudo`, the lock screen or the login screen opens. Your password always keeps working. Sima runs entirely on your computer.

> **Status: alpha.** An ordinary camera cannot match infrared systems such as Face ID or Windows Hello. Sima is meant to be more convenient than your password, not stronger. Read [Security](docs/SECURITY.md) before you rely on it.

## Screenshots

| Settings | Setup | Second scan with glasses |
|:---:|:---:|:---:|
| ![Settings](docs/img/settings.en.png) | ![Setup](docs/img/scan.en.png) | ![Second scan with glasses](docs/img/glasses.en.png) |

What the indicator at the top of the screen says:

![What the indicator at the top of the screen says](docs/img/indicator.en.png)

<sub>The face in the setup picture is a drawing.</sub>

## Features

- **Learns your changing looks.** If new glasses, a beard or a haircut make it unsure, it asks for your password once. When the password is right, it remembers that look.
- **Extra security, if you want it.** Your face alone unlocks in about a second. Switch on extra security and Sima also asks for two random head turns, which no photo can do. If a turn is wrong, missing or cancelled, face unlock pauses until you use your password.
- **Works with your camera only.** Your face is tied to the camera it was recorded with. A camera someone else plugs in is refused, and so are remote logins.
- **Guided setup.** Hold still, then turn your head from right to left while the ring fills up. A second scan covers glasses.
- **On-screen indicator.** A small face at the top of the GNOME desktop and lock screen tells you what to do. It can be added to the login screen.
- **Locks when you walk away (optional).** Every 20 minutes, or as often as you like, Sima checks whether you are there. First it looks at when the mouse or keyboard was last used. Only after 10 quiet minutes does it ask the camera. If nobody is there, it counts down 10 seconds and locks the screen.
- **Reminds you to sit up straight (optional).** It remembers how you sit when upright and tells you when you slump, lean in or tilt your head.
- **Private.** No pictures are stored and the service has no network access. Your face is saved as encrypted numbers, with the key sealed by the TPM if there is one.
- **Password first.** After a restart, after 72 hours and after five failures.
- **Four languages.** English, Turkish, German and Russian, chosen from your system language.

## How it works

### Unlocking with your face

1. You run `sudo` or wake the lock screen. Sima switches the camera on and shows a small face at the top of the screen.
2. It compares your face with the saved one and checks that it is not a photo or a screen.
3. If everything fits, it opens, after about a second. If not, you type your password as usual.

**With extra security** Sima also asks you to turn your head twice, each time to a random side. A photo cannot do that, and a prepared video would have to guess. Switch it on in the Sima window or with `sudo sima extra on`.

After a restart, after 72 hours and after five failed attempts, Sima asks for the password first. If a requested turn is wrong, missing or cancelled, it asks for the password right away.

If you look different, for example with new glasses, Sima may be unsure and ask for the password. When it is right, that look is remembered.

### Locking when you walk away

```mermaid
flowchart TD
    A[Time for a check] --> B{Mouse or keyboard used<br>in the last 10 minutes?}
    B -- yes --> O[Screen stays open,<br>camera stays off]
    B -- no --> C{Does the camera<br>see somebody?}
    C -- yes --> P[Screen stays open]
    C -- "no, twice in a row" --> D[10 second countdown]
    D -- "somebody comes or<br>the mouse moves" --> P
    D -- nobody --> L[Screen locks]
```

So if you read or watch a film without touching anything, the camera sees you and the screen stays open. It also stays open if the room is dark or the camera has been turned to look somewhere else. Sima recognizes that by the background behind you.

### Sitting up straight

When you switch this on, Sima notes how high and how large your face is in the picture. Later it compares, and tells you if you slump, lean in or tilt your head twice in a row.

### What is saved

| | |
|---|---|
| Your face | As encrypted numbers, on this computer only |
| Your upright position | Three numbers |
| The background behind you | A few hundred points, in memory only, gone after a restart |
| Mouse and keyboard | Only when they were last used, never what you type |
| Pictures and videos | Never |

## Requirements

- Fedora 43 and 44, Ubuntu 24.04, 26.04 and 26.10, or Debian 13. Installation is tested on each of them.
- Python 3.12 or newer and systemd
- A webcam
- GNOME 46 to 51 for the window and the indicator. Without GNOME, everything else works in the terminal.

## Installation

**1.** Install. This downloads about 200 MB and does not change your login:

```bash
git clone https://github.com/canyorg/sima-faceidforpc sima
cd sima
sudo ./install.sh
```

**2.** Log out and in once, open **Sima** from the app menu (or run `sima-setup`) and set up your face. Without a desktop use `sudo sima enroll`. Then check the values:

```bash
sudo sima test
```

**3.** `match` should be above 0.38 and `live` above 0.70. Keep a root shell open in a second terminal (`sudo -i`) and turn it on for `sudo`:

```bash
sudo sima pam enable sudo
sudo -k; sudo ls
sudo -k; sudo ls
```

**4.** The first `sudo` after a restart asks for the password, the next one for your face. If that works, turn it on for the lock and login screens:

```bash
sudo sima pam enable gdm-password
```

**5.** Optional: show the indicator on the login screen too.

```bash
sudo sima login-indicator enable
```

## Windows

The Windows version locks the screen, like Windows+L, when nobody has been there at a check (every 10 minutes), and reminds you to sit up straight (every 5 minutes). Both are **on** from the first start and can be switched off or changed in the window. The camera light goes on for about two seconds at each check, and during the countdown before locking. Nothing is recorded.

[Download Sima.exe](https://github.com/canyorg/sima-faceidforpc/releases/latest) and run it. It needs no installation. The file is not signed, so Windows shows a warning the first time.

**It does not sign you in with your face.** For that, Windows needs your stored password inside its sign-in screen, which is not safe with an ordinary webcam. Use Windows Hello instead. Details: [windows/README.md](windows/README.md).

<img src="docs/img/windows.en.png" width="420" alt="Sima on Windows">

## Automatic locking and posture reminder

On Linux both are **off** until you switch them on, in the Sima window or in the terminal:

```bash
sudo sima away on 20
sudo sima posture on 5
sudo sima away off
sudo sima posture off
```

- The camera light goes on for about two seconds at each check, and during the countdown before locking. Nothing is recorded.
- If the mouse or keyboard was used in the last 10 minutes, the camera stays off and the screen open. If you check more often than every 10 minutes, that shorter time counts. Sima learns only when they were last used, never what you type.
- If the posture reminder is on as well, its check also locks when it finds nobody and the mouse and keyboard have been quiet for as long as its interval. With the default of 5 minutes, that is about 5 minutes after you leave. Its camera check also runs while you type, because it has to see how you sit.
- The screen is not locked if the room is dark, if the camera points somewhere else, or if another program is using the camera.
- Automatic locking needs the GNOME indicator. Keep GNOME's own screen lock switched on as well.
- Run `sima posture on` again after moving the camera or changing your chair. It is a nudge, not medical advice.

## Commands

| | |
|---|---|
| `sima-setup` | The Sima window (without `sudo`) |
| `sima enroll [NAME]` | Record a look in the terminal, for example `sudo sima enroll glasses` |
| `sima test` | Live match, liveness and light values for 15 seconds |
| `sima list` / `sima remove NAME` | Show or delete saved looks |
| `sima forget` / `sima wipe` | Delete what was learned automatically / all face data |
| `sima doctor` | Check the installation and show the latest attempts |
| `sima away on [MIN]` / `off` / `now` | Lock when nobody is there, default 20 minutes |
| `sima posture on [MIN]` / `off` / `now` | Posture reminder, default 5 minutes |
| `sima pam enable\|disable SERVICE` | Turn face unlock on or off for `sudo`, `gdm-password`, `sddm` or `lightdm` |
| `sima indicator enable\|disable` / `sima login-indicator enable\|disable` | Indicator on the desktop and lock screen / on the login screen |
| `sima camera show` / `sima camera trust` | Show the camera Sima accepts / accept the current one |
| `sima extra on` / `off` | Extra security: also ask for head turns, off by default |

All commands except `sima-setup` need `sudo`. Settings are in `/etc/sima/config.toml`.

## Troubleshooting

- **"This is not the camera your face was recorded with":** You have a new camera or used another USB socket. Run `sudo sima camera trust`.
- **It does not recognize me:** `sudo sima doctor` shows the latest attempts and why they failed. Recording yourself again in the current light helps most: `sudo sima enroll evening`.
- **No indicator:** Log out and in once, then look at the indicator line in `sudo sima doctor`.
- **The login screen is broken:** Press Ctrl+Alt+F3, log in with your password and run `sudo sima login-indicator disable`, `sudo sima pam disable gdm-password` and `sudo reboot`.
- **Chrome or Wi-Fi asks for a password:** Face unlock cannot open the GNOME keyring. Logging in with the password once does.

## Changes

**0.9.0**

- **Your face alone now unlocks, in about a second.** The head turns have become an option called extra security, and it is off after the update. Switch it on in the Sima window or with `sudo sima extra on` if you want the protection of 0.8. What that means for safety: [security report](docs/SECURITY.md).
- In exchange, fast mode looks at more frames and refuses if a single one looks like a screen.

**0.8.4**

- New: if the posture check finds an empty chair, it counts down 10 seconds and locks, just like the automatic locking. This needs automatic locking to be on, and the mouse and keyboard to have been quiet for the interval of the posture check, normally 5 minutes.

<details>
<summary>Earlier versions</summary>

**0.8.3**

- New: automatic locking looks at the mouse and keyboard first. If they were used in the last 10 minutes, the camera stays off. Only then does the camera look, and if nobody is there, the screen locks.
- After you leave, the screen now locks about 10 minutes after the last key press and no longer waits for the next full interval.

**0.8.2**

- New: the camera keeps looking during the countdown. If somebody comes, the screen stays open.
- New: if the camera is turned to look somewhere else, Sima notices and does not lock. For this it remembers the background behind you as a few hundred points, in memory only. With a plain wall behind you it cannot tell.

**0.8.1**

- Fixed: automatic locking. `sudo sima away now` said that it locks but never did. It now counts down 10 seconds and locks.
- Fixed: if you left shortly before a check, the screen stayed open until the next one. Sima now waits until there has been no input for 30 seconds and then counts down.
- If you move the mouse during the countdown, or GNOME refuses to lock, the indicator says so.

**0.8.0**

- **Security update, please install.** A review of the whole code found ten weaknesses. All are fixed. Details: [security report](docs/SECURITY.md).
- Two random head turns instead of one. A turn that is wrong, missing or cancelled asks for the password.
- Your face is tied to your camera. After the update, enter your password once. For a new camera or USB socket: `sudo sima camera trust`.
- Nothing is learned without the password any more, not even a slowly growing beard.
- The indicator says who is asking, for example sudo.

**0.7.0**

- The project is now called sima-faceidforpc, because it runs on more than Linux.
- Windows: both helpers are on from the first start, automatic locking every 10 minutes and the posture reminder every 5. Both can be switched off in the window.
- Windows: on the first start Sima asks you to sit upright and saves that position. If it cannot see you, it tries again later.

**0.6.0**

- New: Sima for Windows, one file without installation, with automatic locking and posture reminder.
- Ubuntu 24.04, 26.04 and 26.10 and Debian 13 are supported. Every change is installed and tested on these and on Fedora 43 and 44.
- GNOME 51 is supported, and an error on GNOME 50 is fixed.
- On the login screen, face unlock now comes after the system's own checks, such as no login for root.

**0.5.0**

- New: locks the screen when nobody is there, after a 10 second countdown that any mouse movement stops.
- New: the Sima window with all settings in one place.
- Russian added, and this page in four languages with its own screenshots.

**0.4.0**

- New: posture reminder. It saves how you sit when upright and tells you when you slump, lean in or tilt your head.

**0.3.0**

- Recognizes you more easily: lower threshold (0.38 instead of 0.42), more time (6 seconds instead of 4) and a smaller head turn.
- Pauses after five failures instead of three.
- Follows gradual changes such as a growing beard by itself.
- `sima doctor` also shows the indicator and the latest attempts with their reasons.

**0.2.0**

- Guided setup: hold still, then turn your head from right to left while a ring fills up.
- On-screen indicator with a green face, on the desktop, the lock screen and, if you like, the login screen.
- Hints while scanning, such as hold still, move closer or take off your glasses.

**0.1.0**

- First version: face unlock for `sudo`, the lock screen and the login screen, as a replacement for Howdy.
- Learns a changed look after the right password and asks for a random head turn against photos.
- Encrypted face data, a separate protected service, password first after a restart.

</details>

## Uninstall

```bash
sudo ./uninstall.sh
```

Removes everything, including your face data.

## Security

How attacks are handled, what was found and fixed, and what Sima does **not** protect against: [security report](docs/SECURITY.md).

## Licenses

The code is MIT. The models are downloaded during installation and have their own licenses:

| | | |
|---|---|---|
| YuNet | Finds the face | MIT |
| MiniFASNet | Detects prints and screens | Apache-2.0 |
| ArcFace R50 | Recognizes the face (default) | InsightFace, **non-commercial research only** |
| SFace (`./install.sh --sface`) | Recognizes the face | Apache-2.0 |

---

<sub>Sima is an independent project. It is not affiliated with or endorsed by Apple. Face ID is a trademark of Apple Inc.</sub>
