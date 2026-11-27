import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from mutagen.id3 import ID3
from mutagen.mp4 import MP4

from audio_file_tagger.cli import main
from audio_file_tagger.writer import write_tags

FIXTURES = Path(__file__).parent / "fixtures"

HEADER = "Artist: Grateful Dead\nAlbum: 30 Days of Dead 2026\nGenre: Rock\n"


def make_folder(folder: Path, *names: str) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in names:
        src = FIXTURES / ("silent.m4a" if name.endswith((".m4a", ".mp4")) else f"silent{Path(name).suffix}")
        paths.append(Path(shutil.copy(src, folder / name)))
    return paths


def write_tagfile(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(paths: list[Path]) -> list[bytes]:
    return [p.read_bytes() for p in paths]


def title_of(path: Path) -> str:
    if path.suffix == ".mp3":
        return str(ID3(path)["TIT2"])
    return MP4(path).tags["\xa9nam"][0]


def year_of(path: Path) -> str | None:
    if path.suffix == ".mp3":
        tags = ID3(path)
        return str(tags["TDRC"]) if "TDRC" in tags else None
    return (MP4(path).tags.get("\xa9day") or [None])[0]


# --- basics ---


def test_help_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for option in ("TAGFILE", "FOLDER", "--year-from-title", "--dry-run", "--no-track-numbers", "--no-artwork"):
        assert option in out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_tagfile_is_required(capsys):
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


# --- tagging ---


def test_tags_mp3_and_m4a_in_natural_order(tmp_path, capsys):
    files = make_folder(tmp_path, "track1.mp3", "track2.m4a", "track10.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\nThree\n")

    assert main([str(tagfile)]) == 0

    assert [title_of(p) for p in files] == ["One", "Two", "Three"]
    tags = ID3(files[0])
    assert str(tags["TPE1"]) == "Grateful Dead"
    assert str(tags["TALB"]) == "30 Days of Dead 2026"
    assert str(tags["TCON"]) == "Rock"
    assert str(tags["TRCK"]) == "1/3"
    assert MP4(files[1]).tags["trkn"] == [(2, 3)]
    assert str(ID3(files[2])["TRCK"]) == "3/3"
    out = capsys.readouterr().out
    assert "Tagged 3 of 3 file(s)." in out


def test_folder_argument(tmp_path):
    files = make_folder(tmp_path / "music", "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags" / "tags.txt", HEADER + "\nOne\n")
    assert main([str(tagfile), str(tmp_path / "music")]) == 0
    assert title_of(files[0]) == "One"


def test_no_track_numbers(tmp_path):
    files = make_folder(tmp_path, "01.mp3", "02.m4a")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\n")
    assert main([str(tagfile), "--no-track-numbers"]) == 0
    assert "TRCK" not in ID3(files[0])
    assert "trkn" not in MP4(files[1]).tags


# --- year ---


def test_header_year_used_without_flag(tmp_path):
    files = make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", "Year: 1972\n\nScarlet Begonias 5/8/77\n")
    assert main([str(tagfile)]) == 0
    assert year_of(files[0]) == "1972"
    assert title_of(files[0]) == "Scarlet Begonias 5/8/77"


def test_year_from_title(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.m4a", "03.mp3")
    tagfile = write_tagfile(
        tmp_path / "tags.txt",
        "Year: 1990\n\nScarlet Begonias 5/8/77\nMorning Dew (1972)\nNo Year Here\n",
    )
    assert main([str(tagfile), "--year-from-title"]) == 0
    assert [year_of(p) for p in files] == ["1977", "1972", "1990"]
    # Title is written unchanged.
    assert title_of(files[0]) == "Scarlet Begonias 5/8/77"
    err = capsys.readouterr().err
    assert "warning: 03.mp3: no year at end of title 'No Year Here'; using header Year 1990" in err


def test_year_from_title_no_header_year_clears_existing_year(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.m4a")
    for f in files:
        write_tags(f, {"Year": "2026"})  # e.g. the download year
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nNo Year Here\nAlso None\n")
    assert main([str(tagfile), "--year-from-title"]) == 0
    assert [year_of(f) for f in files] == [None, None]
    assert "any existing Year cleared" in capsys.readouterr().err


def test_dry_run_shows_dash_for_cleared_year(tmp_path, capsys):
    make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nNo Year Here\n")
    assert main([str(tagfile), "--dry-run", "--year-from-title"]) == 0
    (row,) = table_rows(capsys.readouterr().out)
    assert row.endswith("  -")


def test_existing_year_kept_without_year_from_title(tmp_path):
    files = make_folder(tmp_path, "01.mp3")
    write_tags(files[0], {"Year": "2026"})
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nNo Year Here 1977\n")
    assert main([str(tagfile)]) == 0
    assert year_of(files[0]) == "2026"


# --- artwork ---


def test_artwork_auto_detected(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.m4a")
    shutil.copy(FIXTURES / "cover.jpg", tmp_path / "cover.jpg")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\n")
    assert main([str(tagfile)]) == 0
    cover = (FIXTURES / "cover.jpg").read_bytes()
    assert ID3(files[0]).getall("APIC")[0].data == cover
    assert bytes(MP4(files[1]).tags["covr"][0]) == cover
    assert "with artwork cover.jpg" in capsys.readouterr().out


def test_artwork_key(tmp_path):
    files = make_folder(tmp_path / "music", "01.mp3")
    shutil.copy(FIXTURES / "cover.png", tmp_path / "front.png")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "Artwork: front.png\n\nOne\n")
    assert main([str(tagfile), str(tmp_path / "music")]) == 0
    assert ID3(files[0]).getall("APIC")[0].mime == "image/png"


def test_no_artwork_flag(tmp_path):
    files = make_folder(tmp_path, "01.mp3")
    shutil.copy(FIXTURES / "cover.jpg", tmp_path / "cover.jpg")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\n")
    assert main([str(tagfile), "--no-artwork"]) == 0
    assert ID3(files[0]).getall("APIC") == []


def test_no_artwork_flag_ignores_bad_artwork_key(tmp_path):
    make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "Artwork: missing.jpg\n\nOne\n")
    assert main([str(tagfile), "--no-artwork"]) == 0


# --- dry run ---


def test_dry_run_changes_nothing_and_prints_table(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.m4a")
    shutil.copy(FIXTURES / "cover.png", tmp_path / "cover.png")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nScarlet Begonias 5/8/77\nMorning Dew\n")
    before = snapshot(files)

    assert main([str(tagfile), "--dry-run", "--year-from-title"]) == 0

    assert snapshot(files) == before
    out = capsys.readouterr().out
    assert "Artist:  Grateful Dead" in out
    assert f"Artwork: {tmp_path / 'cover.png'}" in out
    lines = out.splitlines()
    assert "1/2  01.mp3  Scarlet Begonias 5/8/77  1977" in lines
    assert "2/2  02.m4a  Morning Dew              -" in lines
    assert "Dry run: no files were changed." in out


def table_rows(out: str) -> list[str]:
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("---")) + 1
    return [line for line in lines[start:] if line and not line.startswith("Dry run")]


def test_dry_run_marks_only_header_year_fallback(tmp_path, capsys):
    make_folder(tmp_path, "01.mp3", "02.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", "Year: 1990\n\nScarlet Begonias 5/8/77\nMorning Dew\n")
    assert main([str(tagfile), "--dry-run", "--year-from-title"]) == 0
    rows = table_rows(capsys.readouterr().out)
    assert rows[0].endswith("  1977")
    assert rows[1].endswith("  1990 (header)")


@pytest.mark.parametrize("flags", [["-d", "-y"], ["-dy"], ["-yd"]])
def test_short_options(tmp_path, capsys, flags):
    files = make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", "Year: 1990\n\nScarlet Begonias 5/8/77\n")
    before = snapshot(files)
    assert main([str(tagfile), *flags]) == 0
    assert snapshot(files) == before  # -d: nothing written
    (row,) = table_rows(capsys.readouterr().out)
    assert row.endswith("  1977")  # -y: year from title


def test_dry_run_header_year_unmarked_without_flag(tmp_path, capsys):
    make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", "Year: 1990\n\nScarlet Begonias 5/8/77\n")
    assert main([str(tagfile), "--dry-run"]) == 0
    (row,) = table_rows(capsys.readouterr().out)
    assert row.endswith("  1990")


# --- validation errors: nothing is written ---


def assert_fails_unchanged(argv, files, capsys, message):
    before = snapshot(files)
    assert main(argv) == 1
    assert snapshot(files) == before
    err = capsys.readouterr().err
    assert message in err
    assert "no files were changed" in err


def test_count_mismatch(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\nThree\n")
    assert_fails_unchanged([str(tagfile)], files, capsys, "found 2 audio file(s)")


def test_no_audio_files(tmp_path, capsys):
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\n")
    assert_fails_unchanged([str(tagfile)], [], capsys, "no audio files")


def test_raw_aac_stops_everything(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.aac", "03.m4a")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\nThree\n")
    assert_fails_unchanged([str(tagfile)], files, capsys, "raw AAC")


def test_bad_tag_file(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", "Artsit: A\n\nOne\n")
    assert_fails_unchanged([str(tagfile)], files, capsys, "line 1: unknown key 'Artsit'")


def test_missing_tag_file(tmp_path, capsys):
    assert_fails_unchanged([str(tmp_path / "nope.txt")], [], capsys, "can't read tag file")


def test_missing_folder(tmp_path, capsys):
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\n")
    assert_fails_unchanged([str(tagfile), str(tmp_path / "nope")], [], capsys, "folder not found")


def test_bad_artwork(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3")
    (tmp_path / "cover.jpg").write_text("not an image")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\n")
    assert_fails_unchanged([str(tagfile)], files, capsys, "JPEG or PNG")


def test_dry_run_still_validates(tmp_path, capsys):
    make_folder(tmp_path, "01.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\n")
    assert main([str(tagfile), "--dry-run"]) == 1


# --- write failures ---


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write read-only files")
def test_write_failure_continues_and_exits_nonzero(tmp_path, capsys):
    files = make_folder(tmp_path, "01.mp3", "02.mp3", "03.mp3")
    tagfile = write_tagfile(tmp_path / "tags.txt", HEADER + "\nOne\nTwo\nThree\n")
    files[1].chmod(0o444)
    try:
        assert main([str(tagfile)]) == 1
    finally:
        files[1].chmod(0o644)
    assert title_of(files[0]) == "One"
    assert title_of(files[2]) == "Three"
    captured = capsys.readouterr()
    assert "02.mp3" in captured.err
    assert "Tagged 2 of 3 file(s)." in captured.out


# --- entry points ---


def test_python_dash_m(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "audio_file_tagger", "--version"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout
