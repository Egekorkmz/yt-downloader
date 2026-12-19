"""Concurrent download queue manager powered by yt-dlp and QThreadPool."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from yt_downloader.core.fetcher import extract_thumbnail_url
from yt_downloader.core.ffmpeg import find_ffmpeg
from yt_downloader.core.models import (
    DownloadStatus,
    DownloadTask,
    build_ytdlp_options,
)


class _DownloadPaused(Exception):
    """Internal control-flow signal when a user pauses a download."""


class _DownloadCancelled(Exception):
    """Internal control-flow signal when a user cancels a download."""


class _WorkerSignals(QObject):
    progress = Signal(str, dict)   # task_id, payload
    completed = Signal(str, str)   # task_id, output_path
    paused = Signal(str)           # task_id
    cancelled = Signal(str)        # task_id
    failed = Signal(str, str)      # task_id, error_message


class DownloadWorker(QRunnable):
    """Executes a single yt-dlp download on a worker thread."""

    def __init__(
        self,
        task: DownloadTask,
        ffmpeg_path: str | None,
        pause_event: threading.Event,
        cancel_event: threading.Event,
        ydl_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        super().__init__()
        self.task = task
        self.ffmpeg_path = ffmpeg_path
        self.pause_event = pause_event
        self.cancel_event = cancel_event
        self._ydl_factory = ydl_factory
        self.signals = _WorkerSignals()
        self._last_emit = 0.0
        self._output_path: str | None = None

    def _check_control(self) -> None:
        if self.cancel_event.is_set():
            raise _DownloadCancelled()
        if self.pause_event.is_set():
            raise _DownloadPaused()

    def _progress_hook(self, data: dict[str, Any]) -> None:
        self._check_control()

        status = data.get("status")
        filename = data.get("filename")
        if filename:
            self._output_path = str(filename)

        if status == "downloading":
            now = time.monotonic()
            if now - self._last_emit < 0.08:
                return
            self._last_emit = now

            downloaded = int(data.get("downloaded_bytes") or 0)
            total_raw = data.get("total_bytes") or data.get("total_bytes_estimate")
            total = int(total_raw) if total_raw else None
            percent = (downloaded / total * 100.0) if (total and total > 0) else 0.0
            percent = max(0.0, min(100.0, percent))

            self.signals.progress.emit(
                self.task.id,
                {
                    "status": DownloadStatus.DOWNLOADING.value,
                    "progress": percent,
                    "speed": data.get("speed"),
                    "eta": data.get("eta"),
                    "downloaded_bytes": downloaded,
                    "total_bytes": total,
                    "output_path": self._output_path,
                },
            )
        elif status == "finished":
            self.signals.progress.emit(
                self.task.id,
                {
                    "status": DownloadStatus.PROCESSING.value,
                    "progress": 100.0,
                    "speed": None,
                    "eta": 0.0,
                    "output_path": self._output_path,
                },
            )

    def _postprocessor_hook(self, data: dict[str, Any]) -> None:
        self._check_control()
        info = data.get("info_dict")
        if isinstance(info, dict):
            fp = info.get("filepath") or info.get("_filename")
            if fp:
                self._output_path = str(fp)

    def _make_ydl(self, opts: dict[str, Any]) -> Any:
        if self._ydl_factory is not None:
            return self._ydl_factory(opts)
        import yt_dlp

        return yt_dlp.YoutubeDL(opts)

    def run(self) -> None:
        try:
            self._check_control()
            Path(self.task.output_dir).mkdir(parents=True, exist_ok=True)

            opts = build_ytdlp_options(self.task, self.ffmpeg_path)
            opts["progress_hooks"] = [self._progress_hook]
            opts["postprocessor_hooks"] = [self._postprocessor_hook]

            with self._make_ydl(opts) as ydl:
                info = ydl.extract_info(self.task.url, download=True) if hasattr(ydl, "extract_info") else None
                if info is None and hasattr(ydl, "download"):
                    ydl.download([self.task.url])
                if isinstance(info, dict):
                    requested = info.get("requested_downloads") or []
                    if requested and isinstance(requested[0], dict) and requested[0].get("filepath"):
                        self._output_path = str(requested[0]["filepath"])
                    elif info.get("_filename"):
                        self._output_path = str(info["_filename"])
                    elif not self._output_path and hasattr(ydl, "prepare_filename"):
                        self._output_path = str(ydl.prepare_filename(info))
                    meta: dict[str, Any] = {}
                    title = info.get("title")
                    if title:
                        meta["title"] = str(title)
                    uploader = info.get("uploader") or info.get("channel")
                    if uploader:
                        meta["uploader"] = str(uploader)
                    thumb_url = extract_thumbnail_url(info, self.task.url)
                    if thumb_url:
                        meta["thumbnail_url"] = thumb_url
                    if meta:
                        self.signals.progress.emit(self.task.id, meta)

            self._check_control()
            final_path = self._output_path or ""
            self.signals.completed.emit(self.task.id, final_path)
        except _DownloadPaused:
            self.signals.paused.emit(self.task.id)
        except _DownloadCancelled:
            self.signals.cancelled.emit(self.task.id)
        except Exception as exc:
            self.signals.failed.emit(self.task.id, str(exc))


class DownloadManager(QObject):
    """Manages queued, active, paused, completed, and failed download tasks."""

    task_added = Signal(object)       # DownloadTask
    task_updated = Signal(object)     # DownloadTask
    task_completed = Signal(object)   # DownloadTask
    task_failed = Signal(object)      # DownloadTask
    queue_changed = Signal()

    def __init__(
        self,
        max_concurrent: int | None = 2,
        custom_ffmpeg_path: str | None = None,
        ydl_factory: Callable[[dict[str, Any]], Any] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._max_concurrent: int | None = self._normalize_limit(max_concurrent)
        self._custom_ffmpeg_path = custom_ffmpeg_path or None
        self._ydl_factory = ydl_factory

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(5)

        self._tasks: dict[str, DownloadTask] = {}
        self._order: list[str] = []
        self._active_ids: set[str] = set()
        self._pause_events: dict[str, threading.Event] = {}
        self._cancel_events: dict[str, threading.Event] = {}

    @property
    def tasks(self) -> list[DownloadTask]:
        return [self._tasks[tid] for tid in self._order if tid in self._tasks]

    @property
    def active_count(self) -> int:
        return sum(
            1
            for t in self._tasks.values()
            if t.status in {
                DownloadStatus.QUEUED,
                DownloadStatus.FETCHING,
                DownloadStatus.DOWNLOADING,
                DownloadStatus.PROCESSING,
            }
        )

    def get_task(self, task_id: str) -> DownloadTask | None:
        return self._tasks.get(task_id)

    @staticmethod
    def _normalize_limit(value: int | None) -> int | None:
        if value is None:
            return None
        parsed = int(value)
        if parsed <= 0:
            return None
        return max(1, min(5, parsed))

    def set_max_concurrent(self, value: int | None) -> None:
        self._max_concurrent = self._normalize_limit(value)
        self._dispatch()

    def set_custom_ffmpeg_path(self, path: str | None) -> None:
        self._custom_ffmpeg_path = path or None

    def enqueue(self, tasks: list[DownloadTask]) -> None:
        for task in tasks:
            task.status = DownloadStatus.QUEUED
            task.error_message = None
            self._tasks[task.id] = task
            self._order.append(task.id)
            self.task_added.emit(task)
        self.queue_changed.emit()
        self._dispatch()

    def pause(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if task_id in self._active_ids:
            ev = self._pause_events.get(task_id)
            if ev is not None:
                ev.set()
        elif task.status == DownloadStatus.QUEUED:
            task.status = DownloadStatus.PAUSED
            task.speed = None
            self.task_updated.emit(task)
            self.queue_changed.emit()

    def resume(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if task.status == DownloadStatus.PAUSED:
            task.status = DownloadStatus.QUEUED
            task.error_message = None
            self.task_updated.emit(task)
            self.queue_changed.emit()
            self._dispatch()

    def cancel(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if task_id in self._active_ids:
            ev = self._cancel_events.get(task_id)
            if ev is not None:
                ev.set()
        elif task.status in {DownloadStatus.QUEUED, DownloadStatus.PAUSED}:
            task.status = DownloadStatus.CANCELLED
            task.speed = None
            task.eta = None
            self.task_updated.emit(task)
            self.queue_changed.emit()

    def retry(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if task.status in {DownloadStatus.FAILED, DownloadStatus.CANCELLED}:
            task.status = DownloadStatus.QUEUED
            task.progress = 0.0
            task.speed = None
            task.eta = None
            task.error_message = None
            self.task_updated.emit(task)
            self.queue_changed.emit()
            self._dispatch()

    def pause_all(self) -> None:
        for tid in list(self._order):
            self.pause(tid)

    def resume_all(self) -> None:
        for tid in list(self._order):
            self.resume(tid)

    def clear_completed(self) -> None:
        removable = {
            DownloadStatus.COMPLETED,
            DownloadStatus.CANCELLED,
            DownloadStatus.FAILED,
        }
        new_order: list[str] = []
        for tid in self._order:
            task = self._tasks.get(tid)
            if task and task.status in removable and tid not in self._active_ids:
                del self._tasks[tid]
            else:
                new_order.append(tid)
        self._order = new_order
        self.queue_changed.emit()

    def shutdown(self, wait_ms: int = 3000) -> None:
        """Pause active downloads and wait briefly for worker threads to stop."""
        for tid in list(self._active_ids):
            ev = self._pause_events.get(tid)
            if ev is not None:
                ev.set()
        self._pool.waitForDone(wait_ms)

    def _dispatch(self) -> None:
        if self._max_concurrent is not None and len(self._active_ids) >= self._max_concurrent:
            return

        ffmpeg_path = find_ffmpeg(self._custom_ffmpeg_path)
        for tid in self._order:
            if self._max_concurrent is not None and len(self._active_ids) >= self._max_concurrent:
                break
            task = self._tasks.get(tid)
            if not task or task.status != DownloadStatus.QUEUED or tid in self._active_ids:
                continue

            pause_ev = threading.Event()
            cancel_ev = threading.Event()
            self._pause_events[tid] = pause_ev
            self._cancel_events[tid] = cancel_ev
            self._active_ids.add(tid)

            if self._max_concurrent is None and len(self._active_ids) > self._pool.maxThreadCount():
                self._pool.setMaxThreadCount(len(self._active_ids))

            task.status = DownloadStatus.DOWNLOADING
            task.speed = None
            task.eta = None
            self.task_updated.emit(task)
            self.queue_changed.emit()

            worker = DownloadWorker(
                task=task,
                ffmpeg_path=ffmpeg_path,
                pause_event=pause_ev,
                cancel_event=cancel_ev,
                ydl_factory=self._ydl_factory,
            )
            worker.signals.progress.connect(self._on_worker_progress)
            worker.signals.completed.connect(self._on_worker_completed)
            worker.signals.paused.connect(self._on_worker_paused)
            worker.signals.cancelled.connect(self._on_worker_cancelled)
            worker.signals.failed.connect(self._on_worker_failed)
            self._pool.start(worker)

    def _finish_worker(self, task_id: str) -> None:
        self._active_ids.discard(task_id)
        self._pause_events.pop(task_id, None)
        self._cancel_events.pop(task_id, None)

    def _on_worker_progress(self, task_id: str, payload: dict[str, Any]) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if "title" in payload:
            task.title = str(payload["title"])
        if "uploader" in payload:
            task.uploader = str(payload["uploader"])
        if payload.get("thumbnail_url"):
            task.thumbnail_url = str(payload["thumbnail_url"])
        if "status" in payload:
            task.status = DownloadStatus(payload["status"])
        if "progress" in payload:
            task.progress = float(payload["progress"])
        if "speed" in payload:
            task.speed = payload["speed"]
        if "eta" in payload:
            task.eta = payload["eta"]
        if "downloaded_bytes" in payload:
            task.downloaded_bytes = int(payload["downloaded_bytes"] or 0)
        if "total_bytes" in payload:
            task.total_bytes = payload["total_bytes"]
        if payload.get("output_path"):
            task.output_path = str(payload["output_path"])
        self.task_updated.emit(task)

    def _on_worker_completed(self, task_id: str, output_path: str) -> None:
        self._finish_worker(task_id)
        task = self._tasks.get(task_id)
        if task:
            task.status = DownloadStatus.COMPLETED
            task.progress = 100.0
            task.speed = None
            task.eta = 0.0
            if output_path:
                task.output_path = output_path
            if task.output_path and os.path.isfile(task.output_path):
                task.total_bytes = os.path.getsize(task.output_path)
            self.task_updated.emit(task)
            self.task_completed.emit(task)
        self.queue_changed.emit()
        self._dispatch()

    def _on_worker_paused(self, task_id: str) -> None:
        self._finish_worker(task_id)
        task = self._tasks.get(task_id)
        if task:
            task.status = DownloadStatus.PAUSED
            task.speed = None
            self.task_updated.emit(task)
        self.queue_changed.emit()
        self._dispatch()

    def _on_worker_cancelled(self, task_id: str) -> None:
        self._finish_worker(task_id)
        task = self._tasks.get(task_id)
        if task:
            task.status = DownloadStatus.CANCELLED
            task.speed = None
            task.eta = None
            self.task_updated.emit(task)
        self.queue_changed.emit()
        self._dispatch()

    def _on_worker_failed(self, task_id: str, error_message: str) -> None:
        self._finish_worker(task_id)
        task = self._tasks.get(task_id)
        if task:
            task.status = DownloadStatus.FAILED
            task.speed = None
            task.eta = None
            task.error_message = error_message
            self.task_updated.emit(task)
            self.task_failed.emit(task)
        self.queue_changed.emit()
        self._dispatch()
