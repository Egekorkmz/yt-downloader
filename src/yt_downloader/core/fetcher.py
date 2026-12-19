"""Asynchronous URL parsing and metadata fetching via yt-dlp."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from yt_downloader.core.models import MediaEntry


def parse_urls(raw_text: str) -> list[str]:
    """Extract unique valid http(s) URLs from multi-line text while preserving order."""
    seen: set[str] = set()
    urls: list[str] = []
    for line in raw_text.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if not (candidate.startswith("http://") or candidate.startswith("https://")):
            continue
        if candidate not in seen:
            seen.add(candidate)
            urls.append(candidate)
    return urls


@dataclass
class FetchResult:
    is_playlist: bool = False
    playlist_title: str | None = None
    entries: list[MediaEntry] = field(default_factory=list)
    available_heights: list[int] = field(default_factory=list)


def _extract_entry_url(entry: dict[str, Any], fallback_url: str) -> str:
    url = entry.get("webpage_url") or entry.get("url") or fallback_url
    if url and not (url.startswith("http://") or url.startswith("https://")):
        return f"https://www.youtube.com/watch?v={url}"
    return str(url)


def extract_thumbnail_url(info: dict[str, Any], source_url: str = "") -> str | None:
    """Return the best http(s) thumbnail URL from a yt-dlp info dict."""
    direct = info.get("thumbnail")
    if isinstance(direct, str) and direct.startswith(("http://", "https://")):
        return direct

    thumbs = info.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        valid = [
            t
            for t in thumbs
            if isinstance(t, dict)
            and isinstance(t.get("url"), str)
            and t["url"].startswith(("http://", "https://"))
        ]
        if valid:
            # Prefer a compact preview thumbnail (240–480px wide) when available.
            medium = [
                t for t in valid if isinstance(t.get("width"), int) and 240 <= t["width"] <= 480
            ]
            if medium:
                return str(medium[-1]["url"])
            return str(valid[-1]["url"])

    vid = info.get("id")
    ref = str(info.get("webpage_url") or source_url or "").lower()
    if isinstance(vid, str) and vid and ("youtube.com" in ref or "youtu.be" in ref):
        return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return None


def _extract_heights(info: dict[str, Any]) -> list[int]:
    heights: set[int] = set()
    for fmt in info.get("formats") or []:
        if not isinstance(fmt, dict):
            continue
        h = fmt.get("height")
        if isinstance(h, int) and h > 0 and fmt.get("vcodec") != "none":
            heights.add(h)
    return sorted(heights, reverse=True)


class _FetchSignals(QObject):
    finished = Signal(object)  # FetchResult
    failed = Signal(str)


class FetchWorker(QRunnable):
    """Background worker that resolves metadata for one or more URLs."""

    def __init__(
        self,
        urls: list[str],
        ydl_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        super().__init__()
        self.urls = urls
        self._ydl_factory = ydl_factory
        self.signals = _FetchSignals()

    def _make_ydl(self) -> Any:
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
        }
        if self._ydl_factory is not None:
            return self._ydl_factory(opts)
        import yt_dlp

        return yt_dlp.YoutubeDL(opts)

    def run(self) -> None:
        try:
            entries: list[MediaEntry] = []
            heights: set[int] = set()
            is_playlist = False
            playlist_title: str | None = None

            with self._make_ydl() as ydl:
                for url in self.urls:
                    info = ydl.extract_info(url, download=False)
                    if not isinstance(info, dict):
                        continue

                    raw_entries = info.get("entries")
                    if raw_entries is not None:
                        is_playlist = True
                        if len(self.urls) == 1:
                            playlist_title = info.get("title") or "Playlist"
                        for item in raw_entries:
                            if not isinstance(item, dict):
                                continue
                            entry_url = _extract_entry_url(item, url)
                            entries.append(
                                MediaEntry(
                                    url=entry_url,
                                    title=str(item.get("title") or item.get("id") or "Untitled"),
                                    duration=item.get("duration"),
                                    uploader=item.get("uploader") or item.get("channel"),
                                    thumbnail_url=extract_thumbnail_url(item, entry_url),
                                    is_playlist_item=True,
                                )
                            )
                    else:
                        entry_url = _extract_entry_url(info, url)
                        heights.update(_extract_heights(info))
                        entries.append(
                            MediaEntry(
                                url=entry_url,
                                title=str(info.get("title") or url),
                                duration=info.get("duration"),
                                uploader=info.get("uploader") or info.get("channel"),
                                thumbnail_url=extract_thumbnail_url(info, entry_url),
                                is_playlist_item=False,
                            )
                        )

            if not entries:
                self.signals.failed.emit("No downloadable videos were found at the provided URL(s).")
                return

            result = FetchResult(
                is_playlist=is_playlist or len(entries) > 1,
                playlist_title=playlist_title,
                entries=entries,
                available_heights=sorted(heights, reverse=True),
            )
            self.signals.finished.emit(result)
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class MetadataFetcher(QObject):
    """High-level async metadata fetcher using QThreadPool."""

    finished = Signal(object)  # FetchResult
    failed = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        ydl_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._ydl_factory = ydl_factory

    def fetch(self, urls: list[str]) -> None:
        cleaned = [u.strip() for u in urls if u.strip()]
        if not cleaned:
            self.failed.emit("Please enter at least one valid URL.")
            return
        worker = FetchWorker(cleaned, ydl_factory=self._ydl_factory)
        worker.signals.finished.connect(self.finished)
        worker.signals.failed.connect(self.failed)
        self._pool.start(worker)
