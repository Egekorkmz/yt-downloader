"""Tests for FFmpeg discovery."""

from pathlib import Path

from yt_downloader.core.ffmpeg import find_ffmpeg


def test_find_ffmpeg_prefers_existing_custom_path(tmp_path: Path) -> None:
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    assert find_ffmpeg(custom_path=str(fake)) == str(fake)


def test_find_ffmpeg_ignores_missing_custom_path(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    result = find_ffmpeg(custom_path=str(missing))
    assert result != str(missing)
    assert result is None or Path(result).is_file()
