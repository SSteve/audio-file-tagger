"""Write tags to MP3 (ID3) and AAC-in-MP4 (.m4a/.mp4) files with mutagen.

Only the fields passed in are changed; every other existing tag is kept.
An empty value removes that field's existing tag.
"""

from collections.abc import Mapping
from enum import Enum
from pathlib import Path

import mutagen
from mutagen.aac import AAC
from mutagen.id3 import (
    APIC,
    COMM,
    ID3,
    TALB,
    TCOM,
    TCON,
    TDRC,
    TIT2,
    TPE1,
    TPE2,
    TPOS,
    TRCK,
    ID3NoHeaderError,
    PictureType,
)
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover

from audio_file_tagger.artwork import Artwork

# Tag names (as produced by tagfile.SUPPORTED_KEYS, plus Title) → ID3 frame class.
_ID3_TEXT_FRAMES = {
    "Title": TIT2,
    "Artist": TPE1,
    "Album": TALB,
    "Album Artist": TPE2,
    "Genre": TCON,
    "Year": TDRC,
    "Composer": TCOM,
}

# Tag names → MP4 atom.
_MP4_TEXT_ATOMS = {
    "Title": "\xa9nam",
    "Artist": "\xa9ART",
    "Album": "\xa9alb",
    "Album Artist": "aART",
    "Genre": "\xa9gen",
    "Year": "\xa9day",
    "Composer": "\xa9wrt",
    "Comment": "\xa9cmt",
}

WRITABLE_KEYS = frozenset(_MP4_TEXT_ATOMS) | {"Disc"}

# v2.4-only frames that update_to_v23() would delete but that are kept, as
# mutagen's docs suggest: v2.3 readers skip frames they don't know, and iTunes
# itself writes the sort frames (TSOP etc.) in v2.3. Not kept: frames that
# update_to_v23() converts (TDRC → TYER, TDOR → TORY, TIPL/TMCL → IPLS), and
# ASPI, SEEK and SIGN, which describe file layout or sign other frames and
# would be wrong after rewriting.
_KEEP_V24_FRAMES = (
    "TSOP",  # artist sort order
    "TSOA",  # album sort order
    "TSOT",  # title sort order
    "TSST",  # set subtitle
    "TDRL",  # release time
    "TDEN",  # encoding time
    "TDTG",  # tagging time
    "TMOO",  # mood
    "TPRO",  # produced notice
    "RVA2",  # relative volume (ReplayGain)
    "EQU2",  # equalisation
)

_LATIN1 = 0  # ID3 text encodings
_UTF8 = 3  # mutagen converts this to UTF-16 when saving as v2.3


class AudioFormat(Enum):
    MP3 = "mp3"
    MP4 = "mp4"


class TagWriteError(Exception):
    """A file couldn't be read or its tags couldn't be saved."""


class UnsupportedFormatError(TagWriteError):
    """The file isn't an MP3 or an MP4 container (e.g. a raw ADTS .aac file)."""


def detect_format(path: str | Path) -> AudioFormat:
    """Identify the file from its contents. Raises ``UnsupportedFormatError``."""
    path = Path(path)
    try:
        audio = mutagen.File(path)
    except mutagen.MutagenError as e:
        raise TagWriteError(f"{path}: can't read file ({e})") from e

    if isinstance(audio, MP3):
        return AudioFormat.MP3
    if isinstance(audio, MP4):
        return AudioFormat.MP4
    if isinstance(audio, AAC):
        raise UnsupportedFormatError(
            f"{path}: raw AAC (ADTS) files can't hold tags; convert to .m4a first"
        )
    if audio is None:
        raise UnsupportedFormatError(f"{path}: not a recognized audio file")
    raise UnsupportedFormatError(f"{path}: unsupported format ({type(audio).__name__})")


def write_tags(
    path: str | Path,
    values: Mapping[str, str],
    *,
    track: tuple[int, int] | None = None,
    artwork: Artwork | None = None,
) -> None:
    """Write ``values`` (tag name → text) to the file at ``path``.

    ``values`` keys must be in ``WRITABLE_KEYS``; ``Disc`` is ``"n"`` or
    ``"n/total"``. An empty value removes that tag (e.g. ``{"Year": ""}``
    clears an existing year). ``track`` is ``(number, total)``. ``artwork`` replaces any
    existing front cover; when ``None``, existing artwork is left alone.
    """
    unknown = set(values) - WRITABLE_KEYS
    if unknown:
        raise ValueError(f"unsupported tag name(s): {', '.join(sorted(unknown))}")

    path = Path(path)
    fmt = detect_format(path)
    try:
        if fmt is AudioFormat.MP3:
            _write_mp3(path, values, track, artwork)
        else:
            _write_mp4(path, values, track, artwork)
    except mutagen.MutagenError as e:
        raise TagWriteError(f"{path}: can't save tags ({e})") from e
    except OSError as e:
        raise TagWriteError(f"{path}: can't save tags ({e.strerror})") from e


