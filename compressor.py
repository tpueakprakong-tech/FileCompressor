#!/usr/bin/env python3
"""
FileCompressor - shrink (almost) any file with Low / Medium / High / Custom-MB presets.

Handles:
  - Images  (jpg, jpeg, png, webp, bmp, tiff, gif)  via Pillow
  - Video   (mp4, mkv, mov, avi, webm, flv, m4v)     via ffmpeg
  - Audio   (mp3, wav, flac, aac, ogg, m4a, opus)    via ffmpeg
  - PDF                                              via Ghostscript (if installed)
  - Anything else                                    via max-compression ZIP

External tools (optional, auto-detected):
  - ffmpeg / ffprobe   -> for video & audio        https://www.gyan.dev/ffmpeg/builds/
  - Ghostscript        -> for best PDF compression  https://www.ghostscript.com/releases/

Only Pillow is a hard requirement, and only if you compress images.
"""

import os
import sys
import shutil
import zipfile
import threading
import subprocess
import tempfile
import json
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ----------------------------------------------------------------------------
# File-type groups
# ----------------------------------------------------------------------------
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v", ".wmv", ".mpg", ".mpeg"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".opus", ".wma"}
PDF_EXTS   = {".pdf"}

# Hide console windows for subprocess calls on Windows
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

APP_NAME = "FileCompressor"
APP_TAGLINE = "Shrink any file — Low · Medium · High · Custom MB"


def resource_path(rel: str) -> str:
    """Locate a bundled resource whether running as .py or a PyInstaller .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _run(cmd):
    """Run a command quietly. Returns (returncode, stdout+stderr)."""
    p = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=_NO_WINDOW,
        text=True,
    )
    return p.returncode, p.stdout


import glob as _glob

_tool_cache = {}


def _tool_search_dirs():
    """Extra folders to look in when a tool isn't on PATH yet (e.g. just installed)."""
    dirs = []
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    dirs += [base, os.path.join(base, "bin")]
    if getattr(sys, "frozen", False):
        dirs.append(os.path.dirname(sys.executable))
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        dirs.append(os.path.join(la, "Microsoft", "WinGet", "Links"))
        dirs += _glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages",
                                        "Gyan.FFmpeg*", "**", "bin"), recursive=True)
    for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"),
               os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        dirs += _glob.glob(os.path.join(pf, "gs", "*", "bin"))
        dirs.append(os.path.join(pf, "ffmpeg", "bin"))
    return dirs


def which(name):
    """Find an external tool on PATH, or in common install dirs as a fallback."""
    if name in _tool_cache:
        return _tool_cache[name]
    found = shutil.which(name)
    if not found:
        exe = name if name.lower().endswith(".exe") else name + ".exe"
        for d in _tool_search_dirs():
            cand = os.path.join(d, exe)
            if os.path.isfile(cand):
                found = cand
                break
    _tool_cache[name] = found
    return found


def human(nbytes):
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024 or unit == "GB":
            return f"{nbytes:.1f} {unit}" if unit != "B" else f"{nbytes} B"
        nbytes /= 1024


def unique_path(path: Path) -> Path:
    """Avoid overwriting: file.ext -> file (1).ext, etc."""
    if not path.exists():
        return path
    i = 1
    while True:
        cand = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not cand.exists():
            return cand
        i += 1


