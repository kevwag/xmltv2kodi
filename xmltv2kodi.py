#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
xmltv2kodi.py - Parse an XMLTV EPG file and convert its free-text genres to
Kodi-compatible values (the DVB genre IDs used by pvr.iptvsimple / Kodi PVR).

What it does
------------
1. Parses an XMLTV file (<tv> ... <programme> ... <category>...</category>).
2. Collects every unique <category> (optionally <genre>) value.
3. Maps each one to a canonical Kodi DVB genre ID using an ordered,
   keyword-based rule table (specific -> general).
4. Emits, by default, a drop-in  genres.xml  mapping file that you can place in:

       userdata/addon_data/pvr.iptvsimple/genres.xml

   so pvr.iptvsimple colour-codes / categorises your EPG correctly.

Other outputs (see --help):
   --rewrite OUT.xml   write a copy of the EPG with each <category> replaced by
                       the canonical Kodi genre name
   --csv OUT.csv       write a report: original category, kodi id, kodi name
   --unmatched         list categories that could not be mapped (to add rules)

The rule table (RULES below) is intentionally editable - extend it for any
category strings your particular feed uses.
"""

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, Counter

# ---------------------------------------------------------------------------
# Canonical Kodi DVB genre table  (id -> name)
# Source: pvr.iptvsimple resources/data/genres/kodiDvbGenres.xml
#         (ETSI EN 300 468 - the first nibble is the genre, the last the subtype)
# ---------------------------------------------------------------------------
KODI_GENRES = {
    0x10: "General Movie / Drama",
    0x11: "Detective / Thriller",
    0x12: "Adventure / Western / War",
    0x13: "Science Fiction / Fantasy / Horror",
    0x14: "Comedy",
    0x15: "Soap / Melodrama / Folkloric",
    0x16: "Romance",
    0x17: "Serious / Classical / Religious / Historical Movie / Drama",
    0x18: "Adult Movie / Drama",

    0x20: "News / Current Affairs",
    0x21: "News / Weather Report",
    0x22: "News Magazine",
    0x23: "Documentary",
    0x24: "Discussion / Interview / Debate",

    0x30: "Show / Game Show",
    0x31: "Game Show / Quiz / Contest",
    0x32: "Variety Show",
    0x33: "Talk Show",

    0x40: "Sports",
    0x41: "Special Event",
    0x42: "Sport Magazine",
    0x43: "Football",
    0x44: "Tennis / Squash",
    0x45: "Team Sports",
    0x46: "Athletics",
    0x47: "Motor Sport",
    0x48: "Water Sport",
    0x49: "Winter Sports",
    0x4A: "Equestrian",
    0x4B: "Martial Sports",

    0x50: "Children's / Youth Programmes",
    0x51: "Pre-school Children's Programmes",
    0x52: "Entertainment Programmes for 6 to 14",
    0x53: "Entertainment Programmes for 10 to 16",
    0x54: "Informational / Educational / School Programme",
    0x55: "Cartoons / Puppets",

    0x60: "Music / Ballet / Dance",
    0x61: "Rock / Pop",
    0x62: "Serious / Classical Music",
    0x63: "Folk / Traditional Music",
    0x64: "Jazz",
    0x65: "Musical / Opera",
    0x66: "Ballet",

    0x70: "Arts / Culture",
    0x71: "Performing Arts",
    0x72: "Fine Arts",
    0x73: "Religion",
    0x74: "Popular Culture / Traditional Arts",
    0x75: "Literature",
    0x76: "Film / Cinema",
    0x77: "Experimental Film / Video",
    0x78: "Broadcasting / Press",
    0x79: "New Media",
    0x7A: "Arts / Culture Magazines",
    0x7B: "Fashion",

    0x80: "Social / Political / Economics",
    0x81: "Magazines / Reports / Documentary",
    0x82: "Economics / Social Advisory",
    0x83: "Remarkable People",

    0x90: "Education / Science / Factual",
    0x91: "Nature / Animals / Environment",
    0x92: "Technology / Natural Sciences",
    0x93: "Medicine / Physiology / Psychology",
    0x94: "Foreign Countries / Expeditions",
    0x95: "Social / Spiritual Sciences",
    0x96: "Further Education",
    0x97: "Languages",

    0xA0: "Leisure / Hobbies",
    0xA1: "Tourism / Travel",
    0xA2: "Handicraft",
    0xA3: "Motoring",
    0xA4: "Fitness and Health",
    0xA5: "Cooking",
    0xA6: "Advertisement / Shopping",
    0xA7: "Gardening",

    0xB0: "Special Characteristics",
    0xB1: "Original Language",
    0xB2: "Black and White",
    0xB3: "Unpublished",
    0xB4: "Live Broadcast",
}

# ---------------------------------------------------------------------------
# Mapping rules. Each entry is (keywords, kodi_genre_id).
# Rules are evaluated in order - the FIRST match wins - so keep specific
# entries above general ones. Add your own feed's category strings here.
# A keyword with a space is matched as a phrase; a single word is matched on
# whole-word boundaries (so "art" will not match inside "party").
# ---------------------------------------------------------------------------
RULES = [
    # --- Sports (specific first) ------------------------------------------
    (("formula 1", "f1", "motorsport", "motor sport", "car racing", "drag racing",
      "moto gp", "nascar", "racing"), 0x47),                       # Motor Sport
    (("football", "soccer"), 0x43),                                # Football
    (("tennis", "squash"), 0x44),                                  # Tennis / Squash
    (("rugby", "cricket", "baseball", "basketball", "hockey", "ice hockey",
      "handball", "volleyball", "netball", "field hockey", "lacrosse",
      "water polo"), 0x45),                                       # Team Sports
    (("athletics", "track and field", "gymnastics"), 0x46),        # Athletics
    (("swimming", "sailing", "rowing", "canoe", "kayak", "surfing"), 0x48),  # Water Sport
    (("skiing", "snowboard", "bobsleigh", "luge", "figure skating",
      "winter sports"), 0x49),                                    # Winter Sports
    (("equestrian", "horse racing", "polo"), 0x4A),               # Equestrian
    (("martial arts", "boxing", "wrestling", "mma", "karate", "judo",
      "taekwondo", "ufc"), 0x4B),                                 # Martial Sports
    (("sport magazine", "sports news", "highlights", "sports talk"), 0x42),   # Sport Magazine
    (("sports", "sport"), 0x40),                                  # Sports (generic)

    # --- Documentary (lives in the News block in DVB) ---------------------
    (("documentary", "docuseries"), 0x23),

    # --- Movie / Drama (specific first) -----------------------------------
    (("detective", "thriller", "crime", "mystery", "noir", "true crime"), 0x11),
    (("adventure", "western", "war"), 0x12),
    (("science fiction", "sci-fi", "fantasy", "horror", "supernatural"), 0x13),
    (("comedy", "sitcom"), 0x14),
    (("soap opera", "telenovela", "melodrama", "soap"), 0x15),
    (("romance", "romantic"), 0x16),
    (("historical", "period drama", "classic film"), 0x17),
    (("adult", "pornography", "xxx"), 0x18),

    # --- News (specific first) --------------------------------------------
    (("weather report", "weather forecast"), 0x21),
    (("news magazine",), 0x22),
    (("interview", "debate", "discussion", "panel show", "talk back"), 0x24),
    (("news", "bulletin", "current affairs", "headlines", "world news"), 0x20),

    # --- Show --------------------------------------------------------------
    (("game show", "quiz", "contest", "competition"), 0x31),
    (("variety show", "variety"), 0x32),
    (("talk show", "chat show", "talk"), 0x33),
    (("reality tv", "reality", "dating show", "survival", "talent show"), 0x30),

    # --- Children / Youth --------------------------------------------------
    (("preschool", "pre-school", "toddler", "baby"), 0x51),
    (("cartoon", "animation", "animated", "puppet", "anime"), 0x55),
    (("children", "kids", "kid", "family entertainment", "youth"), 0x50),

    # --- Music (specific first) -------------------------------------------
    (("classical music", "serious music"), 0x62),
    (("rock", "pop music", "pop"), 0x61),
    (("folk", "traditional music", "country music", "bluegrass"), 0x63),
    (("jazz",), 0x64),
    (("opera", "musical"), 0x65),
    (("ballet", "dance"), 0x66),
    (("music", "concert"), 0x60),

    # --- Arts / Culture ----------------------------------------------------
    (("fine art", "painting", "sculpture", "photography", "art exhibition"), 0x72),
    (("theatre", "theater", "stage play", "performing arts"), 0x71),
    (("religion", "religious", "faith", "church", "worship"), 0x73),
    (("literature", "book", "novel", "poetry"), 0x75),
    (("fashion", "beauty", "style", "makeup"), 0x7B),
    (("arts", "culture", "art"), 0x70),

    # --- Social / Political / Economics -----------------------------------
    (("politics", "political", "government", "election", "parliament"), 0x80),
    (("economics", "business", "finance", "economy", "markets", "money"), 0x82),
    (("magazine", "report"), 0x81),

    # --- Education / Science / Factual ------------------------------------
    (("nature", "animals", "wildlife", "environment", "planet earth"), 0x91),
    (("technology", "tech", "computing", "space", "physics", "chemistry",
      "invention"), 0x92),
    (("fitness", "workout", "yoga", "exercise", "pilates"), 0xA4),  # Leisure fitness first
    (("health", "medicine", "medical", "psychology", "wellness"), 0x93),
    (("languages", "language learning", "foreign languages"), 0x97),
    (("education", "educational", "science", "factual", "learning"), 0x90),

    # --- Leisure / Hobbies -------------------------------------------------
    (("tourism", "travel"), 0xA1),
    (("cooking", "food", "cuisine", "culinary", "recipe", "baking"), 0xA5),
    (("gardening", "diy", "home improvement", "crafts", "handicraft", "making"), 0xA7),
    (("motoring", "automotive", "car review", "cars"), 0xA3),
    (("shopping", "advertisement", "commercial"), 0xA6),

    # --- Special -----------------------------------------------------------
    (("live broadcast", "live event", "live now"), 0xB4),

    # --- Movie / Drama generic (catch-all, kept near the end) -------------
    (("movie", "film", "cinema", "series", "drama", "episode", "feature"), 0x10),
]

# ---------------------------------------------------------------------------
# Matching helpers
# ---------------------------------------------------------------------------
_NORM_RE = re.compile(r"[^a-z0-9]+")


def _norm(text):
    """lowercase + collapse to alnum tokens separated by single spaces."""
    return _NORM_RE.sub(" ", text.lower()).strip()


def _compile_rules():
    compiled = []
    for keywords, gid in RULES:
        patterns = []
        for kw in keywords:
            k = _norm(kw)
            if " " in k:                       # phrase -> anchored substring
                patterns.append(re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])"))
            else:                              # single word -> whole-word match
                patterns.append(re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])"))
        compiled.append((patterns, gid))
    return compiled


_RULES_C = _compile_rules()


def map_category(text):
    """Return (kodi_id, kodi_name) for a category string, or (None, None)."""
    if not text:
        return None, None
    n = _norm(text)
    if not n:
        return None, None
    for patterns, gid in _RULES_C:
        for p in patterns:
            if p.search(n):
                return gid, KODI_GENRES[gid]
    return None, None


# ---------------------------------------------------------------------------
# XMLTV parsing
# ---------------------------------------------------------------------------
def parse_xmltv(path, include_genre=False):
    """Return (unique_categories OrderedDict text->count, total_programmes)."""
    cats = Counter()
    nprog = 0
    tags = {"category"} | ({"genre"} if include_genre else set())

    # iterparse keeps memory low on large guide files
    for event, elem in ET.iterparse(path, events=("end",)):
        if elem.tag != "programme":
            continue
        nprog += 1
        seen_here = set()
        for child in elem:
            if child.tag in tags and child.text:
                val = child.text.strip()
                if val and val not in seen_here:
                    cats[val] += 0          # ensure key exists (count distinct)
                    seen_here.add(val)
        elem.clear()

    # count how many programmes each category appears on (distinct per programme)
    return cats, nprog


def collect_categories(path, include_genre=False):
    """Return OrderedDict original_text -> number of programmes it appears on."""
    counter = Counter()
    tags = {"category"} | ({"genre"} if include_genre else set())
    for event, elem in ET.iterparse(path, events=("end",)):
        if elem.tag != "programme":
            continue
        seen_here = set()
        for child in elem:
            if child.tag in tags and child.text:
                val = child.text.strip()
                if val and val not in seen_here:
                    counter[val] += 1
                    seen_here.add(val)
        elem.clear()
    # preserve first-seen order
    ordered = OrderedDict()
    for k, v in counter.items():
        ordered[k] = v
    return ordered


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------
def write_genres_xml(mapping, path):
    """mapping: OrderedDict original_text -> (kodi_id or None, kodi_name)."""
    lines = [
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
        "<!--",
        "  genres.xml - generated by xmltv2kodi.py for pvr.iptvsimple / Kodi PVR.",
        "  Place this file in: userdata/addon_data/pvr.iptvsimple/genres.xml",
        "  Each <category> string from your EPG is mapped to a Kodi DVB genreId.",
        "  Categories that could not be mapped are listed as comments at the bottom.",
        "-->",
        "<genres>",
        '  <name>Kodi DVB Genres (generated from XMLTV categories)</name>',
    ]
    unmatched = []
    for text, (gid, name) in mapping.items():
        if gid is None:
            safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            unmatched.append(safe)
            continue
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append('  <!-- %s -->' % safe)
        lines.append('  <genre genreId="0x%02X">%s</genre>' % (gid, name))

    if unmatched:
        lines.append("")
        lines.append("  <!-- UNMATCHED categories - add rules in xmltv2kodi.py or map manually -->")
        for u in unmatched:
            lines.append("  <!--   %s -->" % u)

    lines.append("</genres>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return len(unmatched)


def write_csv(mapping, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["original_category", "kodi_genre_id", "kodi_genre_name"])
        for text, (gid, name) in mapping.items():
            gid_s = ("0x%02X" % gid) if gid is not None else ""
            w.writerow([text, gid_s, name or "(unmatched)"])


def rewrite_xmltv(in_path, out_path, include_genre=False):
    """Write a copy of the EPG with each <category>/<genre> replaced by the
    canonical Kodi genre name (only when a mapping was found)."""
    tags = {"category"} | ({"genre"} if include_genre else set())
    tree = ET.parse(in_path)
    root = tree.getroot()
    changed = 0
    for prog in root.iter("programme"):
        for child in prog:
            if child.tag in tags and child.text:
                val = child.text.strip()
                gid, name = map_category(val)
                if name:
                    child.text = name
                    changed += 1
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    return changed


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Convert XMLTV EPG genres to Kodi-compatible DVB genre values.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("What it does", 1)[0])
    ap.add_argument("epg", help="path to the XMLTV .xml/.xtm EPG file")
    ap.add_argument("-o", "--output", default="genres.xml",
                    help="output path for the genres.xml mapping file (default: genres.xml)")
    ap.add_argument("--include-genre", action="store_true",
                    help="also map <genre> elements, not just <category>")
    ap.add_argument("--rewrite", metavar="OUT.XML",
                    help="write a copy of the EPG with categories replaced by Kodi names")
    ap.add_argument("--csv", metavar="OUT.CSV", help="write a CSV report of all mappings")
    ap.add_argument("--unmatched", action="store_true",
                    help="print only the categories that could not be mapped")
    args = ap.parse_args(argv)

    cats = collect_categories(args.epg, args.include_genre)
    if not cats:
        print("No <category>%s elements found in %s" %
              ("/<genre>" if args.include_genre else "", args.epg), file=sys.stderr)
        return 1

    mapping = OrderedDict()
    for text in cats:
        gid, name = map_category(text)
        mapping[text] = (gid, name)

    matched = sum(1 for g, _ in mapping.values() if g is not None)

    # default: write the drop-in genres.xml
    n_unmatched = write_genres_xml(mapping, args.output)

    if args.csv:
        write_csv(mapping, args.csv)
        print("CSV report written to %s" % args.csv)

    if args.rewrite:
        changed = rewrite_xmltv(args.epg, args.rewrite, args.include_genre)
        print("Rewritten EPG written to %s (%d categories normalised)" % (args.rewrite, changed))

    if args.unmatched:
        for text, (gid, _) in mapping.items():
            if gid is None:
                print(text)
        return 0

    # summary table
    print("Scanned %s" % args.epg)
    print("Unique categories : %d   matched: %d   unmatched: %d" %
          (len(mapping), matched, n_unmatched))
    print("genres.xml written to: %s" % args.output)
    print("-" * 78)
    hdr = "%-34s %-8s %s" % ("CATEGORY", "KODI_ID", "KODI GENRE")
    print(hdr)
    print("-" * 78)
    for text, (gid, name) in mapping.items():
        t = text if len(text) <= 34 else text[:31] + "..."
        gid_s = ("0x%02X" % gid) if gid is not None else "--"
        print("%-34s %-8s %s" % (t, gid_s, name or "(unmatched)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
