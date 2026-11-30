from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from .models import OutputPaths


def created_at(stat: os.stat_result) -> datetime:
    """Creation time when the platform records it (Windows), else modification time."""
    timestamp = getattr(stat, "st_birthtime", None)
    if not isinstance(timestamp, int | float):
        timestamp = stat.st_mtime
    return datetime.fromtimestamp(timestamp).astimezone()


def fill_path_template(template: str, moment: datetime) -> str:
    """Replace `{year}` in an output or archive path template."""
    return template.replace("{year}", f"{moment.year:04d}")


def output_root(template: Path, source: Path) -> Path:
    """Output folder for `source`, with `{year}` from the source file's creation time."""
    value = str(template)
    if "{year}" not in value:
        return template
    return Path(fill_path_template(value, created_at(source.stat())))


def safe_stem(source: Path) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", source.stem).strip("._")
    return value or "audio"


def safe_profile_component(value: str) -> str:
    component = re.sub(r"[^\w.-]+", "_", value).strip("._")
    return component or "profile"


def media_stem(source: Path) -> str:
    # Keep Unicode and spaces, but make the component portable to Windows.
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", source.stem).strip(" .")
    device = value.split(".")[0].upper()
    if device in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or re.fullmatch(
        r"(?:COM|LPT)[1-9¹²³]", device
    ):
        value = "_" + value
    # Leave space for the hash suffix and transcript filenames on Windows.
    shortened = value.encode("utf-16-le")[:120].decode("utf-16-le", errors="ignore")
    return shortened.rstrip(" .") or "audio"


def output_paths(
    output_dir: Path, source: Path, *, mode: str, profile: str,
    source_hash: str, fingerprint: str,
) -> OutputPaths:
    directory = output_dir / f"{media_stem(source)}_{source_hash[:12]}"
    stem = (
        f"transcript_{safe_profile_component(mode)}_"
        f"{safe_profile_component(profile)[:40]}_{fingerprint[:12]}"
    )
    return OutputPaths(
        audio=directory / "audio.flac",
        markdown=directory / f"{stem}.md",
        srt=directory / f"{stem}.srt",
        jsonl=directory / f"{stem}.jsonl",
        manifest=directory / f"{stem}.manifest.json",
        text=directory / f"{stem}.txt",
    )


def job_directory(state_dir: Path, source: Path, fingerprint: str) -> Path:
    return state_dir / "jobs" / f"{safe_stem(source)}-{fingerprint[:12]}"
