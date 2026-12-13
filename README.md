# xmltv2kodi

A single-file, dependency-free Python script that parses an XMLTV EPG file and converts its free-text genres to **Kodi-compatible DVB genre values**.

---

## Why "Kodi compatible"?

The script maps every `<category>` (and optionally `<genre>`) string in your EPG to the official **Kodi DVB genre table** — the same `genreId` set used by [`pvr.iptvsimple`](https://github.com/kodi-pvr/pvr.iptvsimple) (`kodiDvbGenres.xml`, sourced from the [ETSI EN 300 468](https://www.etsi.org/standards) standard) and read by Kodi's `EpgGenre` parser.

The output is exactly what Kodi understands for **categorisation** and **colour-coding** of EPG entries.

---

## Requirements

- **Python 3.x** (standard library only — no third-party packages needed)
- An XMLTV-format EPG file (`.xml` or `.xtm`)

---

## Quick Start

```bash
# Scan your EPG, write a drop-in genres.xml, and print a mapping report
python xmltv2kodi.py your_epg.xml
```

That's it. You'll get:

1. A `genres.xml` file ready to place in your Kodi profile.
2. A console report showing every category → genre ID mapping.

---

## Usage

```
python xmltv2kodi.py EPG [options]
```

### Arguments

| Argument | Description |
|----------|-------------|
| `epg` | Path to the XMLTV `.xml`/`.xtm` EPG file |

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `-o`, `--output` FILE | `genres.xml` | Output path for the genres mapping file |
| `--include-genre` | off | Also map `<genre>` elements, not just `<category>` |
| `--rewrite` OUT.XML | — | Write a copy of the EPG with categories replaced by canonical Kodi names |
| `--csv` OUT.CSV | — | Write a CSV report of all mappings (original category, Kodi ID, Kodi name) |
| `--unmatched` | off | Print only the categories that could **not** be mapped (useful for adding rules) |

### Examples

```bash
# Basic: generate genres.xml + console report
python xmltv2kodi.py my_guide.xml

# Custom output filename
python xmltv2kodi.py my_guide.xml -o /path/to/custom_genres.xml

# Include <genre> elements in the scan
python xmltv2kodi.py my_guide.xml --include-genre

# Rewrite the EPG with canonical Kodi category names
python xmltv2kodi.py my_guide.xml --rewrite clean_guide.xml

# Export a CSV report of all mappings
python xmltv2kodi.py my_guide.xml --csv mapping_report.csv

# Only show unmatched categories (to add new rules)
python xmltv2kodi.py my_guide.xml --unmatched

# Combine options
python xmltv2kodi.py my_guide.xml --include-genre --rewrite out.xml --csv report.csv
```

---

## What It Produces

### 1. `genres.xml` (default)

A ready-to-drop-in mapping file for **pvr.iptvsimple / Kodi PVR**.

Place it at:

```
userdata/addon_data/pvr.iptvsimple/genres.xml
```

Each unique `<category>` from your feed becomes a `<genre genreId="0xNN">…</genre>` line in the exact format Kodi's parser accepts. Unmapped categories are listed as XML comments at the bottom so you know what still needs rules.

**Example output:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<genres>
  <name>Kodi DVB Genres (generated from XMLTV categories)</name>
  <!-- News -->
  <genre genreId="0x20">News / Current Affairs</genre>
  <!-- Drama -->
  <genre genreId="0x10">General Movie / Drama</genre>
  <!-- Football -->
  <genre genreId="0x43">Football</genre>
  <!-- Documentary -->
  <genre genreId="0x28">Documentary</genre>
  <!-- Children -->
  <genre genreId="0x50">Children's / Youth Programmes</genre>

  <!-- Unmapped categories (add rules for these):
       - "Late Night Special"
       - "Viewer Phone-in"
  -->
</genres>
```

### 2. Console Report

A table printed to stdout showing every category, its matched Kodi genre ID and canonical name, plus summary counts:

```
Category                    Kodi ID   Kodi Name
---------------------------- --------- ----------------------------------
News                        0x20      News / Current Affairs
Drama                       0x10      General Movie / Drama
Football                    0x43      Football
Documentary                 0x28      Documentary
Late Night Special          --        (unmatched)

Total: 5 categories | 4 matched | 1 unmatched
```

### 3. Rewritten EPG (`--rewrite`)

A copy of your original EPG file with every `<category>` text replaced by the canonical Kodi genre name. Useful if you want to normalise your feed before importing.

### 4. CSV Report (`--csv`)

A spreadsheet-friendly export with columns: `original_category`, `kodi_genre_id`, `kodi_genre_name`. Handy for auditing or adding rules.

---

## How the Mapping Works

The script uses an ordered, keyword-based rule table (`RULES` in the source). Rules are evaluated **top to bottom** — the first match wins. Specific entries sit above general ones:

```python
RULES = [
    # Sports (specific first)
    (("formula 1", "f1", "motorsport", ...), 0x47),   # Motor Sport
    (("football", "soccer"),                    0x43), # Football
    (("rugby", "cricket", "baseball", ...),     0x45), # Team Sports
    ...
]
```

- A **multi-word** keyword is matched as a phrase (case-insensitive).
- A **single word** is matched on whole-word boundaries, so `"art"` won't match inside `"party"`.

### Adding Your Own Rules

Open `xmltv2kodi.py` and edit the `RULES` list. For example, to map a feed that uses `"True Crime"`:

```python
(("true crime", "crime documentary"), 0x11),  # Detective / Thriller
```

Place it **above** any broader rule that might also match (e.g. before the generic `"crime"` entry).

---

## Kodi DVB Genre Reference

The full set of genre IDs used is from [pvr.iptvsimple's kodiDvbGenres.xml](https://github.com/kodi-pvr/pvr.iptvsimple/blob/master/resources/data/genres/kodiDvbGenres.xml), based on ETSI EN 300 468. A few examples:

| ID | Name |
|----|------|
| `0x10` | General Movie / Drama |
| `0x11` | Detective / Thriller |
| `0x12` | Adventure / Western / War |
| `0x14` | Comedy |
| `0x20` | News / Current Affairs |
| `0x28` | Documentary |
| `0x40` | Sports |
| `0x43` | Football |
| `0x50` | Children's / Youth Programmes |
| `0x55` | Cartoons / Puppets |

---

## License

MIT