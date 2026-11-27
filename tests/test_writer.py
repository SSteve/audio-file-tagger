import shutil
from pathlib import Path

import pytest
from mutagen.id3 import (
    APIC,
    COMM,
    ID3,
    RVA2,
    SEEK,
    TCON,
    TDRC,
    TDRL,
    TIPL,
    TSOA,
    TSOP,
    TSOT,
    TXXX,
    PictureType,
)
from mutagen.mp4 import MP4, MP4Cover

from audio_file_tagger.artwork import load_artwork
from audio_file_tagger.writer import (
    AudioFormat,
    TagWriteError,
    UnsupportedFormatError,
    detect_format,
    parse_disc,
    write_tags,
)

FIXTURES = Path(__file__).parent / "fixtures"

ALL_VALUES = {
    "Title": "Scarlet Begonias 5/8/77",
    "Artist": "Grateful Dead",
    "Album": "30 Days of Dead 2026",
    "Album Artist": "Grateful Dead",
    "Genre": "Rock",
    "Year": "1977",
    "Composer": "Garcia/Hunter",
    "Comment": "Barton Hall",
    "Disc": "1/2",
}


@pytest.fixture
def mp3(tmp_path):
    return Path(shutil.copy(FIXTURES / "silent.mp3", tmp_path / "01.mp3"))


@pytest.fixture
def m4a(tmp_path):
    return Path(shutil.copy(FIXTURES / "silent.m4a", tmp_path / "01.m4a"))


@pytest.fixture
def jpeg():
    return load_artwork(FIXTURES / "cover.jpg")


@pytest.fixture
def png():
    return load_artwork(FIXTURES / "cover.png")


def front_covers(tags: ID3) -> list[APIC]:
    return [f for f in tags.getall("APIC") if f.type == PictureType.COVER_FRONT]


# --- format detection ---


def test_detect_mp3(mp3):
    assert detect_format(mp3) is AudioFormat.MP3


def test_detect_m4a(m4a):
    assert detect_format(m4a) is AudioFormat.MP4


def test_detect_mp4_extension(tmp_path):
    path = shutil.copy(FIXTURES / "silent.m4a", tmp_path / "01.mp4")
    assert detect_format(path) is AudioFormat.MP4


def test_raw_aac_is_unsupported(tmp_path):
    path = shutil.copy(FIXTURES / "silent.aac", tmp_path / "01.aac")
    with pytest.raises(UnsupportedFormatError, match="raw AAC"):
        detect_format(path)


def test_raw_aac_write_leaves_file_untouched(tmp_path):
    path = Path(shutil.copy(FIXTURES / "silent.aac", tmp_path / "01.aac"))
    before = path.read_bytes()
    with pytest.raises(UnsupportedFormatError):
        write_tags(path, {"Title": "x"})
    assert path.read_bytes() == before


def test_m4a_content_with_mp3_extension_is_detected_by_content(tmp_path):
    path = shutil.copy(FIXTURES / "silent.m4a", tmp_path / "wrong.mp3")
    assert detect_format(path) is AudioFormat.MP4


def test_non_audio_file(tmp_path):
    path = tmp_path / "fake.mp3"
    path.write_text("not audio")
    with pytest.raises(TagWriteError):
        detect_format(path)


def test_missing_file(tmp_path):
    with pytest.raises(TagWriteError):
        detect_format(tmp_path / "missing.mp3")


# --- MP3 ---


def test_mp3_all_values(mp3):
    write_tags(mp3, ALL_VALUES, track=(3, 12))
    tags = ID3(mp3)
    assert tags.version == (2, 3, 0)
    assert str(tags["TIT2"]) == "Scarlet Begonias 5/8/77"
    assert str(tags["TPE1"]) == "Grateful Dead"
    assert str(tags["TALB"]) == "30 Days of Dead 2026"
    assert str(tags["TPE2"]) == "Grateful Dead"
    assert str(tags["TCON"]) == "Rock"
    assert str(tags["TCOM"]) == "Garcia/Hunter"
    assert str(tags["COMM::eng"]) == "Barton Hall"
    assert str(tags["TPOS"]) == "1/2"
    assert str(tags["TRCK"]) == "3/12"
    # v2.3 has no TDRC; mutagen reads TYER back as TDRC.
    assert str(tags["TDRC"]) == "1977"


def test_mp3_saved_as_valid_v23(mp3):
    write_tags(mp3, {"Title": "Björk ♪", "Year": "1977"})
    header = mp3.read_bytes()[:256]
    assert header.startswith(b"ID3\x03")
    assert b"TYER" in header
    assert b"TDRC" not in header
    # v2.3 has no UTF-8; text must be saved as UTF-16 (encoding 1).
    assert ID3(mp3)["TIT2"].encoding == 1


def test_mp3_creates_tag_when_none(mp3):
    with pytest.raises(Exception):
        ID3(mp3)
    write_tags(mp3, {"Title": "One"})
    assert str(ID3(mp3)["TIT2"]) == "One"


def test_mp3_utf8_text(mp3):
    write_tags(mp3, {"Title": "Cumberland Blues — 1970 ♪", "Artist": "Björk"})
    tags = ID3(mp3)
    assert str(tags["TIT2"]) == "Cumberland Blues — 1970 ♪"
    assert str(tags["TPE1"]) == "Björk"


def test_mp3_disc_without_total_and_spaces(mp3):
    write_tags(mp3, {"Disc": "2"})
    assert str(ID3(mp3)["TPOS"]) == "2"
    write_tags(mp3, {"Disc": "2 / 3"})
    assert str(ID3(mp3)["TPOS"]) == "2/3"


def test_mp3_keeps_other_tags(mp3):
    tags = ID3()
    tags.add(TCON(encoding=3, text=["Jazz"]))
    tags.add(TXXX(encoding=3, desc="Source", text=["dead.net"]))
    tags.add(COMM(encoding=3, lang="eng", desc="iTunNORM", text=["0000"]))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {"Title": "One", "Comment": "Note"})

    tags = ID3(mp3)
    assert str(tags["TIT2"]) == "One"
    assert str(tags["TCON"]) == "Jazz"
    assert str(tags["TXXX:Source"]) == "dead.net"
    assert str(tags["COMM:iTunNORM:eng"]) == "0000"
    assert str(tags["COMM::eng"]) == "Note"



def test_mp3_comment_replaces_plain_comments_in_any_language(mp3):
    tags = ID3()
    tags.add(COMM(encoding=3, lang="XXX", desc="", text=["old xxx"]))
    tags.add(COMM(encoding=3, lang="\x00\x00\x00", desc="", text=["old null"]))
    tags.add(COMM(encoding=3, lang="eng", desc="", text=["old eng"]))
    tags.add(COMM(encoding=3, lang="XXX", desc="iTunNORM", text=["0000"]))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {"Comment": "new"})

    comments = {(c.lang, c.desc): str(c) for c in ID3(mp3).getall("COMM")}
    assert comments == {("eng", ""): "new", ("XXX", "iTunNORM"): "0000"}


def test_mp3_without_comment_keeps_existing_comments(mp3):
    tags = ID3()
    tags.add(COMM(encoding=3, lang="XXX", desc="", text=["keep"]))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {"Title": "One"})

    assert [str(c) for c in ID3(mp3).getall("COMM")] == ["keep"]


def test_mp3_keeps_v24_only_frames(mp3):
    # A v2.4 tag from e.g. Picard or foobar2000: sort order and ReplayGain
    # frames have no v2.3 equivalent but must survive.
    tags = ID3()
    tags.add(TSOP(encoding=3, text=["Dead, Grateful"]))
    tags.add(TSOA(encoding=3, text=["Thirty Days of Dead"]))
    tags.add(TSOT(encoding=3, text=["Dark Star ☮"]))
    tags.add(TDRL(encoding=3, text=["2026-11-01"]))
    tags.add(RVA2(desc="track", channel=1, gain=-6.5, peak=0.9))
    tags.save(mp3, v2_version=4)

    write_tags(mp3, {"Title": "Dark Star"})

    tags = ID3(mp3, translate=False)
    assert tags.version[:2] == (2, 3)
    assert str(tags["TSOP"]) == "Dead, Grateful"
    assert str(tags["TSOA"]) == "Thirty Days of Dead"
    assert str(tags["TSOT"]) == "Dark Star ☮"
    assert str(tags["TDRL"]) == "2026-11-01"
    assert tags["RVA2:track"].gain == -6.5
    assert tags["TSOP"].encoding == 1  # UTF-16, as v2.3 requires


def test_mp3_v24_frames_still_converted_or_dropped(mp3):
    tags = ID3()
    tags.add(TDRC(encoding=3, text=["1977-05-08"]))
    tags.add(TIPL(encoding=3, people=[["producer", "Owsley"]]))
    tags.add(SEEK(offset=100, size=0))
    tags.save(mp3, v2_version=4)

    write_tags(mp3, {"Title": "Dark Star"})

    tags = ID3(mp3, translate=False)
    assert str(tags["TYER"]) == "1977"
    assert "TDRC" not in tags
    assert tags["IPLS"].people == [["producer", "Owsley"]]
    assert "TIPL" not in tags
    assert "SEEK" not in tags  # describes file layout, wrong after a rewrite

