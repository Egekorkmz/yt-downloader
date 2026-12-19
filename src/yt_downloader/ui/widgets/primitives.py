"""Custom vector icons, logo badge, async thumbnail loader, and preview widget."""

from __future__ import annotations

import hashlib
import ssl
import urllib.request

from PySide6.QtCore import QObject, QPointF, QRectF, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

_GRADIENT_PALETTES: list[tuple[str, str]] = [
    ("#d926aa", "#6c3df4"),  # magenta -> purple
    ("#fb923c", "#e11d74"),  # coral orange -> rose
    ("#34d399", "#059669"),  # emerald -> teal
    ("#38bdf8", "#3b82f6"),  # cyan -> blue
    ("#6366f1", "#475569"),  # indigo -> slate
    ("#f97316", "#ec4899"),  # warm orange -> pink
]


class _ThumbFetchSignals(QObject):
    fetched = Signal(str, bytes)
    failed = Signal(str)


class _ThumbFetchWorker(QRunnable):
    """Downloads raw image bytes on a background thread."""

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url
        self.signals = _ThumbFetchSignals()

    def run(self) -> None:
        try:
            req = urllib.request.Request(
                self.url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; YTDownloader/0.1)"},
            )
            ctx = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
                data = resp.read()
            if data:
                self.signals.fetched.emit(self.url, data)
            else:
                self.signals.failed.emit(self.url)
        except Exception:
            self.signals.failed.emit(self.url)


class _ThumbnailLoader(QObject):
    """Thread-safe in-memory thumbnail fetcher and cache."""

    loaded = Signal(str, QPixmap)

    def __init__(self) -> None:
        super().__init__()
        self._cache: dict[str, QPixmap] = {}
        self._in_flight: set[str] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(4)

    def request(self, url: str) -> QPixmap | None:
        if not url or not url.startswith(("http://", "https://")):
            return None
        cached = self._cache.get(url)
        if cached is not None:
            return cached
        if url in self._in_flight:
            return None
        self._in_flight.add(url)
        worker = _ThumbFetchWorker(url)
        worker.signals.fetched.connect(self._on_bytes_loaded)
        worker.signals.failed.connect(self._on_failed)
        self._pool.start(worker)
        return None

    def _on_bytes_loaded(self, url: str, data: bytes) -> None:
        self._in_flight.discard(url)
        pixmap = QPixmap()
        if pixmap.loadFromData(data) and not pixmap.isNull():
            self._cache[url] = pixmap
            self.loaded.emit(url, pixmap)

    def _on_failed(self, url: str) -> None:
        self._in_flight.discard(url)


_thumbnail_loader: _ThumbnailLoader | None = None


def get_thumbnail_loader() -> _ThumbnailLoader:
    global _thumbnail_loader
    if _thumbnail_loader is None:
        _thumbnail_loader = _ThumbnailLoader()
    return _thumbnail_loader


