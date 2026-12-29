# Security report

**English** · [Türkçe](SECURITY.tr.md) · [Deutsch](SECURITY.de.md) · [Русский](SECURITY.ru.md)

Sima 0.9.0 · December 2026

## Summary

For 0.8.0 the whole code was read from an attacker's point of view. That turned up **2 high, 3 medium and 5 low** findings. All ten are fixed, and the attacks that can be automated now run as tests on every change.

This was the project's own review, done with the help of an AI (Claude). **It is not an independent audit.** Sima stays alpha.

**The limit that no code can remove:** an ordinary webcam sees a flat colour picture. A very good video or deepfake, played by someone who reacts to the instructions, can fool it. Infrared systems such as Face ID and Windows Hello are stronger. Use Sima where convenience matters, and a password or FIDO2 key where security does.

## Fast or extra safe

Since 0.9.0 your face alone unlocks by default. It is quick, and it is less safe than before. With **extra security** switched on, Sima also asks for two random head turns, as 0.8.0 always did.

| | Fast (default) | Extra security |
|---|---|---|
| Photo on paper or a phone | Screen and paper check | Same check, and a photo cannot turn its head |
| Good prepared video | **Only the screen and paper check** | Would also have to guess two directions |
| Malware that calls `sudo` while you sit there | **Can succeed without you doing anything** | You would have to turn your head |

Switch it on in the Sima window or with `sudo sima extra on`. It is a good idea if others can reach your computer, or if you use Sima for `sudo` and run programs you do not fully trust.

## Which version is safe

| Version | |
|---|---|
| 0.8.0 and newer | Supported |
| 0.7.0 and older | **Please update.** S-01 and S-02 affect face unlock on Linux |

The Windows program never signs anyone in, so S-01 to S-09 do not apply to it.

## What is protected, and from whom

Sima protects your session, `sudo` and your stored face data. Root and the kernel are trusted: whoever controls them has already won.

| Attacker | Considered |
|---|---|
| Stranger at your unlocked or locked computer, with photos or a prepared video of you | Yes |
| The same person with their own USB device | Yes, within limits (see below) |
| Someone logged in remotely, for example over SSH | Yes |
| Another user of the same computer | Yes |
| Someone who copies your disk | Partly, use disk encryption |
| Malware already running as you | Only made more visible |
| Root, a changed kernel, someone who knows your password | No |

## Findings

Ratings are the project's own.

| No. | Severity | What an attacker could do | Now |
|---|---|---|---|
| S-01 | High | Cancel (Ctrl+C) or unplug the camera whenever the requested direction did not fit a prepared video, and try again without limit | An unanswered direction locks face unlock until the password is entered, even after a crash. Two turns instead of one. Applies with extra security on. In fast mode, hanging up while a picture is held up counts as a failure |
| S-02 | High | Plug in a fake camera that feeds a video directly | The profile is tied to one camera: model, serial number and socket. Virtual cameras are always refused |
| S-03 | Medium | Start a request from an SSH login in a way that looked local, and wait for you to turn your head | Refused while a remote session of that user exists, and whenever the origin is unclear |
| S-04 | Medium | Pass the screen check with a straight face and then show something else for the turn | The turned face is checked too. A head that is already turning when asked is treated as a recording. Applies with extra security on |
| S-05 | Medium | A lookalike who got in once could slowly shift what Sima remembers | Nothing is learned without the password any more |
| S-06 | Low | A program of yours could reach the terminal of a `sudo sima` command | Helper commands run without a terminal and with fixed paths |
| S-07 | Low | The settings window kept its administrator rights as long as it was open | They end after 5 minutes without use |
| S-08 | Low | The settings file could switch off the screen check | Such values are refused. The head turn is a visible choice since 0.9.0 |
| S-09 | Low | A hidden program could ask for your face without saying who it is | The indicator names the service, for example "sudo: ..." |
| S-10 | Low | A changed build tool could have ended up in the program | All build steps and packages are pinned to exact checksums |

### S-01 in numbers

This is about extra security. Without head turns, a video that gets past the screen check gets in.

The test simulates an attacker who has one prepared video and whose video is not recognized as a screen. In other words, the worst case.

| | Gets in |
|---|---|
| 0.7.0 | 20 of 20 |
| 0.8.0, or 0.9.0 with extra security | 87 of 300 (29 %, expected 25 %), then the password is needed |