def test_mp3_rewrite_replaces_not_duplicates(mp3, jpeg):
    write_tags(mp3, {"Title": "One", "Comment": "a"}, track=(1, 2), artwork=jpeg)
    write_tags(mp3, {"Title": "Two", "Comment": "b"}, track=(2, 2), artwork=jpeg)
    tags = ID3(mp3)
    assert tags.getall("TIT2")[0].text == ["Two"]
    assert len(tags.getall("TIT2")) == 1
    assert [str(c) for c in tags.getall("COMM")] == ["b"]
    assert str(tags["TRCK"]) == "2/2"
    assert len(tags.getall("APIC")) == 1


def test_mp3_artwork_embedded(mp3, png):
    write_tags(mp3, {"Title": "One"}, artwork=png)
    (cover,) = front_covers(ID3(mp3))
    assert cover.mime == "image/png"
    assert cover.data == png.data


def test_mp3_artwork_frame_is_latin1_with_empty_description(mp3, jpeg):
    # Apple Music doesn't show artwork whose APIC frame uses UTF-16
    # (a BOM-prefixed empty description). Write it the way iTunes does.
    write_tags(mp3, {"Title": "Björk ♪"}, artwork=jpeg)
    raw = mp3.read_bytes()
    start = raw.index(b"APIC") + 10  # skip the 10-byte frame header
    assert raw[start:].startswith(b"\x00image/jpeg\x00\x03\x00" + jpeg.data[:4])


def test_mp3_artwork_replaces_front_cover_keeps_other_pictures(mp3, jpeg, png):
    tags = ID3()
    tags.add(APIC(encoding=3, mime="image/jpeg", type=PictureType.COVER_FRONT, desc="old", data=jpeg.data))
    tags.add(APIC(encoding=3, mime="image/jpeg", type=PictureType.COVER_BACK, desc="back", data=jpeg.data))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {}, artwork=png)

    tags = ID3(mp3)
    (cover,) = front_covers(tags)
    assert cover.data == png.data
    assert [p.type for p in tags.getall("APIC") if p.type != PictureType.COVER_FRONT] == [PictureType.COVER_BACK]



def test_mp3_artwork_keeps_other_picture_with_empty_description(mp3, jpeg, png):
    # mutagen keys pictures by description, so a back cover with desc "" would
    # be overwritten by the new front cover (also desc "") unless renamed.
    tags = ID3()
    tags.add(APIC(encoding=0, mime="image/jpeg", type=PictureType.COVER_BACK, desc="", data=jpeg.data))
    tags.add(APIC(encoding=0, mime="image/jpeg", type=PictureType.ARTIST, desc="Back Cover", data=jpeg.data))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {}, artwork=png)

    pictures = {(p.type, p.desc): p.data for p in ID3(mp3).getall("APIC")}
    assert pictures == {
        (PictureType.COVER_FRONT, ""): png.data,
        (PictureType.COVER_BACK, "Back Cover 2"): jpeg.data,
        (PictureType.ARTIST, "Back Cover"): jpeg.data,
    }


def test_mp3_artwork_renamed_picture_uses_its_type_name(mp3, jpeg, png):
    tags = ID3()
    tags.add(APIC(encoding=0, mime="image/jpeg", type=PictureType.LEAFLET_PAGE, desc="", data=jpeg.data))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {}, artwork=png)

    descs = {p.type: p.desc for p in ID3(mp3).getall("APIC")}
    assert descs == {PictureType.COVER_FRONT: "", PictureType.LEAFLET_PAGE: "Leaflet Page"}

def test_mp3_existing_artwork_kept_without_new_artwork(mp3, jpeg):
    write_tags(mp3, {"Title": "One"}, artwork=jpeg)
    write_tags(mp3, {"Title": "Two"})
    (cover,) = front_covers(ID3(mp3))
    assert cover.data == jpeg.data


def test_mp3_audio_still_readable(mp3, jpeg):
    from mutagen.mp3 import MP3

    length = MP3(mp3).info.length
    write_tags(mp3, ALL_VALUES, track=(1, 1), artwork=jpeg)
    assert MP3(mp3).info.length == pytest.approx(length)


# --- MP4 ---


def test_m4a_all_values(m4a):
    write_tags(m4a, ALL_VALUES, track=(3, 12))
    tags = MP4(m4a).tags
    assert tags["\xa9nam"] == ["Scarlet Begonias 5/8/77"]
    assert tags["\xa9ART"] == ["Grateful Dead"]
    assert tags["\xa9alb"] == ["30 Days of Dead 2026"]
    assert tags["aART"] == ["Grateful Dead"]
    assert tags["\xa9gen"] == ["Rock"]
    assert tags["\xa9day"] == ["1977"]
    assert tags["\xa9wrt"] == ["Garcia/Hunter"]
    assert tags["\xa9cmt"] == ["Barton Hall"]
    assert tags["disk"] == [(1, 2)]
    assert tags["trkn"] == [(3, 12)]


