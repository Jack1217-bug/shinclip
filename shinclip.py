#!/usr/bin/env python3
"""ShinClip - turn horizontal game videos into vertical short-form clips.

Free, local, no uploads. Requires FFmpeg (bundled in the Windows release,
or found on PATH when running from source).

GUI:  python shinclip.py
CLI:  python shinclip.py clip.mp4 --mode crop --loudnorm
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.1.0"

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".wmv", ".flv", ".ts"}
PRESETS = {
    "1080x1920": (1080, 1920),
    "720x1280": (720, 1280),
    "1440x2560": (1440, 2560),
}
MODES = ("crop", "fit-blur", "fit-black")
POSITIONS = ("top-right", "top-left", "bottom-right", "bottom-left", "center")


@dataclass
class Options:
    mode: str = "crop"
    width: int = 1080
    height: int = 1920
    fps: int = 0  # 0 = keep original
    loudnorm: bool = True
    subtitle: str = "auto"  # auto | none | path to .srt (single file only)
    subtitle_size: int = 10
    watermark: str = ""
    watermark_opacity: float = 0.85
    watermark_scale: float = 0.18  # fraction of output width
    watermark_position: str = "top-right"
    start: float = 0.0
    end: float = 0.0  # 0 = to the end
    crf: int = 18
    preset: str = "medium"
    output_dir: str = ""
    suffix: str = "_vertical"
    overwrite: bool = False


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_tool(name: str) -> str | None:
    env = os.environ.get(f"SHINCLIP_{name.upper()}")
    if env and Path(env).exists():
        return env
    for candidate in (app_dir() / f"{name}.exe", app_dir() / name,
                      app_dir() / "ffmpeg" / f"{name}.exe", app_dir() / "ffmpeg" / name):
        if candidate.exists():
            return str(candidate)
    return shutil.which(name)


def probe(path: Path) -> dict:
    """Return {'duration': float, 'has_audio': bool, 'width': int, 'height': int}."""
    ffprobe = find_tool("ffprobe")
    info = {"duration": 0.0, "has_audio": True, "width": 0, "height": 0}
    if not ffprobe:
        return info
    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "stream=codec_type,width,height:format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(out.stdout or "{}")
        info["duration"] = float(data.get("format", {}).get("duration") or 0)
        streams = data.get("streams", [])
        info["has_audio"] = any(s.get("codec_type") == "audio" for s in streams)
        for s in streams:
            if s.get("codec_type") == "video":
                info["width"] = int(s.get("width") or 0)
                info["height"] = int(s.get("height") or 0)
                break
    except Exception:
        pass
    return info


def escape_filter_path(path: Path) -> str:
    p = str(path.resolve()).replace("\\", "/")
    p = p.replace(":", "\\:").replace("'", "\\'")
    return p


def base_filter(opts: Options) -> str:
    w, h = opts.width, opts.height
    fps = f",fps={opts.fps}" if opts.fps else ""
    if opts.mode == "crop":
        return (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                f"crop={w}:{h},setsar=1{fps}")
    if opts.mode == "fit-black":
        return (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1{fps}")
    # fit-blur needs a filter_complex graph; handled in build_command
    return ""


def subtitle_filter(srt: Path, size: int) -> str:
    style = (f"FontName=Arial,FontSize={size},Bold=1,"
             "PrimaryColour=&HFFFFFF,OutlineColour=&H80000000,"
             "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=90")
    return f"subtitles='{escape_filter_path(srt)}':force_style='{style}'"


def overlay_xy(position: str, margin: int = 36) -> str:
    return {
        "top-right": f"W-w-{margin}:{margin}",
        "top-left": f"{margin}:{margin}",
        "bottom-right": f"W-w-{margin}:H-h-{margin}",
        "bottom-left": f"{margin}:H-h-{margin}",
        "center": "(W-w)/2:(H-h)/2",
    }[position]


def resolve_subtitle(src: Path, opts: Options) -> Path | None:
    if opts.subtitle == "none":
        return None
    if opts.subtitle == "auto":
        candidate = src.with_suffix(".srt")
        return candidate if candidate.exists() else None
    p = Path(opts.subtitle)
    return p if p.exists() else None


def output_path(src: Path, opts: Options) -> Path:
    out_dir = Path(opts.output_dir) if opts.output_dir else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{src.stem}{opts.suffix}.mp4"
    if out.exists() and not opts.overwrite:
        i = 2
        while out.exists():
            out = out_dir / f"{src.stem}{opts.suffix}_{i}.mp4"
            i += 1
    return out


def build_command(ffmpeg: str, src: Path, out: Path, opts: Options,
                  has_audio: bool) -> list[str]:
    cmd = [ffmpeg, "-hide_banner", "-y" if opts.overwrite else "-n"]
    if opts.start > 0:
        cmd += ["-ss", str(opts.start)]
    cmd += ["-i", str(src)]
    if opts.end > 0:
        cmd += ["-t", str(max(0.1, opts.end - opts.start))]
    watermark = Path(opts.watermark) if opts.watermark else None
    if watermark and watermark.exists():
        cmd += ["-i", str(watermark)]
    else:
        watermark = None

    srt = resolve_subtitle(src, opts)
    w, h = opts.width, opts.height
    fps = f",fps={opts.fps}" if opts.fps else ""

    # Build the video filter graph.
    if opts.mode == "fit-blur":
        graph = (
            f"[0:v]split[a][b];"
            f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"gblur=sigma=40,eq=brightness=-0.08[bg];"
            f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1{fps}[vbase]"
        )
    else:
        graph = f"[0:v]{base_filter(opts)}[vbase]"

    label = "vbase"
    if srt:
        graph += f";[{label}]{subtitle_filter(srt, opts.subtitle_size)}[vsub]"
        label = "vsub"
    if watermark:
        wm_w = max(16, int(w * opts.watermark_scale))
        graph += (f";[1:v]scale={wm_w}:-1,format=rgba,"
                  f"colorchannelmixer=aa={opts.watermark_opacity:.2f}[wm];"
                  f"[{label}][wm]overlay={overlay_xy(opts.watermark_position)}[vout]")
        label = "vout"

    cmd += ["-filter_complex", graph, "-map", f"[{label}]"]
    if has_audio:
        cmd += ["-map", "0:a:0"]
        if opts.loudnorm:
            cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11"]
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-preset", opts.preset, "-crf", str(opts.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-progress", "pipe:1", "-nostats", str(out)]
    return cmd


def convert(src: Path, opts: Options, log=print, progress=None) -> Path:
    ffmpeg = find_tool("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "FFmpeg not found. Install FFmpeg and add it to PATH, "
            "or place ffmpeg.exe next to ShinClip. / 找不到 FFmpeg，"
            "請安裝 FFmpeg 或把 ffmpeg.exe 放在程式旁邊。")
    info = probe(src)
    out = output_path(src, opts)
    cmd = build_command(ffmpeg, src, out, opts, info["has_audio"])
    log(f"▶ {src.name} → {out.name}")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    tail: list[str] = []
    duration = info["duration"]
    if opts.end > 0:
        duration = min(duration or opts.end, opts.end) - opts.start
    elif opts.start > 0 and duration:
        duration -= opts.start
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.strip()
        if line.startswith("out_time_ms=") and duration > 0 and progress:
            try:
                pct = min(100.0, int(line.split("=", 1)[1]) / 1_000_000 / duration * 100)
                progress(pct)
            except ValueError:
                pass
        elif line and not line.startswith(("frame=", "fps=", "bitrate=",
                                            "total_size=", "out_time", "dup_frames=",
                                            "drop_frames=", "speed=", "progress=")):
            tail.append(line)
            tail = tail[-15:]
    proc.wait()
    if proc.returncode != 0:
        # Retry once without loudnorm in case the source has no usable audio.
        if opts.loudnorm and info["has_audio"]:
            log("… retrying without loudness normalization")
            retry = Options(**{**opts.__dict__, "loudnorm": False, "overwrite": True})
            return convert(src, retry, log=log, progress=progress)
        raise RuntimeError("FFmpeg failed:\n" + "\n".join(tail))
    if progress:
        progress(100.0)
    log(f"✔ Done: {out}")
    return out


def collect_inputs(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files += sorted(f for f in p.iterdir()
                            if f.suffix.lower() in VIDEO_EXTS)
        elif p.exists():
            files.append(p)
        else:
            print(f"⚠ Not found, skipped: {raw}", file=sys.stderr)
    return files


def run_cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="shinclip",
        description="ShinClip - turn horizontal videos into vertical short-form clips.")
    parser.add_argument("inputs", nargs="*", help="Video files or folders")
    parser.add_argument("--gui", action="store_true", help="Open the GUI")
    parser.add_argument("--mode", choices=MODES, default="crop",
                        help="crop = fill screen (default), fit-blur, fit-black")
    parser.add_argument("--preset", choices=list(PRESETS), default="1080x1920")
    parser.add_argument("--fps", type=int, default=0, help="0 = keep original")
    parser.add_argument("--no-loudnorm", action="store_true",
                        help="Do not normalize loudness to -14 LUFS")
    parser.add_argument("--subtitle", default="auto",
                        help="auto (same-name .srt), none, or a .srt path")
    parser.add_argument("--subtitle-size", type=int, default=10)
    parser.add_argument("--watermark", default="", help="Logo PNG path")
    parser.add_argument("--watermark-opacity", type=float, default=0.85)
    parser.add_argument("--watermark-scale", type=float, default=0.18)
    parser.add_argument("--watermark-position", choices=POSITIONS, default="top-right")
    parser.add_argument("--start", type=float, default=0.0, help="Start second")
    parser.add_argument("--end", type=float, default=0.0, help="End second")
    parser.add_argument("--crf", type=int, default=10)
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--version", action="version", version=f"ShinClip {__version__}")
    args = parser.parse_args(argv)

    if args.gui or not args.inputs:
        return run_gui()

    w, h = PRESETS[args.preset]
    opts = Options(mode=args.mode, width=w, height=h, fps=args.fps,
                   loudnorm=not args.no_loudnorm, subtitle=args.subtitle,
                   subtitle_size=args.subtitle_size, watermark=args.watermark,
                   watermark_opacity=args.watermark_opacity,
                   watermark_scale=args.watermark_scale,
                   watermark_position=args.watermark_position,
                   start=args.start, end=args.end, crf=args.crf,
                   output_dir=args.output_dir, overwrite=args.overwrite)
    files = collect_inputs(args.inputs)
    if not files:
        print("No video files found.", file=sys.stderr)
        return 2
    failed = 0
    for f in files:
        try:
            convert(f, opts, progress=lambda p: print(f"\r  {p:5.1f}%", end="", flush=True))
            print()
        except Exception as exc:  # noqa: BLE001 - report and continue batch
            failed += 1
            print(f"✘ {f.name}: {exc}", file=sys.stderr)
    print(f"Finished: {len(files) - failed}/{len(files)} succeeded.")
    return 1 if failed else 0


def run_gui() -> int:
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except Exception as exc:  # noqa: BLE001
        print(f"GUI unavailable ({exc}). Use the CLI instead.", file=sys.stderr)
        return 2

    root = tk.Tk()
    root.title(f"ShinClip {__version__} — 直式短影音工具")
    root.geometry("720x640")
    root.minsize(640, 560)

    files: list[Path] = []

    tk.Label(root, text="ShinClip — 把橫式影片變成直式短影音",
             font=("", 15, "bold")).pack(pady=(12, 2))
    tk.Label(root, text="TikTok / Reels / Shorts 9:16 ・ 批次處理 ・ 本機轉檔不上傳",
             fg="#666").pack()

    listbox = tk.Listbox(root, height=7)
    listbox.pack(fill="both", expand=False, padx=14, pady=10)

    def refresh():
        listbox.delete(0, tk.END)
        for f in files:
            listbox.insert(tk.END, str(f))

    def add_files():
        for name in filedialog.askopenfilenames(
                title="選擇影片",
                filetypes=[("Videos", "*.mp4 *.mov *.mkv *.webm *.avi *.m4v"),
                           ("All files", "*.*")]):
            p = Path(name)
            if p not in files:
                files.append(p)
        refresh()

    def add_folder():
        name = filedialog.askdirectory(title="選擇資料夾")
        if name:
            for f in sorted(Path(name).iterdir()):
                if f.suffix.lower() in VIDEO_EXTS and f not in files:
                    files.append(f)
            refresh()

    btns = tk.Frame(root)
    btns.pack(padx=14, fill="x")
    tk.Button(btns, text="＋ 加入影片", command=add_files).pack(side="left")
    tk.Button(btns, text="＋ 加入資料夾", command=add_folder).pack(side="left", padx=6)
    tk.Button(btns, text="清除", command=lambda: (files.clear(), refresh())).pack(side="left")

    form = tk.Frame(root)
    form.pack(padx=14, pady=12, fill="x")
    mode_var = tk.StringVar(value="crop")
    preset_var = tk.StringVar(value="1080x1920")
    fps_var = tk.StringVar(value="原始")
    loud_var = tk.BooleanVar(value=True)
    sub_var = tk.BooleanVar(value=True)
    wm_var = tk.StringVar(value="")
    out_var = tk.StringVar(value="")

    rows = [
        ("模式 Mode", ttk.Combobox(form, textvariable=mode_var, values=list(MODES),
                                   state="readonly", width=18),
         "crop=裁切填滿 / fit-blur=模糊背景 / fit-black=黑邊"),
        ("解析度 Size", ttk.Combobox(form, textvariable=preset_var,
                                     values=list(PRESETS), state="readonly", width=18), ""),
        ("幀率 FPS", ttk.Combobox(form, textvariable=fps_var,
                                  values=["原始", "30", "60"], state="readonly", width=18), ""),
    ]
    for i, (label, widget, hint) in enumerate(rows):
        tk.Label(form, text=label).grid(row=i, column=0, sticky="e", padx=6, pady=4)
        widget.grid(row=i, column=1, sticky="w")
        tk.Label(form, text=hint, fg="#888").grid(row=i, column=2, sticky="w", padx=8)

    tk.Checkbutton(form, text="音量正規化 Loudnorm (-14 LUFS)",
                   variable=loud_var).grid(row=3, column=1, sticky="w", pady=2)
    tk.Checkbutton(form, text="自動燒錄同名字幕 (.srt)",
                   variable=sub_var).grid(row=4, column=1, sticky="w", pady=2)

    tk.Label(form, text="浮水印 Logo").grid(row=5, column=0, sticky="e", padx=6, pady=4)
    tk.Entry(form, textvariable=wm_var, width=34).grid(row=5, column=1, sticky="w")
    tk.Button(form, text="選擇 PNG",
              command=lambda: wm_var.set(filedialog.askopenfilename(
                  filetypes=[("PNG", "*.png")]) or wm_var.get())
              ).grid(row=5, column=2, sticky="w", padx=8)

    tk.Label(form, text="輸出資料夾").grid(row=6, column=0, sticky="e", padx=6, pady=4)
    tk.Entry(form, textvariable=out_var, width=34).grid(row=6, column=1, sticky="w")
    tk.Button(form, text="選擇（空=原資料夾）",
              command=lambda: out_var.set(filedialog.askdirectory() or out_var.get())
              ).grid(row=6, column=2, sticky="w", padx=8)

    progress = ttk.Progressbar(root, maximum=100)
    progress.pack(fill="x", padx=14)
    log_box = tk.Text(root, height=8, state="disabled")
    log_box.pack(fill="both", expand=True, padx=14, pady=10)

    def log(msg: str):
        def _write():
            log_box.config(state="normal")
            log_box.insert(tk.END, msg + "\n")
            log_box.see(tk.END)
            log_box.config(state="disabled")
        root.after(0, _write)

    start_btn = tk.Button(root, text="▶ 開始轉換 Convert", font=("", 12, "bold"),
                          bg="#7c3aed", fg="white")
    start_btn.pack(pady=(0, 14), ipadx=24, ipady=6)

    def work():
        w, h = PRESETS[preset_var.get()]
        opts = Options(
            mode=mode_var.get(), width=w, height=h,
            fps=0 if fps_var.get() == "原始" else int(fps_var.get()),
            loudnorm=loud_var.get(),
            subtitle="auto" if sub_var.get() else "none",
            watermark=wm_var.get(), output_dir=out_var.get())
        ok = 0
        for f in list(files):
            try:
                convert(f, opts, log=log,
                        progress=lambda p: root.after(0, progress.config, {"value": p}))
                ok += 1
            except Exception as exc:  # noqa: BLE001
                log(f"✘ {f.name}: {exc}")
        log(f"完成 Finished: {ok}/{len(files)}")
        root.after(0, start_btn.config, {"state": "normal"})
        if ok:
            root.after(0, lambda: messagebox.showinfo(
                "ShinClip", f"完成 {ok}/{len(files)} 支影片！"))

    def start():
        if not files:
            messagebox.showwarning("ShinClip", "請先加入影片。")
            return
        if not find_tool("ffmpeg"):
            messagebox.showerror("ShinClip",
                                 "找不到 FFmpeg。請把 ffmpeg.exe 放在程式旁邊，"
                                 "或安裝 FFmpeg 並加入 PATH。")
            return
        start_btn.config(state="disabled")
        progress.config(value=0)
        threading.Thread(target=work, daemon=True).start()

    start_btn.config(command=start)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli(sys.argv[1:]))
