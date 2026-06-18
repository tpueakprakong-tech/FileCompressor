FileCompressor
==============

Shrink almost any file. Four modes: Low, Medium, High, and Custom MB (target size).
Each mode shows the ESTIMATED output size in MB before you compress.

HOW TO RUN
----------
Double-click the "FileCompressor" icon on your Desktop
(or dist\FileCompressor.exe). No install needed.

WHAT IT HANDLES
---------------
Images  jpg jpeg png webp bmp tiff gif   -> re-encoded (Pillow)        [built in]
Video   mp4 mkv mov avi webm flv m4v ... -> re-encoded (ffmpeg, 2-pass)[installed]
Audio   mp3 wav flac aac ogg m4a opus    -> re-encoded (ffmpeg)        [installed]
PDF     pdf                              -> compressed (Ghostscript)   [installed]
Other   anything else                    -> max-compression .zip       [built in]

All three engines (ffmpeg, ffprobe, Ghostscript) are already installed on this PC.
The app shows a green check for each on the status line.

Output files are named  originalname_compressed.ext  and saved next to the
original (or in a folder you pick). Originals are never touched.

PRESETS
-------
Low     = smallest file
Medium  = balanced
High    = best quality, modest savings
Custom  = type a target size in MB (exact).

When you add files, the app estimates each preset's output size:
  ≈  means an accurate estimate (images, video, audio)
  ~  means a rough guess (PDF / zipped files — true size only known after running)

Video/audio targets are hit with a 2-pass encode, so the result lands very close
to the shown size for normal footage. (Pure-noise or already-tiny clips are the
exceptions — they can't be squeezed below a hard quality floor.)

NOTES
-----
- Already-compressed files may not shrink much; if a re-encode would grow the
  file, the app keeps the original instead.
- Custom MB and the High preset use a 2-pass video encode, so they're slower but
  size-accurate.

REBUILDING (for the curious)
----------------------------
  python make_icon.py                 # regenerate the icon
  pyinstaller FileCompressor.spec     # rebuild dist\FileCompressor.exe
