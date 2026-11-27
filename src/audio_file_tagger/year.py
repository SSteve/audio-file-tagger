"""Find a recording year at the end of a song title.

Recognized endings (optionally in ``()`` or ``[]``, optionally after a
separator such as ``-`` or ``,``, and optionally followed by ``.``, ``!``
or ``?``):

* a month/day/year date: ``5/8/77``, ``5-8-77``, ``05.08.1977``
* a four-digit year: ``1977``

Two-digit years use a pivot: ``00``–``29`` → 20xx, ``30``–``99`` → 19xx.
"""

import re

PIVOT = 30  # two-digit years below this are 20xx, the rest 19xx

# What may come right before the year/date: the start of the title, or a
# space or separator. This keeps "Title 21977" or "Title 125/8/77" from matching.
_LEAD = r"(?:^|(?<=[\s,\-–—]))"
_OPEN = r"(?P<open>[\(\[]?)"
_CLOSE = r"(?P<close>[\)\]]?)"
_END = r"[.!?]*\s*$"  # trailing punctuation is allowed: "Song 1977."

_DATE_RE = re.compile(
    _LEAD
    + _OPEN
    + r"(?P<month>\d{1,2})(?P<sep>[/.\-])(?P<day>\d{1,2})(?P=sep)(?P<year>\d{4}|\d{2})"
    + _CLOSE
    + _END
)
_YEAR_RE = re.compile(_LEAD + _OPEN + r"(?P<year>\d{4})" + _CLOSE + _END)

_BRACKET_PAIRS = {("", ""), ("(", ")"), ("[", "]")}


def extract_year(title: str) -> str | None:
    """Return the four-digit year at the end of ``title``, or ``None``.

    The date pattern is tried first. A title that ends in something shaped like
    a date but with an impossible month or day (``20/40/77``) has no year; it is
    not re-read as a plain year. A title that is nothing but a year or date has
    no song name, so it isn't treated as having a year either.
    """
    title = title.strip()

    m = _DATE_RE.search(title)
    if m and _valid_match(title, m):
        if not (1 <= int(m["month"]) <= 12 and 1 <= int(m["day"]) <= 31):
            return None
        return _full_year(m["year"])

    m = _YEAR_RE.search(title)
    if m and _valid_match(title, m):
        return _full_year(m["year"])

    return None


def _valid_match(title: str, m: re.Match[str]) -> bool:
    if (m["open"], m["close"]) not in _BRACKET_PAIRS:
        return False
    # Require some song name before the year.
    return bool(title[: m.start()].strip(" \t,-–—"))


def _full_year(digits: str) -> str | None:
    if len(digits) == 2:
        n = int(digits)
        return str(2000 + n if n < PIVOT else 1900 + n)
    if digits.startswith(("19", "20")):
        return digits
    return None