def test_mp4_extension(tmp_path):
    path = shutil.copy(FIXTURES / "silent.m4a", tmp_path / "01.mp4")
    write_tags(path, {"Title": "One"})
    assert MP4(path).tags["\xa9nam"] == ["One"]


def test_m4a_utf8_text(m4a):
    write_tags(m4a, {"Title": "Cumberland Blues — 1970 ♪"})
    assert MP4(m4a).tags["\xa9nam"] == ["Cumberland Blues — 1970 ♪"]


def test_m4a_disc_without_total(m4a):
    write_tags(m4a, {"Disc": "2"})
    assert MP4(m4a).tags["disk"] == [(2, 0)]


def test_m4a_keeps_other_tags(m4a):
    audio = MP4(m4a)
    audio.tags["\xa9gen"] = ["Jazz"]
    audio.tags["----:com.apple.iTunes:Source"] = [b"dead.net"]
    audio.save()

    write_tags(m4a, {"Title": "One"})

    tags = MP4(m4a).tags
    assert tags["\xa9nam"] == ["One"]
    assert tags["\xa9gen"] == ["Jazz"]
    assert tags["----:com.apple.iTunes:Source"] == [b"dead.net"]


def test_m4a_with_tags_deleted(tmp_path):
    path = Path(shutil.copy(FIXTURES / "silent.m4a", tmp_path / "01.m4a"))
    audio = MP4(path)
    audio.delete()
    assert not MP4(path).tags
    write_tags(path, {"Title": "One"})
    assert MP4(path).tags["\xa9nam"] == ["One"]


def test_m4a_artwork_embedded(m4a, jpeg, png):
    write_tags(m4a, {}, artwork=jpeg)
    (cover,) = MP4(m4a).tags["covr"]
    assert cover.imageformat == MP4Cover.FORMAT_JPEG
    assert bytes(cover) == jpeg.data

    write_tags(m4a, {}, artwork=png)
    (cover,) = MP4(m4a).tags["covr"]
    assert cover.imageformat == MP4Cover.FORMAT_PNG
    assert bytes(cover) == png.data


def test_m4a_existing_artwork_kept_without_new_artwork(m4a, jpeg):
    write_tags(m4a, {"Title": "One"}, artwork=jpeg)
    write_tags(m4a, {"Title": "Two"})
    (cover,) = MP4(m4a).tags["covr"]
    assert bytes(cover) == jpeg.data


def test_m4a_audio_still_readable(m4a, png):
    length = MP4(m4a).info.length
    write_tags(m4a, ALL_VALUES, track=(1, 1), artwork=png)
    assert MP4(m4a).info.length == pytest.approx(length)


# --- misc ---



# --- empty values remove tags ---


def test_mp3_empty_value_removes_tag(mp3):
    write_tags(mp3, {"Title": "One", "Year": "1977", "Comment": "note", "Disc": "1/2"})
    tags = ID3(mp3)
    tags.add(COMM(encoding=3, lang="eng", desc="iTunNORM", text=["0000"]))
    tags.save(mp3, v2_version=3)

    write_tags(mp3, {"Year": "", "Comment": "", "Disc": ""})

    tags = ID3(mp3)
    assert str(tags["TIT2"]) == "One"
    assert not tags.getall("TDRC") and not tags.getall("TYER")
    assert [c.desc for c in tags.getall("COMM")] == ["iTunNORM"]
    assert not tags.getall("TPOS")


def test_mp3_empty_value_on_missing_tag_is_harmless(mp3):
    write_tags(mp3, {"Year": ""})
    assert not ID3(mp3).getall("TDRC")


def test_m4a_empty_value_removes_tag(m4a):
    write_tags(m4a, {"Title": "One", "Year": "1977", "Comment": "note", "Disc": "1/2"})
    write_tags(m4a, {"Year": "", "Comment": "", "Disc": ""})
    tags = MP4(m4a).tags
    assert tags["\xa9nam"] == ["One"]
    assert "\xa9day" not in tags and "\xa9cmt" not in tags and "disk" not in tags

def test_unknown_tag_name_rejected(mp3):
    with pytest.raises(ValueError, match="Artwork"):
        write_tags(mp3, {"Artwork": "cover.jpg"})


def test_empty_values_with_no_track_or_artwork(mp3):
    write_tags(mp3, {})
    assert len(ID3(mp3)) == 0


@pytest.mark.parametrize("value, expected", [("1", (1, None)), ("1/2", (1, 2)), ("2 / 3", (2, 3))])
def test_parse_disc(value, expected):
    assert parse_disc(value) == expected