# ----------------------------------------------------------------------------
# IMAGES  (Pillow)
# ----------------------------------------------------------------------------
def compress_image(src: Path, dst: Path, preset: str, target_mb, log):
    from PIL import Image  # imported lazily so non-image jobs don't need it

    img = Image.open(src)
    fmt = (img.format or src.suffix[1:].upper())
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)

    if getattr(img, "is_animated", False):
        # Animated GIF/WebP: just optimize, don't try per-frame quality math
        img.save(dst, optimize=True, save_all=True)
        return

    quality_map = {"low": 35, "medium": 65, "high": 82}

    def save_jpeg(im, path, q):
        im.convert("RGB").save(path, "JPEG", quality=q, optimize=True, progressive=True)

    def save_webp(im, path, q):
        im.save(path, "WEBP", quality=q, method=6)

    def save_png(im, path, colors=None):
        if colors and not has_alpha:
            im.convert("RGB").quantize(colors=colors).save(path, "PNG", optimize=True)
        else:
            im.save(path, "PNG", optimize=True)

    upper = fmt.upper()

    if preset != "custom":
        q = quality_map[preset]
        if upper in ("JPEG", "MPO"):
            save_jpeg(img, dst, q)
        elif upper == "WEBP":
            save_webp(img, dst, q)
        elif upper == "PNG":
            colors = {"low": 64, "medium": 128}.get(preset)
            save_png(img, dst, colors)
        else:
            # bmp/tiff/gif -> keep extension but optimize
            try:
                img.save(dst, optimize=True)
            except Exception:
                img.save(dst)
        return

    # ---- Custom MB target: shrink quality, then downscale, until it fits ----
    target_bytes = int(float(target_mb) * 1024 * 1024)
    base = img
    scale = 1.0
    for _ in range(14):
        if scale == 1.0:
            work = base
        else:
            work = base.resize((max(1, int(base.width * scale)),
                                max(1, int(base.height * scale))))
        if upper == "PNG" and has_alpha:
            save_png(work, dst)
            if dst.stat().st_size <= target_bytes:
                return
        elif upper == "PNG":
            for colors in (256, 128, 64, 32, 16):
                save_png(work, dst, colors)
                if dst.stat().st_size <= target_bytes:
                    return
        elif upper == "WEBP":
            for q in (90, 80, 70, 60, 50, 40, 30, 20, 10):
                save_webp(work, dst, q)
                if dst.stat().st_size <= target_bytes:
                    return
        else:  # JPEG and everything else -> JPEG
            for q in (90, 80, 70, 60, 50, 40, 30, 20, 10):
                save_jpeg(work, dst, q)
                if dst.stat().st_size <= target_bytes:
                    return
        scale *= 0.8
    log(f"   (couldn't reach {target_mb} MB exactly; saved smallest version)")


# ----------------------------------------------------------------------------
# VIDEO / AUDIO  (ffmpeg)
# ----------------------------------------------------------------------------
def media_duration(src: Path):
    ffprobe = which("ffprobe")
    if not ffprobe:
        return None
    code, out = _run([ffprobe, "-v", "quiet", "-print_format", "json",
                      "-show_format", str(src)])
    if code != 0:
        return None
    try:
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return None


def probe_video(src: Path):
    """Return (duration_s, width, height, fps) or None."""
    ffprobe = which("ffprobe")
    if not ffprobe:
        return None
    code, out = _run([ffprobe, "-v", "quiet", "-print_format", "json",
                      "-show_format", "-show_streams", str(src)])
    if code != 0:
        return None
    try:
        data = json.loads(out)
    except Exception:
        return None
    dur = None
    try:
        dur = float(data["format"]["duration"])
    except Exception:
        pass
    w = h = None
    fps = 30.0
    for s in data.get("streams", []):
        if s.get("codec_type") == "video":
            w, h = s.get("width"), s.get("height")
            rate = s.get("avg_frame_rate") or s.get("r_frame_rate") or "30/1"
            try:
                num, den = rate.split("/")
                fps = float(num) / float(den) if float(den) else 30.0
            except Exception:
                fps = 30.0
            break
    if not dur or not w or not h:
        return None
    return dur, int(w), int(h), max(1.0, min(fps, 60.0))


# Quality tiers expressed as a fraction of the ORIGINAL size, so the three
# options are always distinct and always smaller — works for any source,
# including already-efficient screen recordings.
_VIDEO_RATIO = {"low": 0.30, "medium": 0.50, "high": 0.70}
_AUDIO_RATIO = {"low": 0.40, "medium": 0.60, "high": 0.80}

_video_encoder_cache = None


