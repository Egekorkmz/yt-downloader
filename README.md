# YT Downloader

A cross-platform (macOS & Windows) desktop YouTube downloader built with Python, PySide6 (Qt6), and `yt-dlp`.

## Features

- **Video & Audio Downloads**: Video up to 4K (`MP4`, `WebM`, `MKV`) or audio-only (`MP3`, `M4A`, `FLAC`, `WAV`, `Opus`).
- **Playlists & Batch URLs**: Paste a single video URL, a playlist URL, or multiple URLs (one per line), inspect entries, and choose which ones to queue.
- **Queue Management**: Concurrent downloads with pause, resume, cancel, retry, clear completed, and real-time progress/speed/ETA.
- **Download History**: Searchable SQLite-backed history with open file, reveal in folder, re-download, and delete actions.
- **Cross-Platform Packaging**: Ready-to-use PyInstaller spec and build scripts for macOS (`.app` / `.dmg`) and Windows (`.exe`).
- **Automatic FFmpeg Detection**: Uses custom path, bundled binary, system `PATH`, or `imageio-ffmpeg` fallback.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

pip install -e ".[dev]"
python -m yt_downloader
```

## Running Tests

```bash
QT_QPA_PLATFORM=offscreen pytest -v
```

## Packaging

Install build dependencies:

```bash
pip install -e ".[build]"
```

### macOS (`.app` and optional `.dmg`)

```bash
chmod +x scripts/build_macos.sh
./scripts/build_macos.sh
```

Output: `dist/YT Downloader.app` and `dist/YT-Downloader-macOS.dmg`.

### Windows (`.exe`)

Run in PowerShell:

```powershell
.\scripts\build_windows.ps1
```

Output: `dist\YT Downloader\YT Downloader.exe`.

## Automated Builds (GitHub Actions)

The workflow in `.github/workflows/build.yml` runs the test suite and builds both `YT-Downloader-macOS.dmg` and `YT-Downloader-Windows.zip` on pushes to `main`, pull requests, and manual workflow dispatches.

To publish both artifacts to a GitHub Release automatically, push a version tag starting with `v`:

```bash
git tag v0.1.0
git push origin v0.1.0
```
