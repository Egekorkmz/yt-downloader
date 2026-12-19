"""Tests for data models, URL parsing, and yt-dlp option building."""

from yt_downloader.core.fetcher import parse_urls
from yt_downloader.core.models import (
    DownloadMode,
    DownloadTask,
    FormatSpec,
    build_ytdlp_options,
)


def test_parse_urls_filters_and_deduplicates() -> None:
    raw = """
    https://www.youtube.com/watch?v=abc
    not-a-url
      https://www.youtube.com/watch?v=def
    https://www.youtube.com/watch?v=abc
    http://example.com/video
    """
    assert parse_urls(raw) == [
        "https://www.youtube.com/watch?v=abc",
        "https://www.youtube.com/watch?v=def",
        "http://example.com/video",
    ]


def test_build_ytdlp_options_video_with_ffmpeg() -> None:
    task = DownloadTask(
        url="https://www.youtube.com/watch?v=abc",
        title="Sample",
        output_dir="/tmp/out",
        format_spec=FormatSpec(mode=DownloadMode.VIDEO, container="mp4", max_height=1080),
    )
    opts = build_ytdlp_options(task, ffmpeg_path="/usr/local/bin/ffmpeg")
    assert opts["ffmpeg_location"] == "/usr/local/bin/ffmpeg"
    assert opts["merge_output_format"] == "mp4"
    assert "height<=1080" in opts["format"]
    assert opts["continuedl"] is True
    assert opts["noplaylist"] is True


def test_build_ytdlp_options_video_without_ffmpeg_fallback() -> None:
    task = DownloadTask(
        url="https://www.youtube.com/watch?v=abc",
        title="Sample",
        output_dir="/tmp/out",
        format_spec=FormatSpec(mode=DownloadMode.VIDEO, container="webm", max_height=720),
    )
    opts = build_ytdlp_options(task, ffmpeg_path=None)
    assert "ffmpeg_location" not in opts
    assert "merge_output_format" not in opts
    assert "best[height<=720][ext=webm]" in opts["format"]


def test_build_ytdlp_options_audio_mp3_and_flac() -> None:
    mp3_task = DownloadTask(
        url="https://www.youtube.com/watch?v=abc",
        title="Track",
        output_dir="/tmp/out",
        format_spec=FormatSpec(mode=DownloadMode.AUDIO, audio_format="mp3", audio_bitrate="320"),
    )
    opts = build_ytdlp_options(mp3_task, ffmpeg_path="/usr/local/bin/ffmpeg")
    assert opts["format"] == "bestaudio/best"
    pp = opts["postprocessors"][0]
    assert pp["key"] == "FFmpegExtractAudio"
    assert pp["preferredcodec"] == "mp3"
    assert pp["preferredquality"] == "320"

    flac_task = DownloadTask(
        url="https://www.youtube.com/watch?v=abc",
        title="Lossless",
        output_dir="/tmp/out",
        format_spec=FormatSpec(mode=DownloadMode.AUDIO, audio_format="flac"),
    )
    flac_opts = build_ytdlp_options(flac_task, ffmpeg_path="/usr/local/bin/ffmpeg")
    flac_pp = flac_opts["postprocessors"][0]
    assert flac_pp["preferredcodec"] == "flac"
    assert "preferredquality" not in flac_pp


def test_format_spec_roundtrip() -> None:
    spec = FormatSpec(mode=DownloadMode.AUDIO, audio_format="m4a", audio_bitrate="128")
    assert FormatSpec.from_dict(spec.to_dict()) == spec
    assert spec.label == "M4A 128k"
