"""Downloads the sources pinned in the lock file, and reads them."""

import hashlib
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from typing import Any, TypedDict

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "sources.lock.json"
CACHE_PATH = Path(os.environ.get("STROKES_SOURCES", ROOT / ".cache" / "sources"))


class SourceError(Exception):
    """A source is missing, or is not the pinned one."""


class Drawing(TypedDict):
    character: str
    strokes: list[str]
    medians: list[list[list[float]]]


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _download(name: str, url: str, expected: str) -> str:
    target = CACHE_PATH / name
    if target.exists() and _checksum(target) == expected:
        return f"{name}: already there"
    partial = target.with_name(f"{name}.part")
    with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as output:
        while chunk := response.read(1 << 20):
            output.write(chunk)
    if _checksum(partial) != expected:
        partial.unlink()
        raise SourceError(f"{name} is not the pinned version: {url}")
    partial.replace(target)
    return f"{name}: downloaded"


def fetch() -> None:
    CACHE_PATH.mkdir(parents=True, exist_ok=True)
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=6) as executor:
        downloads = [executor.submit(_download, name, entry["url"], entry["sha256"]) for name, entry in lock.items()]
        for download in downloads:
            print(download.result(), flush=True)


def source_path(name: str) -> Path:
    path = CACHE_PATH / name
    if not path.exists():
        raise SourceError(f"{name} is missing: run `python -m strokes_builder fetch` first.")
    return path


def _json_lines(name: str) -> dict[str, Any]:
    entries = {}
    with source_path(name).open(encoding="utf-8") as lines:
        for line in lines:
            if line.strip():
                entry = json.loads(line)
                entries[entry["character"]] = entry
    return entries


@cache
def drawings(source: str) -> dict[str, Drawing]:
    """The strokes of each character of a source in Hanzi Writer's format."""
    return _json_lines(f"{source}.jsonl")
