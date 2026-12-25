# Security

## What it is for

Sima replaces typing a password when someone without your password has a short time at your computer. It assumes that root and the kernel are not compromised.

## What stops what

| Attempt | Defence |
|---|---|
| Another person | Face match over at least 3 frames of one continuous face |
| Printed photo, photo on a phone | Texture check, then a random head turn |
| Swinging the photo | Turn is measured as the nose position in the eye-mouth plane, which barely changes for a flat object |
| Switching to another face midway | Continuous tracking, and the turned face must match the frontal one |
| Repeated tries | Pause after 5 failures, or at once after a wrong turn |
| Someone else's face being learned | Needs the correct password, a live face and a minimum likeness to a deliberately recorded face |
| Stolen face files | AES-256-GCM, bound to the user name, TPM-sealed key where available |
| Tampered models | SHA-256 checked at every start |
| Remote sessions | Refused, based on logind and not on environment variables |

## What it does not stop

- **A prepared video.** A clip of you turning your head matches the requested direction half of the time, if the texture check misses the screen. `challenge_steps = 2` lowers that to a quarter.
- **Live deepfakes and good 3D masks.**
- **An identical twin or a very close lookalike.**
- **Being made to look at the camera.**
- **Malware already running as you.** It can show its own `sudo` prompt and wait for you to turn your head, as it could wait for your password.
- **Someone who knows your password.**

If one of these matters to you, use the password or a FIDO2 key. For many people, enabling Sima on the lock screen but not on `sudo` is a good middle ground.

## Thresholds

Cosine similarity on 300 image pairs (25 images, from the DeepFace test set). This is a sanity check, not a benchmark.

| | ArcFace R50 | SFace |
|---|---|---|
| Same person, lowest | 0.52 | 0.60 |
| Same person with drawn-on glasses and beard, lowest / median | 0.40 / 0.57 | 0.41 / 0.55 |
| Different people, highest | 0.20 | 0.34 |
| **Unlock threshold** | **0.38** | **0.50** |
| **Lowest score that can be learned** | **0.30** | **0.42** |

A photo tilted up to 50 degrees moved the turn value by at most 0.09. The threshold is 0.18, and real head turns in the test videos went past 0.45.

A complete but narrow success (face and head turn) also adds the current look, if it reaches the unlock threshold against the *enrolled* templates. This follows a growing beard without a password, and cannot move beyond what would have been accepted anyway.

## How the password is noticed

When the face is refused, the daemon gives the PAM module a one-time token, kept in memory. Applications call the PAM *account* step only after authentication succeeded, so a token found there means the password was right. It is sent back once, within three minutes. Without it nothing is learned and no lockout is lifted.

## Locking when you walk away

This is a convenience on top of the normal screen lock, not a replacement. When the camera is covered, in use, or the room is dark, Sima does not lock. A face on a poster or a television in view counts as somebody. It checks only every few minutes, so lock the screen yourself when it matters.

The countdown and the locking happen in the GNOME extension. Locking is the only action it can take.

## The indicator and the Sima window

The indicator reads a small status file that the daemon writes for each user, readable by that user only. It holds the text on screen and nothing measured, and the daemon never reads it back. A second one tells the window which helpers are switched on.

The Sima window runs without privileges. Saving a face or changing a setting goes through `pkexec`, which asks for an administrator password, and only ever for the user who started it. The preview shown in it is not stored.

## Reporting

Please use GitHub's private vulnerability reporting instead of a public issue.
