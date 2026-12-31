@echo off
REM Build ShinClip.exe locally on Windows.
REM Requirements: Python 3.10+, and ffmpeg.exe + ffprobe.exe in this folder
REM (download from https://www.gyan.dev/ffmpeg/builds/ - "release essentials").
setlocal
cd /d %~dp0

if not exist ffmpeg.exe (
  echo [ERROR] ffmpeg.exe not found in this folder.
  echo Download "ffmpeg-release-essentials.zip" from https://www.gyan.dev/ffmpeg/builds/
  echo and copy bin\ffmpeg.exe and bin\ffprobe.exe here, then run again.
  pause
  exit /b 1
)

python -m pip install --upgrade pyinstaller
python -m PyInstaller --onefile --noconsole --name ShinClip shinclip.py

mkdir dist\ShinClip-windows 2>nul
copy /y dist\ShinClip.exe dist\ShinClip-windows\
copy /y ffmpeg.exe dist\ShinClip-windows\
copy /y ffprobe.exe dist\ShinClip-windows\
copy /y README.md dist\ShinClip-windows\
copy /y LICENSE dist\ShinClip-windows\

echo.
echo Done: dist\ShinClip-windows\  (zip this folder for GitHub Releases)
pause