def video_encoder(ffmpeg):
    """Pick the fastest available H.264 encoder: GPU (NVENC) if present, else CPU."""
    global _video_encoder_cache
    if _video_encoder_cache is None:
        code, out = _run([ffmpeg, "-hide_banner", "-encoders"])
        _video_encoder_cache = ("h264_nvenc"
                                if (code == 0 and "h264_nvenc" in out) else "libx264")
    return _video_encoder_cache


def video_plan(src: Path, preset, custom_mb):
    """Compute (target_bytes, video_bps, audio_bps, duration) for a video."""
    info = probe_video(src)
    if not info:
        return None
    dur, w, h, fps = info
    orig = src.stat().st_size
    audio_bps = 128_000
    if preset == "custom":
        target_bytes = int(float(custom_mb) * 1024 * 1024)
    else:
        target_bytes = int(orig * _VIDEO_RATIO[preset])
    video_bps = max(60_000, int(target_bytes * 8 / dur - audio_bps))
    return target_bytes, video_bps, audio_bps, dur


def audio_plan(src: Path, preset, custom_mb):
    """Compute (target_bytes, bitrate_bps, duration) for an audio file."""
    dur = media_duration(src)
    if not dur or dur <= 0:
        return None
    orig = src.stat().st_size
    if preset == "custom":
        target_bytes = int(float(custom_mb) * 1024 * 1024 * 0.97)
    else:
        target_bytes = int(orig * _AUDIO_RATIO[preset])
    bps = max(48_000, int(target_bytes * 8 / dur))
    return target_bytes, bps, dur


def _estimate_image_bytes(src: Path, preset, custom_mb):
    """Predict an image's compressed size by encoding it to memory (exact)."""
    from PIL import Image
    import io
    img = Image.open(src)
    if getattr(img, "is_animated", False):
        return None
    fmt = (img.format or src.suffix[1:].upper()).upper()
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    if preset == "custom":
        return int(float(custom_mb) * 1024 * 1024)
    q = {"low": 35, "medium": 65, "high": 82}[preset]
    buf = io.BytesIO()
    try:
        if fmt in ("JPEG", "MPO"):
            img.convert("RGB").save(buf, "JPEG", quality=q, optimize=True, progressive=True)
        elif fmt == "WEBP":
            img.save(buf, "WEBP", quality=q, method=6)
        elif fmt == "PNG":
            colors = {"low": 64, "medium": 128}.get(preset)
            if colors and not has_alpha:
                img.convert("RGB").quantize(colors=colors).save(buf, "PNG", optimize=True)
            else:
                img.save(buf, "PNG", optimize=True)
        else:
            img.save(buf, optimize=True)
    except Exception:
        return None
    return min(buf.tell(), src.stat().st_size)


def estimate_output_bytes(src: Path, preset, custom_mb):
    """Best-effort predicted output size in bytes; None if it can't be known cheaply."""
    ext = src.suffix.lower()
    try:
        if ext in IMAGE_EXTS:
            return _estimate_image_bytes(src, preset, custom_mb)
        if ext in VIDEO_EXTS:
            p = video_plan(src, preset, custom_mb)
            return p[0] if p else None
        if ext in AUDIO_EXTS:
            p = audio_plan(src, preset, custom_mb)
            return p[0] if p else None
    except Exception:
        return None
    return None  # PDF / generic ZIP: not known until it runs


