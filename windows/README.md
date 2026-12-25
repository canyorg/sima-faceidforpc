# Sima for Windows

Locks the screen when nobody is there and reminds you to sit up straight. Windows 10 and 11, 64 bit.

**It does not sign you in with your face.** Signing in to Windows takes a credential provider: a component that runs inside the Windows sign-in screen and hands over your real password, which would then have to be stored on the computer. A mistake there can lock you out, and an ordinary webcam would make sign-in weaker. Windows Hello does this properly with an infrared camera, a fingerprint reader or a PIN.

## Use

Download `Sima.exe` from the [latest release](https://github.com/canyorg/sima-faceidforlinux/releases/latest) and run it. It needs no installation and no administrator rights. The file is not signed, so SmartScreen warns the first time. Compare its SHA-256 with `Sima.exe.sha256`:

```powershell
Get-FileHash Sima.exe
```

Both helpers are off until you switch them on. Closing the window keeps Sima running next to the clock; quit it from there. Settings are in `%APPDATA%\Sima`. To remove Sima, switch off "Start with Windows", quit it, and delete the file and that folder.

## Build

```powershell
windows\build.ps1
```
