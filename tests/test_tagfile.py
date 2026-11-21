import pytest

from audio_file_tagger.tagfile import TagFileError, parse_tag_text, read_tag_file

SAMPLE = """\
Artist: Grateful Dead
Album: 30 Days of Dead 2026
Genre: Rock

Scarlet Begonias 1977
Fire on the Mountain 1977
Morning Dew (1972)
"""


def test_normal_file():
    spec = parse_tag_text(SAMPLE)
    assert spec.common == {
        "Artist": "Grateful Dead",
        "Album": "30 Days of Dead 2026",
        "Genre": "Rock",
    }
    assert spec.titles == [
        "Scarlet Begonias 1977",
        "Fire on the Mountain 1977",
        "Morning Dew (1972)",
    ]


def test_keys_are_case_and_space_insensitive():
    spec = parse_tag_text("ARTIST: A\nalbum artist: B\nGENRE : C\n\nT\n")
    assert spec.common == {"Artist": "A", "Album Artist": "B", "Genre": "C"}


def test_album_artist_without_space():
    assert parse_tag_text("AlbumArtist: B\n\nT\n").common == {"Album Artist": "B"}


def test_all_supported_keys():
    text = (
        "Artist: A\nAlbum: B\nAlbum Artist: C\nGenre: D\nYear: 1977\n"
        "Composer: E\nComment: F\nDisc: 1/2\nArtwork: cover.jpg\n\nT\n"
    )
    assert set(parse_tag_text(text).common) == {
        "Artist", "Album", "Album Artist", "Genre", "Year",
        "Composer", "Comment", "Disc", "Artwork",
    }


def test_value_may_contain_colon():
    spec = parse_tag_text("Comment: Set 2: encore\n\nT\n")
    assert spec.common["Comment"] == "Set 2: encore"


def test_comments_in_header_are_ignored():
    spec = parse_tag_text("# the band\nArtist: Grateful Dead\n  # indented\n\nT\n")
    assert spec.common == {"Artist": "Grateful Dead"}


def test_whitespace_trimmed_and_blank_lines_in_titles_ignored():
    spec = parse_tag_text("\n\n  Artist:   A  \n\n  One  \n\n\nTwo\n   \n")
    assert spec.common == {"Artist": "A"}
    assert spec.titles == ["One", "Two"]


def test_crlf_line_endings():
    spec = parse_tag_text("Artist: A\r\n\r\nOne\r\nTwo\r\n")
    assert spec.common == {"Artist": "A"}
    assert spec.titles == ["One", "Two"]


def test_empty_header_is_allowed():
    # A file that is only titles: header is empty, everything after the blank line counts.
    spec = parse_tag_text("# no common tags\n\nOne\n")
    assert spec.common == {}
    assert spec.titles == ["One"]


def test_missing_blank_line_reports_line():
    with pytest.raises(TagFileError, match=r"line 2: .*blank line"):
        parse_tag_text("Artist: A\nScarlet Begonias\n")


def test_missing_blank_line_with_colon_title_is_unknown_key():
    with pytest.raises(TagFileError, match=r"line 2: unknown key 'Jack Straw'"):
        parse_tag_text("Artist: A\nJack Straw: live\n")


def test_unknown_key():
    with pytest.raises(TagFileError, match=r"line 1: unknown key 'Artsit'"):
        parse_tag_text("Artsit: A\n\nT\n")


def test_duplicate_key():
    with pytest.raises(TagFileError, match=r"line 2: duplicate key 'Artist'"):
        parse_tag_text("Artist: A\nartist: B\n\nT\n")


def test_empty_value():
    with pytest.raises(TagFileError, match=r"line 1: no value given for 'Genre'"):
        parse_tag_text("Genre:\n\nT\n")


@pytest.mark.parametrize("value", ["77", "1877", "1977a", "May 1977"])
def test_bad_year(value):
    with pytest.raises(TagFileError, match="Year"):
        parse_tag_text(f"Year: {value}\n\nT\n")


@pytest.mark.parametrize("value", ["1", "1/2", "2 / 2"])
def test_good_disc(value):
    assert parse_tag_text(f"Disc: {value}\n\nT\n").common["Disc"] == value


@pytest.mark.parametrize("value", ["0", "one", "3/2", "1/0", "1/2/3"])
def test_bad_disc(value):
    with pytest.raises(TagFileError, match="Disc"):
        parse_tag_text(f"Disc: {value}\n\nT\n")


def test_empty_title_section():
    with pytest.raises(TagFileError, match="no song titles"):
        parse_tag_text("Artist: A\n\n\n   \n")


def test_empty_file():
    with pytest.raises(TagFileError, match="no song titles"):
        parse_tag_text("")


def test_read_utf8_titles(tmp_path):
    path = tmp_path / "tags.txt"
    path.write_text("Artist: Grateful Dead\n\nCumberland Blues — 1970\nSugaree ♪\n", encoding="utf-8")
    assert read_tag_file(path).titles == ["Cumberland Blues — 1970", "Sugaree ♪"]


def test_read_utf8_with_bom(tmp_path):
    path = tmp_path / "tags.txt"
    path.write_text("Artist: A\n\nT\n", encoding="utf-8-sig")
    assert read_tag_file(path).common == {"Artist": "A"}


def test_read_invalid_utf8(tmp_path):
    path = tmp_path / "tags.txt"
    path.write_bytes(b"Artist: Bj\xf6rk\n\nT\n")
    with pytest.raises(TagFileError, match="not valid UTF-8"):
        read_tag_file(path)


def test_read_error_includes_path(tmp_path):
    path = tmp_path / "tags.txt"
    path.write_text("Bogus: A\n\nT\n", encoding="utf-8")
    with pytest.raises(TagFileError, match=r"tags\.txt: line 1"):
        read_tag_file(path)