def compress_video(src: Path, dst: Path, preset: str, target_mb, log):
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found - install it for video. See README.")
    plan = video_plan(src, preset, target_mb)
    if not plan:
        raise RuntimeError("Could not read video info (need ffprobe).")
    target_bytes, vb, ab, _dur = plan
    maxrate, bufsize = int(vb * 1.5), int(vb * 2)

    def cmd(encoder):
        if encoder == "h264_nvenc":          # GPU — fast
            v = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr",
                 "-b:v", str(vb), "-maxrate", str(maxrate), "-bufsize", str(bufsize)]
        else:                                 # CPU fallback — still single-pass/fast
            v = ["-c:v", "libx264", "-preset", "veryfast",
                 "-b:v", str(vb), "-maxrate", str(maxrate), "-bufsize", str(bufsize)]
        return ([ffmpeg, "-y", "-i", str(src)] + v +
                ["-c:a", "aac", "-b:a", str(ab), "-movflags", "+faststart", str(dst)])

    enc = video_encoder(ffmpeg)
    label = "GPU (NVENC)" if enc == "h264_nvenc" else "CPU (x264)"
    log(f"   {label} 1-pass @ ~{vb // 1000} kbps  (target ≈ {human(target_bytes)})")
    code, out = _run(cmd(enc))
    if code != 0 and enc == "h264_nvenc":
        log("   GPU encode unavailable — retrying on CPU…")
        code, out = _run(cmd("libx264"))
    if code != 0:
        raise RuntimeError("ffmpeg failed:\n" + out[-800:])


def compress_audio(src: Path, dst: Path, preset: str, target_mb, log):
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found - install it for audio. See README.")
    plan = audio_plan(src, preset, target_mb)
    if not plan:
        raise RuntimeError("Could not read audio duration (need ffprobe).")
    target_bytes, bps, _dur = plan
    abr = f"{bps // 1000}k"
    log(f"   bitrate {abr}  (target ≈ {human(target_bytes)})")
    code, out = _run([ffmpeg, "-y", "-i", str(src), "-b:a", abr, str(dst)])
    if code != 0:
        raise RuntimeError("ffmpeg failed:\n" + out[-800:])


# ----------------------------------------------------------------------------
# PDF  (Ghostscript)
# ----------------------------------------------------------------------------
def compress_pdf(src: Path, dst: Path, preset: str, target_mb, log):
    gs = which("gswin64c") or which("gswin32c") or which("gs")
    if not gs:
        raise RuntimeError("Ghostscript not found - falling back to ZIP. See README to install.")
    setting = {"low": "/screen", "medium": "/ebook", "high": "/printer",
               "custom": "/screen"}[preset]
    if preset == "custom":
        log("   PDFs can't target an exact MB; using maximum (/screen) compression.")
    code, out = _run([gs, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
                      f"-dPDFSETTINGS={setting}",
                      "-dNOPAUSE", "-dQUIET", "-dBATCH",
                      f"-sOutputFile={dst}", str(src)])
    if code != 0:
        raise RuntimeError("Ghostscript failed:\n" + out[-800:])


# ----------------------------------------------------------------------------
# Generic  (ZIP, max compression)
# ----------------------------------------------------------------------------
def compress_generic(src: Path, dst: Path, log):
    dst = dst.with_suffix(".zip")
    with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(src, arcname=src.name)
    return dst


# ----------------------------------------------------------------------------
# Dispatch one file
# ----------------------------------------------------------------------------
def compress_one(src: Path, out_dir: Path, preset: str, target_mb, log):
    ext = src.suffix.lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = unique_path(out_dir / f"{src.stem}_compressed{src.suffix}")

    if ext in IMAGE_EXTS:
        compress_image(src, dst, preset, target_mb, log)
    elif ext in VIDEO_EXTS:
        compress_video(src, dst, preset, target_mb, log)
    elif ext in AUDIO_EXTS:
        compress_audio(src, dst, preset, target_mb, log)
    elif ext in PDF_EXTS:
        try:
            compress_pdf(src, dst, preset, target_mb, log)
        except RuntimeError as e:
            log(f"   {e}")
            dst = compress_generic(src, dst, log)
    else:
        dst = compress_generic(src, dst, log)

    # If we somehow made it bigger (already-optimized file), keep the original instead
    if dst.exists() and dst.stat().st_size >= src.stat().st_size and dst.suffix == src.suffix:
        log("   already optimized — copying original (no gain from re-encoding)")
        shutil.copy2(src, dst)
    return dst


