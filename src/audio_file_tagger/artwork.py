"""Find and load the album artwork image applied to every file."""

from dataclasses import dataclass
from pathlib import Path

# Cover file names searched for in the audio folder, in priority order.
COVER_NAMES = ("cover.jpg", "cover.jpeg", "cover.png", "folder.jpg", "folder.png")

_SIGNATURES = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)


class ArtworkError(ValueError):
    """The artwork image is missing, unreadable, or not a JPEG/PNG."""


@dataclass(frozen=True)
class Artwork:
    path: Path
    data: bytes
    mime: str  # "image/jpeg" or "image/png"


def find_artwork(
    artwork_value: str | None, tag_file_dir: str | Path, folder: str | Path
) -> Artwork | None:
    """Return the artwork to apply, or ``None`` if there is none.

    ``artwork_value`` is the tag file's ``Artwork:`` value, if any. A relative
    path is resolved against ``tag_file_dir`` (the folder holding the tag file).
    Without it, ``folder`` is searched for one of ``COVER_NAMES``
    (case-insensitive), first match wins.

    Raises ``ArtworkError`` if the chosen image can't be read or isn't a
    JPEG or PNG.
    """
    if artwork_value:
        path = Path(artwork_value).expanduser()
        if not path.is_absolute():
            path = Path(tag_file_dir) / path
        return load_artwork(path)

    cover = find_cover_file(folder)
    return load_artwork(cover) if cover else None


def find_cover_file(folder: str | Path) -> Path | None:
    """Return the first ``COVER_NAMES`` file in ``folder``, ignoring case."""
    by_name = {
        p.name.lower(): p for p in Path(folder).iterdir() if p.name.lower() in COVER_NAMES
    }
    for name in COVER_NAMES:
        path = by_name.get(name)
        if path is not None and path.is_file():
            return path
    return None


def load_artwork(path: str | Path) -> Artwork:
    """Read an image file and detect its type from its first bytes."""
    path = Path(path)
    if not path.exists():
        raise ArtworkError(f"artwork file not found: {path}")
    if not path.is_file():
        raise ArtworkError(f"artwork is not a file: {path}")
    try:
        data = path.read_bytes()
    except OSError as e:
        raise ArtworkError(f"can't read artwork file {path}: {e.strerror}") from e

    mime = detect_image_type(data)
    if mime is None:
        raise ArtworkError(f"artwork must be a JPEG or PNG image: {path}")
    return Artwork(path=path, data=data, mime=mime)


def detect_image_type(data: bytes) -> str | None:
    """Return ``image/jpeg`` or ``image/png`` from the file signature, else ``None``."""
    for signature, mime in _SIGNATURES:
        if data.startswith(signature):
            return mime
    return None
