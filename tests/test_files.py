import unicodedata
from pathlib import Path

import pytest

from audio_file_tagger.files import find_audio_files, natural_sort_key


def make(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).write_bytes(b"")


def names(paths: list[Path]) -> list[str]:
    return [p.name for p in paths]


def test_finds_supported_extensions(tmp_path):
    make(tmp_path, "a.mp3", "b.m4a", "c.mp4", "d.aac")
    assert names(find_audio_files(tmp_path)) == ["a.mp3", "b.m4a", "c.mp4", "d.aac"]


def test_extensions_are_case_insensitive(tmp_path):
    make(tmp_path, "a.MP3", "b.M4a", "c.Mp4", "d.AAC")
    assert names(find_audio_files(tmp_path)) == ["a.MP3", "b.M4a", "c.Mp4", "d.AAC"]


def test_other_files_are_ignored(tmp_path):
    make(tmp_path, "a.mp3", "tags.txt", "cover.jpg", "notes.pdf", "mp3", "b.mp3.bak", "c.flac")
    assert names(find_audio_files(tmp_path)) == ["a.mp3"]


def test_hidden_files_are_ignored(tmp_path):
    make(tmp_path, "a.mp3", "._a.mp3", ".DS_Store", ".hidden.m4a")
    assert names(find_audio_files(tmp_path)) == ["a.mp3"]


def test_subfolders_are_ignored(tmp_path):
    make(tmp_path, "a.mp3")
    (tmp_path / "folder.mp3").mkdir()
    (tmp_path / "sub").mkdir()
    make(tmp_path / "sub", "b.mp3")
    assert names(find_audio_files(tmp_path)) == ["a.mp3"]


def test_unpadded_numbers_sort_by_value(tmp_path):
    make(tmp_path, "track10.mp3", "track2.mp3", "track1.mp3", "track20.mp3", "track3.mp3")
    assert names(find_audio_files(tmp_path)) == [
        "track1.mp3", "track2.mp3", "track3.mp3", "track10.mp3", "track20.mp3",
    ]


def test_padded_numbers(tmp_path):
    make(tmp_path, "10 Morning Dew.mp3", "02 Fire.mp3", "01 Scarlet.mp3")
    assert names(find_audio_files(tmp_path)) == [
        "01 Scarlet.mp3", "02 Fire.mp3", "10 Morning Dew.mp3",
    ]


def test_multiple_number_runs(tmp_path):
    make(tmp_path, "d2t10.mp3", "d1t2.mp3", "d2t1.mp3", "d1t10.mp3")
    assert names(find_audio_files(tmp_path)) == [
        "d1t2.mp3", "d1t10.mp3", "d2t1.mp3", "d2t10.mp3",
    ]


def test_text_sort_is_case_insensitive(tmp_path):
    make(tmp_path, "b.mp3", "A.mp3", "c.mp3")
    assert names(find_audio_files(tmp_path)) == ["A.mp3", "b.mp3", "c.mp3"]


def test_mixed_extensions_sort_together(tmp_path):
    make(tmp_path, "2.m4a", "1.mp3", "3.mp3")
    assert names(find_audio_files(tmp_path)) == ["1.mp3", "2.m4a", "3.mp3"]


def test_names_starting_with_text_or_digits():
    paths = [Path("a1.mp3"), Path("1a.mp3"), Path("10.mp3"), Path("b.mp3")]
    assert names(sorted(paths, key=natural_sort_key)) == ["1a.mp3", "10.mp3", "a1.mp3", "b.mp3"]


def test_equal_numbers_tie_break_is_stable():
    paths = [Path("1.mp3"), Path("01.mp3"), Path("001.mp3")]
    assert names(sorted(paths, key=natural_sort_key)) == ["001.mp3", "01.mp3", "1.mp3"]


def test_unicode_normalization_does_not_change_order():
    nfc = Path(unicodedata.normalize("NFC", "Café 2.mp3"))
    nfd = Path(unicodedata.normalize("NFD", "Café 1.mp3"))
    assert names(sorted([nfc, nfd], key=natural_sort_key)) == [nfd.name, nfc.name]


def test_empty_folder(tmp_path):
    assert find_audio_files(tmp_path) == []


def test_missing_folder(tmp_path):
    with pytest.raises(FileNotFoundError):
        find_audio_files(tmp_path / "nope")


def test_not_a_folder(tmp_path):
    make(tmp_path, "a.mp3")
    with pytest.raises(NotADirectoryError):
        find_audio_files(tmp_path / "a.mp3")


def test_accepts_str_path(tmp_path):
    make(tmp_path, "a.mp3")
    assert names(find_audio_files(str(tmp_path))) == ["a.mp3"]
