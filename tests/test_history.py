"""Tests for SQLite HistoryStore."""

from pathlib import Path

from yt_downloader.core.history import HistoryStore
from yt_downloader.core.models import HistoryRecord


def test_history_crud_and_search(tmp_path: Path) -> None:
    store = HistoryStore(db_path=tmp_path / "history.db")

    id1 = store.add(
        HistoryRecord(
            url="https://www.youtube.com/watch?v=1",
            title="Python Tutorial",
            mode="video",
            format_label="MP4 · 1080p",
            output_path="/tmp/python.mp4",
            file_size=123456,
        )
    )
    id2 = store.add(
        HistoryRecord(
            url="https://www.youtube.com/watch?v=2",
            title="Lo-fi Chill Beats",
            mode="audio",
            format_label="MP3 192k",
            output_path="/tmp/lofi.mp3",
            file_size=9876,
        )
    )

    all_rows = store.list_all()
    assert len(all_rows) == 2
    assert all_rows[0].id == id2
    assert all_rows[1].id == id1

    matches = store.list_all(query="Lo-fi")
    assert len(matches) == 1
    assert matches[0].title == "Lo-fi Chill Beats"

    store.delete(id1)
    assert len(store.list_all()) == 1

    store.clear()
    assert store.list_all() == []
