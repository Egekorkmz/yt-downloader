"""History panel with filter pills, search, thumbnail rows, and icon actions."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from yt_downloader.core.ffmpeg import open_path_in_file_manager
from yt_downloader.core.history import HistoryStore
from yt_downloader.core.models import HistoryRecord
from yt_downloader.ui.widgets.formatters import format_bytes, format_relative_date
from yt_downloader.ui.widgets.primitives import (
    ThumbnailWidget,
    make_icon,
    make_pixmap,
)


def _format_display_label(label: str) -> str:
    """Format label nicely for display while keeping stored values intact."""
    if not label:
        return "—"
    if label.endswith("k") and " " in label:
        # e.g. "MP3 192k" -> "MP3 · 192 kbps"
        parts = label.split(" ", 1)
        return f"{parts[0]} · {parts[1][:-1]} kbps"
    return label


class HistoryPanel(QWidget):
    """Searchable and filterable history of completed downloads."""

    redownload_requested = Signal(str)  # url

    def __init__(self, store: HistoryStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._mode_filter: str | None = None
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 24)
        root.setSpacing(18)

        # Header
        header_col = QVBoxLayout()
        header_col.setSpacing(4)
        title = QLabel("History")
        title.setObjectName("sectionTitle")
        hint = QLabel("Everything you have downloaded. Removing an entry never deletes the file.")
        hint.setObjectName("sectionHint")
        header_col.addWidget(title)
        header_col.addWidget(hint)
        root.addLayout(header_col)

        # Toolbar: Filter pills + Search box
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)

        self.filter_all_btn = self._make_filter_pill("All", None, checked=True)
        self.filter_video_btn = self._make_filter_pill("Video", "video")
        self.filter_audio_btn = self._make_filter_pill("Audio", "audio")
        toolbar.addWidget(self.filter_all_btn)
        toolbar.addWidget(self.filter_video_btn)
        toolbar.addWidget(self.filter_audio_btn)

        toolbar.addStretch(1)

        search_box = QFrame()
        search_box.setObjectName("recessedBox")
        search_box.setFixedWidth(260)
        search_layout = QHBoxLayout(search_box)
        search_layout.setContentsMargins(12, 4, 10, 4)
        search_layout.setSpacing(8)

        search_icon = QLabel()
        search_icon.setPixmap(make_pixmap("search", "#8a92a6", 15))
        search_layout.addWidget(search_icon)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("Search history")
        self.search_input.textChanged.connect(self.refresh)
        search_layout.addWidget(self.search_input, 1)

        toolbar.addWidget(search_box)
        root.addLayout(toolbar)

        # Rounded table card
        table_card = QFrame()
        table_card.setObjectName("card")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        # Column headers
        hdr_widget = QWidget()
        hdr_layout = QHBoxLayout(hdr_widget)
        hdr_layout.setContentsMargins(18, 12, 18, 10)
        hdr_layout.setSpacing(14)

        preview_hdr = QLabel("PREVIEW")
        preview_hdr.setObjectName("capsLabel")
        preview_hdr.setFixedWidth(68)
        hdr_layout.addWidget(preview_hdr)

        title_hdr = QLabel("TITLE")
        title_hdr.setObjectName("capsLabel")
        hdr_layout.addWidget(title_hdr, 1)

        fmt_hdr = QLabel("FORMAT")
        fmt_hdr.setObjectName("capsLabel")
        fmt_hdr.setFixedWidth(130)
        hdr_layout.addWidget(fmt_hdr)

        size_hdr = QLabel("SIZE")
        size_hdr.setObjectName("capsLabel")
        size_hdr.setFixedWidth(84)
        hdr_layout.addWidget(size_hdr)

        date_hdr = QLabel("DATE")
        date_hdr.setObjectName("capsLabel")
        date_hdr.setFixedWidth(82)
        hdr_layout.addWidget(date_hdr)

        actions_hdr = QLabel("")
        actions_hdr.setFixedWidth(152)
        hdr_layout.addWidget(actions_hdr)

        table_layout.addWidget(hdr_widget)

        hdr_div = QFrame()
        hdr_div.setObjectName("divider")
        table_layout.addWidget(hdr_div)

        # Scrollable rows
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        self.scroll.setWidget(self.rows_container)
        table_layout.addWidget(self.scroll, 1)

        root.addWidget(table_card, 1)

    def _make_filter_pill(
        self, label: str, mode: str | None, checked: bool = False
    ) -> QPushButton:
        btn = QPushButton(label)
        btn.setObjectName("filterPill")
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _c=False, m=mode: self._set_mode_filter(m))
        self.filter_group.addButton(btn)
        return btn

    def _set_mode_filter(self, mode: str | None) -> None:
        self._mode_filter = mode
        self.refresh()

    def _clear_rows(self) -> None:
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def refresh(self) -> None:
        query = self.search_input.text()
        records = self._store.list_all(query=query, mode=self._mode_filter)
        self._clear_rows()

        if not records:
            msg = QLabel(
                "No matching downloads found."
                if (query.strip() or self._mode_filter)
                else "Your download history will appear here once downloads finish."
            )
            msg.setObjectName("rowSubtitle")
            msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            msg.setContentsMargins(20, 48, 20, 48)
            self.rows_layout.addWidget(msg)
            self.rows_layout.addStretch(1)
            return

        for idx, rec in enumerate(records):
            if idx > 0:
                div = QFrame()
                div.setObjectName("divider")
                self.rows_layout.addWidget(div)
            self.rows_layout.addWidget(self._build_row(rec))

        self.rows_layout.addStretch(1)

    def _make_icon_btn(self, icon_name: str, tooltip: str, callback: object) -> QPushButton:
        btn = QPushButton()
        btn.setObjectName("iconButton")
        btn.setIcon(make_icon(icon_name, "#9aa3b8", 16))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(callback)  # type: ignore[arg-type]
        return btn

    def _build_row(self, rec: HistoryRecord) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(14)

        file_exists = bool(rec.output_path) and Path(rec.output_path).expanduser().exists()

        thumb = ThumbnailWidget(
            seed=rec.url or rec.title,
            width=64,
            height=38,
            duration_text="",
            radius=6,
            dimmed=not file_exists,
            thumbnail_url=rec.thumbnail_url or None,
            parent=row,
        )
        thumb_wrap = QWidget()
        thumb_wrap.setFixedWidth(68)
        tw_layout = QHBoxLayout(thumb_wrap)
        tw_layout.setContentsMargins(0, 0, 0, 0)
        tw_layout.addWidget(thumb)
        layout.addWidget(thumb_wrap)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        title_lbl = QLabel(rec.title)
        title_lbl.setObjectName("rowTitle" if file_exists else "rowTitleMuted")
        title_lbl.setMinimumWidth(0)
        title_lbl.setToolTip(rec.output_path or rec.url)
        title_col.addWidget(title_lbl)

        if file_exists:
            sub_lbl = QLabel(rec.uploader or rec.mode.capitalize())
            sub_lbl.setObjectName("rowSubtitle")
        else:
            sub_lbl = QLabel("File moved or deleted")
            sub_lbl.setObjectName("rowSubtitleError")
        sub_lbl.setMinimumWidth(0)
        title_col.addWidget(sub_lbl)
        layout.addLayout(title_col, 1)

        fmt_lbl = QLabel(_format_display_label(rec.format_label))
        fmt_lbl.setObjectName("monoText")
        fmt_lbl.setFixedWidth(130)
        layout.addWidget(fmt_lbl)

        size_lbl = QLabel(format_bytes(rec.file_size))
        size_lbl.setObjectName("monoText")
        size_lbl.setFixedWidth(84)
        layout.addWidget(size_lbl)

        date_lbl = QLabel(format_relative_date(rec.completed_at))
        date_lbl.setObjectName("rowSubtitle")
        date_lbl.setFixedWidth(82)
        layout.addWidget(date_lbl)

        actions = QWidget()
        actions.setFixedWidth(152)
        act_layout = QHBoxLayout(actions)
        act_layout.setContentsMargins(0, 0, 0, 0)
        act_layout.setSpacing(4)
        act_layout.addStretch(1)

        out_path = rec.output_path
        url = rec.url
        rid = rec.id
        if file_exists:
            act_layout.addWidget(
                self._make_icon_btn(
                    "open_ext",
                    "Open file",
                    lambda: open_path_in_file_manager(out_path, reveal=False),
                )
            )
            act_layout.addWidget(
                self._make_icon_btn(
                    "folder",
                    "Reveal in folder",
                    lambda: open_path_in_file_manager(out_path, reveal=True),
                )
            )
            act_layout.addWidget(
                self._make_icon_btn(
                    "retry",
                    "Re-download",
                    lambda: self.redownload_requested.emit(url),
                )
            )
        else:
            redl_btn = QPushButton("Download again")
            redl_btn.setObjectName("outlineAccentButton")
            redl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            redl_btn.setToolTip("Re-download this file")
            redl_btn.clicked.connect(lambda: self.redownload_requested.emit(url))
            act_layout.addWidget(redl_btn)

        act_layout.addWidget(
            self._make_icon_btn(
                "trash",
                "Remove from history",
                lambda: self._on_delete(rid),
            )
        )
        layout.addWidget(actions)
        return row

    def _on_delete(self, record_id: int | None) -> None:
        if record_id is None:
            return
        self._store.delete(record_id)
        self.refresh()
