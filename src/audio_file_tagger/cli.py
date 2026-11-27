"""Command-line entry point for audio-file-tagger.

Everything is validated (tag file, file count, file formats, artwork) before
any file is written, so a mistake can't leave a folder half-tagged.
"""

import argparse
import sys
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TextIO

from audio_file_tagger.artwork import Artwork, ArtworkError, find_artwork
from audio_file_tagger.files import find_audio_files
from audio_file_tagger.tagfile import TagFileError, read_tag_file
from audio_file_tagger.writer import TagWriteError, detect_format, write_tags
from audio_file_tagger.year import extract_year

PROG = "audio-file-tagger"


class PlanError(Exception):
    """Validation failed; nothing has been written."""


@dataclass
class PlannedFile:
    path: Path
    values: dict[str, str]  # tag name → value, including Title
    track: tuple[int, int] | None
    # True if --year-from-title found no year in the title and the header
    # Year was used instead. The dry run marks these rows "(header)".
    year_fallback: bool = False


@dataclass
class Plan:
    folder: Path
    common: dict[str, str]
    artwork: Artwork | None
    files: list[PlannedFile]
    warnings: list[str] = field(default_factory=list)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Tag MP3/AAC files with metadata taken from a text file.",
    )
    parser.add_argument("tagfile", metavar="TAGFILE", type=Path, help="text file with tag values and titles")
    parser.add_argument(
        "folder",
        metavar="FOLDER",
        type=Path,
        nargs="?",
        help="folder with the audio files (default: the folder that holds TAGFILE)",
    )
    parser.add_argument(
        "-y",
        "--year-from-title",
        action="store_true",
        help="take the Year tag from a year or date at the end of each title",
    )
    parser.add_argument(
        "-d",
        "--dry-run",
        action="store_true",
        help="show what would be written without changing any files",
    )
    parser.add_argument(
        "--no-track-numbers",
        action="store_true",
        help="don't set track number / total",
    )
    parser.add_argument(
        "--no-artwork",
        action="store_true",
        help="don't apply album artwork, even if a cover image is found",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {_version()}")
    return parser


def _version() -> str:
    try:
        return version(PROG)
    except PackageNotFoundError:  # running from a source checkout, not installed
        return "unknown"


def build_plan(
    tagfile: Path,
    folder: Path | None = None,
    *,
    year_from_title: bool = False,
    track_numbers: bool = True,
    artwork: bool = True,
) -> Plan:
    """Read and validate everything and work out each file's tags.

    Raises ``PlanError`` (with a user-facing message) if anything is wrong.
    """
    try:
        spec = read_tag_file(tagfile)
    except TagFileError as e:
        raise PlanError(str(e)) from e
    except OSError as e:
        raise PlanError(f"can't read tag file {tagfile}: {e.strerror}") from e

    folder = folder if folder is not None else tagfile.parent
    try:
        paths = find_audio_files(folder)
    except OSError as e:
        raise PlanError(str(e)) from e

    if not paths:
        raise PlanError(f"no audio files (.mp3, .m4a, .mp4, .aac) found in {folder}")
    if len(paths) != len(spec.titles):
        raise PlanError(
            f"found {len(paths)} audio file(s) in {folder} but {len(spec.titles)} title(s) "
            f"in {tagfile}; they must match one to one"
        )

    format_errors = []
    for path in paths:
        try:
            detect_format(path)
        except TagWriteError as e:
            format_errors.append(str(e))
    if format_errors:
        raise PlanError("unsupported file(s):\n  " + "\n  ".join(format_errors))

    cover = None
    if artwork:
        try:
            cover = find_artwork(spec.common.get("Artwork"), tagfile.parent, folder)
        except ArtworkError as e:
            raise PlanError(str(e)) from e

    common = {k: v for k, v in spec.common.items() if k != "Artwork"}
    header_year = common.get("Year")
    total = len(paths)
    plan = Plan(folder=folder, common=common, artwork=cover, files=[])

    for number, (path, title) in enumerate(zip(paths, spec.titles), start=1):
        values = {**common, "Title": title}
        found = extract_year(title) if year_from_title else None
        if found:
            values["Year"] = found
        elif year_from_title:
            if not header_year:
                values["Year"] = ""  # clear any existing year, e.g. the download year
            fallback = f"using header Year {header_year}" if header_year else "any existing Year cleared"
            plan.warnings.append(f"{path.name}: no year at end of title {title!r}; {fallback}")
        plan.files.append(
            PlannedFile(
                path=path,
                values=values,
                track=(number, total) if track_numbers else None,
                year_fallback=year_from_title and not found and bool(header_year),
            )
        )
    return plan


def print_plan(plan: Plan, out: TextIO) -> None:
    """Print a dry-run summary: common tags, artwork, and a table of files."""
    summary = [("Folder", str(plan.folder))]
    summary += [(k, v) for k, v in plan.common.items() if k != "Year"]
    summary.append(("Artwork", str(plan.artwork.path) if plan.artwork else "(none)"))
    label_width = max(len(label) for label, _ in summary) + 1
    for label, value in summary:
        print(f"{label + ':':<{label_width}} {value}", file=out)
    print(file=out)

    headers = ("#", "File", "Title", "Year")
    rows = [
        (
            f"{f.track[0]}/{f.track[1]}" if f.track else "-",
            f.path.name,
            f.values["Title"],
            (f.values.get("Year") or "-") + (" (header)" if f.year_fallback else ""),
        )
        for f in plan.files
    ]
    widths = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    line = "  ".join("{:<%d}" % w for w in widths)
    print(line.format(*headers).rstrip(), file=out)
    print("  ".join("-" * w for w in widths), file=out)
    for row in rows:
        print(line.format(*row).rstrip(), file=out)


def apply_plan(plan: Plan, out: TextIO, err: TextIO) -> int:
    """Write every file; keep going past failures. Returns the exit code."""
    failures = 0
    for f in plan.files:
        try:
            write_tags(f.path, f.values, track=f.track, artwork=plan.artwork)
        except TagWriteError as e:
            failures += 1
            print(f"{PROG}: error: {e}", file=err)
        else:
            print(f"Tagged {f.path.name}: {f.values['Title']}", file=out)

    written = len(plan.files) - failures
    summary = f"Tagged {written} of {len(plan.files)} file(s)"
    if plan.artwork:
        summary += f" with artwork {plan.artwork.path.name}"
    print(summary + ".", file=out)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        plan = build_plan(
            args.tagfile,
            args.folder,
            year_from_title=args.year_from_title,
            track_numbers=not args.no_track_numbers,
            artwork=not args.no_artwork,
        )
    except PlanError as e:
        print(f"{PROG}: error: {e}", file=sys.stderr)
        print(f"{PROG}: no files were changed", file=sys.stderr)
        return 1

    for warning in plan.warnings:
        print(f"{PROG}: warning: {warning}", file=sys.stderr)

    if args.dry_run:
        print_plan(plan, sys.stdout)
        print("\nDry run: no files were changed.", file=sys.stdout)
        return 0
    return apply_plan(plan, sys.stdout, sys.stderr)
