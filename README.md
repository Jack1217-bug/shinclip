# ShinClip

**Turn horizontal game clips into vertical shorts in one click — batch convert, burn subtitles, normalize loudness, add your watermark. Free and 100% local.**

![ShinClip demo](assets/demo.png)

Made for gamers and creators posting to **TikTok, Instagram Reels, and YouTube Shorts**. No uploads, no accounts, no watermark from us — your videos never leave your computer.

## Download

👉 **[Download the latest Windows release](../../releases/latest)** — unzip and run `ShinClip.exe`. FFmpeg is included, nothing to install.

macOS / Linux: run from source (Python 3.10+ and FFmpeg required):

```bash
git clone https://github.com/YOUR_USERNAME/shinclip.git
cd shinclip
python3 shinclip.py
```

## Features

- 🎬 **9:16 conversion** — 1080×1920 (default), 720×1280, or 1440×2560
- ✂️ **Three modes**
  - `crop` — fill the screen, center-crop the sides (best for gameplay)
  - `fit-blur` — keep the whole frame with a blurred background
  - `fit-black` — keep the whole frame with black bars
- 📦 **Batch processing** — add files or a whole folder
- 💬 **Subtitle burn-in** — put `clip.srt` next to `clip.mp4` and it is burned in automatically
- 🔊 **Loudness normalization** to -14 LUFS, the social-media standard
- 🏷️ **Watermark** — add your logo PNG with adjustable opacity, size, and position
- 🎞️ Keep original FPS, or force 30 / 60
- 💻 **GUI + CLI** — friendly window for creators, command line for automation
- 🔒 **Private by design** — everything runs locally with FFmpeg

## Quick start (GUI)

1. Open ShinClip
2. Add your videos (or a folder)
3. Pick a mode — `crop` works for most gameplay
4. Click **Convert**

Output files are saved next to the originals as `name_vertical.mp4`.

## Quick start (CLI)

```bash
# One clip, default settings
python3 shinclip.py gameplay.mp4

# A whole folder, blurred background, 720p
python3 shinclip.py ./clips --mode fit-blur --preset 720x1280

# With watermark, trim to 5s–35s
python3 shinclip.py clip.mp4 --watermark logo.png --start 5 --end 35

# No loudness normalization, no subtitles
python3 shinclip.py clip.mp4 --no-loudnorm --subtitle none
```

Run `python3 shinclip.py --help` for all options.

## Requirements

- Windows release: nothing (FFmpeg bundled)
- From source: Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html) on your PATH

## Roadmap

- [ ] Drag & drop in the GUI
- [ ] Crop position slider (left / center / right) and facecam-safe layouts
- [ ] Auto captions with Whisper (Chinese / Japanese / English)
- [ ] Highlight detection: find loud moments and auto-cut them
- [ ] macOS app bundle

Ideas and bug reports are welcome in [Issues](../../issues).

## 繁體中文說明

ShinClip 是免費的直式短影音工具，專門把橫式遊戲影片一鍵轉成 TikTok / Reels / Shorts 的 9:16 直式影片：

- 三種模式：裁切填滿、模糊背景、黑邊
- 批次處理整個資料夾
- 同名 `.srt` 字幕自動燒錄
- 音量正規化到 -14 LUFS，不怕影片太小聲
- 可加自己的 Logo 浮水印
- 全部在本機轉檔，影片不會上傳

Windows 使用者到 [Releases](../../releases/latest) 下載 zip，解壓後執行 `ShinClip.exe` 即可，不需要安裝任何東西。

## About

Created by **SHIN WORLD** — video editing, gaming clips, and creator tools from Taiwan.

- TikTok: [@biish_1217](https://www.tiktok.com/@biish_1217)
- YouTube: [@sheng1217](https://www.youtube.com/@sheng1217)
- Instagram: [@pigloveyuyu10](https://www.instagram.com/pigloveyuyu10)
- X: [@Morita__TW](https://x.com/Morita__TW)

If ShinClip saved you time, a ⭐ star helps other creators find it.

## License

[MIT](LICENSE) © SHIN WORLD. FFmpeg is a separate project under its own license; the Windows release bundles FFmpeg binaries from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/).

ShinClip is not affiliated with TikTok, Instagram, YouTube, CapCut, or FFmpeg.