Every correct password allows one new attempt. `challenge_steps = 3` in `/etc/sima/config.toml` halves the chance again. An attacker who can switch between videos as asked is **not** stopped by the turns, only by the screen check.

## What stops what

| Attempt | Defence |
|---|---|
| Another person | Face match over 5 frames of one continuous face, 3 with extra security |
| Photo on paper or a phone | Screen and paper check. With extra security also two random head turns |
| Swinging the photo | With extra security: the turn is measured inside the face, where a flat picture barely changes |
| Switching faces midway | Continuous tracking. With extra security the turned face must match the frontal one |
| Trying again and again | Pause after 5 failures, at once after a direction that was not followed |
| Copied face data | AES-256-GCM, tied to the user name, key sealed by the TPM where there is one |
| Replaced models | SHA-256 checked at every start |
| A hole in the service itself | No network, no access to home folders, a short list of system calls, a single special right (chown). `systemd-analyze security` rates it 1.5 (0 is best, 10 is worst) |

## What remains

- **Good videos, deepfakes and 3D masks.** In fast mode they only have to get past the screen check. With extra security they also have to react to the instructions.
- **An identical twin** or a very close lookalike.
- **Being made to look at the camera.**
- **Malware running as you.** It can call `sudo` while you sit there. In fast mode that is enough, with extra security you would have to turn your head. If the indicator appears without you having started anything, look away and press Ctrl+C.
- **A special USB device** that copies your camera's serial number and sits in the same socket.
- **A copied, unencrypted disk.** Without a TPM the key is on the same disk. With one, someone who starts your computer from their own system may still reach it. Use LUKS and Secure Boot.
- **Restored old data.** Someone with root rights can put back an older profile.
- **SELinux (Fedora).** The rule that lets the login screen talk to Sima is broader than necessary, because Sima has no SELinux type of its own.
- **Automatic locking is a convenience.** With a covered, turned or busy camera, in a dark room or if any face is in view, it does not lock.
- **Sima.exe is not signed.** A checksum is attached to each release, from 0.8.0 on also a statement by GitHub about where it was built.
- **Pillow (Windows)** has one published flaw without a fix (CVE-2026-137940). It concerns manipulated image files. Sima opens none.

## How it was tested

- 91 automated tests, including attacks on the service, a hostile service against the login module (with memory error detection) and random input.
- Real login with real models on test videos, in both modes: owner, the owner's video on a simulated phone, another person, still picture, swung picture, changed look.
- Installation, `sudo` and removal on Fedora 43 and 44, Ubuntu 24.04, 26.04 and 26.10 and Debian 13.
- CodeQL: 0 findings. Package check: nothing known apart from the Pillow flaw above.

**Not tested:** real printed photos, phones, masks and deepfakes in front of a real camera, in a number that would allow a failure rate to be stated. The numbers below are a sanity check, not a benchmark.

| Similarity (300 pairs from 25 pictures) | ArcFace R50 | SFace |
|---|---|---|
| Same person, lowest | 0.52 | 0.60 |
| Same person with drawn-on glasses and beard, lowest | 0.40 | 0.41 |
| Different people, highest | 0.20 | 0.34 |
| **Needed to unlock** | **0.38** | **0.50** |
| **Needed to be learned, with the password** | **0.30** | **0.42** |

A photo tilted by up to 50 degrees moved the turn value by at most 0.09. 0.18 is needed.

## Recommended settings

1. Encrypt the disk (LUKS) and leave Secure Boot on.
2. Use Sima for the lock screen. Leave it off for `sudo` if you often run programs you do not know: `sudo sima pam disable sudo`.
3. Switch on extra security: `sudo sima extra on`. For even more, set `challenge_steps = 3`.
4. New camera or another USB socket: `sudo sima camera trust`.
5. Look at `sudo sima doctor` now and then. It lists the latest attempts.

## How the password is noticed

When the face is refused, the service gives the login module a one-time token. Programs reach the next login step only after a correct password, so a token arriving there proves it. It is valid once and for three minutes. Without it nothing is learned and no lock is lifted.

## Reporting a problem

Please do not open a public issue. [Report it privately](https://github.com/canyorg/sima-faceidforpc/security/advisories/new) and describe how to reproduce it.
