"""Application entry point."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from yt_downloader import APP_NAME, __version__
from yt_downloader.ui.main_window import MainWindow
from yt_downloader.ui.theme import STYLESHEET
from yt_downloader.ui.widgets.primitives import make_app_icon


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("YTDownloader")
    app.setWindowIcon(make_app_icon())
    app.setStyleSheet(STYLESHEET)

    window = MainWindow()
    window.show()
    return app.exec()
