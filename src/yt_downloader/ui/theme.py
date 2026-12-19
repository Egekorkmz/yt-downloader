"""Modern dark periwinkle Qt stylesheet for YT Downloader."""

STYLESHEET = """
QWidget {
    background-color: transparent;
    color: #e6e9f2;
    font-family: ".AppleSystemUIFont", "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QMainWindow, QWidget#appCanvas, QStackedWidget, QDialog, QMessageBox {
    background-color: #0d0f13;
}

QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: transparent;
    border: none;
}

/* Sidebar */
QFrame#sidebar {
    background-color: #101218;
    border-right: 1px solid #1e222b;
}

QLabel#brandTitle {
    font-size: 15px;
    font-weight: 700;
    color: #f4f6fb;
    background: transparent;
}

QPushButton#navButton {
    background-color: transparent;
    color: #9aa3b8;
    border: none;
    border-radius: 10px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#navButton:hover {
    background-color: #181c25;
    color: #e6e9f2;
}

QPushButton#navButton:checked {
    background-color: #1c202a;
    color: #f4f6fb;
    font-weight: 600;
}

QFrame#navRow {
    background-color: transparent;
    border-radius: 10px;
}

QFrame#navRow:hover {
    background-color: #181c25;
}

QFrame#navRow[active="true"] {
    background-color: #1c202a;
}

QPushButton#navRowButton {
    background-color: transparent;
    color: #9aa3b8;
    border: none;
    padding: 10px 8px 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#navRowButton[active="true"] {
    color: #f4f6fb;
    font-weight: 600;
}

QLabel#navBadge {
    background-color: #8ea4ff;
    color: #0d1018;
    font-size: 11px;
    font-weight: 700;
    border-radius: 10px;
    padding: 1px 6px;
    min-width: 18px;
}

/* Sidebar live speed card */
QFrame#speedCard {
    background-color: #15181f;
    border: 1px solid #222631;
    border-radius: 14px;
}

QFrame#speedCard QLabel {
    background: transparent;
}

QLabel#speedValue {
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 20px;
    font-weight: 700;
    color: #f4f6fb;
}

QLabel#speedUnit {
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 12px;
    color: #8a92a6;
}

QLabel#speedCaption {
    font-size: 11px;
    color: #8a92a6;
}

/* Typography */
QLabel#sectionTitle {
    font-size: 26px;
    font-weight: 700;
    color: #f4f6fb;
    background: transparent;
}

QLabel#sectionHint {
    font-size: 13px;
    color: #8a92a6;
    background: transparent;
}

QLabel#cardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #f4f6fb;
    background: transparent;
}

QLabel#rowTitle {
    font-size: 13px;
    font-weight: 600;
    color: #f4f6fb;
    background: transparent;
}

QLabel#rowSubtitle {
    font-size: 12px;
    color: #8a92a6;
    background: transparent;
}

QLabel#rowTitleMuted {
    font-size: 13px;
    font-weight: 600;
    color: #8a92a6;
    background: transparent;
}

QLabel#rowSubtitleError {
    font-size: 12px;
    color: #e06c75;
    background: transparent;
}

QLabel#capsLabel {
    font-size: 11px;
    font-weight: 600;
    color: #8a92a6;
    background: transparent;
    letter-spacing: 0.6px;
}

QLabel#monoText {
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 12px;
    color: #b4bcd0;
    background: transparent;
}

QLabel#monoMuted {
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 11px;
    color: #8a92a6;
    background: transparent;
}

QLabel#statusOk {
    color: #5ee39a;
    background: transparent;
    font-size: 12px;
}

QLabel#statusWarn {
    color: #ffb85c;
    background: transparent;
    font-size: 12px;
}

QLabel#statusError {
    color: #f87171;
    background: transparent;
    font-size: 12px;
}

/* Cards & recessed boxes */
QFrame#card {
    background-color: #15181f;
    border: 1px solid #222631;
    border-radius: 14px;
}

QFrame#card QLabel {
    background: transparent;
}

QFrame#queueCard {
    background-color: #15181f;
    border: 1px solid #222631;
    border-radius: 14px;
}

QFrame#queueCard QLabel {
    background: transparent;
}

QFrame#recessedBox {
    background-color: #101218;
    border: 1px solid #262b36;
    border-radius: 10px;
}

QFrame#recessedBox QLabel {
    background: transparent;
}

QFrame#divider {
    background-color: #20242f;
    border: none;
    max-height: 1px;
    min-height: 1px;
}

QFrame#segmentedContainer {
    background-color: #101218;
    border: 1px solid #262b36;
    border-radius: 10px;
}

/* Buttons */
QPushButton {
    background-color: #1b1f29;
    color: #e6e9f2;
    border: 1px solid #2a303d;
    border-radius: 9px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #242937;
    border-color: #363e50;
}

QPushButton:pressed {
    background-color: #171a23;
}

QPushButton:disabled {
    background-color: #14171e;
    color: #4f576a;
    border-color: #1f232d;
}

QPushButton#primaryButton {
    background-color: #8ea4ff;
    color: #0d1018;
    border: none;
    border-radius: 10px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 700;
}

QPushButton#primaryButton:hover {
    background-color: #a0b3ff;
}

QPushButton#primaryButton:pressed {
    background-color: #7992f5;
}

QPushButton#primaryButton:disabled {
    background-color: #2e354d;
    color: #6d7690;
}

QPushButton#pillButton {
    background-color: #101218;
    color: #c5cde0;
    border: 1px solid #262b36;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#pillButton:hover {
    background-color: #1a1f2a;
    border-color: #363e50;
}

QPushButton#pillButton:checked {
    background-color: #8ea4ff;
    color: #0d1018;
    border-color: #8ea4ff;
}

QPushButton#pillButton:disabled {
    background-color: #101218;
    color: #444b5c;
    border-color: #1e222b;
}

QPushButton#segmentButton {
    background-color: transparent;
    color: #9aa3b8;
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#segmentButton:hover {
    color: #f4f6fb;
}

QPushButton#segmentButton:checked {
    background-color: #8ea4ff;
    color: #0d1018;
}

QPushButton#compactButton {
    background-color: #1b1f29;
    color: #e6e9f2;
    border: 1px solid #2b3140;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton#compactButton:hover {
    background-color: #262c3b;
}

QPushButton#iconButton {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    padding: 5px;
    min-width: 28px;
    min-height: 28px;
}

QPushButton#iconButton:hover {
    background-color: #222734;
}

QPushButton#iconButton:pressed {
    background-color: #2c3344;
}

QPushButton#filterPill {
    background-color: #15181f;
    color: #9aa3b8;
    border: 1px solid #262b36;
    border-radius: 8px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#filterPill:hover {
    background-color: #1d222d;
    color: #e6e9f2;
}

QPushButton#filterPill:checked {
    background-color: #8ea4ff;
    color: #0d1018;
    border-color: #8ea4ff;
}

QPushButton#outlineAccentButton {
    background-color: transparent;
    color: #8ea4ff;
    border: 1px solid #8ea4ff;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#outlineAccentButton:hover {
    background-color: rgba(142, 164, 255, 0.14);
}

/* Inputs */
QLineEdit, QPlainTextEdit {
    background-color: #101218;
    color: #f4f6fb;
    border: 1px solid #262b36;
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: #8ea4ff;
    selection-color: #0d1018;
}

QLineEdit:focus, QPlainTextEdit:focus {
    border-color: #8ea4ff;
}

QPlainTextEdit#urlInput {
    background-color: transparent;
    border: none;
    padding: 3px 4px;
    font-family: "SF Mono", "Menlo", "Consolas", monospace;
    font-size: 13px;
    color: #f4f6fb;
}

QLineEdit#searchInput {
    background-color: transparent;
    border: none;
    padding: 4px 2px;
    font-size: 13px;
    color: #f4f6fb;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #c5cde0;
    background: transparent;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #384052;
    background-color: #101218;
}

QCheckBox::indicator:hover {
    border-color: #8ea4ff;
}

QCheckBox::indicator:checked {
    background-color: #8ea4ff;
    border-color: #8ea4ff;
}

/* Progress bars */
QProgressBar#thinProgress {
    background-color: #202531;
    border: none;
    border-radius: 2px;
    max-height: 4px;
    min-height: 4px;
}

QProgressBar#thinProgress::chunk {
    background-color: #8ea4ff;
    border-radius: 2px;
}

QProgressBar#queueProgress {
    background-color: #232836;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}

QProgressBar#queueProgress::chunk {
    background-color: #8ea4ff;
    border-radius: 3px;
}

QProgressBar#queueProgressPaused {
    background-color: #232836;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}

QProgressBar#queueProgressPaused::chunk {
    background-color: #566078;
    border-radius: 3px;
}

QProgressBar#queueProgressFailed {
    background-color: #2b1d21;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}

QProgressBar#queueProgressFailed::chunk {
    background-color: #f87171;
    border-radius: 3px;
}

QProgressBar#queueProgressDone {
    background-color: #182b24;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}

QProgressBar#queueProgressDone::chunk {
    background-color: #5ee39a;
    border-radius: 3px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px 0;
}

QScrollBar::handle:vertical {
    background: #282e3d;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #3a4256;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

/* Tooltips */
QToolTip {
    background-color: #1c202b;
    color: #f4f6fb;
    border: 1px solid #30374a;
    border-radius: 6px;
    padding: 4px 8px;
}
"""
