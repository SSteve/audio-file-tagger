from pathlib import Path

import pytest

from audio_file_tagger.artwork import (
    ArtworkError,
    detect_image_type,
    find_artwork,
    find_cover_file,
    load_artwork,
)

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def write(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# --- detect_image_type ---


def test_detect_jpeg():
    assert detect_image_type(JPEG) == "image/jpeg"


def test_detect_png():
    assert detect_image_type(PNG) == "image/png"


@pytest.mark.parametrize("data", [b"", b"GIF89a....", b"\xff\xd8", b"RIFF....WEBP", b"not an image"])
def test_detect_other(data):
    assert detect_image_type(data) is None


# --- explicit Artwork: path ---


def test_explicit_relative_path_resolves_against_tag_file_dir(tmp_path):
    tag_dir = tmp_path / "tags"
    music = tmp_path / "music"
    music.mkdir()
    write(tag_dir / "art" / "front.png", PNG)
    art = find_artwork("art/front.png", tag_dir, music)
    assert art.path == tag_dir / "art" / "front.png"
    assert art.mime == "image/png"
    assert art.data == PNG


def test_explicit_absolute_path(tmp_path):
    image = write(tmp_path / "elsewhere" / "pic.jpg", JPEG)
    art = find_artwork(str(image), tmp_path / "tags", tmp_path)
    assert art.path == image
    assert art.mime == "image/jpeg"


def test_explicit_path_overrides_cover_in_folder(tmp_path):
    write(tmp_path / "cover.jpg", JPEG)
    write(tmp_path / "other.png", PNG)
    art = find_artwork("other.png", tmp_path, tmp_path)
    assert art.path.name == "other.png"


def test_type_comes_from_bytes_not_extension(tmp_path):
    write(tmp_path / "really_png.jpg", PNG)
    assert find_artwork("really_png.jpg", tmp_path, tmp_path).mime == "image/png"


def test_explicit_missing_file(tmp_path):
    with pytest.raises(ArtworkError, match="not found"):
        find_artwork("missing.jpg", tmp_path, tmp_path)


def test_explicit_non_image(tmp_path):
    write(tmp_path / "cover.jpg", b"this is text")
    with pytest.raises(ArtworkError, match="JPEG or PNG"):
        find_artwork("cover.jpg", tmp_path, tmp_path)


def test_explicit_path_is_folder(tmp_path):
    (tmp_path / "art").mkdir()
    with pytest.raises(ArtworkError, match="not a file"):
        find_artwork("art", tmp_path, tmp_path)


# --- auto-detected cover ---


@pytest.mark.parametrize("name", ["cover.jpg", "cover.jpeg", "cover.png", "folder.jpg", "folder.png"])
def test_auto_detects_each_cover_name(tmp_path, name):
    write(tmp_path / name, PNG if name.endswith(".png") else JPEG)
    art = find_artwork(None, tmp_path, tmp_path)
    assert art.path.name == name


def test_auto_detect_is_case_insensitive(tmp_path):
    write(tmp_path / "Cover.JPG", JPEG)
    assert find_artwork(None, tmp_path, tmp_path).path.name == "Cover.JPG"


def test_auto_detect_priority_order(tmp_path):
    write(tmp_path / "folder.jpg", JPEG)
    write(tmp_path / "cover.png", PNG)
    write(tmp_path / "cover.jpeg", JPEG)
    assert find_cover_file(tmp_path).name == "cover.jpeg"


def test_auto_detect_searches_audio_folder_not_tag_dir(tmp_path):
    tag_dir = tmp_path / "tags"
    music = tmp_path / "music"
    write(tag_dir / "cover.jpg", JPEG)
    music.mkdir()
    assert find_artwork(None, tag_dir, music) is None


def test_auto_detect_ignores_other_images(tmp_path):
    write(tmp_path / "front.jpg", JPEG)
    write(tmp_path / "cover.gif", b"GIF89a")
    assert find_artwork(None, tmp_path, tmp_path) is None


def test_auto_detect_skips_folder_named_like_cover(tmp_path):
    (tmp_path / "cover.jpg").mkdir()
    write(tmp_path / "folder.png", PNG)
    assert find_cover_file(tmp_path).name == "folder.png"



def test_auto_detect_checks_every_case_variant(tmp_path, monkeypatch):
    # On a case-sensitive volume, "COVER.JPG" (a folder) and "cover.jpg" (a
    # file) can both exist. This test's volume may be case-insensitive, so
    # fake the listing. The folder entry comes last, so keeping only one entry
    # per lowercased name would keep the folder and lose the file.
    fake_dir = tmp_path / "elsewhere" / "COVER.JPG"
    fake_dir.mkdir(parents=True)
    real = write(tmp_path / "cover.jpg", JPEG)
    monkeypatch.setattr(Path, "iterdir", lambda self: iter([real, fake_dir]))
    assert find_cover_file(tmp_path) == real


def test_unreadable_folder_is_an_artwork_error(tmp_path, monkeypatch):
    def denied(self):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "iterdir", denied)
    with pytest.raises(ArtworkError, match="Permission denied"):
        find_artwork(None, tmp_path, tmp_path)

def test_auto_detected_non_image_is_an_error(tmp_path):
    write(tmp_path / "cover.jpg", b"")
    with pytest.raises(ArtworkError, match="JPEG or PNG"):
        find_artwork(None, tmp_path, tmp_path)


def test_empty_artwork_value_falls_back_to_search(tmp_path):
    write(tmp_path / "cover.jpg", JPEG)
    assert find_artwork("", tmp_path, tmp_path).path.name == "cover.jpg"


# --- no cover ---


def test_no_cover(tmp_path):
    write(tmp_path / "01.mp3", b"")
    assert find_artwork(None, tmp_path, tmp_path) is None


def test_load_artwork_directly(tmp_path):
    image = write(tmp_path / "x.png", PNG)
    art = load_artwork(image)
    assert (art.path, art.mime, art.data) == (image, "image/png", PNG)
