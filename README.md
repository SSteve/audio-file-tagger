# Audio File Tagger

## Description

This program adds tag metadata to existing MP3/AAC files in a given folder. Tag values are taken from a text file. Its main purpose is to tag files downloaded from [30 Days of Dead](https://www.dead.net/30daysofdead) before importing them in the Apple's Music app.

## Details

The app will be written in Python.

The app will take the name of a text file. The beginning of the text file will contain values to be applied to every audio file. Example:
    Artist: Grateful Dead
    Album: 30 Days of Dead 2026
    Genre: Rock

Following that data will be a blank line followed by the song titles. The titles are in the same order as the files when the files are sorted by name.

Optionally, the Year value for the audio file will be taken from the year at the end of the song title.

## Technical Description

### Dependencies

- **Python 3.14** (pinned in `.python-version`; standard library: `argparse`, `pathlib`, `re`, `dataclasses`)
- **[mutagen](https://mutagen.readthedocs.io/)**: the only third-party dependency. It reads and writes ID3 tags (MP3) and MP4 atoms (AAC in `.m4a`/`.mp4` containers) without re-encoding the audio.
- **pytest** for tests (dev dependency group only)

### Development with uv

The project is managed with [uv](https://docs.astral.sh/uv/), set up with `uv init` as a packaged app (`src/` layout, `uv_build` backend). uv creates and manages `.venv/` and `uv.lock`; there's no need to activate the environment by hand.

| Task | Command |
|---|---|
| Add the runtime dependency | `uv add mutagen` |
| Add the test dependency | `uv add --dev pytest` |
| Sync the environment after a pull | `uv sync` |
| Run the tests | `uv run pytest` |
| Run the program from the project | `uv run audio-file-tagger TAGFILE [FOLDER]` |
| Install it as a command for everyday use | `uv tool install .` (re-run with `--reinstall` after changes) |

`uv.lock` is committed so the environment is reproducible; `.venv/` is already in `.gitignore`.

### Command-Line Interface

```
audio-file-tagger TAGFILE [FOLDER] [options]
```

| Argument / Option | Meaning |
|---|---|
| `TAGFILE` | Path to the text file with tag values and titles |
| `FOLDER` | Folder with the audio files (default: the folder that holds `TAGFILE`) |
| `-y`, `--year-from-title` | Take the Year tag from a year at the end of each title |
| `-d`, `--dry-run` | Print the planned file → tag mapping without writing anything. With `--year-from-title`, a year marked `(header)` means the title had no year and the tag file's `Year:` was used; `-` means no year will be set |
| `--no-track-numbers` | Don't set track number / total (they are set by default) |
| `--no-artwork` | Don't apply album artwork, even if a cover image is found |

### Tag File Format

```
Artist: Grateful Dead
Album: 30 Days of Dead 2026
Genre: Rock

Scarlet Begonias 1977
Fire on the Mountain 1977
Morning Dew (1972)
```

- **Header section:** `Key: Value` lines up to the first blank line. Keys ignore case and spaces (`album artist`, `AlbumArtist`). Lines beginning with `#` are comments. Blank lines before the header are ignored.
- **Supported keys:** Artist, Album, Album Artist, Genre, Year, Composer, Comment, Disc, Artwork. An unknown key is an error, so typos are caught rather than silently ignored.
- **Header checks:** a repeated key or an empty value is an error. `Year` must be a four-digit year (`19xx`/`20xx`), and `Disc` must be `n` or `n/total`. Errors give the line number.
- **Artwork key:** the path to a JPEG or PNG image, relative to the tag file (see [Album Artwork](#album-artwork)).
- **Titles section:** one title per non-blank line after the blank line. Leading/trailing whitespace is trimmed; blank lines in this section are ignored.
- The file is read as UTF-8 (with BOM tolerated) so titles with non-ASCII characters work.

### Year Extraction

With `--year-from-title`, the end of each title is checked against two patterns, in this order. Either may be wrapped in matching `()` or `[]` and preceded by a separator such as `-` or `,`. Implemented in `year.py` as `extract_year(title)`.

1. **Date with a short or full year:** month, day and year separated by `/`, `-` or `.` (the same separator both times), e.g. `5/8/77`, `5-8-77`, `05.08.1977`, `5/8/1977`.
2. **Four-digit year on its own:** `19xx` or `20xx`, e.g. `Title 1977`, `Title (1977)`.

- A two-digit year is expanded with a pivot: `00`–`29` → `20xx`, `30`–`99` → `19xx`. This covers the Grateful Dead's 1965–1995 era and recent releases.
- Month and day are only checked for being in range (1–12, 1–31) so a title ending in something like `20/40/77` isn't read as a date. Such a title gets no year from the title. Only the year is used for the tag.
- The year or date must be separated from the song name by a space or separator (`Song21977` and `Song 125/8/77` don't match), and there must be a song name before it (a title that is just `1999` has no year).
- A two-digit year on its own (`Song 77`) isn't recognized.
- If a pattern matches, the year becomes that file's Year tag, overriding any `Year:` in the header.
- If it doesn't match, the header Year (if any) is used and a warning is printed.
- The title itself is written unchanged, including the year.

### File Matching

1. List files directly in `FOLDER` (subfolders aren't searched) with extensions `.mp3`, `.m4a`, `.mp4`, `.aac` (case-insensitive); skip hidden files such as `._*` and `.DS_Store`.
2. Sort with a **natural sort** (so `track2.mp3` comes before `track10.mp3`), since plain lexical sorting would misorder unpadded track numbers. Text compares case-insensitively; names that differ only in zero padding (`01` vs `1`) fall back to plain name order.
3. Pair files with titles in order. If the counts differ, stop with an error listing both counts and write nothing.

### Writing Tags

A small mapping layer turns tag names into format-specific fields:

| Tag | ID3 (MP3) | MP4 (AAC) |
|---|---|---|
| Title | `TIT2` | `©nam` |
| Artist | `TPE1` | `©ART` |
| Album | `TALB` | `©alb` |
| Album Artist | `TPE2` | `aART` |
| Genre | `TCON` | `©gen` |
| Year | `TDRC` | `©day` |
| Composer | `TCOM` | `©wrt` |
| Comment | `COMM` | `©cmt` |
| Track n/total | `TRCK` | `trkn` |
| Disc n/total | `TPOS` | `disk` |
| Artwork | `APIC` (type 3, front cover) | `covr` |

- The format is detected from the file's contents, not its extension.
- MP3 files are saved as ID3v2.3, which Apple Music reads most reliably: text is stored as UTF-16 and v2.4-only frames are converted (e.g. the year is written as `TYER`). Files with no tag get a new one.
- Only the fields the program sets are changed; other existing tags are kept. For MP3, Comment replaces only the plain English comment, so iTunes' own comments (e.g. `iTunNORM`) survive.
- When artwork is applied, it replaces any existing front cover (other MP3 picture types such as a back cover are kept); when no artwork is applied, existing artwork is left alone.
- The MP3 artwork frame (`APIC`) is written the way iTunes writes it: Latin-1 encoding with an empty description. Apple Music doesn't show artwork whose frame uses UTF-16, even though Finder and other taggers do.
- Apple Music remembers artwork from when a track was first imported. To pick up new artwork on tracks already in the library, remove them from the library and import them again.
- Raw `.aac` (ADTS) files can't hold MP4 tags. The program reports them as unsupported and stops before writing anything. Skipping them instead would shift every later title onto the wrong file. Convert them to `.m4a` first.

### Album Artwork

The same image is embedded in every file. It is found as follows:

1. If the tag file has an `Artwork:` key, that image is used. A relative path is relative to the tag file's folder; absolute paths and `~` also work. If the file doesn't exist or isn't a JPEG or PNG, it's an error.
2. Otherwise, the program looks in `FOLDER` for `cover.jpg`, `cover.jpeg`, `cover.png`, `folder.jpg` or `folder.png` (case-insensitive) and uses the first one found, in that order. A cover file that turns out not to be a JPEG or PNG is also an error rather than being skipped.
3. If none is found, no artwork is applied and existing artwork is left alone.

`--no-artwork` skips all of this. The image type is detected from the file's first bytes, not its extension, and passed to mutagen with the right MIME type (`image/jpeg` or `image/png`). Images are embedded as is, without resizing.

### Renaming Files

Out of scope: the program only tags files and never renames or moves them.

### Error Handling

- All parsing and validation (tag file, file count, supported formats, artwork image) happens **before** any file is written, so a mistake can't leave a folder half-tagged.
- If one file fails to write, the error is reported, the remaining files are still processed, and the program exits non-zero.
- `--dry-run` runs the same validation, so it also reports these errors.
- Errors and warnings (such as a title with no year under `--year-from-title`) go to stderr; exit code 0 means every file was tagged, 1 means a validation or write error, 2 means bad command-line arguments.

### Project Layout

```
audio-file-tagger/
├── pyproject.toml          # package metadata, dependencies, console script entry point
├── uv.lock                 # locked dependency versions (managed by uv)
├── .python-version         # Python version for uv (3.14)
├── README.md               # this file
├── src/audio_file_tagger/
│   ├── __init__.py
│   ├── __main__.py         # allows `python -m audio_file_tagger`
│   ├── cli.py              # argparse, orchestration, output; main() is the entry point
│   ├── tagfile.py          # parse tag file → TagSpec(common: dict, titles: list)
│   ├── year.py             # year extraction
│   ├── files.py            # discover + natural-sort audio files
│   ├── artwork.py          # find and load the cover image
│   └── writer.py           # format detection and mutagen tag writing
└── tests/
    ├── fixtures/           # tiny silent MP3 and M4A files, small JPEG/PNG, sample tag files
    ├── test_tagfile.py
    ├── test_year.py
    ├── test_files.py
    ├── test_artwork.py
    └── test_writer.py
```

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

### Phase 8: Documentation
- Add Installation (`uv tool install .`) and Usage sections near the top of this README, with a sample tag file.
- Once the plan is complete, trim or move the Plan section so the README describes the finished program.

## Decisions

- **Dates in titles:** titles ending in a date with a two-digit year (e.g. `5/8/77`) are recognized for the Year tag.
- **Renaming:** the program does not rename files; it only tags them.
- **Artwork:** album artwork is supported, from an `Artwork:` key or a cover image in the folder.

