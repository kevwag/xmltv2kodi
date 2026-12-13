# xmltv2kodi by Kevwag #
## A single-file, dependency-free Python script (stdlib only) that parses an XMLTV EPG file and converts its genres to Kodi-compatible values. ##

Why it's "Kodi compatible": it maps to the official Kodi DVB genre table — the same genreId set used by pvr.iptvsimple (kodiDvbGenres.xml, sourced from the ETSI EN 300 468 standard) and read by Kodi's EpgGenre parser. So the output is exactly what Kodi understands for categorization and colour-coding.

## Usage ##

#### Default:- scan + write a drop-in genres.xml + print a mapping report: ####

python.exe xmltv2kodi.py your_epg.xml

#### Also rewrite the EPG, replacing each <category> with the canonical Kodi name: ####

python xmltv2kodi.py your_epg.xml --rewrite out.xml

#### Options: ####

  -o FILE      custom output for genres.xml (default: genres.xml)
	
  --csv FILE   export a CSV report of every mapping
	
  --include-genre   also read <genre> elements, not just <category>

## What it produces ##
genres.xml — a ready-to-drop-in file for userdata/addon_data/pvr.iptvsimple/. Each unique <category> from your feed becomes a <genre genreId="0xNN">…</genre> line (the exact format Kodi's parser accepts). Unmapped categories are listed as comments at the bottom so you know what to fix.
Report — a table of every category → KODI_ID + canonical name, with matched/unmatched counts.
(optional) rewritten EPG — same file back out with <category> text normalised to the canonical Kodi names.
## How matching works ##
Normalises each category (lowercase, punctuation→spaces), then runs an ordered keyword/phrase table (most-specific → most-general, e.g. Football before generic Sport, Classical Music before bare Music) using word-boundary regexes so art won't match party.
First hit wins; anything unmatched is reported rather than guessed — you can extend the RULES list at the top of the script (each entry is just (keywords…, 0xNN)).
