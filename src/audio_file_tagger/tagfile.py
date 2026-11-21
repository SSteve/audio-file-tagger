"""Parse the tag file: a header of common tag values, a blank line, then titles.

Example::

    Artist: Grateful Dead
    Album: 30 Days of Dead 2026
    Genre: Rock

    Scarlet Begonias 1977
    Fire on the Mountain 1977
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

# Canonical tag names, keyed by their normalized form (lowercase, no spaces).
SUPPORTED_KEYS: dict[str, str] = {
    "artist": "Artist",
    "album": "Album",
    "albumartist": "Album Artist",
    "genre": "Genre",
    "year": "Year",
    "composer": "Composer",
    "comment": "Comment",
    "disc": "Disc",
    "artwork": "Artwork",
}

_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_DISC_RE = re.compile(r"([1-9]\d*)(?:\s*/\s*([1-9]\d*))?")


class TagFileError(ValueError):
    """The tag file is malformed. The message names the line where possible."""


@dataclass
class TagSpec:
    """Parsed tag file contents.

    ``common`` maps canonical tag names (see ``SUPPORTED_KEYS``) to values that
    apply to every file. ``titles`` holds one title per audio file, in order.
    """

    common: dict[str, str] = field(default_factory=dict)
    titles: list[str] = field(default_factory=list)


def read_tag_file(path: str | Path) -> TagSpec:
    """Read and parse a UTF-8 tag file (a leading BOM is allowed)."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise TagFileError(f"{path}: not valid UTF-8 ({e.reason})") from e
    try:
        return parse_tag_text(text)
    except TagFileError as e:
        raise TagFileError(f"{path}: {e}") from e


def parse_tag_text(text: str) -> TagSpec:
    """Parse tag file text. Raises ``TagFileError`` on any problem."""
    lines = text.splitlines()
    spec = TagSpec()

    i = 0
    # Ignore blank lines before the header.
    while i < len(lines) and not lines[i].strip():
        i += 1

    # Header: "Key: Value" lines up to the first blank line.
    while i < len(lines) and lines[i].strip():
        line_no = i + 1
        line = lines[i].strip()
        i += 1
        if line.startswith("#"):
            continue
        key, value = _parse_header_line(line, line_no)
        if key in spec.common:
            raise TagFileError(f"line {line_no}: duplicate key {key!r}")
        spec.common[key] = value

    # Titles: every non-blank line after the header.
    spec.titles = [line.strip() for line in lines[i:] if line.strip()]

    if not spec.titles:
        raise TagFileError(
            "no song titles found; titles must follow the header after a blank line"
        )
    return spec


def _parse_header_line(line: str, line_no: int) -> tuple[str, str]:
    raw_key, sep, value = line.partition(":")
    if not sep:
        raise TagFileError(
            f"line {line_no}: expected 'Key: Value' but got {line!r} "
            "(is the blank line between the header and the titles missing?)"
        )

    normalized = re.sub(r"\s+", "", raw_key).lower()
    key = SUPPORTED_KEYS.get(normalized)
    if key is None:
        supported = ", ".join(SUPPORTED_KEYS.values())
        raise TagFileError(
            f"line {line_no}: unknown key {raw_key.strip()!r} (supported: {supported})"
        )

    value = value.strip()
    if not value:
        raise TagFileError(f"line {line_no}: no value given for {key!r}")

    if key == "Year" and not _YEAR_RE.fullmatch(value):
        raise TagFileError(f"line {line_no}: Year must be a four-digit year, got {value!r}")
    if key == "Disc":
        m = _DISC_RE.fullmatch(value)
        if not m or (m[2] and int(m[1]) > int(m[2])):
            raise TagFileError(
                f"line {line_no}: Disc must be 'n' or 'n/total', got {value!r}"
            )

    return key, value
