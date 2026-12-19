"""Tests for DownloadManager queue lifecycle using a mocked yt-dlp factory."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QCoreApplication

from yt_downloader.core.downloader import DownloadManager
from yt_downloader.core.models import DownloadStatus, DownloadTask


@pytest.fixture(scope="session")
def qt_app() -> QCoreApplication:
    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication([])
    return app


def _wait_until(app: QCoreApplication, predicate: Any, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for condition")


def test_queue_completes_respecting_concurrency(qt_app: QCoreApplication, tmp_path: Path) -> None:
    lock = threading.Lock()
    state = {"active": 0, "peak": 0}

    class FakeYDL:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> FakeYDL:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            try:
                hook = self.opts["progress_hooks"][0]
                out_file = tmp_path / f"{url.rsplit('=', 1)[-1]}.mp4"
                out_file.write_bytes(b"data")
                hook(
                    {
                        "status": "downloading",
                        "filename": str(out_file),
                        "downloaded_bytes": 50,
                        "total_bytes": 100,
                        "speed": 1024.0,
                        "eta": 1,
                    }
                )
                time.sleep(0.08)
                hook({"status": "finished", "filename": str(out_file)})
                return {"title": f"Video {url[-1]}", "_filename": str(out_file)}
            finally:
                with lock:
                    state["active"] -= 1

    mgr = DownloadManager(max_concurrent=2, ydl_factory=FakeYDL)
    tasks = [
        DownloadTask(url=f"https://www.youtube.com/watch?v={i}", title=f"T{i}", output_dir=str(tmp_path))
        for i in range(4)
    ]
    mgr.enqueue(tasks)

    _wait_until(qt_app, lambda: all(t.status == DownloadStatus.COMPLETED for t in mgr.tasks))
    assert state["peak"] <= 2
    assert all(t.progress == 100.0 for t in mgr.tasks)

    mgr.clear_completed()
    assert mgr.tasks == []


def test_queue_pause_resume_cancel_and_retry(qt_app: QCoreApplication, tmp_path: Path) -> None:
    gate = threading.Event()
    calls = {"count": 0}

    class ControlledYDL:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> ControlledYDL:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
            calls["count"] += 1
            hook = self.opts["progress_hooks"][0]
            if calls["count"] == 1:
                gate.set()
                for _ in range(50):
                    hook(
                        {
                            "status": "downloading",
                            "filename": str(tmp_path / "p.mp4"),
                            "downloaded_bytes": 10,
                            "total_bytes": 100,
                        }
                    )
                    time.sleep(0.02)
            out_file = tmp_path / "done.mp4"
            out_file.write_bytes(b"ok")
            return {"title": "Recovered", "_filename": str(out_file)}

    mgr = DownloadManager(max_concurrent=1, ydl_factory=ControlledYDL)
    task = DownloadTask(url="https://www.youtube.com/watch?v=x", title="X", output_dir=str(tmp_path))
    mgr.enqueue([task])

    _wait_until(qt_app, gate.is_set)
    mgr.pause(task.id)
    _wait_until(qt_app, lambda: task.status == DownloadStatus.PAUSED)

    mgr.resume(task.id)
    _wait_until(qt_app, lambda: task.status == DownloadStatus.COMPLETED)

    # Cancel and retry flow on an active task paused by the user
    gate2 = threading.Event()
    calls["count"] = 0

    class ControlledYDL2:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> ControlledYDL2:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
            calls["count"] += 1
            hook = self.opts["progress_hooks"][0]
            if calls["count"] == 1:
                gate2.set()
                for _ in range(50):
                    hook(
                        {
                            "status": "downloading",
                            "filename": str(tmp_path / "y.mp4"),
                            "downloaded_bytes": 10,
                            "total_bytes": 100,
                        }
                    )
                    time.sleep(0.02)
            out_file = tmp_path / "done2.mp4"
            out_file.write_bytes(b"ok")
            return {"title": "Retried", "_filename": str(out_file)}

    mgr2 = DownloadManager(max_concurrent=1, ydl_factory=ControlledYDL2)
    task2 = DownloadTask(url="https://www.youtube.com/watch?v=y", title="Y", output_dir=str(tmp_path))
    mgr2.enqueue([task2])
    _wait_until(qt_app, gate2.is_set)
    mgr2.cancel(task2.id)
    _wait_until(qt_app, lambda: task2.status == DownloadStatus.CANCELLED)
    mgr2.retry(task2.id)
    _wait_until(qt_app, lambda: task2.status == DownloadStatus.COMPLETED)


def test_queue_unlimited_concurrency_runs_all_at_once(
    qt_app: QCoreApplication, tmp_path: Path
) -> None:
    barrier = threading.Barrier(4, timeout=3.0)
    lock = threading.Lock()
    state = {"active": 0, "peak": 0}

    class BarrierYDL:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> BarrierYDL:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = True) -> dict[str, Any]:
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            try:
                barrier.wait()
                out_file = tmp_path / f"{url.rsplit('=', 1)[-1]}.mp4"
                out_file.write_bytes(b"ok")
                return {"title": f"V {url[-1]}", "_filename": str(out_file)}
            finally:
                with lock:
                    state["active"] -= 1

    mgr = DownloadManager(max_concurrent=None, ydl_factory=BarrierYDL)
    tasks = [
        DownloadTask(
            url=f"https://www.youtube.com/watch?v={i}",
            title=f"U{i}",
            output_dir=str(tmp_path),
        )
        for i in range(4)
    ]
    mgr.enqueue(tasks)

    _wait_until(qt_app, lambda: all(t.status == DownloadStatus.COMPLETED for t in mgr.tasks))
    assert state["peak"] == 4
