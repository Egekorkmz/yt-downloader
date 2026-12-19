"""Settings panel with 2-column card layout and instant auto-save."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yt_downloader.core.models import (
    AUDIO_BITRATES,
    AUDIO_FORMATS,
    VIDEO_CONTAINERS,
    AppSettings,
    DownloadMode,
)
from yt_downloader.ui.widgets.formatters import shorten_path
from yt_downloader.ui.widgets.primitives import make_pixmap

_VIDEO_QUALITY_PILLS: list[tuple[str, int | None]] = [
    ("360p", 360),
    ("480p", 480),
    ("720p", 720),
    ("1080p", 1080),
    ("1440p", 1440),
    ("4K", 2160),
]


class SettingsPanel(QWidget):
    """Application preferences panel with auto-saving pills and toggles."""

    settings_saved = Signal(object)  # AppSettings

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._loading = False

        self._conc_buttons: dict[int, QPushButton] = {}
        self._vc_buttons: dict[str, QPushButton] = {}
        self._vq_buttons: dict[int | None, QPushButton] = {}
        self._af_buttons: dict[str, QPushButton] = {}
        self._ab_buttons: dict[str, QPushButton] = {}

        self._build_ui()
        self.load_settings(settings)

    def _build_card(self, title: str, subtitle: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        t_lbl = QLabel(title)
        t_lbl.setObjectName("cardTitle")
        s_lbl = QLabel(subtitle)
        s_lbl.setObjectName("rowSubtitle")
        text_col.addWidget(t_lbl)
        text_col.addWidget(s_lbl)
        layout.addLayout(text_col)
        return card, layout

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 26, 32, 24)
        root.setSpacing(18)

        header_col = QVBoxLayout()
        header_col.setSpacing(4)
        title = QLabel("Settings")
        title.setObjectName("sectionTitle")
        hint = QLabel("Set your defaults once so you do not have to choose every time.")
        hint.setObjectName("sectionHint")
        header_col.addWidget(title)
        header_col.addWidget(hint)
        root.addLayout(header_col)

        # 2-column grid
        cols = QHBoxLayout()
        cols.setSpacing(18)

        # Left column
        left_col = QVBoxLayout()
        left_col.setSpacing(16)

        # Save location card
        loc_card, loc_layout = self._build_card(
            "Save location", "Where finished downloads are stored."
        )
        loc_box = QFrame()
        loc_box.setObjectName("recessedBox")
        loc_box_layout = QHBoxLayout(loc_box)
        loc_box_layout.setContentsMargins(12, 8, 8, 8)
        loc_box_layout.setSpacing(8)
        folder_icon = QLabel()
        folder_icon.setPixmap(make_pixmap("folder", "#8a92a6", 15))
        loc_box_layout.addWidget(folder_icon)
        self.dir_label = QLabel()
        self.dir_label.setObjectName("monoText")
        loc_box_layout.addWidget(self.dir_label, 1)
        change_dir_btn = QPushButton("Change")
        change_dir_btn.setObjectName("compactButton")
        change_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        change_dir_btn.clicked.connect(self._browse_dir)
        loc_box_layout.addWidget(change_dir_btn)
        loc_layout.addWidget(loc_box)
        left_col.addWidget(loc_card)

        # Simultaneous downloads card
        conc_card, conc_layout = self._build_card(
            "Simultaneous downloads",
            "No limit selected — all queued downloads run at once.",
        )
        self.conc_subtitle = conc_card.findChildren(QLabel)[1]
        conc_bar = QFrame()
        conc_bar.setObjectName("segmentedContainer")
        conc_bar_layout = QHBoxLayout(conc_bar)
        conc_bar_layout.setContentsMargins(3, 3, 3, 3)
        conc_bar_layout.setSpacing(3)
        for n in range(1, 6):
            btn = QPushButton(str(n))
            btn.setObjectName("segmentButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, val=n: self._on_concurrent_selected(val))
            conc_bar_layout.addWidget(btn, 1)
            self._conc_buttons[n] = btn
        conc_layout.addWidget(conc_bar)
        left_col.addWidget(conc_card)

        # Start with card
        mode_card, mode_layout = self._build_card(
            "Start with", "The type selected when you open the app."
        )
        mode_bar = QFrame()
        mode_bar.setObjectName("segmentedContainer")
        mode_bar_layout = QHBoxLayout(mode_bar)
        mode_bar_layout.setContentsMargins(3, 3, 3, 3)
        mode_bar_layout.setSpacing(3)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)

        self.start_video_btn = QPushButton("Video")
        self.start_video_btn.setObjectName("segmentButton")
        self.start_video_btn.setCheckable(True)
        self.start_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_video_btn.clicked.connect(
            lambda: self._on_mode_selected(DownloadMode.VIDEO.value)
        )

        self.start_audio_btn = QPushButton("Audio only")
        self.start_audio_btn.setObjectName("segmentButton")
        self.start_audio_btn.setCheckable(True)
        self.start_audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_audio_btn.clicked.connect(
            lambda: self._on_mode_selected(DownloadMode.AUDIO.value)
        )

        self.mode_group.addButton(self.start_video_btn)
        self.mode_group.addButton(self.start_audio_btn)
        mode_bar_layout.addWidget(self.start_video_btn, 1)
        mode_bar_layout.addWidget(self.start_audio_btn, 1)
        mode_layout.addWidget(mode_bar)
        left_col.addWidget(mode_card)

        left_col.addStretch(1)
        cols.addLayout(left_col, 1)

        # Right column
        right_col = QVBoxLayout()
        right_col.setSpacing(16)

        # Default video card
        vid_card, vid_layout = self._build_card(
            "Default video", "Used every time you pick video."
        )
        vc_lbl = QLabel("FORMAT")
        vc_lbl.setObjectName("capsLabel")
        vid_layout.addWidget(vc_lbl)
        vc_row = QHBoxLayout()
        vc_row.setSpacing(8)
        self.vc_group = QButtonGroup(self)
        self.vc_group.setExclusive(True)
        for c in VIDEO_CONTAINERS:
            btn = QPushButton(c.upper())
            btn.setObjectName("pillButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, val=c: self._on_video_container_selected(val))
            self.vc_group.addButton(btn)
            vc_row.addWidget(btn)
            self._vc_buttons[c] = btn
        vc_row.addStretch(1)
        vid_layout.addLayout(vc_row)

        vq_lbl = QLabel("QUALITY")
        vq_lbl.setObjectName("capsLabel")
        vid_layout.addWidget(vq_lbl)
        vq_row = QHBoxLayout()
        vq_row.setSpacing(8)
        self.vq_group = QButtonGroup(self)
        self.vq_group.setExclusive(True)
        for label, height in _VIDEO_QUALITY_PILLS:
            btn = QPushButton(label)
            btn.setObjectName("pillButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, val=height: self._on_video_quality_selected(val))
            self.vq_group.addButton(btn)
            vq_row.addWidget(btn)
            self._vq_buttons[height] = btn
        vq_row.addStretch(1)
        vid_layout.addLayout(vq_row)

        self.limit_to_source_cb = QCheckBox("Limit quality choices to source resolution")
        self.limit_to_source_cb.setCursor(Qt.CursorShape.PointingHandCursor)
        self.limit_to_source_cb.toggled.connect(self._on_limit_to_source_toggled)
        vid_layout.addWidget(self.limit_to_source_cb)

        right_col.addWidget(vid_card)

        # Default audio card
        aud_card, aud_layout = self._build_card(
            "Default audio", "Used every time you pick audio only."
        )
        af_lbl = QLabel("FORMAT")
        af_lbl.setObjectName("capsLabel")
        aud_layout.addWidget(af_lbl)
        af_row = QHBoxLayout()
        af_row.setSpacing(8)
        self.af_group = QButtonGroup(self)
        self.af_group.setExclusive(True)
        for fmt in AUDIO_FORMATS:
            btn = QPushButton(fmt.upper())
            btn.setObjectName("pillButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, val=fmt: self._on_audio_format_selected(val))
            self.af_group.addButton(btn)
            af_row.addWidget(btn)
            self._af_buttons[fmt] = btn
        af_row.addStretch(1)
        aud_layout.addLayout(af_row)

        ab_lbl = QLabel("QUALITY (KBPS)")
        ab_lbl.setObjectName("capsLabel")
        aud_layout.addWidget(ab_lbl)
        ab_row = QHBoxLayout()
        ab_row.setSpacing(8)
        self.ab_group = QButtonGroup(self)
        self.ab_group.setExclusive(True)
        for bitrate in AUDIO_BITRATES:
            btn = QPushButton(bitrate)
            btn.setObjectName("pillButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, val=bitrate: self._on_audio_bitrate_selected(val))
            self.ab_group.addButton(btn)
            ab_row.addWidget(btn)
            self._ab_buttons[bitrate] = btn
        ab_row.addStretch(1)
        aud_layout.addLayout(ab_row)
        right_col.addWidget(aud_card)

        right_col.addStretch(1)
        cols.addLayout(right_col, 1)

        root.addLayout(cols)
        root.addStretch(1)

    def load_settings(self, settings: AppSettings) -> None:
        self._loading = True
        self._settings = AppSettings(
            download_dir=settings.download_dir,
            max_concurrent=settings.max_concurrent,
            default_mode=settings.default_mode,
            default_video_container=settings.default_video_container,
            default_video_quality=settings.default_video_quality,
            default_audio_format=settings.default_audio_format,
            default_audio_bitrate=settings.default_audio_bitrate,
            ffmpeg_path=settings.ffmpeg_path,
            limit_quality_to_source=settings.limit_quality_to_source,
        )

        self.dir_label.setText(shorten_path(settings.download_dir))
        self.dir_label.setToolTip(settings.download_dir)

        for n, btn in self._conc_buttons.items():
            btn.setChecked(settings.max_concurrent == n)
        self._update_concurrent_subtitle()

        if settings.default_mode == DownloadMode.AUDIO.value:
            self.start_audio_btn.setChecked(True)
        else:
            self.start_video_btn.setChecked(True)

        vc_btn = self._vc_buttons.get(settings.default_video_container)
        if vc_btn:
            vc_btn.setChecked(True)

        target_q = settings.default_video_quality if settings.default_video_quality is not None else 1080
        vq_btn = self._vq_buttons.get(target_q) or self._vq_buttons.get(1080)
        if vq_btn:
            vq_btn.setChecked(True)

        af_btn = self._af_buttons.get(settings.default_audio_format)
        if af_btn:
            af_btn.setChecked(True)

        ab_btn = self._ab_buttons.get(settings.default_audio_bitrate)
        if ab_btn:
            ab_btn.setChecked(True)

        self.limit_to_source_cb.setChecked(settings.limit_quality_to_source)

        self._loading = False

    def _emit_saved(self) -> None:
        if self._loading:
            return
        self.settings_saved.emit(self._settings)

    def _browse_dir(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Select Default Download Folder", self._settings.download_dir
        )
        if selected:
            self._settings.download_dir = selected
            self.dir_label.setText(shorten_path(selected))
            self.dir_label.setToolTip(selected)
            self._emit_saved()

    def _update_concurrent_subtitle(self) -> None:
        limit = self._settings.max_concurrent
        if limit is None:
            self.conc_subtitle.setText("No limit selected — all queued downloads run at once.")
        else:
            self.conc_subtitle.setText(
                f"Up to {limit} at once — click {limit} again to remove the limit."
            )

    def _on_concurrent_selected(self, value: int) -> None:
        if self._settings.max_concurrent == value:
            self._settings.max_concurrent = None
        else:
            self._settings.max_concurrent = value
        for n, btn in self._conc_buttons.items():
            btn.setChecked(self._settings.max_concurrent == n)
        self._update_concurrent_subtitle()
        self._emit_saved()

    def _on_mode_selected(self, mode: str) -> None:
        self._settings.default_mode = mode
        self._emit_saved()

    def _on_video_container_selected(self, container: str) -> None:
        self._settings.default_video_container = container
        self._emit_saved()

    def _on_video_quality_selected(self, height: int | None) -> None:
        self._settings.default_video_quality = height
        self._emit_saved()

    def _on_audio_format_selected(self, fmt: str) -> None:
        self._settings.default_audio_format = fmt
        self._emit_saved()

    def _on_audio_bitrate_selected(self, bitrate: str) -> None:
        self._settings.default_audio_bitrate = bitrate
        self._emit_saved()

    def _on_limit_to_source_toggled(self, checked: bool) -> None:
        self._settings.limit_quality_to_source = checked
        self._emit_saved()
