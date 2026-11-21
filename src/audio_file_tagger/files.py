"""Find the audio files in a folder and sort them in natural order."""

import re
import unicodedata
from pathlib import Path

AUDIO_EXTENSIONS = frozenset({".mp3", ".m4a", ".mp4", ".aac"})

_DIGITS_RE = re.compile(r"(\d+)")


def find_audio_files(folder: str | Path) -> list[Path]:
    """Return the audio files directly inside ``folder``, naturally sorted.

    Extensions are matched case-insensitively. Hidden files (names starting
    with ``.``, which includes macOS ``._*`` resource-fork files) and
    subfolders are skipped.

    Raises ``FileNotFoundError`` or ``NotADirectoryError`` if ``folder`` isn't
    an existing folder.
    """
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"folder not found: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"not a folder: {folder}")

    files = [
        p
        for p in folder.iterdir()
        if not p.name.startswith(".")
        and p.suffix.lower() in AUDIO_EXTENSIONS
        and p.is_file()
    ]
    return sorted(files, key=natural_sort_key)


def natural_sort_key(path: Path) -> tuple[list[int | str], str]:
    """Sort key that orders numbers by value: ``track2`` before ``track10``.

    The name is split into alternating text and digit runs; text compares
    case-insensitively and digits compare as integers. Because the runs always
    alternate starting with text, an int is never compared with a str. The full
    name breaks ties (e.g. ``01.mp3`` vs ``1.mp3``) so the order is stable.
    """
    name = unicodedata.normalize("NFC", path.name)
    parts = _DIGITS_RE.split(name)
    key: list[int | str] = [
        int(part) if i % 2 else part.casefold() for i, part in enumerate(parts)
    ]
    return key, name
