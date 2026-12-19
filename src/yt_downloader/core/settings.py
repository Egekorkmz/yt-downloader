"""Cross-platform application settings persistence."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from yt_downloader.core.models import AppSettings, DownloadMode


def get_app_data_dir() -> Path:
    """Return the OS-appropriate application data directory."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "YTDownloader"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
        return base / "YTDownloader"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "yt-downloader"


class SettingsManager:
    """Loads and saves AppSettings as JSON."""

    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path else (get_app_data_dir() / "settings.json")

    def load(self) -> AppSettings:
        defaults = AppSettings()
        if not self.config_path.is_file():
            return defaults

        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return defaults

        if not isinstance(raw, dict):
            return defaults

        mode = str(raw.get("default_mode", defaults.default_mode))
        if mode not in {DownloadMode.VIDEO.value, DownloadMode.AUDIO.value}:
            mode = defaults.default_mode

        max_concurrent: int | None
        if "max_concurrent" in raw and raw["max_concurrent"] is None:
            max_concurrent = None
        else:
            try:
                parsed_mc = int(raw.get("max_concurrent", defaults.max_concurrent))
            except (TypeError, ValueError):
                max_concurrent = defaults.max_concurrent
            else:
                max_concurrent = None if parsed_mc <= 0 else max(1, min(5, parsed_mc))

        quality_raw = raw.get("default_video_quality", defaults.default_video_quality)
        quality: int | None
        if quality_raw in (None, "", "best"):
            quality = None
        else:
            try:
                quality = int(quality_raw)
            except (TypeError, ValueError):
                quality = None

        return AppSettings(
            download_dir=str(raw.get("download_dir", defaults.download_dir)),
            max_concurrent=max_concurrent,
            default_mode=mode,
            default_video_container=str(raw.get("default_video_container", defaults.default_video_container)),
            default_video_quality=quality,
            default_audio_format=str(raw.get("default_audio_format", defaults.default_audio_format)),
            default_audio_bitrate=str(raw.get("default_audio_bitrate", defaults.default_audio_bitrate)),
            ffmpeg_path=str(raw.get("ffmpeg_path", defaults.ffmpeg_path)),
            limit_quality_to_source=bool(
                raw.get("limit_quality_to_source", defaults.limit_quality_to_source)
            ),
        )

    def save(self, settings: AppSettings) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(settings)
        if payload["max_concurrent"] is not None:
            mc = int(payload["max_concurrent"])
            payload["max_concurrent"] = None if mc <= 0 else max(1, min(5, mc))
        self.config_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
