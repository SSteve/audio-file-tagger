import pytest

from audio_file_tagger.year import extract_year


@pytest.mark.parametrize(
    "title, expected",
    [
        # Four-digit years
        ("Scarlet Begonias 1977", "1977"),
        ("Morning Dew (1972)", "1972"),
        ("Morning Dew [1972]", "1972"),
        ("Dark Star - 1969", "1969"),
        ("Dark Star – 1969", "1969"),
        ("Dark Star, 1969", "1969"),
        ("Dark Star 1969   ", "1969"),
        ("Touch of Grey 2015", "2015"),
        # Dates with two-digit years
        ("Scarlet Begonias 5/8/77", "1977"),
        ("Scarlet Begonias 5-8-77", "1977"),
        ("Scarlet Begonias 5.8.77", "1977"),
        ("Scarlet Begonias (5/8/77)", "1977"),
        ("Scarlet Begonias [5/8/77]", "1977"),
        ("Scarlet Begonias - 5/8/77", "1977"),
        ("Scarlet Begonias, 05/08/77", "1977"),
        ("St. Stephen 2/27/69", "1969"),
        # Dates with four-digit years
        ("Scarlet Begonias 5/8/1977", "1977"),
        ("Scarlet Begonias (05.08.1977)", "1977"),
        # Two-digit pivot
        ("Song 1/1/05", "2005"),
        ("Song 1/1/29", "2029"),
        ("Song 1/1/30", "1930"),
        ("Song 1/1/00", "2000"),
        ("Song 12/31/99", "1999"),
        # Month/day boundaries
        ("Song 12/31/77", "1977"),
        ("Song 1/1/77", "1977"),
        # Trailing punctuation
        ("Scarlet Begonias, 1977.", "1977"),
        ("Scarlet Begonias 1977!", "1977"),
        ("Scarlet Begonias (1977).", "1977"),
        ("Scarlet Begonias 5/8/77.", "1977"),
        ("Scarlet Begonias \u2022 Cornell, May 8, 1977.", "1977"),
    ],
)
def test_year_found(title, expected):
    assert extract_year(title) == expected


@pytest.mark.parametrize(
    "title",
    [
        "Scarlet Begonias",
        "",
        # Out-of-range dates aren't dates, and aren't re-read as plain years
        "Song 20/40/77",
        "Song 13/1/77",
        "Song 0/1/77",
        "Song 1/32/77",
        "Song 1/0/77",
        "Song 13/1/1977",
        # Four-digit years outside 19xx/20xx
        "Song 1877",
        "Song 2177",
        "Song 5/8/1877",
        # Not at the end
        "1977 Song",
        "Song 1977 Live",
        # Attached to other characters
        "Song21977",
        "Song 21977",
        "Song 125/8/77",
        "Song x1977",
        # Mixed separators / mismatched brackets
        "Song 5/8-77",
        "Song (1977]",
        "Song [5/8/77)",
        # Two-digit year alone isn't a year
        "Song 77",
        "Song '77",
        # A title that is only a number or date has no song name
        "1999",
        "(1999)",
        "5/8/77",
        " - 1977",
    ],
)
def test_no_year(title):
    assert extract_year(title) is None