def _draw_icon_path(painter: QPainter, name: str, s: float) -> None:
    """Draw a normalized 24x24 stroke icon scaled to size ``s``."""
    k = s / 24.0

    def pt(x: float, y: float) -> QPointF:
        return QPointF(x * k, y * k)

    if name == "download":
        painter.drawLine(pt(12, 4), pt(12, 15))
        painter.drawLine(pt(7.5, 11), pt(12, 15.5))
        painter.drawLine(pt(16.5, 11), pt(12, 15.5))
        path = QPainterPath()
        path.moveTo(pt(5, 16))
        path.lineTo(pt(5, 19))
        path.lineTo(pt(19, 19))
        path.lineTo(pt(19, 16))
        painter.drawPath(path)
    elif name == "queue":
        painter.drawLine(pt(4, 7), pt(20, 7))
        painter.drawLine(pt(4, 12), pt(16, 12))
        painter.drawLine(pt(4, 17), pt(12, 17))
    elif name == "history":
        painter.drawEllipse(QRectF(4 * k, 4 * k, 16 * k, 16 * k))
        painter.drawLine(pt(12, 8), pt(12, 12.2))
        painter.drawLine(pt(12, 12.2), pt(15, 14.2))
    elif name == "settings":
        painter.drawLine(pt(4, 8), pt(10, 8))
        painter.drawLine(pt(14, 8), pt(20, 8))
        painter.drawEllipse(QRectF(10 * k, 6 * k, 4 * k, 4 * k))
        painter.drawLine(pt(4, 16), pt(8, 16))
        painter.drawLine(pt(12, 16), pt(20, 16))
        painter.drawEllipse(QRectF(8 * k, 14 * k, 4 * k, 4 * k))
    elif name == "link":
        painter.drawRoundedRect(QRectF(3.5 * k, 9 * k, 9.5 * k, 6 * k), 3 * k, 3 * k)
        painter.drawRoundedRect(QRectF(11 * k, 9 * k, 9.5 * k, 6 * k), 3 * k, 3 * k)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(pt(3.5, 8))
        path.lineTo(pt(3.5, 18.5))
        path.lineTo(pt(20.5, 18.5))
        path.lineTo(pt(20.5, 8))
        path.lineTo(pt(12, 8))
        path.lineTo(pt(10, 5.5))
        path.lineTo(pt(3.5, 5.5))
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "search":
        painter.drawEllipse(QRectF(4.5 * k, 4.5 * k, 11 * k, 11 * k))
        painter.drawLine(pt(14.2, 14.2), pt(19.5, 19.5))
    elif name == "pause":
        painter.drawLine(pt(9, 6.5), pt(9, 17.5))
        painter.drawLine(pt(15, 6.5), pt(15, 17.5))
    elif name == "play":
        path = QPainterPath()
        path.moveTo(pt(8, 6))
        path.lineTo(pt(18, 12))
        path.lineTo(pt(8, 18))
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "close":
        painter.drawLine(pt(7, 7), pt(17, 17))
        painter.drawLine(pt(17, 7), pt(7, 17))
    elif name == "retry":
        painter.drawArc(QRectF(5 * k, 5 * k, 14 * k, 14 * k), 45 * 16, 285 * 16)
        painter.drawLine(pt(15.5, 4.5), pt(18.8, 7.8))
        painter.drawLine(pt(18.8, 7.8), pt(14.5, 8.8))
    elif name == "open_ext":
        path = QPainterPath()
        path.moveTo(pt(14, 5))
        path.lineTo(pt(19, 5))
        path.lineTo(pt(19, 10))
        painter.drawPath(path)
        painter.drawLine(pt(19, 5), pt(11, 13))
        box = QPainterPath()
        box.moveTo(pt(11, 6))
        box.lineTo(pt(5.5, 6))
        box.lineTo(pt(5.5, 18.5))
        box.lineTo(pt(18, 18.5))
        box.lineTo(pt(18, 13))
        painter.drawPath(box)
    elif name == "trash":
        painter.drawLine(pt(4.5, 7), pt(19.5, 7))
        painter.drawLine(pt(9, 7), pt(9, 4.5))
        painter.drawLine(pt(9, 4.5), pt(15, 4.5))
        painter.drawLine(pt(15, 4.5), pt(15, 7))
        path = QPainterPath()
        path.moveTo(pt(6.5, 7))
        path.lineTo(pt(7.5, 19.5))
        path.lineTo(pt(16.5, 19.5))
        path.lineTo(pt(17.5, 7))
        painter.drawPath(path)
        painter.drawLine(pt(10, 10.5), pt(10, 16))
        painter.drawLine(pt(14, 10.5), pt(14, 16))


def make_icon(name: str, color: str = "#9aa3b8", size: int = 18) -> QIcon:
    """Create a crisp HiDPI vector QIcon drawn with QPainter."""
    dpr = 2.0
    px = int(size * dpr)
    pixmap = QPixmap(px, px)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.75)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    _draw_icon_path(painter, name, float(size))
    painter.end()
    return QIcon(pixmap)


def make_pixmap(name: str, color: str = "#9aa3b8", size: int = 16) -> QPixmap:
    return make_icon(name, color=color, size=size).pixmap(size, size)


