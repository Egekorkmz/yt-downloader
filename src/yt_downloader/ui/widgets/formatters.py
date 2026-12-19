"""Formatting helpers shared across UI panels."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path


def format_bytes(num_bytes: int | float | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "—"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return "—"


def format_speed(bytes_per_sec: float | None) -> str:
    if not bytes_per_sec or bytes_per_sec <= 0:
        return "—"
    return f"{format_bytes(bytes_per_sec)}/s"


def format_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return ""
    total = int(seconds)
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def format_eta_left(seconds: float | None) -> str:
    if seconds is None or seconds <= 0:
        return ""
    formatted = format_duration(seconds)
    return f"{formatted} left" if formatted else ""


def format_relative_date(iso_str: str) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_dt = dt.astimezone()
        today = datetime.now().astimezone().date()
        delta = (today - local_dt.date()).days
        if delta == 0:
            return "Today"
        if delta == 1:
            return "Yesterday"
        return f"{local_dt.strftime('%b')} {local_dt.day}"
    except ValueError:
        return iso_str.split("T")[0]


def shorten_path(path: str) -> str:
    if not path:
        return ""
    try:
        home = str(Path.home())
        if path == home:
            return "~"
        if path.startswith(home + "/"):
            return "~" + path[len(home) :]
        if path.startswith(home + "\\"):
            return "~" + path[len(home) :]
    except Exception:
        pass
    return path
