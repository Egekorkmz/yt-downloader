"""Offscreen UI smoke tests for the redesigned YT Downloader panels."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from yt_downloader.core.fetcher import extract_thumbnail_url
from yt_downloader.core.history import HistoryStore
from yt_downloader.core.models import HistoryRecord
from yt_downloader.ui.widgets.formatters import (
    format_eta_left,
    format_relative_date,
    shorten_path,
)


def test_history_mode_filter_and_uploader(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "history.db")
    store.add(
        HistoryRecord(
            url="https://www.youtube.com/watch?v=1",
            title="Synthwave Mix",
            mode="video",
            format_label="MP4 · 1080p",
            output_path="/tmp/synth.mp4",
            file_size=1024,
            uploader="Neon Harbor",
        )
    )
    store.add(
        HistoryRecord(
            url="https://www.youtube.com/watch?v=2",
            title="Rainy Cafe",
            mode="audio",
            format_label="MP3 320k",
            output_path="/tmp/rain.mp3",
            file_size=2048,
            uploader="Slow Hours",
        )
    )

    assert len(store.list_all()) == 2
    videos = store.list_all(mode="video")
    assert len(videos) == 1 and videos[0].uploader == "Neon Harbor"
    audio = store.list_all(mode="audio")
    assert len(audio) == 1 and audio[0].uploader == "Slow Hours"
    assert len(store.list_all(query="Neon")) == 1


def test_extract_thumbnail_url_variants() -> None:
    assert (
        extract_thumbnail_url({"thumbnail": "https://img.example.com/a.jpg"})
        == "https://img.example.com/a.jpg"
    )
    assert (
        extract_thumbnail_url(
            {
                "thumbnails": [
                    {"url": "https://img.example.com/tiny.jpg", "width": 120},
                    {"url": "https://img.example.com/mid.jpg", "width": 320},
                    {"url": "https://img.example.com/huge.jpg", "width": 1920},
                ]
            }
        )
        == "https://img.example.com/mid.jpg"
    )
    assert (
        extract_thumbnail_url(
            {"id": "dQw4w9WgXcQ"},
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        )
        == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
    )


def test_history_thumbnail_url_persistence(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "history.db")
    store.add(
        HistoryRecord(
            url="https://www.youtube.com/watch?v=abc",
            title="Video With Thumb",
            mode="video",
            format_label="MP4 · 1080p",
            output_path=str(tmp_path / "v.mp4"),
            file_size=5000,
            uploader="Creator",
            thumbnail_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
        )
    )
    rows = store.list_all()
    assert len(rows) == 1
    assert rows[0].thumbnail_url == "https://i.ytimg.com/vi/abc/hqdefault.jpg"


def test_formatters_helpers() -> None:
    assert format_eta_left(37) == "0:37 left"
    assert format_eta_left(None) == ""
    assert shorten_path(str(Path.home() / "Downloads")) == f"~{os.sep}Downloads"
    assert format_relative_date("2025-12-14T10:00:00+00:00") == "Dec 14"


def test_main_window_and_panels_smoke(tmp_path: Path) -> None:
    script = f"""
from pathlib import Path
from PySide6.QtWidgets import QApplication
from yt_downloader.core.fetcher import FetchResult
from yt_downloader.core.fetcher import extract_thumbnail_url
from yt_downloader.core.history import HistoryStore
from yt_downloader.core.models import (
    DownloadMode,
    DownloadStatus,
    DownloadTask,
    FormatSpec,
    HistoryRecord,
    MediaEntry,
)
from yt_downloader.core.settings import SettingsManager
from yt_downloader.ui.main_window import MainWindow
from yt_downloader.ui.theme import STYLESHEET

tmp = Path({str(tmp_path)!r})
app = QApplication([])
app.setStyleSheet(STYLESHEET)

mgr = SettingsManager(config_path=tmp / "settings.json")
store = HistoryStore(db_path=tmp / "history.db")
win = MainWindow(settings_manager=mgr, history_store=store)
assert not win.speed_card.isVisibleTo(win)

result = FetchResult(
    is_playlist=True,
    playlist_title="Focus & Flow",
    entries=[
        MediaEntry(
            url="https://www.youtube.com/watch?v=a",
            title="Late Night Drive",
            duration=4328,
            uploader="Neon Harbor",
            is_playlist_item=True,
        ),
        MediaEntry(
            url="https://www.youtube.com/watch?v=b",
            title="Espresso Machines",
            duration=866,
            uploader="Brew Lab",
            is_playlist_item=True,
        ),
    ],
)
win.download_panel._on_fetch_finished(result)
assert "2 of 2 selected" in win.download_panel.master_checkbox.text()
assert "Download 2 videos" in win.download_panel.add_btn.text()