def make_app_icon_pixmap(size: int = 256, with_padding: bool = True) -> QPixmap:
    """Render the periwinkle gradient YT Downloader app icon."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    margin = size * (0.09 if with_padding else 0.0)
    side = size - margin * 2.0
    rect = QRectF(margin, margin, side, side)
    radius = side * 0.225

    grad = QLinearGradient(margin, margin, margin + side, margin + side)
    grad.setColorAt(0.0, QColor("#9bb0ff"))
    grad.setColorAt(1.0, QColor("#768ff7"))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawRoundedRect(rect, radius, radius)

    # Crisp dark download arrow centered inside the rounded square
    pen = QPen(QColor("#0d1018"))
    pen.setWidthF(max(1.8, side * 0.088))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    inner_pad = side * 0.20
    inner = side - inner_pad * 2.0
    painter.save()
    painter.translate(margin + inner_pad, margin + inner_pad)
    _draw_icon_path(painter, "download", inner)
    painter.restore()
    painter.end()
    return pixmap


def make_app_icon() -> QIcon:
    """Create a multi-resolution QIcon for window titlebar, Dock, and taskbar."""
    icon = QIcon()
    for sz in (32, 64, 128, 256, 512):
        icon.addPixmap(make_app_icon_pixmap(sz, with_padding=True))
    return icon


class AppLogoWidget(QWidget):
    """Periwinkle rounded-square logo icon with a dark download arrow."""

    def __init__(self, size: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#8ea4ff"))
        painter.drawRoundedRect(rect, 9.0, 9.0)

        pen = QPen(QColor("#0d1018"))
        pen.setWidthF(2.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        pad = self.width() * 0.22
        inner = self.width() - pad * 2
        painter.save()
        painter.translate(pad, pad)
        _draw_icon_path(painter, "download", inner)
        painter.restore()
        painter.end()


class ThumbnailWidget(QWidget):
    """Rounded thumbnail tile that loads a real image with gradient fallback."""

    def __init__(
        self,
        seed: str,
        width: int = 96,
        height: int = 54,
        duration_text: str = "",
        radius: int = 8,
        dimmed: bool = False,
        thumbnail_url: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._seed = seed or "default"
        self._duration_text = duration_text
        self._radius = radius
        self._dimmed = dimmed
        self._thumbnail_url: str | None = None
        self._pixmap: QPixmap | None = None
        self._connected_loader = False
        self.setFixedSize(width, height)

        digest = hashlib.md5(self._seed.encode("utf-8")).digest()
        c1, c2 = _GRADIENT_PALETTES[digest[0] % len(_GRADIENT_PALETTES)]
        self._color_start = QColor(c1)
        self._color_end = QColor(c2)

        if thumbnail_url:
            self.set_thumbnail_url(thumbnail_url)

    def set_duration(self, duration_text: str) -> None:
        self._duration_text = duration_text
        self.update()

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap if (pixmap and not pixmap.isNull()) else None
        self.update()

    def set_thumbnail_url(self, url: str | None) -> None:
        if not url or url == self._thumbnail_url:
            return
        self._thumbnail_url = url
        loader = get_thumbnail_loader()
        cached = loader.request(url)
        if cached is not None:
            self._pixmap = cached
            self.update()
        elif not self._connected_loader:
            loader.loaded.connect(self._on_thumbnail_loaded)
            self._connected_loader = True
            self.destroyed.connect(self._disconnect_loader)

    def _disconnect_loader(self) -> None:
        if self._connected_loader and _thumbnail_loader is not None:
            try:
                _thumbnail_loader.loaded.disconnect(self._on_thumbnail_loaded)
            except (RuntimeError, TypeError):
                pass
            self._connected_loader = False

    def _on_thumbnail_loaded(self, url: str, pixmap: QPixmap) -> None:
        if url == self._thumbnail_url and not pixmap.isNull():
            self._pixmap = pixmap
            self.update()

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = QRectF(0, 0, self.width(), self.height())
        path = QPainterPath()
        path.addRoundedRect(rect, float(self._radius), float(self._radius))
        painter.setClipPath(path)

        if self._pixmap is not None and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, (scaled.width() - self.width()) // 2)
            sy = max(0, (scaled.height() - self.height()) // 2)
            painter.drawPixmap(0, 0, scaled, sx, sy, self.width(), self.height())
        else:
            grad = QLinearGradient(0, 0, self.width(), self.height())
            grad.setColorAt(0.0, self._color_start)
            grad.setColorAt(1.0, self._color_end)
            painter.fillRect(rect, grad)

        if self._dimmed:
            painter.fillRect(rect, QColor(13, 15, 19, 130))

        if self._duration_text:
            font = QFont()
            font.setFamilies(["SF Mono", "Menlo", "Consolas", "monospace"])
            font.setPixelSize(10)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)

            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(self._duration_text)
            th = fm.height()
            pill_w = tw + 10
            pill_h = th + 4
            pill_x = self.width() - pill_w - 5
            pill_y = self.height() - pill_h - 5

            pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(10, 12, 16, 210))
            painter.drawRoundedRect(pill_rect, 4.0, 4.0)

            painter.setPen(QColor("#f3f5fa"))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, self._duration_text)

        painter.end()
