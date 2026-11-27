# Audio File Tagger

This program adds tag metadata to existing MP3/AAC files in a given folder. Tag values are taken from a text file. Its main purpose is to tag files downloaded from [30 Days of Dead](https://www.dead.net/30daysofdead) before importing them into Apple's Music app.

It sets the title, artist, album, genre, year, track number and album artwork, and it checks everything before changing any file.

## Installation

You need [uv](https://docs.astral.sh/uv/). uv downloads Python 3.14 itself if you don't have it.

From the project folder, install the `audio-file-tagger` command:

```sh
uv tool install .
```

After changing the code, reinstall with `uv tool install --reinstall .`. To run it from the project without installing, use `uv run audio-file-tagger …` instead.

## Usage

```
audio-file-tagger [options] TAGFILE [FOLDER]
```

### Quick Start

1. Put the downloaded audio files in a folder, along with the cover image (named `cover.jpg`, `cover.jpeg` or `cover.png`) and a tag file (see below).
2. Do a dry run to check that each title lines up with the right file:
   ```sh
   audio-file-tagger -dy "30 Days of Dead 2026/Track List.txt"
   ```
3. If it looks right, tag the files:
   ```sh
   audio-file-tagger -y "30 Days of Dead 2026/Track List.txt"
   ```
4. Import the folder into Apple Music.

### Sample Tag File

```
Artist: Grateful Dead
Album: 30 Days of Dead 2026
Album Artist: Grateful Dead
Genre: Rock

The Wheel>Terrapin Station • Philadelphia, PA, The Spectrum • April 22, 1977
Dark Star • San Francisco, CA, Family Dog at the Great Highway • August 30, 1969
He's Gone>Truckin'>The Other One • Chicago, IL, International Amphitheatre • February 19, 1973
```

The lines before the blank line apply to every file. After it comes one title per file, in the same order as the files sorted by name.

### Sample Output

The dry run (`-d`) shows what will be written:

```
Folder:       30 Days of Dead 2026
Artist:       Grateful Dead
Album:        30 Days of Dead 2026
Album Artist: Grateful Dead
Genre:        Rock
Artwork:      30 Days of Dead 2026/cover.jpeg

#    File                                     Title                                                                                           Year
---  ---------------------------------------  ----------------------------------------------------------------------------------------------  ----
1/3  day01_bbnPVlvaccVYFaQ_wheel_station.mp3  The Wheel>Terrapin Station • Philadelphia, PA, The Spectrum • April 22, 1977                    1977
2/3  day02_cdQwdQxspvhvSIJ_star_family.mp3    Dark Star • San Francisco, CA, Family Dog at the Great Highway • August 30, 1969                1969
3/3  day03_CeioWteLHkHdPPE_gone_gone.mp3      He's Gone>Truckin'>The Other One • Chicago, IL, International Amphitheatre • February 19, 1973  1973

Dry run: no files were changed.
```

Without `-d`, it tags the files:

```
Tagged day01_bbnPVlvaccVYFaQ_wheel_station.mp3: The Wheel>Terrapin Station • Philadelphia, PA, The Spectrum • April 22, 1977
Tagged day02_cdQwdQxspvhvSIJ_star_family.mp3: Dark Star • San Francisco, CA, Family Dog at the Great Highway • August 30, 1969
Tagged day03_CeioWteLHkHdPPE_gone_gone.mp3: He's Gone>Truckin'>The Other One • Chicago, IL, International Amphitheatre • February 19, 1973
Tagged 3 of 3 file(s) with artwork cover.jpeg.
```

### Options

| Argument / Option | Meaning |
|---|---|
| `TAGFILE` | Path to the text file with tag values and titles |
| `FOLDER` | Folder with the audio files (default: the folder that holds `TAGFILE`) |
| `-y`, `--year-from-title` | Take the Year tag from a year or date at the end of each title |
| `-d`, `--dry-run` | Print the planned file → tag mapping without writing anything. With `-y`, a year marked `(header)` means the title had no year and the tag file's `Year:` was used; `-` means the title had no year and there's no `Year:`, so any existing year will be cleared |
| `--no-track-numbers` | Don't set track number / total (they are set by default) |
| `--no-artwork` | Don't apply album artwork, even if a cover image is found |
| `--version` | Show the version |
| `-h`, `--help` | Show help |

### Tag File Format

- **Header section:** `Key: Value` lines up to the first blank line. Keys ignore case and spaces (`album artist`, `AlbumArtist`). Lines beginning with `#` are comments. Blank lines before the header are ignored.
- **Supported keys:** Artist, Album, Album Artist, Genre, Year, Composer, Comment, Disc, Artwork. An unknown key is an error, so typos are caught rather than silently ignored.
- **Header checks:** a repeated key or an empty value is an error. `Year` must be a four-digit year (`19xx`/`20xx`), and `Disc` must be `n` or `n/total`. Errors give the line number.
- **Artwork key:** the path to a JPEG or PNG image, relative to the tag file (see [Album Artwork](#album-artwork)). Without it, a cover image in the folder is used.
- **Titles section:** one title per non-blank line after the blank line. Leading/trailing whitespace is trimmed; blank lines in this section are ignored.
- The file is read as UTF-8 (with BOM tolerated) so titles with non-ASCII characters work.

### Tips

- **Artwork not showing in Apple Music?** Apple Music remembers artwork from when a track was first imported. Remove the tracks from your library and import them again.
- **Raw `.aac` files** can't hold tags, so the program stops if it finds one. Convert them to `.m4a` first, without re-encoding:
  ```sh
  ffmpeg -i input.aac -c copy output.m4a
  ```
- **Wrong title on a file?** The number of titles must match the number of files, but the program can't tell if they're in the wrong order. Check the dry run before tagging.

## Technical Description

### Dependencies

- **Python 3.14** (pinned in `.python-version`; standard library: `argparse`, `pathlib`, `re`, `dataclasses`)
- **[mutagen](https://mutagen.readthedocs.io/)**: the only third-party dependency. It reads and writes ID3 tags (MP3) and MP4 atoms (AAC in `.m4a`/`.mp4` containers) without re-encoding the audio.
- **pytest** for tests (dev dependency group only)

### Development with uv

The project is managed with [uv](https://docs.astral.sh/uv/) as a packaged app (`src/` layout, `uv_build` backend). uv creates and manages `.venv/` and `uv.lock`; there's no need to activate the environment by hand.

| Task | Command |
|---|---|
| Set up or sync the environment | `uv sync` |
| Run the tests | `uv run pytest` |
| Run the program from the project | `uv run audio-file-tagger TAGFILE [FOLDER]` |
| Install it as a command | `uv tool install .` (re-run with `--reinstall` after changes) |

`uv.lock` is committed so the environment is reproducible; `.venv/` is in `.gitignore`. The original development plan is in [PLAN.md](PLAN.md).

### Year Extraction

With `--year-from-title`, the end of each title is checked against two patterns, in this order. Either may be wrapped in matching `()` or `[]` and preceded by a separator such as `-` or `,`. Implemented in `year.py` as `extract_year(title)`.

1. **Date with a short or full year:** month, day and year separated by `/`, `-` or `.` (the same separator both times), e.g. `5/8/77`, `5-8-77`, `05.08.1977`, `5/8/1977`.
2. **Four-digit year on its own:** `19xx` or `20xx`, e.g. `Title 1977`, `Title (1977)`, `Title • April 22, 1977`.

- A two-digit year is expanded with a pivot: `00`–`29` → `20xx`, `30`–`99` → `19xx`. This covers the Grateful Dead's 1965–1995 era and recent releases.
- Month and day are only checked for being in range (1–12, 1–31) so a title ending in something like `20/40/77` isn't read as a date. Such a title gets no year from the title. Only the year is used for the tag.
- The year or date must be separated from the song name by a space or separator (`Song21977` and `Song 125/8/77` don't match), and there must be a song name before it (a title that is just `1999` has no year).
- A two-digit year on its own (`Song 77`) isn't recognized.
- If a pattern matches, the year becomes that file's Year tag, overriding any `Year:` in the header.
- If it doesn't match, the header Year is used and a warning is printed. With no header Year, any existing year in the file is cleared (so a stale download year doesn't linger), again with a warning.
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
- MP3 files are saved as ID3v2.3, which Apple Music reads most reliably: text is stored as UTF-16 and v2.4-only frames are converted (e.g. the year is written as `TYER`). v2.4 frames with no v2.3 equivalent, such as sort order (`TSOP`, `TSOA`, `TSOT`) and ReplayGain (`RVA2`), are kept as they are, as iTunes does; only `ASPI`, `SEEK` and `SIGN`, which describe the old file layout, are dropped. Files with no tag get a new one.
- Only the fields the program sets are changed; other existing tags are kept. For MP3, Comment replaces every comment with no description (in any language), so iTunes' own named comments (e.g. `iTunNORM`) survive.
- When artwork is applied, it replaces any existing front cover (other MP3 picture types such as a back cover are kept; one with an empty description, which the new front cover would otherwise overwrite, is given a description named after its type, such as `Back Cover`); when no artwork is applied, existing artwork is left alone.
- The MP3 artwork frame (`APIC`) is written the way iTunes writes it: Latin-1 encoding with an empty description. Apple Music doesn't show artwork whose frame uses UTF-16, even though Finder and other taggers do.
- Raw `.aac` (ADTS) files can't hold MP4 tags. The program reports them as unsupported and stops before writing anything. Skipping them instead would shift every later title onto the wrong file.
- The program only tags files; it never renames or moves them.

### Album Artwork

The same image is embedded in every file. It is found as follows:

1. If the tag file has an `Artwork:` key, that image is used. A relative path is relative to the tag file's folder; absolute paths and `~` also work. If the file doesn't exist or isn't a JPEG or PNG, it's an error.
2. Otherwise, the program looks in `FOLDER` for `cover.jpg`, `cover.jpeg`, `cover.png`, `folder.jpg` or `folder.png` (case-insensitive) and uses the first one found, in that order. A cover file that turns out not to be a JPEG or PNG is also an error rather than being skipped.
3. If none is found, no artwork is applied and existing artwork is left alone.

`--no-artwork` skips all of this. The image type is detected from the file's first bytes, not its extension, and passed to mutagen with the right MIME type (`image/jpeg` or `image/png`). Images are embedded as is, without resizing.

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
├── LICENSE                 # MIT license
├── README.md               # this file
├── PLAN.md                 # original requirements and development plan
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
    ├── fixtures/           # tiny silent MP3, M4A and raw AAC files; small JPEG/PNG
    ├── test_cli.py
    ├── test_tagfile.py
    ├── test_year.py
    ├── test_files.py
    ├── test_artwork.py
    └── test_writer.py
```

## License

MIT — see [LICENSE](LICENSE).