# ----------------------------------------------------------------------------
# GUI
# ----------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("700x600")
        self.minsize(640, 540)

        self.files = []
        self.preset = tk.StringVar(value="medium")
        self.custom_mb = tk.StringVar(value="5")
        self.out_var = tk.StringVar(value="(same folder as each file)")
        self.out_dir = None

        self._set_icon()
        self._set_style()
        self._build()
        self._refresh_tools()

    def _set_icon(self):
        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass

    def _set_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        accent = "#2563eb"
        self.configure(bg="#f4f5f7")
        style.configure(".", background="#f4f5f7", font=("Segoe UI", 10))
        style.configure("TFrame", background="#f4f5f7")
        style.configure("TLabel", background="#f4f5f7")
        style.configure("TLabelframe", background="#f4f5f7", bordercolor="#d6dae1")
        style.configure("TLabelframe.Label", background="#f4f5f7", foreground="#334155")
        style.configure("TRadiobutton", background="#f4f5f7")
        style.configure("Header.TFrame", background=accent)
        style.configure("Header.TLabel", background=accent, foreground="white")
        style.configure("Accent.TButton", font=("Segoe UI", 11, "bold"),
                        foreground="white", background=accent, padding=8)
        style.map("Accent.TButton",
                  background=[("active", "#1d4ed8"), ("disabled", "#94a3b8")])

    def _build(self):
        pad = {"padx": 10, "pady": 6}

        # Header banner
        header = ttk.Frame(self, style="Header.TFrame")
        header.pack(fill="x")
        hin = ttk.Frame(header, style="Header.TFrame")
        hin.pack(fill="x", padx=16, pady=12)
        self._icon_img = None
        try:
            self._icon_img = tk.PhotoImage(file=resource_path("icon.png")).subsample(6, 6)
            ttk.Label(hin, image=self._icon_img, style="Header.TLabel").pack(side="left", padx=(0, 12))
        except Exception:
            pass
        htxt = ttk.Frame(hin, style="Header.TFrame"); htxt.pack(side="left")
        ttk.Label(htxt, text=APP_NAME, style="Header.TLabel",
                  font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(htxt, text=APP_TAGLINE, style="Header.TLabel",
                  font=("Segoe UI", 9)).pack(anchor="w")

        # File list
        top = ttk.Frame(self); top.pack(fill="x", **pad)
        ttk.Label(top, text="Files to compress:", font=("Segoe UI", 10, "bold")).pack(anchor="w")

        midf = ttk.Frame(self); midf.pack(fill="both", expand=True, padx=10)
        self.listbox = tk.Listbox(midf, selectmode="extended")
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(midf, command=self.listbox.yview); sb.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=sb.set)

        btns = ttk.Frame(self); btns.pack(fill="x", **pad)
        ttk.Button(btns, text="Add files…", command=self.add_files).pack(side="left")
        ttk.Button(btns, text="Remove selected", command=self.remove_selected).pack(side="left", padx=6)
        ttk.Button(btns, text="Clear", command=self.clear_files).pack(side="left")

        # Quality
        qf = ttk.LabelFrame(self, text="Quality / size  —  estimated output shown per option")
        qf.pack(fill="x", **pad)
        self._base_labels = {"low": "Low  ·  smallest",
                             "medium": "Medium  ·  balanced",
                             "high": "High  ·  best quality"}
        self._radio = {}
        grid = ttk.Frame(qf); grid.pack(fill="x", padx=8, pady=6)
        for i, val in enumerate(("low", "medium", "high")):
            rb = ttk.Radiobutton(grid, text=self._base_labels[val], value=val,
                                 variable=self.preset)
            rb.grid(row=i, column=0, sticky="w", pady=2)
            self._radio[val] = rb
        crow = ttk.Frame(qf); crow.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Radiobutton(crow, text="Custom target:", value="custom",
                        variable=self.preset).pack(side="left", padx=(0, 4))
        ttk.Entry(crow, textvariable=self.custom_mb, width=8).pack(side="left")
        ttk.Label(crow, text="MB  (exact)").pack(side="left", padx=(4, 0))

        # Output
        of = ttk.Frame(self); of.pack(fill="x", **pad)
        ttk.Label(of, text="Save to:").pack(side="left")
        ttk.Label(of, textvariable=self.out_var, foreground="#444").pack(side="left", padx=6)
        ttk.Button(of, text="Choose folder…", command=self.choose_out).pack(side="right")
        ttk.Button(of, text="Same as source", command=self.reset_out).pack(side="right", padx=6)

        # Action
        af = ttk.Frame(self); af.pack(fill="x", **pad)
        self.go_btn = ttk.Button(af, text="Compress", command=self.start, style="Accent.TButton")
        self.go_btn.pack(side="left", ipadx=10)
        self.tools_lbl = ttk.Label(af, text="", foreground="#888")
        self.tools_lbl.pack(side="right")

        # Log
        self.log_box = tk.Text(self, height=9, state="disabled", wrap="word",
                               bg="#111", fg="#ddd", font=("Consolas", 9))
        self.log_box.pack(fill="both", expand=False, padx=10, pady=(0, 10))

    def _refresh_tools(self):
        bits = []
        bits.append("ffmpeg ✓" if which("ffmpeg") else "ffmpeg ✗ (no video/audio)")
        bits.append("ghostscript ✓" if (which("gswin64c") or which("gs")) else "gs ✗ (PDF→zip)")
        try:
            import PIL  # noqa
            bits.append("Pillow ✓")
        except Exception:
            bits.append("Pillow ✗ (no images)")
        self.tools_lbl.config(text="   ".join(bits))

    # ---- file list ops ----
    def add_files(self):
        paths = filedialog.askopenfilenames(title="Pick files to compress")
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                try:
                    sz = human(os.path.getsize(p))
                except OSError:
                    sz = "?"
                self.listbox.insert("end", f"{Path(p).name}    [{sz}]")
        self.update_estimates()

    def remove_selected(self):
        for i in reversed(self.listbox.curselection()):
            self.listbox.delete(i)
            del self.files[i]
        self.update_estimates()

    def clear_files(self):
        self.listbox.delete(0, "end")
        self.files.clear()
        self.update_estimates()

    def update_estimates(self):
        """Show the predicted output size next to Low / Medium / High."""
        files = list(self.files)
        if not files:
            for val, base in self._base_labels.items():
                self._radio[val].config(text=base)
            return
        for val, base in self._base_labels.items():
            self._radio[val].config(text=base + "    …")
        self._est_seq = getattr(self, "_est_seq", 0) + 1
        seq = self._est_seq
        cmb = self.custom_mb.get()

        def work():
            results = {}
            for val in ("low", "medium", "high"):
                total, exact = 0, True
                for f in files:
                    b = estimate_output_bytes(Path(f), val, cmb)
                    if b is None:                       # unknown (PDF/zip) -> assume ~original
                        b = os.path.getsize(f)
                        exact = False
                    total += b
                results[val] = (total, exact)

            def apply():
                if seq != getattr(self, "_est_seq", -1):
                    return
                for val, base in self._base_labels.items():
                    total, exact = results[val]
                    tag = "≈" if exact else "~"
                    self._radio[val].config(text=f"{base}    {tag} {human(total)}")
            self.after(0, apply)

        threading.Thread(target=work, daemon=True).start()

    def choose_out(self):
        d = filedialog.askdirectory(title="Choose output folder")
        if d:
            self.out_dir = Path(d)
            self.out_var.set(d)

    def reset_out(self):
        self.out_dir = None
        self.out_var.set("(same folder as each file)")

    # ---- logging ----
    def log(self, msg):
        self.log_box.config(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")
        self.update_idletasks()

    # ---- run ----
    def start(self):
        if not self.files:
            messagebox.showinfo("FileCompressor", "Add some files first.")
            return
        if self.preset.get() == "custom":
            try:
                if float(self.custom_mb.get()) <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("FileCompressor", "Enter a valid custom MB number.")
                return
        self.go_btn.config(state="disabled")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        preset = self.preset.get()
        target = self.custom_mb.get()
        total_in = total_out = 0
        ok = fail = 0
        self.log(f"\n=== Compressing {len(self.files)} file(s) — preset: {preset.upper()}"
                 + (f" ({target} MB)" if preset == "custom" else "") + " ===")
        last_out_dir = None
        for f in list(self.files):
            src = Path(f)
            out_dir = self.out_dir if self.out_dir else src.parent
            last_out_dir = out_dir
            try:
                self.log(f"• {src.name}")
                dst = compress_one(src, out_dir, preset, target, self.log)
                so, sn = src.stat().st_size, dst.stat().st_size
                total_in += so; total_out += sn
                pct = (1 - sn / so) * 100 if so else 0
                self.log(f"   {human(so)} -> {human(sn)}  ({pct:+.1f}%)   {dst.name}")
                ok += 1
            except Exception as e:
                self.log(f"   ERROR: {e}")
                fail += 1
        if total_in:
            saved = (1 - total_out / total_in) * 100
            self.log(f"=== Done: {ok} ok, {fail} failed.  "
                     f"Total {human(total_in)} -> {human(total_out)}  ({saved:+.1f}%) ===")
        self.go_btn.config(state="normal")
        self.after(0, lambda: self._show_done(ok, fail, total_in, total_out, last_out_dir))

    def _show_done(self, ok, fail, total_in, total_out, out_dir):
        win = tk.Toplevel(self)
        win.title("Done!")
        win.configure(bg="white")
        win.resizable(False, False)
        try:
            win.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass
        frm = tk.Frame(win, bg="white", padx=30, pady=24)
        frm.pack()

        good = ok > 0
        cv = tk.Canvas(frm, width=88, height=88, bg="white", highlightthickness=0)
        cv.pack()
        if good:
            cv.create_oval(8, 8, 80, 80, fill="#22c55e", outline="")
            cv.create_line(28, 46, 40, 58, fill="white", width=8,
                           capstyle="round", joinstyle="round")
            cv.create_line(40, 58, 62, 32, fill="white", width=8,
                           capstyle="round", joinstyle="round")
            tk.Label(frm, text="YAY — FINISHED!", bg="white", fg="#166534",
                     font=("Segoe UI", 17, "bold")).pack(pady=(12, 4))
        else:
            cv.create_oval(8, 8, 80, 80, fill="#ef4444", outline="")
            cv.create_line(32, 32, 56, 56, fill="white", width=8, capstyle="round")
            cv.create_line(56, 32, 32, 56, fill="white", width=8, capstyle="round")
            tk.Label(frm, text="Couldn't compress", bg="white", fg="#991b1b",
                     font=("Segoe UI", 17, "bold")).pack(pady=(12, 4))

        if total_in:
            saved = (1 - total_out / total_in) * 100
            msg = (f"{ok} file(s) compressed"
                   + (f", {fail} failed" if fail else "") + ".\n"
                   f"{human(total_in)}   →   {human(total_out)}"
                   f"      ({saved:.0f}% smaller)")
        else:
            msg = f"{fail} file(s) failed — see the log for details."
        tk.Label(frm, text=msg, bg="white", fg="#334155",
                 font=("Segoe UI", 10), justify="center").pack(pady=(0, 16))

        btns = tk.Frame(frm, bg="white"); btns.pack()
        if good and out_dir:
            tk.Button(btns, text="📂  Open folder", width=14, relief="groove",
                      command=lambda: os.startfile(str(out_dir))).pack(side="left", padx=6)
        tk.Button(btns, text="OK", width=10, relief="groove",
                  command=win.destroy).pack(side="left", padx=6)

        win.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_y() + (self.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        win.transient(self)
        win.grab_set()
        win.bell()


def main():
    try:
        import PIL  # noqa
    except Exception:
        # Not fatal — only images need it — but warn early.
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
