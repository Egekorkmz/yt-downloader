"""Queue panel displaying download cards with live progress and icon controls."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from yt_downloader.core.downloader import DownloadManager
from yt_downloader.core.ffmpeg import open_path_in_file_manager
from yt_downloader.core.models import DownloadStatus, DownloadTask
from yt_downloader.ui.widgets.formatters import (
    format_bytes,
    format_eta_left,
    format_speed,
)
from yt_downloader.ui.widgets.primitives import ThumbnailWidget, make_icon


def _meta_line(task: DownloadTask) -> str:
    parts = [task.format_spec.label]
    if task.downloaded_bytes and task.total_bytes:
        parts.append(f"{format_bytes(task.downloaded_bytes)} of {format_bytes(task.total_bytes)}")
    elif task.total_bytes:
        parts.append(format_bytes(task.total_bytes))
    return " · ".join(parts)


def _status_text_and_style(task: DownloadTask) -> tuple[str, str, str]:
    """Return (label_text, label_object_name, progress_object_name)."""
    pct = int(max(0.0, min(100.0, task.progress)))
    if task.status == DownloadStatus.DOWNLOADING:
        return f"{pct}% · Downloading", "rowTitle", "queueProgress"
    if task.status == DownloadStatus.PROCESSING:
        return "Processing...", "rowTitle", "queueProgress"
    if task.status == DownloadStatus.FETCHING:
        return "Fetching...", "rowSubtitle", "queueProgress"
    if task.status == DownloadStatus.QUEUED:
        return "Queued", "rowSubtitle", "queueProgressPaused"
    if task.status == DownloadStatus.PAUSED:
        return f"{pct}% · Paused", "rowSubtitle", "queueProgressPaused"
    if task.status == DownloadStatus.COMPLETED:
        return "100% · Completed", "statusOk", "queueProgressDone"
    if task.status == DownloadStatus.CANCELLED:
        return "Cancelled", "rowSubtitle", "queueProgressPaused"
    if task.status == DownloadStatus.FAILED:
        reason = (task.error_message or "error").splitlines()[0][:64]
        return f"Failed · {reason}", "statusError", "queueProgressFailed"
    return task.status.value.capitalize(), "rowSubtitle", "queueProgress"


class _QueueCardWidget(QFrame):
    """Card widget for a single DownloadTask."""

    def __init__(
        self,
        task: DownloadTask,
        manager: DownloadManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("queueCard")
        self.task_id = task.id
        self._manager = manager
        self._last_status: DownloadStatus | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(16)

        self.thumb = ThumbnailWidget(
            seed=task.url or task.title,
            width=112,
            height=64,
            duration_text="",
            radius=8,
            thumbnail_url=task.thumbnail_url,
            parent=self,
        )
        layout.addWidget(self.thumb)

        mid = QVBoxLayout()
        mid.setContentsMargins(0, 2, 0, 2)
        mid.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        self.title_lbl = QLabel(task.title)
        self.title_lbl.setObjectName("rowTitle")
        self.status_lbl = QLabel("")
        top_row.addWidget(self.title_lbl, 1)
        top_row.addWidget(self.status_lbl)
        mid.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        mid.addWidget(self.progress_bar)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setObjectName("monoMuted")
        mid.addWidget(self.meta_lbl)

        layout.addLayout(mid, 1)

        # Speed & ETA column
        stats_col = QVBoxLayout()
        stats_col.setContentsMargins(8, 0, 8, 0)
        stats_col.setSpacing(2)
        stats_col.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        self.speed_lbl = QLabel("")
        self.speed_lbl.setObjectName("monoText")
        self.speed_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.eta_lbl = QLabel("")
        self.eta_lbl.setObjectName("monoMuted")
        self.eta_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        stats_col.addWidget(self.speed_lbl)
        stats_col.addWidget(self.eta_lbl)
        self.stats_container = QWidget()
        self.stats_container.setFixedWidth(96)
        self.stats_container.setLayout(stats_col)
        layout.addWidget(self.stats_container)

        # Action icon buttons
        self.actions_box = QWidget()
        self.actions_layout = QHBoxLayout(self.actions_box)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(4)
        layout.addWidget(self.actions_box)

        self.update_task(task)

    def _make_icon_btn(self, icon_name: str, tooltip: str, callback: object, color: str = "#9aa3b8") -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("iconButton")
        btn.setIcon(make_icon(icon_name, color, 16))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(callback)  # type: ignore[arg-type]
        return btn

    def update_task(self, task: DownloadTask) -> None:
        self.title_lbl.setText(task.title)
        self.title_lbl.setToolTip(task.error_message or task.url)
        if task.thumbnail_url:
            self.thumb.set_thumbnail_url(task.thumbnail_url)

        status_text, status_obj, prog_obj = _status_text_and_style(task)
        if self.status_lbl.objectName() != status_obj:
            self.status_lbl.setObjectName(status_obj)
            self.status_lbl.style().unpolish(self.status_lbl)
            self.status_lbl.style().polish(self.status_lbl)
        self.status_lbl.setText(status_text)

        if self.progress_bar.objectName() != prog_obj:
            self.progress_bar.setObjectName(prog_obj)
            self.progress_bar.style().unpolish(self.progress_bar)
            self.progress_bar.style().polish(self.progress_bar)
        self.progress_bar.setValue(int(max(0.0, min(100.0, task.progress))))

        self.meta_lbl.setText(_meta_line(task))

        if task.status == DownloadStatus.DOWNLOADING:
            self.speed_lbl.setText(format_speed(task.speed) if task.speed else "—")
            self.eta_lbl.setText(format_eta_left(task.eta))
            self.stats_container.setVisible(True)
        else:
            self.speed_lbl.setText("")
            self.eta_lbl.setText("")
            self.stats_container.setVisible(False)

        if self._last_status != task.status:
            self._last_status = task.status
            self._rebuild_actions(task)

    def _rebuild_actions(self, task: DownloadTask) -> None:
        while self.actions_layout.count():
            item = self.actions_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        tid = task.id
        if task.status in {
            DownloadStatus.QUEUED,
            DownloadStatus.DOWNLOADING,
            DownloadStatus.PROCESSING,
            DownloadStatus.FETCHING,
        }:
            self.actions_layout.addWidget(
                self._make_icon_btn("pause", "Pause", lambda: self._manager.pause(tid))
            )
            self.actions_layout.addWidget(
                self._make_icon_btn("close", "Cancel", lambda: self._manager.cancel(tid))
            )
        elif task.status == DownloadStatus.PAUSED:
            self.actions_layout.addWidget(
                self._make_icon_btn("play", "Resume", lambda: self._manager.resume(tid))
            )
            self.actions_layout.addWidget(
                self._make_icon_btn("close", "Cancel", lambda: self._manager.cancel(tid))
            )
        elif task.status in {DownloadStatus.FAILED, DownloadStatus.CANCELLED}:
            self.actions_layout.addWidget(
                self._make_icon_btn("retry", "Retry", lambda: self._manager.retry(tid))
            )
            self.actions_layout.addWidget(
                self._make_icon_btn(
                    "close",
                    "Remove from queue",
                    lambda: self._manager.clear_completed(),
                )
            )
        elif task.status == DownloadStatus.COMPLETED:
            target = task.output_path or task.output_dir
            self.actions_layout.addWidget(
                self._make_icon_btn(
                    "folder",
                    "Show in folder",
                    lambda: open_path_in_file_manager(target, reveal=True),
                )
            )


class QueuePanel(QWidget):
    """Displays the download queue as stacked rounded cards."""

    def __init__(self, manager: DownloadManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._manager = manager
        self._cards_by_id: dict[str, _QueueCardWidget] = {}

        self._build_ui()

        manager.task_added.connect(self._refresh)
        manager.task_updated.connect(self._on_task_updated)
        manager.queue_changed.connect(self._refresh)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 24)
        root.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title = QLabel("Queue")
        title.setObjectName("sectionTitle")
        self.summary_label = QLabel("No downloads in queue.")
        self.summary_label.setObjectName("sectionHint")
        title_col.addWidget(title)
        title_col.addWidget(self.summary_label)
        header.addLayout(title_col, 1)

        self.clear_done_btn = QPushButton("Clear finished")
        self.clear_done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_done_btn.clicked.connect(self._manager.clear_completed)
        self.clear_done_btn.setVisible(False)

        self.pause_all_btn = QPushButton("  Pause all")
        self.pause_all_btn.setIcon(make_icon("pause", "#e6e9f2", 14))
        self.pause_all_btn.setIconSize(QSize(14, 14))
        self.pause_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_all_btn.clicked.connect(self._manager.pause_all)

        self.resume_all_btn = QPushButton("  Resume all")
        self.resume_all_btn.setIcon(make_icon("play", "#e6e9f2", 14))
        self.resume_all_btn.setIconSize(QSize(14, 14))
        self.resume_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.resume_all_btn.clicked.connect(self._manager.resume_all)

        header.addWidget(self.clear_done_btn)
        header.addWidget(self.pause_all_btn)
        header.addWidget(self.resume_all_btn)
        root.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 4, 0)
        self.cards_layout.setSpacing(12)
        self.scroll.setWidget(self.cards_container)
        root.addWidget(self.scroll, 1)

        self._refresh()

    def _update_summary(self) -> None:
        tasks = self._manager.tasks
        if not tasks:
            self.summary_label.setText("No downloads in queue.")
            self.clear_done_btn.setVisible(False)
            return

        downloading = sum(
            1
            for t in tasks
            if t.status in {DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING, DownloadStatus.FETCHING}
        )
        queued = sum(1 for t in tasks if t.status == DownloadStatus.QUEUED)
        paused = sum(1 for t in tasks if t.status == DownloadStatus.PAUSED)
        failed = sum(1 for t in tasks if t.status == DownloadStatus.FAILED)
        done = sum(
            1
            for t in tasks
            if t.status in {DownloadStatus.COMPLETED, DownloadStatus.CANCELLED}
        )

        parts: list[str] = []
        if downloading:
            parts.append(f"{downloading} downloading")
        if queued:
            parts.append(f"{queued} queued")
        if paused:
            parts.append(f"{paused} paused")
        if failed:
            parts.append(f"{failed} failed")
        if done:
            parts.append(f"{done} completed")
        self.summary_label.setText(" · ".join(parts) if parts else f"{len(tasks)} item(s)")
        self.clear_done_btn.setVisible((done + failed) > 0)

    def _refresh(self, *_args: object) -> None:
        tasks = self._manager.tasks
        self._cards_by_id.clear()
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not tasks:
            empty_card = QFrame()
            empty_card.setObjectName("card")
            ec_layout = QVBoxLayout(empty_card)
            ec_layout.setContentsMargins(24, 48, 24, 48)
            msg = QLabel("No active downloads.\nAdd links from the Download tab to get started.")
            msg.setObjectName("rowSubtitle")
            msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ec_layout.addWidget(msg)
            self.cards_layout.addWidget(empty_card)
            self.cards_layout.addStretch(1)
            self._update_summary()
            return

        for task in tasks:
            card = _QueueCardWidget(task, self._manager, self.cards_container)
            self.cards_layout.addWidget(card)
            self._cards_by_id[task.id] = card

        self.cards_layout.addStretch(1)
        self._update_summary()

    def _on_task_updated(self, task: DownloadTask) -> None:
        card = self._cards_by_id.get(task.id)
        if card is None:
            self._refresh()
            return
        card.update_task(task)
        self._update_summary()