win.download_panel.audio_mode_btn.click()
assert win.download_panel._current_mode() == DownloadMode.AUDIO
assert "audio files" in win.download_panel.add_btn.text()

win._set_active_page(1)
win.download_manager._tasks["t1"] = DownloadTask(
    id="t1",
    url="https://www.youtube.com/watch?v=a",
    title="Late Night Drive",
    output_dir=str(tmp),
    format_spec=FormatSpec(mode=DownloadMode.VIDEO, container="mp4", max_height=1080),
    status=DownloadStatus.DOWNLOADING,
    progress=64.0,
    speed=6_200_000.0,
    eta=37.0,
    downloaded_bytes=412_000_000,
    total_bytes=640_000_000,
)
win.download_manager._order.append("t1")
win.queue_panel._refresh()
win._update_sidebar_stats()
assert win.speed_card.isVisibleTo(win)
assert win.queue_badge.text() == "1"
assert "downloading" in win.speed_status_label.text()

win._set_active_page(2)
existing_file = tmp / "a.mp4"
existing_file.write_bytes(b"ok")
store.add(
    HistoryRecord(
        url="https://www.youtube.com/watch?v=a",
        title="Late Night Drive",
        mode="video",
        format_label="MP4 · 1080p",
        output_path=str(existing_file),
        file_size=640_000_000,
        uploader="Neon Harbor",
    )
)
store.add(
    HistoryRecord(
        url="https://www.youtube.com/watch?v=missing",
        title="Midnight City",
        mode="audio",
        format_label="FLAC (Lossless)",
        output_path=str(tmp / "deleted.flac"),
        file_size=86_000_000,
        uploader="Neon Harbor",
    )
)
win.history_panel.refresh()
labels_text = [lbl.text() for lbl in win.history_panel.findChildren(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel)]
buttons_text = [btn.text() for btn in win.history_panel.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)]
assert "File moved or deleted" in labels_text
assert "Download again" in buttons_text
assert "Neon Harbor" in labels_text
win.history_panel.filter_audio_btn.click()
win.history_panel.filter_all_btn.click()

win._set_active_page(3)
win.settings_panel._conc_buttons[4].click()
assert mgr.load().max_concurrent == 4
win.settings_panel._conc_buttons[4].click()
assert mgr.load().max_concurrent is None
assert not any(btn.isChecked() for btn in win.settings_panel._conc_buttons.values())

# Verify limit_quality_to_source constrains quality pills to fetched source max height
win._set_active_page(0)
win.download_panel.video_mode_btn.click()
low_res = FetchResult(
    is_playlist=False,
    entries=[
        MediaEntry(
            url="https://www.youtube.com/watch?v=low",
            title="720p Clip",
            duration=120,
            uploader="Test Channel",
        )
    ],
    available_heights=[720, 480, 360],
)
win.download_panel._on_fetch_finished(low_res)
assert win.download_panel.quality_lbl.text() == "QUALITY · MAX 720P"
assert win.download_panel._quality_buttons[720].isEnabled()
assert win.download_panel._quality_buttons[720].isChecked()
assert not win.download_panel._quality_buttons[1080].isEnabled()
assert not win.download_panel._quality_buttons[1440].isEnabled()
assert not win.download_panel._quality_buttons[2160].isEnabled()

win._set_active_page(3)
win.settings_panel.limit_to_source_cb.click()
assert mgr.load().limit_quality_to_source is False
assert win.download_panel._quality_buttons[1080].isEnabled()
assert win.download_panel._quality_buttons[2160].isEnabled()
assert win.download_panel.quality_lbl.text() == "QUALITY"

# Verify ThumbnailWidget renders pixmap without error
from PySide6.QtGui import QPixmap
from yt_downloader.ui.widgets.primitives import ThumbnailWidget
tw = ThumbnailWidget(seed="test", width=96, height=54, duration_text="1:23")
pm = QPixmap(160, 90)
pm.fill()
tw.set_pixmap(pm)
tw.grab()
print("SMOKE OK")
"""
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}"
    assert "SMOKE OK" in proc.stdout
