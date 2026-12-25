# Sima

Face unlock for Linux (`sudo`, GDM login and lock screen) for ordinary webcams.

[Türkçe](README.tr.md)

- **Learns your changing looks.** New glasses, a beard or a haircut may cost you one password. If the camera saw a live face that was probably you and the password was right, Sima remembers that look.
- **Guided setup.** Hold still, then turn your head from right to left while a ring fills up. A second scan covers glasses.
- **On-screen indicator.** A small pill at the top of the GNOME desktop and lock screen says what to do: hold still, turn left, take off your glasses.
- **Posture reminder (optional).** `sima posture on` saves how you sit when upright, then looks for a moment every few minutes and tells you when you slump, lean in or tilt.
- **Asks for a random head turn.** A photo, printed or on a phone, cannot turn its nose relative to its eyes. Turning the wrong way pauses face unlock until the next password.
- **Password first after a reboot**, after 72 hours and after five failures.
- **Separate daemon.** The camera, models and face data stay in one sandboxed service. The PAM module is a small C client, and only root can talk to the service.
- **No photos stored.** Only face vectors are kept, encrypted with AES-256-GCM. The key is sealed by your TPM if you have one.
- **Offline.** The service has no network access. Models are downloaded once, at install, and checked against pinned SHA-256 hashes.

> **Status: alpha.** Tested with recorded video and a real PAM stack, not yet on a wide range of cameras.
> An ordinary camera cannot match infrared systems such as Face ID or Windows Hello. Sima is meant to be
> convenient, not stronger than your password. Read [docs/SECURITY.md](docs/SECURITY.md) first.

![Indicator states: looking, turn left, turn right, recognized, slumped, sitting up, not recognized](docs/indicator.png)

## Install

Fedora is the main target. Debian and Ubuntu should work too. You need Python 3.12 or newer.

```bash
git clone https://github.com/canyorg/sima && cd sima
sudo ./install.sh
sima-setup          # without a desktop: sudo sima enroll
sudo sima test
```

Log out and in once to see the indicator (GNOME 46 to 50).

The installer never changes your login. Turn it on yourself, `sudo` first, with a root shell open in a second terminal:

```bash
sudo sima pam enable sudo
sudo sima pam enable gdm-password
```

Any active Howdy lines in those files are switched off, because Howdy would let people skip Sima's checks. `sima pam disable` restores the file.

## Commands

| Command | What it does |
|---|---|
| `sima-setup` | Guided setup window (run without `sudo`) |
| `sima enroll [label]` | The same in the terminal, for example `sima enroll glasses` |
| `sima test` | Live match, liveness and light values for 15 seconds |
| `sima list` / `remove LABEL` | Show or delete recorded looks |
| `sima forget` | Delete everything learned automatically |
| `sima wipe` | Delete all of a user's face data |
| `sima status` / `doctor` | Is it ready / is the installation healthy |
| `sima posture on [MINUTES]` / `off` / `now` | Posture reminder, every 5 minutes unless told otherwise |
| `sima indicator enable\|disable` | The indicator on the desktop and lock screen |
| `sima pam enable\|disable SERVICE` | `sudo`, `gdm-password`, `sddm`, `lightdm` |

Settings are in `/etc/sima/config.toml`. Logs: `journalctl -u sima`.

## Good to know

- The indicator on the GDM login screen is separate: `sudo sima login-indicator enable`. After a boot the login screen still asks for the password first.
- Face login does not unlock the GNOME keyring, because there is no password to unlock it with. The password after each boot takes care of that.
- KDE's lock screen does not run as root and is not supported.
- Face unlock is refused in SSH and other remote sessions.
- The posture reminder switches the camera on for about two seconds each time. It pauses while the screen is locked, while you are idle and while another program uses the camera. Run `sima posture on` again after moving the camera. It is a nudge, not medical advice.

## Licenses

Sima's code is MIT. Model weights are downloaded, not included, and have their own licenses:

| Model | Use | License |
|---|---|---|
| YuNet | Face detection | MIT |
| MiniFASNet V2, V1SE | Print and screen detection | Apache-2.0 |
| ArcFace R50 (default) | Recognition | InsightFace, **non-commercial research only** |
| SFace (`./install.sh --sface`) | Recognition | Apache-2.0 |

## Development

```bash
make test
sudo python3 tests/e2e_video.py MODEL_DIR VIDEO_DIR
```

Similar projects: [Howdy](https://github.com/boltgolt/howdy), [Gaze](https://github.com/GunduLabs/gaze), [Biopass](https://github.com/TickLabVN/biopass).
