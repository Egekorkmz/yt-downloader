"""Main application window wiring sidebar navigation and backend services."""

from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from yt_downloader import APP_NAME
from yt_downloader.core.downloader import DownloadManager
from yt_downloader.core.history import HistoryStore
from yt_downloader.core.models import (
    AppSettings,
    DownloadStatus,
    DownloadTask,
    HistoryRecord,
)
from yt_downloader.core.settings import SettingsManager
from yt_downloader.ui.widgets.download_panel import DownloadPanel
from yt_downloader.ui.widgets.formatters import format_bytes
from yt_downloader.ui.widgets.history_panel import HistoryPanel
from yt_downloader.ui.widgets.primitives import AppLogoWidget, make_icon
from yt_downloader.ui.widgets.queue_panel import QueuePanel
from yt_downloader.ui.widgets.settings_panel import SettingsPanel


class MainWindow(QMainWindow):
    """Top-level desktop window for YT Downloader."""

    def __init__(
        self,
        settings_manager: SettingsManager | None = None,
        history_store: HistoryStore | None = None,
        download_manager: DownloadManager | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1160, 740)
        self.setMinimumSize(960, 620)

        self.settings_manager = settings_manager or SettingsManager()
        self.settings: AppSettings = self.settings_manager.load()
        self.history_store = history_store or HistoryStore()
        self.download_manager = download_manager or DownloadManager(
            max_concurrent=self.settings.max_concurrent,
            custom_ffmpeg_path=self.settings.ffmpeg_path or None,
            parent=self,
        )

        self._nav_rows: list[tuple[QFrame, QPushButton, str]] = []
        self._build_ui()
        self._connect_signals()
        self._set_active_page(0)
        self._update_sidebar_stats()

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("appCanvas")
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 22, 16, 18)
        side_layout.setSpacing(6)

        # Brand header
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 0, 4, 0)
        brand_row.setSpacing(11)
        logo = AppLogoWidget(34, sidebar)
        brand = QLabel(APP_NAME)
        brand.setObjectName("brandTitle")
        brand_row.addWidget(logo)
        brand_row.addWidget(brand, 1)
        side_layout.addLayout(brand_row)
        side_layout.addSpacing(22)

        # Navigation items
        self.btn_download = self._add_nav_row(side_layout, "Download", "download", 0)
        self.btn_queue, self.queue_badge = self._add_nav_row_with_badge(
            side_layout, "Queue", "queue", 1
        )
        self.btn_history = self._add_nav_row(side_layout, "History", "history", 2)
        self.btn_settings = self._add_nav_row(side_layout, "Settings", "settings", 3)

        side_layout.addStretch(1)

        # Bottom live speed card (hidden when idle)
        self.speed_card = QFrame()
        self.speed_card.setObjectName("speedCard")
        self.speed_card.setVisible(False)
        speed_layout = QVBoxLayout(self.speed_card)
        speed_layout.setContentsMargins(14, 12, 14, 12)
        speed_layout.setSpacing(6)

        speed_title = QLabel("Total speed")
        speed_title.setObjectName("speedCaption")
        speed_layout.addWidget(speed_title)

        val_row = QHBoxLayout()
        val_row.setContentsMargins(0, 0, 0, 0)
        val_row.setSpacing(6)
        self.speed_value_label = QLabel("0")
        self.speed_value_label.setObjectName("speedValue")
        self.speed_unit_label = QLabel("B/s")
        self.speed_unit_label.setObjectName("speedUnit")
        val_row.addWidget(self.speed_value_label)
        val_row.addWidget(self.speed_unit_label, 0, Qt.AlignmentFlag.AlignBottom)
        val_row.addStretch(1)
        speed_layout.addLayout(val_row)

        self.speed_progress = QProgressBar()
        self.speed_progress.setObjectName("thinProgress")
        self.speed_progress.setRange(0, 100)
        self.speed_progress.setValue(0)
        self.speed_progress.setTextVisible(False)
        speed_layout.addWidget(self.speed_progress)

        self.speed_status_label = QLabel("Idle")
        self.speed_status_label.setObjectName("speedCaption")
        speed_layout.addWidget(self.speed_status_label)

        side_layout.addWidget(self.speed_card)

        # Content stack
        self.stack = QStackedWidget()
        self.download_panel = DownloadPanel(self.settings, self)
        self.queue_panel = QueuePanel(self.download_manager, self)
        self.history_panel = HistoryPanel(self.history_store, self)
        self.settings_panel = SettingsPanel(self.settings, self)

        self.stack.addWidget(self.download_panel)
        self.stack.addWidget(self.queue_panel)
        self.stack.addWidget(self.history_panel)
        self.stack.addWidget(self.settings_panel)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

    def _add_nav_row(
        self, parent_layout: QVBoxLayout, label: str, icon_name: str, page_index: int
    ) -> QPushButton:
        row = QFrame()
        row.setObjectName("navRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 8, 0)
        row_layout.setSpacing(0)

        btn = QPushButton(f"  {label}")
        btn.setObjectName("navRowButton")
        btn.setIcon(make_icon(icon_name, "#9aa3b8", 17))
        btn.setIconSize(QSize(17, 17))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda: self._set_active_page(page_index))
        row_layout.addWidget(btn, 1)

        parent_layout.addWidget(row)
        self._nav_rows.append((row, btn, icon_name))
        return btn

    def _add_nav_row_with_badge(
        self, parent_layout: QVBoxLayout, label: str, icon_name: str, page_index: int
    ) -> tuple[QPushButton, QLabel]:
        row = QFrame()
        row.setObjectName("navRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 10, 0)
        row_layout.setSpacing(4)

        btn = QPushButton(f"  {label}")
        btn.setObjectName("navRowButton")
        btn.setIcon(make_icon(icon_name, "#9aa3b8", 17))
        btn.setIconSize(QSize(17, 17))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda: self._set_active_page(page_index))
        row_layout.addWidget(btn, 1)

        badge = QLabel("0")
        badge.setObjectName("navBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedHeight(20)
        badge.setVisible(False)
        row_layout.addWidget(badge)

        parent_layout.addWidget(row)
        self._nav_rows.append((row, btn, icon_name))
        return btn, badge

    def _set_active_page(self, page_index: int) -> None:
        self.stack.setCurrentIndex(page_index)
        for idx, (row, btn, icon_name) in enumerate(self._nav_rows):
            active = idx == page_index
            row.setProperty("active", active)
            btn.setProperty("active", active)
            btn.setIcon(make_icon(icon_name, "#8ea4ff" if active else "#9aa3b8", 17))
            row.style().unpolish(row)
            row.style().polish(row)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _connect_signals(self) -> None:
        self.download_panel.tasks_submitted.connect(self._on_tasks_submitted)
        self.download_manager.task_completed.connect(self._on_task_completed)
        self.download_manager.task_updated.connect(self._update_sidebar_stats)
        self.download_manager.queue_changed.connect(self._update_sidebar_stats)
        self.history_panel.redownload_requested.connect(self._on_redownload_requested)
        self.settings_panel.settings_saved.connect(self._on_settings_saved)

    def _on_tasks_submitted(self, tasks: list[DownloadTask]) -> None:
        self.download_manager.enqueue(tasks)
        self._set_active_page(1)

    def _on_task_completed(self, task: DownloadTask) -> None:
        out_path = task.output_path or task.output_dir
        file_size = task.total_bytes or 0
        if not file_size and out_path and os.path.isfile(out_path):
            file_size = os.path.getsize(out_path)

        record = HistoryRecord(
            url=task.url,
            title=task.title,
            mode=task.format_spec.mode.value,
            format_label=task.format_spec.label,
            output_path=out_path,
            file_size=file_size,
            uploader=task.uploader,
            thumbnail_url=task.thumbnail_url or "",
        )
        self.history_store.add(record)
        self.history_panel.refresh()

    def _on_redownload_requested(self, url: str) -> None:
        self.download_panel.set_url_and_focus(url)
        self._set_active_page(0)

    def _on_settings_saved(self, settings: AppSettings) -> None:
        self.settings = settings
        self.settings_manager.save(settings)
        self.download_manager.set_max_concurrent(settings.max_concurrent)
        self.download_manager.set_custom_ffmpeg_path(settings.ffmpeg_path or None)
        self.download_panel.apply_settings(settings)

    def _update_sidebar_stats(self, *_args: object) -> None:
        tasks = self.download_manager.tasks
        active = self.download_manager.active_count
        if active > 0:
            self.queue_badge.setText(str(active))
            self.queue_badge.setVisible(True)
        else:
            self.queue_badge.setVisible(False)

        downloading = [
            t
            for t in tasks
            if t.status in {DownloadStatus.DOWNLOADING, DownloadStatus.PROCESSING}
        ]
        queued = [t for t in tasks if t.status == DownloadStatus.QUEUED]
        paused = [t for t in tasks if t.status == DownloadStatus.PAUSED]

        has_activity = bool(downloading or queued or paused)
        self.speed_card.setVisible(has_activity)
        if not has_activity:
            self.speed_value_label.setText("0")
            self.speed_unit_label.setText("B/s")
            self.speed_progress.setValue(0)
            self.speed_status_label.setText("Idle")
            return

        total_speed = sum(float(t.speed or 0.0) for t in downloading)
        if total_speed > 0:
            formatted = format_bytes(total_speed)
            parts = formatted.split(" ")
            if len(parts) == 2:
                self.speed_value_label.setText(parts[0])
                self.speed_unit_label.setText(f"{parts[1]}/s")
            else:
                self.speed_value_label.setText(formatted)
                self.speed_unit_label.setText("/s")
        else:
            self.speed_value_label.setText("0")
            self.speed_unit_label.setText("B/s")

        if downloading:
            avg_pct = sum(t.progress for t in downloading) / len(downloading)
            self.speed_progress.setValue(int(max(0.0, min(100.0, avg_pct))))
        else:
            self.speed_progress.setValue(0)

        summary_parts: list[str] = []
        if downloading:
            summary_parts.append(f"{len(downloading)} downloading")
        elif queued:
            summary_parts.append(f"{len(queued)} queued")
        if paused:
            summary_parts.append(f"{len(paused)} paused")
        self.speed_status_label.setText(" · ".join(summary_parts) if summary_parts else "Idle")

    def closeEvent(self, event: QCloseEvent) -> None:
        self.download_manager.shutdown(wait_ms=2500)
        super().closeEvent(event)
