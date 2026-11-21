"""Command-line entry point for audio-file-tagger."""

import argparse
from importlib.metadata import version


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audio-file-tagger",
        description="Tag MP3/AAC files with metadata taken from a text file.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('audio-file-tagger')}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
