"""Download panel for entering URLs, previewing entries, and choosing formats."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from yt_downloader.core.fetcher import FetchResult, MetadataFetcher, parse_urls
from yt_downloader.core.models import (
    AUDIO_BITRATES,
    AUDIO_FORMATS,
    VIDEO_CONTAINERS,
    AppSettings,
    DownloadMode,
    DownloadTask,
    FormatSpec,
    MediaEntry,
)
from yt_downloader.ui.widgets.formatters import format_duration, shorten_path
from yt_downloader.ui.widgets.primitives import (
    ThumbnailWidget,
    make_icon,
    make_pixmap,
)

_VIDEO_QUALITY_PILLS: list[tuple[str, int | None]] = [
    ("360p", 360),
    ("480p", 480),
    ("720p", 720),
    ("1080p", 1080),
    ("1440p", 1440),
    ("4K", 2160),
]


class _EntryRowWidget(QWidget):
    """Single video row in the fetched playlist/batch preview list."""

    toggled = Signal(bool)

    def __init__(self, entry: MediaEntry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        self.checkbox = QCheckBox()
        self.checkbox.setChecked(True)
        self.checkbox.toggled.connect(self.toggled.emit)
        layout.addWidget(self.checkbox)

        thumb = ThumbnailWidget(
            seed=entry.url or entry.title,
            width=96,
            height=54,
            duration_text=format_duration(entry.duration),
            radius=8,
            thumbnail_url=entry.thumbnail_url,
            parent=self,
        )
        layout.addWidget(thumb)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(4)
        title_lbl = QLabel(entry.title)
        title_lbl.setObjectName("rowTitle")
        title_lbl.setWordWrap(False)
        title_lbl.setToolTip(entry.title)
        text_col.addWidget(title_lbl)

        sub = entry.uploader or entry.url
        sub_lbl = QLabel(sub)
        sub_lbl.setObjectName("rowSubtitle")
        sub_lbl.setToolTip(sub)
        text_col.addWidget(sub_lbl)
        text_col.addStretch(1)

        layout.addLayout(text_col, 1)


class DownloadPanel(QWidget):
    """Main download submission panel matching the redesigned layout."""

    tasks_submitted = Signal(list)  # list[DownloadTask]

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._output_dir = settings.download_dir
        self._fetcher = MetadataFetcher(self)
        self._fetcher.finished.connect(self._on_fetch_finished)
        self._fetcher.failed.connect(self._on_fetch_failed)

        self._fetched_entries: list[MediaEntry] = []
        self._entry_rows: list[_EntryRowWidget] = []
        self._source_max_height: int | None = None
        self._format_buttons: dict[str, QPushButton] = {}
        self._quality_buttons: dict[str | int | None, QPushButton] = {}
        self._selected_video_container = settings.default_video_container
        self._selected_video_quality: int | None = settings.default_video_quality
        self._selected_audio_format = settings.default_audio_format
        self._selected_audio_bitrate = settings.default_audio_bitrate

        self._build_ui()
        self.apply_settings(settings)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 24)
        root.setSpacing(18)

        # Header
        header_col = QVBoxLayout()
        header_col.setSpacing(4)
        title = QLabel("New download")
        title.setObjectName("sectionTitle")
        hint = QLabel("Paste a video, a playlist or a list of links.")
        hint.setObjectName("sectionHint")
        header_col.addWidget(title)
        header_col.addWidget(hint)
        root.addLayout(header_col)

        # Top URL bar + Fetch button
        url_row = QHBoxLayout()
        url_row.setSpacing(12)

        url_box = QFrame()
        url_box.setObjectName("recessedBox")
        url_box.setFixedHeight(44)
        url_box_layout = QHBoxLayout(url_box)
        url_box_layout.setContentsMargins(14, 0, 12, 0)
        url_box_layout.setSpacing(10)

        link_icon = QLabel()
        link_icon.setPixmap(make_pixmap("link", "#8a92a6", 17))
        link_icon.setFixedSize(20, 20)
        link_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        url_box_layout.addWidget(link_icon, 0, Qt.AlignmentFlag.AlignVCenter)

        self.url_input = QPlainTextEdit()
        self.url_input.setObjectName("urlInput")
        self.url_input.setPlaceholderText("https://www.youtube.com/playlist?list=...")
        self.url_input.setFixedHeight(28)
        self.url_input.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.url_input.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.url_input.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.url_input.installEventFilter(self)
        self.url_input.textChanged.connect(self._update_cta_label)
        url_box_layout.addWidget(self.url_input, 1, Qt.AlignmentFlag.AlignVCenter)

        url_row.addWidget(url_box, 1)

        self.fetch_btn = QPushButton("Fetch")
        self.fetch_btn.setObjectName("primaryButton")
        self.fetch_btn.setFixedWidth(112)
        self.fetch_btn.setFixedHeight(44)
        self.fetch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fetch_btn.clicked.connect(self._on_fetch_clicked)
        url_row.addWidget(self.fetch_btn)
        root.addLayout(url_row)

        self.status_label = QLabel("")
        self.status_label.setObjectName("sectionHint")
        self.status_label.setVisible(False)
        root.addWidget(self.status_label)

        # Two-column body
        body = QHBoxLayout()
        body.setSpacing(18)

        # Left: Playlist / batch selection card
        left_card = QFrame()
        left_card.setObjectName("card")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        list_header = QHBoxLayout()
        list_header.setContentsMargins(18, 14, 18, 12)
        list_header.setSpacing(10)

        title_stack = QVBoxLayout()
        title_stack.setSpacing(2)
        self.preview_title = QLabel("Ready to fetch")
        self.preview_title.setObjectName("cardTitle")
        self.preview_subtitle = QLabel("Enter a URL above and click Fetch to preview videos.")
        self.preview_subtitle.setObjectName("rowSubtitle")
        title_stack.addWidget(self.preview_title)
        title_stack.addWidget(self.preview_subtitle)
        list_header.addLayout(title_stack, 1)

        self.master_checkbox = QCheckBox("0 of 0 selected")
        self.master_checkbox.setVisible(False)
        self.master_checkbox.clicked.connect(self._on_master_checkbox_clicked)
        list_header.addWidget(self.master_checkbox)

        left_layout.addLayout(list_header)

        header_div = QFrame()
        header_div.setObjectName("divider")
        left_layout.addWidget(header_div)

        self.entries_scroll = QScrollArea()
        self.entries_scroll.setWidgetResizable(True)
        self.entries_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.entries_container = QWidget()
        self.entries_vbox = QVBoxLayout(self.entries_container)
        self.entries_vbox.setContentsMargins(0, 0, 0, 0)
        self.entries_vbox.setSpacing(0)
        self.entries_scroll.setWidget(self.entries_container)
        left_layout.addWidget(self.entries_scroll, 1)

        self._show_empty_state()
        body.addWidget(left_card, 1)

        # Right: Format & quality options card
        opts_card = QFrame()
        opts_card.setObjectName("card")
        opts_card.setFixedWidth(310)
        opts_layout = QVBoxLayout(opts_card)
        opts_layout.setContentsMargins(18, 18, 18, 18)
        opts_layout.setSpacing(16)

        # TYPE
        type_col = QVBoxLayout()
        type_col.setSpacing(8)
        type_lbl = QLabel("TYPE")
        type_lbl.setObjectName("capsLabel")
        type_col.addWidget(type_lbl)

        seg_frame = QFrame()
        seg_frame.setObjectName("segmentedContainer")
        seg_layout = QHBoxLayout(seg_frame)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(3)

        self.video_mode_btn = QPushButton("Video")
        self.video_mode_btn.setObjectName("segmentButton")
        self.video_mode_btn.setCheckable(True)
        self.video_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.audio_mode_btn = QPushButton("Audio only")
        self.audio_mode_btn.setObjectName("segmentButton")
        self.audio_mode_btn.setCheckable(True)
        self.audio_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.video_mode_btn)
        self.mode_group.addButton(self.audio_mode_btn)
        self.video_mode_btn.clicked.connect(self._on_mode_changed)
        self.audio_mode_btn.clicked.connect(self._on_mode_changed)

        seg_layout.addWidget(self.video_mode_btn, 1)
        seg_layout.addWidget(self.audio_mode_btn, 1)
        type_col.addWidget(seg_frame)
        opts_layout.addLayout(type_col)

        # FORMAT
        fmt_col = QVBoxLayout()
        fmt_col.setSpacing(8)
        fmt_lbl = QLabel("FORMAT")
        fmt_lbl.setObjectName("capsLabel")
        fmt_col.addWidget(fmt_lbl)
        self.format_grid = QGridLayout()
        self.format_grid.setSpacing(8)
        self.format_group = QButtonGroup(self)
        self.format_group.setExclusive(True)
        fmt_col.addLayout(self.format_grid)
        opts_layout.addLayout(fmt_col)

        # QUALITY
        qual_col = QVBoxLayout()
        qual_col.setSpacing(8)
        self.quality_lbl = QLabel("QUALITY")
        self.quality_lbl.setObjectName("capsLabel")
        qual_col.addWidget(self.quality_lbl)
        self.quality_grid = QGridLayout()
        self.quality_grid.setSpacing(8)
        self.quality_group = QButtonGroup(self)
        self.quality_group.setExclusive(True)
        qual_col.addLayout(self.quality_grid)
        opts_layout.addLayout(qual_col)

        # SAVE TO
        save_col = QVBoxLayout()
        save_col.setSpacing(8)
        save_lbl = QLabel("SAVE TO")
        save_lbl.setObjectName("capsLabel")
        save_col.addWidget(save_lbl)

        save_box = QFrame()
        save_box.setObjectName("recessedBox")
        save_layout = QHBoxLayout(save_box)
        save_layout.setContentsMargins(10, 7, 8, 7)
        save_layout.setSpacing(8)

        folder_icon = QLabel()
        folder_icon.setPixmap(make_pixmap("folder", "#8a92a6", 15))
        save_layout.addWidget(folder_icon)

        self.output_dir_label = QLabel()
        self.output_dir_label.setObjectName("monoText")
        save_layout.addWidget(self.output_dir_label, 1)

        change_btn = QPushButton("Change")
        change_btn.setObjectName("compactButton")
        change_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        change_btn.clicked.connect(self._on_browse_folder)
        save_layout.addWidget(change_btn)

        save_col.addWidget(save_box)
        opts_layout.addLayout(save_col)

        opts_layout.addStretch(1)

        # Primary CTA
        self.add_btn = QPushButton("Download")
        self.add_btn.setObjectName("primaryButton")
        self.add_btn.setIcon(make_icon("download", "#0d1018", 16))
        self.add_btn.setIconSize(QSize(16, 16))
        self.add_btn.setMinimumHeight(44)
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._on_add_to_queue)
        opts_layout.addWidget(self.add_btn)

        body.addWidget(opts_card)
        root.addLayout(body, 1)

    def _clear_layout(self, layout: QGridLayout | QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _show_empty_state(self) -> None:
        self._clear_layout(self.entries_vbox)
        placeholder = QLabel(
            "Paste a YouTube link, playlist URL, or multiple links above.\n"
            "Click Fetch to preview and choose items, or click Download directly."
        )
        placeholder.setObjectName("rowSubtitle")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setWordWrap(True)
        self.entries_vbox.addStretch(1)
        self.entries_vbox.addWidget(placeholder)
        self.entries_vbox.addStretch(1)

    def _set_status(self, message: str, level: str = "hint") -> None:
        if not message:
            self.status_label.setVisible(False)
            self.status_label.setText("")
            return
        name_map = {
            "ok": "statusOk",
            "warn": "statusWarn",
            "error": "statusError",
            "hint": "sectionHint",
        }
        self.status_label.setObjectName(name_map.get(level, "sectionHint"))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.setText(message)
        self.status_label.setVisible(True)

    def apply_settings(self, settings: AppSettings) -> None:
        self._settings = settings
        self._output_dir = settings.download_dir
        self._selected_video_container = settings.default_video_container
        self._selected_video_quality = settings.default_video_quality
        self._selected_audio_format = settings.default_audio_format
        self._selected_audio_bitrate = settings.default_audio_bitrate

        self._update_output_dir_label()
        if settings.default_mode == DownloadMode.AUDIO.value:
            self.audio_mode_btn.setChecked(True)
        else:
            self.video_mode_btn.setChecked(True)
        self._rebuild_option_pills()
        self._update_cta_label()

    def set_url_and_focus(self, url: str) -> None:
        self.url_input.setPlainText(url)
        self.url_input.setFocus()

    def _update_output_dir_label(self) -> None:
        self.output_dir_label.setText(shorten_path(self._output_dir))
        self.output_dir_label.setToolTip(self._output_dir)

    def _current_mode(self) -> DownloadMode:
        return DownloadMode.AUDIO if self.audio_mode_btn.isChecked() else DownloadMode.VIDEO

    def _on_mode_changed(self) -> None:
        self._rebuild_option_pills()
        self._update_cta_label()

    def _rebuild_option_pills(self) -> None:
        # Remove old buttons from groups & layouts
        for btn in list(self.format_group.buttons()):
            self.format_group.removeButton(btn)
        for btn in list(self.quality_group.buttons()):
            self.quality_group.removeButton(btn)
        self._clear_layout(self.format_grid)
        self._clear_layout(self.quality_grid)
        self._format_buttons.clear()
        self._quality_buttons.clear()

        if self._current_mode() == DownloadMode.VIDEO:
            self.quality_lbl.setText("QUALITY")
            for col, container in enumerate(VIDEO_CONTAINERS):
                btn = QPushButton(container.upper())
                btn.setObjectName("pillButton")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setChecked(container == self._selected_video_container)
                btn.clicked.connect(
                    lambda _checked=False, c=container: self._select_video_container(c)
                )
                self.format_group.addButton(btn)
                self.format_grid.addWidget(btn, 0, col)
                self._format_buttons[container] = btn

            target_q = self._selected_video_quality if self._selected_video_quality is not None else 1080
            matched = False
            for idx, (label, height) in enumerate(_VIDEO_QUALITY_PILLS):
                btn = QPushButton(label)
                btn.setObjectName("pillButton")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                if height == target_q:
                    btn.setChecked(True)
                    matched = True
                btn.clicked.connect(
                    lambda _checked=False, h=height: self._select_video_quality(h)
                )
                self.quality_group.addButton(btn)
                self.quality_grid.addWidget(btn, idx // 3, idx % 3)
                self._quality_buttons[height] = btn
            if not matched and self._quality_buttons:
                # Default highlight Best/1080p and keep state synced
                fallback_height = 1080 if 1080 in self._quality_buttons else next(iter(self._quality_buttons))
                self._selected_video_quality = fallback_height
                self._quality_buttons[fallback_height].setChecked(True)
            self._apply_quality_constraints()
        else:
            self.quality_lbl.setText("QUALITY (KBPS)")
            for idx, fmt in enumerate(AUDIO_FORMATS):
                btn = QPushButton(fmt.upper())
                btn.setObjectName("pillButton")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setChecked(fmt == self._selected_audio_format)
                btn.clicked.connect(
                    lambda _checked=False, f=fmt: self._select_audio_format(f)
                )
                self.format_group.addButton(btn)
                self.format_grid.addWidget(btn, idx // 3, idx % 3)
                self._format_buttons[fmt] = btn

            for idx, bitrate in enumerate(AUDIO_BITRATES):
                btn = QPushButton(bitrate)
                btn.setObjectName("pillButton")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setChecked(bitrate == self._selected_audio_bitrate)
                btn.clicked.connect(
                    lambda _checked=False, b=bitrate: self._select_audio_bitrate(b)
                )
                self.quality_group.addButton(btn)
                self.quality_grid.addWidget(btn, idx // 4, idx % 4)
                self._quality_buttons[bitrate] = btn
            self._update_audio_bitrate_enabled()

    def _select_video_container(self, container: str) -> None:
        self._selected_video_container = container

    def _select_video_quality(self, height: int | None) -> None:
        self._selected_video_quality = height

    def _apply_quality_constraints(self) -> None:
        if self._current_mode() != DownloadMode.VIDEO:
            return
        if self._settings.limit_quality_to_source and self._source_max_height is not None:
            cap = self._source_max_height
            self.quality_lbl.setText(f"QUALITY · MAX {cap}P")
            allowed = [h for _label, h in _VIDEO_QUALITY_PILLS if h is not None and h <= cap]
            if not allowed:
                allowed = [360]
            allowed_set = set(allowed)

            for h, btn in self._quality_buttons.items():
                btn.setEnabled(h in allowed_set)

            if self._selected_video_quality not in allowed_set:
                best = max(allowed)
                self._selected_video_quality = best
                best_btn = self._quality_buttons.get(best)
                if best_btn is not None:
                    best_btn.setChecked(True)
        else:
            self.quality_lbl.setText("QUALITY")
            for btn in self._quality_buttons.values():
                btn.setEnabled(True)

    def _select_audio_format(self, fmt: str) -> None:
        self._selected_audio_format = fmt
        self._update_audio_bitrate_enabled()

    def _select_audio_bitrate(self, bitrate: str) -> None:
        self._selected_audio_bitrate = bitrate

    def _update_audio_bitrate_enabled(self) -> None:
        lossless = self._selected_audio_format.lower() in {"flac", "wav"}
        for btn in self._quality_buttons.values():
            btn.setEnabled(not lossless)

    def _on_browse_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Select Output Folder",
            self._output_dir or self._settings.download_dir,
        )
        if selected:
            self._output_dir = selected
            self._update_output_dir_label()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.url_input and event.type() == QEvent.Type.KeyPress:
            key = getattr(event, "key", lambda: None)()
            mods = getattr(event, "modifiers", lambda: Qt.KeyboardModifier.NoModifier)()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (mods & Qt.KeyboardModifier.ShiftModifier):
                self._on_fetch_clicked()
                return True
        return super().eventFilter(watched, event)

    def _on_fetch_clicked(self) -> None:
        urls = parse_urls(self.url_input.toPlainText())
        if not urls:
            self._set_status("Enter at least one valid http(s) URL.", "error")
            return

        self.fetch_btn.setEnabled(False)
        self.fetch_btn.setText("Fetching...")
        self._set_status(f"Fetching info for {len(urls)} URL(s)...", "hint")
        self._fetcher.fetch(urls)

    def _on_fetch_finished(self, result: FetchResult) -> None:
        self.fetch_btn.setEnabled(True)
        self.fetch_btn.setText("Fetch")
        self._fetched_entries = list(result.entries)
        self._source_max_height = (
            max(result.available_heights) if result.available_heights else None
        )
        self._entry_rows.clear()
        self._clear_layout(self.entries_vbox)

        count = len(result.entries)
        if result.playlist_title:
            self.preview_title.setText(result.playlist_title)
            self.preview_subtitle.setText(f"Playlist · {count} video{'s' if count != 1 else ''}")
        elif count > 1:
            self.preview_title.setText("Batch links")
            self.preview_subtitle.setText(f"{count} videos")
        else:
            first = result.entries[0]
            self.preview_title.setText(first.title)
            self.preview_subtitle.setText(first.uploader or "Single video")

        for idx, entry in enumerate(result.entries):
            if idx > 0:
                div = QFrame()
                div.setObjectName("divider")
                self.entries_vbox.addWidget(div)
            row = _EntryRowWidget(entry, self.entries_container)
            row.toggled.connect(self._on_entry_toggled)
            self.entries_vbox.addWidget(row)
            self._entry_rows.append(row)

        self.entries_vbox.addStretch(1)
        self.master_checkbox.setVisible(count > 0)
        self._update_selection_count()
        self._apply_quality_constraints()
        self._set_status("", "hint")

    def _on_fetch_failed(self, error_message: str) -> None:
        self.fetch_btn.setEnabled(True)
        self.fetch_btn.setText("Fetch")
        short = error_message.splitlines()[0][:140]
        self._set_status(f"Fetch failed: {short}", "error")

    def _on_master_checkbox_clicked(self, checked: bool) -> None:
        for row in self._entry_rows:
            row.checkbox.blockSignals(True)
            row.checkbox.setChecked(checked)
            row.checkbox.blockSignals(False)
        self._update_selection_count()

    def _on_entry_toggled(self, _checked: bool) -> None:
        self._update_selection_count()

    def _update_selection_count(self) -> None:
        total = len(self._entry_rows)
        selected = sum(1 for r in self._entry_rows if r.checkbox.isChecked())
        self.master_checkbox.setText(f"{selected} of {total} selected")
        self.master_checkbox.blockSignals(True)
        self.master_checkbox.setChecked(total > 0 and selected == total)
        self.master_checkbox.blockSignals(False)
        self._update_cta_label()

    def _update_cta_label(self) -> None:
        if self._entry_rows:
            count = sum(1 for r in self._entry_rows if r.checkbox.isChecked())
        else:
            count = len(parse_urls(self.url_input.toPlainText()))

        if count <= 0:
            self.add_btn.setText("  Download")
            return
        if self._current_mode() == DownloadMode.AUDIO:
            noun = "audio file" if count == 1 else "audio files"
        else:
            noun = "video" if count == 1 else "videos"
        self.add_btn.setText(f"  Download {count} {noun}")

    def _build_format_spec(self) -> FormatSpec:
        if self._current_mode() == DownloadMode.AUDIO:
            return FormatSpec(
                mode=DownloadMode.AUDIO,
                audio_format=self._selected_audio_format,
                audio_bitrate=self._selected_audio_bitrate,
            )
        return FormatSpec(
            mode=DownloadMode.VIDEO,
            container=self._selected_video_container,
            max_height=self._selected_video_quality,
        )

    def _on_add_to_queue(self) -> None:
        out_dir = self._output_dir or self._settings.download_dir
        spec = self._build_format_spec()
        tasks: list[DownloadTask] = []

        if self._entry_rows:
            for row in self._entry_rows:
                if not row.checkbox.isChecked():
                    continue
                entry = row.entry
                tasks.append(
                    DownloadTask(
                        url=entry.url,
                        title=entry.title,
                        output_dir=out_dir,
                        format_spec=spec,
                        uploader=entry.uploader or "",
                        duration=entry.duration,
                        thumbnail_url=entry.thumbnail_url,
                    )
                )
        else:
            for url in parse_urls(self.url_input.toPlainText()):
                tasks.append(
                    DownloadTask(
                        url=url,
                        title=url,
                        output_dir=out_dir,
                        format_spec=spec,
                    )
                )

        if not tasks:
            self._set_status("No valid URLs or selected entries to queue.", "error")
            return

        self.tasks_submitted.emit(tasks)
        self.url_input.clear()
        self._fetched_entries.clear()
        self._entry_rows.clear()
        self._source_max_height = None
        self._apply_quality_constraints()
        self.master_checkbox.setVisible(False)
        self.preview_title.setText("Ready to fetch")
        self.preview_subtitle.setText("Enter a URL above and click Fetch to preview videos.")
        self._show_empty_state()
        self._update_cta_label()
        self._set_status("", "hint")
