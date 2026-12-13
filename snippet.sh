# Default: scan + write a drop-in genres.xml + print a mapping report
python xmltv2kodi.py your_epg.xml

# Also rewrite the EPG, replacing each <category> with the canonical Kodi name
python xmltv2kodi.py your_epg.xml --rewrite out.xml

# Options
  -o FILE      custom output for genres.xml (default: genres.xml)
  --csv FILE   export a CSV report of every mapping
  --include-genre   also read <genre> elements, not just <category>