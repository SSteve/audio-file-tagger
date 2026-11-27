# Audio File Tagger: Development Plan

This is the original plan the program was built from, kept for reference. The [README](README.md) describes the finished program.

## Original Requirements

The app will be written in Python.

The app will take the name of a text file. The beginning of the text file will contain values to be applied to every audio file. Example:

    Artist: Grateful Dead
    Album: 30 Days of Dead 2026
    Genre: Rock

Following that data will be a blank line followed by the song titles. The titles are in the same order as the files when the files are sorted by name.

Optionally, the Year value for the audio file will be taken from the year at the end of the song title.

## Plan

### Phase 1: Project Setup ✅
- ~~Run `uv init` to create `pyproject.toml`, `.python-version` and the `src/audio_file_tagger/` package.~~
- ~~Add a `.gitignore` for Python.~~
- ~~Replace the placeholder `description` in `pyproject.toml`.~~
- ~~`uv add mutagen` and `uv add --dev pytest`; commit `uv.lock`.~~
- ~~Point the console script at the real entry point: `audio-file-tagger = "audio_file_tagger.cli:main"`, and remove the placeholder `main()` from `__init__.py`.~~
- ~~Confirm `uv run audio-file-tagger --help` and `uv run pytest` both work.~~

### Phase 2: Tag File Parser ✅
- ~~Implement `tagfile.py`: header parsing, key validation, title list.~~
- ~~Tests: normal file, comments, missing blank line, unknown key, empty title section, UTF-8 titles.~~

### Phase 3: Year Extraction ✅
- ~~Implement `year.py` with an extract function covering both dates and four-digit years.~~
- ~~Tests: `Title 1977`, `Title (1977)`, `Title - 1977`, `Title [1977]`, `Title 5/8/77`, `Title 5-8-77`, `Title (05.08.1977)`, `Title 1/1/05` (→ 2005), out-of-range dates, no year, a title that is itself a number.~~

### Phase 4: File Discovery ✅
- ~~Implement `files.py`: extension filter, hidden-file skip, natural sort.~~
- ~~Tests: mixed-case extensions, unpadded numbers, ignored files.~~

### Phase 5: Album Artwork ✅
- ~~Implement `artwork.py`: `Artwork:` key lookup, cover-file search, JPEG/PNG detection.~~
- ~~Tests: explicit path, auto-detected cover, no cover, missing file, non-image file.~~

### Phase 6: Tag Writer ✅
- ~~Implement `writer.py` for MP3 (ID3) and M4A (MP4), including track numbers and artwork.~~
- ~~Tests: write to fixture copies in a temp dir, read back with mutagen, confirm artwork is embedded when given and existing artwork is kept when not.~~

### Phase 7: CLI and Dry Run ✅
- ~~Wire everything together in `cli.py`; add `--dry-run` output as a readable table, including the year found for each title and which artwork image will be used.~~
- ~~Validate everything first, then write.~~
- ~~Manual test on a real 30 Days of Dead download, then import into Apple Music to confirm tags and artwork display correctly.~~ This found that Apple Music didn't show artwork written with a UTF-16 description; fixed by writing it as Latin-1.

### Phase 8: Documentation ✅
- ~~Add Installation (`uv tool install .`) and Usage sections near the top of the README, with a sample tag file.~~
- ~~Once the plan is complete, trim or move the Plan section so the README describes the finished program.~~ Moved to this file.

### Phase 9: Code Review ✅
A code review of `4133326..12ce401` found these issues.

#### Important

1. ~~**MP3 artwork can delete a back cover** (`writer.py`). mutagen keys APIC frames by description only, so adding the new front cover (empty description) overwrote any other picture whose description was also empty, despite the README saying other picture types are kept.~~ Fixed: such a picture is given a unique description named after its type (e.g. `Back Cover`) before the front cover is added; the front cover keeps the empty description Apple Music needs.
2. ~~**ID3v2.4-only tags are dropped** (`writer.py`). `update_to_v23()` deleted TSOP/TSOA/TSOT (sort artist/album/title), TSST, TDRL, TMOO, TPRO, RVA2 (ReplayGain), TDEN and TDTG, breaking the promise that only the fields the program sets are changed.~~ Fixed: these frames (and EQU2) are set aside before converting and re-added afterwards; only ASPI, SEEK and SIGN are still dropped.
3. ~~**"No Year set" keeps the existing year** (`cli.py`). With `-y`, a title with no year and no header `Year:` showed `-` in the dry run, which the README says means no year will be set, but the file kept its old year (often the download year).~~ Fixed: the existing year is cleared. An empty value passed to `write_tags` now removes that tag.

#### Minor

4. ~~**Cover lookup on case-sensitive volumes** (`artwork.py`). Only the last entry per lowercased name was kept, so a `COVER.JPG` directory could hide a `cover.jpg` file. An `OSError` there also wasn't wrapped in `ArtworkError`, giving a traceback instead of a clean error.~~ Fixed: every case variant is checked and the first regular file wins; folder read errors become `ArtworkError`.
5. ~~**Crash when run from a source checkout** (`cli.py`). `version(PROG)` runs whenever the parser is built, so running without installing raises `PackageNotFoundError`.~~ Fixed: falls back to `unknown`.
6. ~~**Other taggers' comments stay in MP3s** (`writer.py`). Only the COMM frame with lang `eng` and an empty description was replaced; empty-description comments in other languages (`XXX`, `\x00\x00\x00`) remained and players might still show them.~~ Fixed: every empty-description comment is replaced; named ones such as iTunNORM are kept.
7. ~~**Years followed by punctuation aren't found** (`year.py`). `Song, 1977.` or `Song 1977!` returned no year.~~ Fixed: trailing `.`, `!` and `?` are allowed after the year or date.

## Decisions

- **Dates in titles:** titles ending in a date with a two-digit year (e.g. `5/8/77`) are recognized for the Year tag.
- **Renaming:** the program does not rename files; it only tags them.
- **Artwork:** album artwork is supported, from an `Artwork:` key or a cover image in the folder.

Decisions made during implementation:

- **Raw `.aac` files** stop the run instead of being skipped, since skipping one would shift every later title onto the wrong file.
- **Dry-run year markers:** only years taken from the header `Year:` (because a title had none) are marked, as `(header)`.
- **Short options:** `-y` for `--year-from-title` and `-d` for `--dry-run`.
