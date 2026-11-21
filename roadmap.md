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

- **Python 3.10+** (standard library: `argparse`, `pathlib`, `re`, `dataclasses`)
- **[mutagen](https://mutagen.readthedocs.io/)**: the only third-party dependency. It reads and writes ID3 tags (MP3) and MP4 atoms (AAC in `.m4a`/`.mp4` containers) without re-encoding the audio.
- **pytest** for tests (dev only)

### Command-Line Interface

```
audio-tagger TAGFILE [FOLDER] [options]
```

| Argument / Option | Meaning |
|---|---|
| `TAGFILE` | Path to the text file with tag values and titles |
| `FOLDER` | Folder with the audio files (default: the folder that holds `TAGFILE`) |
| `--year-from-title` | Take the Year tag from a year at the end of each title |
| `--dry-run` | Print the planned file → tag mapping without writing anything |
| `--no-track-numbers` | Don't set track number / total (they are set by default) |

### Tag File Format

```
Artist: Grateful Dead
Album: 30 Days of Dead 2026
Genre: Rock

Scarlet Begonias 1977
Fire on the Mountain 1977
Morning Dew (1972)
```

- **Header section:** `Key: Value` lines up to the first blank line. Keys are case-insensitive. Lines beginning with `#` are comments.
- **Supported keys:** Artist, Album, Album Artist, Genre, Year, Composer, Comment, Disc. An unknown key is an error, so typos are caught rather than silently ignored.
- **Titles section:** one title per non-blank line after the blank line. Leading/trailing whitespace is trimmed; blank lines in this section are ignored.
- The file is read as UTF-8 (with BOM tolerated) so titles with non-ASCII characters work.

### Year Extraction

With `--year-from-title`, a regex matches a four-digit year (`19xx` or `20xx`) at the end of the title, optionally wrapped in `()` or `[]` and optionally preceded by a separator such as `-` or `,`:

```
r"[\s,\-–]*[\(\[]?((?:19|20)\d{2})[\)\]]?\s*$"
```

- If it matches, the captured year becomes that file's Year tag, overriding any `Year:` in the header.
- If it doesn't match, the header Year (if any) is used and a warning is printed.
- The title itself is written unchanged, including the year.

### File Matching

1. List files in `FOLDER` with extensions `.mp3`, `.m4a`, `.mp4`, `.aac` (case-insensitive); skip hidden files such as `._*` and `.DS_Store`.
2. Sort with a **natural sort** (so `track2.mp3` comes before `track10.mp3`), since plain lexical sorting would misorder unpadded track numbers.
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

- MP3 files are saved as ID3v2.3, which Apple Music reads most reliably. Files with no tag get a new one.
- Only the fields the program sets are changed; other existing tags (artwork, etc.) are kept.
- Raw `.aac` (ADTS) files can't hold MP4 tags. The program reports them as unsupported and skips them rather than failing silently.

### Error Handling

- All parsing and validation (tag file, file count, supported formats) happens **before** any file is written, so a mistake can't leave a folder half-tagged.
- If one file fails to write, the error is reported, the remaining files are still processed, and the program exits non-zero.

### Project Layout

```
audio-file-tagger/
├── pyproject.toml          # package metadata, mutagen dependency, console script entry point
├── README.md
├── roadmap.md
├── src/audio_tagger/
│   ├── __init__.py
│   ├── cli.py              # argparse, orchestration, output
│   ├── tagfile.py          # parse tag file → TagSpec(common: dict, titles: list)
│   ├── year.py             # year extraction
│   ├── files.py            # discover + natural-sort audio files
│   └── writer.py           # format detection and mutagen tag writing
└── tests/
    ├── fixtures/           # tiny silent MP3 and M4A files, sample tag files
    ├── test_tagfile.py
    ├── test_year.py
    ├── test_files.py
    └── test_writer.py
```

## Plan

### Phase 1: Project Setup
- Create `pyproject.toml`, package skeleton, and a virtual environment.
- Add mutagen and pytest; add a `.gitignore` for Python.

### Phase 2: Tag File Parser
- Implement `tagfile.py`: header parsing, key validation, title list.
- Tests: normal file, comments, missing blank line, unknown key, empty title section, UTF-8 titles.

### Phase 3: Year Extraction
- Implement `year.py` with an extract function.
- Tests: `Title 1977`, `Title (1977)`, `Title - 1977`, `Title [1977]`, no year, a title that is itself a number.

### Phase 4: File Discovery
- Implement `files.py`: extension filter, hidden-file skip, natural sort.
- Tests: mixed-case extensions, unpadded numbers, ignored files.

### Phase 5: Tag Writer
- Implement `writer.py` for MP3 (ID3) and M4A (MP4), including track numbers.
- Tests: write to fixture copies in a temp dir, read back with mutagen, confirm existing artwork is kept.

### Phase 6: CLI and Dry Run
- Wire everything together in `cli.py`; add `--dry-run` output as a readable table.
- Validate everything first, then write.
- Manual test on a real 30 Days of Dead download, then import into Apple Music to confirm tags display correctly.

### Phase 7: Documentation
- README with installation, usage, and a sample tag file.

## Open Questions

- 30 Days of Dead titles sometimes end with a full date (e.g. `5/8/77`). Should two-digit-year dates be recognized too?
- Should the program also rename files (e.g. `01 Scarlet Begonias.mp3`), or only tag them? (Current plan: tag only.)
- Is album artwork wanted (e.g. a `cover.jpg` in the folder applied to every file)?

