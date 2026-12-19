"""Data models and yt-dlp option builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import uuid4


class DownloadMode(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"


class DownloadStatus(str, Enum):
    QUEUED = "queued"
    FETCHING = "fetching"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


VIDEO_CONTAINERS = ("mp4", "webm", "mkv")
AUDIO_FORMATS = ("mp3", "m4a", "flac", "wav", "opus")
VIDEO_QUALITIES: list[tuple[str, int | None]] = [
    ("Best Available", None),
    ("2160p (4K)", 2160),
    ("1440p", 1440),
    ("1080p", 1080),
    ("720p", 720),
    ("480p", 480),
    ("360p", 360),
]
AUDIO_BITRATES = ("128", "192", "256", "320")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class FormatSpec:
    mode: DownloadMode = DownloadMode.VIDEO
    container: str = "mp4"
    max_height: int | None = None
    audio_format: str = "mp3"
    audio_bitrate: str = "192"

    @property
    def label(self) -> str:
        if self.mode == DownloadMode.AUDIO:
            fmt = self.audio_format.upper()
            if self.audio_format.lower() in {"flac", "wav"}:
                return f"{fmt} (Lossless)"
            return f"{fmt} {self.audio_bitrate}k"
        res = f"{self.max_height}p" if self.max_height else "Best"
        return f"{self.container.upper()} · {res}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "container": self.container,
            "max_height": self.max_height,
            "audio_format": self.audio_format,
            "audio_bitrate": self.audio_bitrate,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FormatSpec:
        mode_raw = data.get("mode", DownloadMode.VIDEO.value)
        try:
            mode = DownloadMode(mode_raw)
        except ValueError:
            mode = DownloadMode.VIDEO
        return cls(
            mode=mode,
            container=str(data.get("container", "mp4")),
            max_height=data.get("max_height"),
            audio_format=str(data.get("audio_format", "mp3")),
            audio_bitrate=str(data.get("audio_bitrate", "192")),
        )


@dataclass
class MediaEntry:
    url: str
    title: str
    duration: float | None = None
    uploader: str | None = None
    thumbnail_url: str | None = None
    is_playlist_item: bool = False


@dataclass
class DownloadTask:
    url: str
    title: str
    output_dir: str
    format_spec: FormatSpec = field(default_factory=FormatSpec)
    id: str = field(default_factory=lambda: uuid4().hex[:12])
    status: DownloadStatus = DownloadStatus.QUEUED
    progress: float = 0.0
    speed: float | None = None
    eta: float | None = None
    total_bytes: int | None = None
    downloaded_bytes: int = 0
    output_path: str | None = None
    error_message: str | None = None
    uploader: str = ""
    duration: float | None = None
    thumbnail_url: str | None = None
    created_at: str = field(default_factory=utc_now_iso)


@dataclass
class HistoryRecord:
    url: str
    title: str
    mode: str
    format_label: str
    output_path: str
    file_size: int = 0
    uploader: str = ""
    thumbnail_url: str = ""
    completed_at: str = field(default_factory=utc_now_iso)
    id: int | None = None


@dataclass
class AppSettings:
    download_dir: str = field(default_factory=lambda: str(Path.home() / "Downloads" / "YTDownloader"))
    max_concurrent: int | None = 2
    default_mode: str = DownloadMode.VIDEO.value
    default_video_container: str = "mp4"
    default_video_quality: int | None = None
    default_audio_format: str = "mp3"
    default_audio_bitrate: str = "192"
    ffmpeg_path: str = ""
    limit_quality_to_source: bool = True


def build_ytdlp_options(task: DownloadTask, ffmpeg_path: str | None = None) -> dict[str, Any]:
    """Build yt-dlp options dictionary for a single DownloadTask."""
    out_dir = Path(task.output_dir)
    opts: dict[str, Any] = {
        "outtmpl": str(out_dir / "%(title)s.%(ext)s"),
        "continuedl": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "retries": 3,
        "fragment_retries": 3,
    }

    if ffmpeg_path:
        opts["ffmpeg_location"] = ffmpeg_path

    spec = task.format_spec
    if spec.mode == DownloadMode.AUDIO:
        audio_fmt = spec.audio_format.lower()
        opts["format"] = "bestaudio/best"
        if ffmpeg_path:
            pp: dict[str, Any] = {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_fmt,
            }
            if audio_fmt not in {"flac", "wav"}:
                pp["preferredquality"] = str(spec.audio_bitrate)
            opts["postprocessors"] = [pp]
    else:
        container = spec.container.lower()
        h = spec.max_height
        if ffmpeg_path:
            if h is not None:
                if container == "mp4":
                    fmt_expr = (
                        f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={h}]+bestaudio/"
                        f"best[height<={h}][ext=mp4]/best[height<={h}]/best"
                    )
                elif container == "webm":
                    fmt_expr = (
                        f"bestvideo[height<={h}][ext=webm]+bestaudio[ext=webm]/"
                        f"bestvideo[height<={h}]+bestaudio/"
                        f"best[height<={h}][ext=webm]/best[height<={h}]/best"
                    )
                else:
                    fmt_expr = (
                        f"bestvideo[height<={h}]+bestaudio/"
                        f"best[height<={h}]/best"
                    )
            else:
                if container == "mp4":
                    fmt_expr = (
                        "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
                        "bestvideo+bestaudio/"
                        "best[ext=mp4]/best"
                    )
                elif container == "webm":
                    fmt_expr = (
                        "bestvideo[ext=webm]+bestaudio[ext=webm]/"
                        "bestvideo+bestaudio/"
                        "best[ext=webm]/best"
                    )
                else:
                    fmt_expr = "bestvideo+bestaudio/best"
            opts["format"] = fmt_expr
            opts["merge_output_format"] = container
        else:
            # Safe single-stream fallback when ffmpeg is unavailable.
            if h is not None:
                opts["format"] = (
                    f"best[height<={h}][ext={container}]/"
                    f"best[height<={h}]/best"
                )
            else:
                opts["format"] = f"best[ext={container}]/best"

    return opts