def parse_disc(value: str) -> tuple[int, int | None]:
    """``"1"`` → ``(1, None)``; ``"1/2"`` → ``(1, 2)``."""
    number, _, total = value.partition("/")
    return int(number), int(total) if total.strip() else None


def _write_mp3(
    path: Path,
    values: Mapping[str, str],
    track: tuple[int, int] | None,
    artwork: Artwork | None,
) -> None:
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()

    for name, value in values.items():
        if not value:
            _remove_mp3(tags, name)
        elif name in _ID3_TEXT_FRAMES:
            frame = _ID3_TEXT_FRAMES[name]
            tags.setall(frame.__name__, [frame(encoding=_UTF8, text=[value])])
        elif name == "Comment":
            _remove_mp3(tags, name)  # replace plain comments, keep named ones
            tags.add(COMM(encoding=_UTF8, lang="eng", desc="", text=[value]))
        elif name == "Disc":
            number, total = parse_disc(value)
            text = f"{number}/{total}" if total else str(number)
            tags.setall("TPOS", [TPOS(encoding=_UTF8, text=[text])])

    if track is not None:
        tags.setall("TRCK", [TRCK(encoding=_UTF8, text=[f"{track[0]}/{track[1]}"])])

    if artwork is not None:
        for key in [k for k, f in tags.items() if k.startswith("APIC") and f.type == PictureType.COVER_FRONT]:
            del tags[key]
        _move_aside_empty_description_picture(tags)
        # Latin-1 with an empty description, as iTunes writes it. With UTF-8,
        # mutagen saves v2.3 as UTF-16 (a BOM-prefixed empty description),
        # which Finder reads but Apple Music doesn't.
        tags.add(
            APIC(
                encoding=_LATIN1,
                mime=artwork.mime,
                type=PictureType.COVER_FRONT,
                desc="",
                data=artwork.data,
            )
        )

    _save_as_v23(tags, path)


def _save_as_v23(tags: ID3, path: Path) -> None:
    """Save as ID3v2.3, converting v2.4 frames but keeping ``_KEEP_V24_FRAMES``."""
    kept = [frame for name in _KEEP_V24_FRAMES for frame in tags.getall(name)]
    for name in _KEEP_V24_FRAMES:
        tags.delall(name)
    tags.update_to_v23()  # TDRC → TYER etc.; deletes other v2.4-only frames
    for frame in kept:
        tags.add(frame)
    tags.save(path, v2_version=3)


def _move_aside_empty_description_picture(tags: ID3) -> None:
    """Give a non-front picture with an empty description a unique one.

    mutagen keys APIC frames by description alone, so adding the new front
    cover (description "") would silently replace, say, a back cover that
    also has an empty description. Renaming it (to e.g. "Back Cover") keeps it.
    """
    other = tags.get("APIC:")
    if other is None:
        return
    # mutagen's PictureType isn't a std Enum (no .name); str() is "PictureType.COVER_BACK".
    base = str(PictureType(other.type)).rpartition(".")[2].replace("_", " ").title()
    if base.isdigit():  # a type number mutagen doesn't name
        base = f"Picture {base}"
    base = {"Cover Back": "Back Cover", "Cover Front": "Front Cover"}.get(base, base)
    desc, n = base, 2
    while f"APIC:{desc}" in tags:
        desc, n = f"{base} {n}", n + 1
    del tags["APIC:"]
    other.desc = desc
    tags.add(other)


def _remove_mp3(tags: ID3, name: str) -> None:
    if name in _ID3_TEXT_FRAMES:
        # mutagen loads v2.3 TYER/TDAT/TIME as a single v2.4 TDRC frame.
        tags.delall(_ID3_TEXT_FRAMES[name].__name__)
    elif name == "Comment":
        # Every plain comment (empty description, in any language, since other
        # taggers use "XXX" or "\x00\x00\x00"); named ones such as iTunNORM stay.
        for key in [k for k, f in tags.items() if k.startswith("COMM") and f.desc == ""]:
            del tags[key]
    elif name == "Disc":
        tags.delall("TPOS")


def _write_mp4(
    path: Path,
    values: Mapping[str, str],
    track: tuple[int, int] | None,
    artwork: Artwork | None,
) -> None:
    audio = MP4(path)
    if audio.tags is None:
        audio.add_tags()
    tags = audio.tags

    for name, value in values.items():
        if not value:
            tags.pop("disk" if name == "Disc" else _MP4_TEXT_ATOMS[name], None)
        elif name in _MP4_TEXT_ATOMS:
            tags[_MP4_TEXT_ATOMS[name]] = [value]
        elif name == "Disc":
            number, total = parse_disc(value)
            tags["disk"] = [(number, total or 0)]

    if track is not None:
        tags["trkn"] = [track]

    if artwork is not None:
        image_format = MP4Cover.FORMAT_PNG if artwork.mime == "image/png" else MP4Cover.FORMAT_JPEG
        tags["covr"] = [MP4Cover(artwork.data, imageformat=image_format)]

    audio.save()
