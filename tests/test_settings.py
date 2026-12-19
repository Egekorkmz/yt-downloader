"""Tests for SettingsManager."""

from pathlib import Path

from yt_downloader.core.models import AppSettings
from yt_downloader.core.settings import SettingsManager


def test_settings_defaults_when_missing(tmp_path: Path) -> None:
    mgr = SettingsManager(config_path=tmp_path / "settings.json")
    s = mgr.load()
    assert s.max_concurrent == 2
    assert s.default_mode == "video"
    assert s.default_video_container == "mp4"


def test_settings_save_and_load_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "settings.json"
    mgr = SettingsManager(config_path=path)
    custom = AppSettings(
        download_dir=str(tmp_path / "downloads"),
        max_concurrent=4,
        default_mode="audio",
        default_video_container="mkv",
        default_video_quality=1440,
        default_audio_format="flac",
        default_audio_bitrate="320",
        ffmpeg_path="/custom/ffmpeg",
        limit_quality_to_source=False,
    )
    mgr.save(custom)
    loaded = mgr.load()
    assert loaded == custom


def test_settings_recovers_from_corrupt_json(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not valid json", encoding="utf-8")
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    assert s.max_concurrent == 2
    assert s.default_video_container == "mp4"


def test_settings_unlimited_max_concurrent_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    mgr = SettingsManager(config_path=path)
    custom = AppSettings(
        download_dir=str(tmp_path / "downloads"),
        max_concurrent=None,
    )
    mgr.save(custom)
    loaded = mgr.load()
    assert loaded.max_concurrent is None
