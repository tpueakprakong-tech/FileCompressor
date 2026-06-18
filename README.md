# FileCompressor

**Shrink almost any file — for free.** A tiny Windows app with four one-click modes: **Low**, **Medium**, **High**, and **Custom MB** (target an exact size). Each mode shows the *estimated* output size before you compress.

No command line, no settings to learn — pick files, pick a mode, click **Compress**.

---

## ⬇️ Download (just want to use it?)

Grab the latest **`FileCompressor_Setup.exe`** from the [**Releases**](../../releases/latest) page and run it.
The installer is fully self-contained — it bundles everything it needs, so it works on a fresh Windows PC with **no extra downloads**.

> Windows may show a SmartScreen warning because the installer isn't code-signed.
> Click **More info → Run anyway**. (It's open source — you can read every line here.)

---

## What it handles

| Type  | Formats                                   | How                         |
|-------|-------------------------------------------|-----------------------------|
| Image | jpg, jpeg, png, webp, bmp, tiff, gif      | re-encoded (Pillow)         |
| Video | mp4, mkv, mov, avi, webm, flv, m4v, …     | re-encoded (ffmpeg, 2-pass) |
| Audio | mp3, wav, flac, aac, ogg, m4a, opus       | re-encoded (ffmpeg)         |
| PDF   | pdf                                       | compressed (Ghostscript)    |
| Other | anything else                             | max-compression `.zip`      |

Output files are named `originalname_compressed.ext` and saved next to the original (or in a folder you pick). **Originals are never touched.**

---

## Build it yourself

Requirements: Python 3, [PyInstaller](https://pyinstaller.org/), and (for the bundled installer) [Inno Setup 6](https://jrsoftware.org/isdl.php).

```sh
pip install pillow pyinstaller
python make_icon.py                 # regenerate the icon (optional)
pyinstaller FileCompressor.spec     # -> dist/FileCompressor.exe
```

To rebuild the shareable installer, place `ffmpeg.exe`, `ffprobe.exe`, `gswin64c.exe`
and `gsdll64.dll` next to the built `dist/FileCompressor.exe` in `installer/payload/`,
then compile `installer/FileCompressor.iss` with Inno Setup's `ISCC.exe`.

The app finds those tools automatically when they sit beside `FileCompressor.exe`,
fall on the system `PATH`, or live in their normal install folders.

---

## Third-party tools & licenses

The app's own code in this repo is **MIT licensed** (see [LICENSE](LICENSE)) — free to use, modify and share.

The released installer also bundles these excellent open-source tools, each under **its own license** (not MIT):

- **FFmpeg** — https://ffmpeg.org/ (GPL/LGPL; build from https://www.gyan.dev/ffmpeg/builds/)
- **Ghostscript** — https://www.ghostscript.com/ (AGPL)
- **Pillow** — https://python-pillow.org/ (HPND/MIT-CMU)

All credit for compression quality goes to those projects.
