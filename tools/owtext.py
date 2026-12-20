"""Shared helpers for the Old World Finnish translation tools.

Covers: locating and classifying the game's text files, reading them, a small
gettext PO reader/writer, and parsing of Old World text markup.
"""
import glob
import os
import re
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(ROOT, "source", "Reference", "XML", "Infos")
PO_DIR = os.path.join(ROOT, "translations", "fi")
MOD_STATIC_DIR = os.path.join(ROOT, "mod", "Finnish")
DIST_DIR = os.path.join(ROOT, "dist")

LANG_FIELD = "fi"
OTHER_LANGS = ("es", "de", "fr", "ja", "zh-TW", "ru", "zh-CN", "pt-BR", "ko")
REFERENCE_LANGS = ("de", "ru")  # shown to translators as context

# ---------------------------------------------------------------------------
# File classification
# ---------------------------------------------------------------------------

# DLC / expansion markers found in file names. Order matters: first match wins.
DLC_PATTERNS = [
    (r"-btt\b", "btt"),
    (r"-sap\b", "sap"),
    (r"-wog\b|^text-calamities-", "wog"),
    (r"-eoti\b|^text-eoti\.xml$", "eoti"),
    (r"-hittite", "hittite"),
    (r"-wd\b|^text-wonders-dynasties-", "wd"),
    (r"^text-kush-", "kush"),
]

DLC_NAMES = {
    "base": "Base game",
    "btt": "Behind the Throne (btt)",
    "sap": "The Sacred and the Profane (sap)",
    "wog": "Wrath of Gods / calamities (wog)",
    "eoti": "Empires of the Indus (eoti)",
    "hittite": "Hittite content (hittite)",
    "wd": "Wonders and Dynasties (wd)",
    "kush": "Kush content (kush)",
}

# Base name (DLC marker stripped) -> tier.
TIERS = {
    1: ("Core terminology", [
        "infos", "yield", "unit", "unitTrait", "improvement", "improvementClass",
        "specialistClass", "promotion", "law", "religion", "nation", "family",
        "tribe", "trait", "character", "effectCity", "effectPlayer", "effectUnit",
        "project", "stat", "subject", "relationship", "occurrenceClass",
        "occurrenceLevel",
    ]),
    2: ("UI, rules and system messages", [
        "ui", "game", "helptext", "misc", "miscOptions", "playerOption", "map",
        "hint", "new", "change", "announcements", "audio", "mission",
        "missionResult", "bonus", "achievement", "achievementTitle", "memory",
        "occurrence", "eventCity", "calamities-map", "calamities-misc",
        "wonders-dynasties-misc", "wonders-dynasties-infos",
        "wonders-dynasties-unitTrait", "kush-misc", "eoti",
        # tutorial scenarios (XML/Mods/LearnToPlayN), Q24 a
        "learnToPlay1", "learnToPlay2", "learnToPlay3", "learnToPlay4", "learnToPlay5",
    ]),
    3: ("Event stories", [
        "eventStoryTitle", "eventOption", "eventStory", "project-event",
        "calamities-events", "wonders-dynasties-events",
    ]),
    4: ("Proper names", [
        "name", "cityName", "mapElementNames",
    ]),
    0: ("Not translated / copy as-is", [
        "invariant", "eventEditor", "locked-change", "wonders-dynasties-wd-add",
    ]),
}
BASE_TO_TIER = {b: t for t, (_, bases) in TIERS.items() for b in bases}


def classify(fname):
    """Return (dlc_code, base_name, tier) for a text-*.xml file name."""
    dlc = "base"
    for pat, code in DLC_PATTERNS:
        if re.search(pat, fname):
            dlc = code
            break
    base = fname[len("text-"):-len(".xml")]
    base = re.sub(r"-(btt|sap|wog|eoti|hittite(-2)?|wd)$", "", base)
    tier = BASE_TO_TIER.get(base)
    if tier is None:
        raise ValueError(f"unclassified text file: {fname} (base {base})")
    return dlc, base, tier


def source_files(src=SOURCE_DIR):
    return sorted(glob.glob(os.path.join(src, "text-*.xml")))


TUTORIAL_GLOB = os.path.join(ROOT, "source", "Reference", "XML", "Mods", "LearnToPlay*",
                             "Infos", "text-learnToPlay*.xml")


def in_scope_files(src=SOURCE_DIR):
    """Base-game and DLC files that are translated (tier 1-4), plus the tutorial scenarios."""
    out = []
    for path in source_files(src):
        dlc, _, tier = classify(os.path.basename(path))
        if tier != 0:  # DLC included since Q32 (2026-12-20)
            out.append(path)
    if src == SOURCE_DIR:
        out += sorted(glob.glob(TUTORIAL_GLOB))
    return out


# ---------------------------------------------------------------------------
# Source entries
# ---------------------------------------------------------------------------

class SourceEntry:
    __slots__ = ("ztype", "en", "refs", "official")

    def __init__(self, ztype, en, refs, official):
        self.ztype = ztype
        self.en = en
        self.refs = refs          # {lang: text} for REFERENCE_LANGS
        self.official = official  # True if any official localisation exists


def read_source(path):
    entries = []
    for e in ET.parse(path).getroot().findall("Entry"):
        ztype = (e.findtext("zType") or "").strip()
        en = e.findtext("en-US") or ""
        if not ztype or not en.strip():
            continue
        refs = {l: e.findtext(l) or "" for l in REFERENCE_LANGS}
        official = any((e.findtext(l) or "").strip() for l in OTHER_LANGS)
        entries.append(SourceEntry(ztype, en, refs, official))
    return entries


def is_skipped(fname, entry):
    """Developer/tool strings that no official localisation translates."""
    if entry.official:
        return False
    return entry.ztype.startswith("TOOLS_") or fname == "text-audio.xml"


# ---------------------------------------------------------------------------
# PO files
# ---------------------------------------------------------------------------

class PoEntry:
    def __init__(self, ctx="", msgid="", msgstr=""):
        self.ctx = ctx
        self.msgid = msgid
        self.msgstr = msgstr
        self.translator_comments = []  # "# ..." lines, kept across extracts
        self.extracted_comments = []   # "#. ..." lines, regenerated
        self.references = []           # "#: ..." lines
        self.flags = []                # "#, ..." flags
        self.previous_msgid = None     # "#| msgid ..." for fuzzy entries
        self.obsolete = False

    @property
    def fuzzy(self):
        return "fuzzy" in self.flags

    def set_fuzzy(self, value):
        if value and "fuzzy" not in self.flags:
            self.flags.append("fuzzy")
        if not value and "fuzzy" in self.flags:
            self.flags.remove("fuzzy")


def po_escape(s):
    return (s.replace("\\", "\\\\").replace("\"", "\\\"")
             .replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n"))


_UNESCAPES = {"\\": "\\", "\"": "\"", "t": "\t", "r": "\r", "n": "\n"}


def po_unescape(s):
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            out.append(_UNESCAPES.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _po_string(keyword, value, prefix=""):
    """Format a keyword + string; multi-line values are split after each \\n."""
    if "\n" not in value or value.endswith("\n") and value.count("\n") == 1:
        return [f'{prefix}{keyword} "{po_escape(value)}"']
    lines = [f'{prefix}{keyword} ""']
    parts = value.split("\n")
    for i, part in enumerate(parts):
        piece = part + ("\n" if i < len(parts) - 1 else "")
        if piece:
            lines.append(f'{prefix}"{po_escape(piece)}"')
    return lines


def write_po(path, entries, header):
    lines = []
    lines += _po_string("msgid", "")
    lines.append('msgstr ""')
    for h in header:
        lines.append(f'"{po_escape(h)}\\n"')
    lines.append("")
    for e in entries:
        prefix = "#~ " if e.obsolete else ""
        lines += [f"# {c}" if c else "#" for c in e.translator_comments]
        lines += [f"#. {c}" for c in e.extracted_comments]
        lines += [f"#: {r}" for r in e.references]
        if e.flags:
            lines.append("#, " + ", ".join(e.flags))
        if e.previous_msgid is not None:
            lines += _po_string("msgid", e.previous_msgid, "#| ")
        lines += _po_string("msgctxt", e.ctx, prefix)
        lines += _po_string("msgid", e.msgid, prefix)
        lines += _po_string("msgstr", e.msgstr, prefix)
        lines.append("")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def read_po(path):
    """Return (header_lines, entries). Header entry (empty msgid) excluded."""
    entries = []
    header = []
    cur = PoEntry()
    field = None
    seen_keyword = False

    def finish():
        nonlocal cur, field, seen_keyword
        if seen_keyword:
            if cur.msgid == "" and cur.ctx == "" and not cur.obsolete:
                header.extend(h for h in cur.msgstr.split("\n") if h)
            else:
                entries.append(cur)
        cur = PoEntry()
        field = None
        seen_keyword = False

    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                finish()
                continue
            obsolete = line.startswith("#~ ")
            if obsolete:
                line = line[3:]
                cur.obsolete = True
            if line.startswith("#| "):
                body = line[3:]
                m = re.match(r'msgid "(.*)"$', body)
                if m:
                    cur.previous_msgid = po_unescape(m.group(1))
                    field = "previous"
                elif body.startswith('"') and field == "previous":
                    cur.previous_msgid += po_unescape(body[1:-1])
                continue
            if line.startswith("#."):
                cur.extracted_comments.append(line[3:] if len(line) > 2 else "")
                continue
            if line.startswith("#:"):
                cur.references.append(line[3:])
                continue
            if line.startswith("#,"):
                cur.flags += [x.strip() for x in line[2:].split(",") if x.strip()]
                continue
            if line.startswith("#"):
                cur.translator_comments.append(line[2:] if len(line) > 1 else "")
                continue
            m = re.match(r'(msgctxt|msgid|msgstr) "(.*)"$', line)
            if m:
                if seen_keyword and m.group(1) == "msgctxt":
                    finish()
                seen_keyword = True
                field = m.group(1)
                val = po_unescape(m.group(2))
                if field == "msgctxt":
                    cur.ctx = val
                elif field == "msgid":
                    cur.msgid = val
                else:
                    cur.msgstr = val
                continue
            if line.startswith('"') and line.endswith('"') and field:
                val = po_unescape(line[1:-1])
                if field == "msgctxt":
                    cur.ctx += val
                elif field == "msgid":
                    cur.msgid += val
                elif field == "msgstr":
                    cur.msgstr += val
                continue
            raise ValueError(f"{path}: cannot parse line: {raw!r}")
    finish()
    return header, entries


def po_path_for(source_fname):
    return os.path.join(PO_DIR, source_fname[:-len(".xml")] + ".po")


def load_all_po(po_dir=PO_DIR):
    """{po_basename: [PoEntry]} for all PO files."""
    out = {}
    for path in sorted(glob.glob(os.path.join(po_dir, "*.po"))):
        out[os.path.basename(path)] = read_po(path)[1]
    return out


# ---------------------------------------------------------------------------
# Markup parsing
# ---------------------------------------------------------------------------

def brace_groups(s):
    """All {...} groups (outermost and nested) as (start, end, content)."""
    out = []
    stack = []
    for i, ch in enumerate(s):
        if ch == "{":
            stack.append(i)
        elif ch == "}" and stack:
            j = stack.pop()
            out.append((j, i, s[j + 1:i]))
    return out


def split_top_level(s, sep=":"):
    """Split on sep only outside nested braces/parentheses."""
    parts, depth, cur = [], 0, []
    for ch in s:
        if ch in "{(":
            depth += 1
        elif ch in "})":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


# Conditional heads that take options separated by ':'.
_COND_RE = re.compile(
    r"^(?P<kind>G|true_|masculine_|singular_|random_R|if_gender_|p\.[a-z_]+\.)"
    r"(?P<arg>[A-Za-z0-9-]+)")
_CASE_RE = re.compile(r"^(uppercase|lowercase|sentencecase):")
_REF_RE = re.compile(
    r"^(?P<head>[A-Z][A-Z0-9]*-[A-Z0-9-]+|\d+|S\d+\.[A-Z_]+|TEXT_[A-Z0-9_]+|[A-Z][A-Z0-9_]*)"
    r"(?:,(?P<form>\d+))?(?:_[A-Za-z0-9]+)?$")


def parse_markup(s):
    """Summarise markup of a text: refs, conditional args, conditionals, etc."""
    refs = []          # (head, form or None) for argument / text references
    cond = []          # (kind, arg, option_count)
    simple = []        # br, bullet, gt, lt ...
    for _, _, content in brace_groups(s):
        if content in ("br", "bullet", "gt", "lt"):
            simple.append(content)
            continue
        if _CASE_RE.match(content):
            continue
        m = _COND_RE.match(content)
        if m and ":" in content or (m and m.group("kind") == "p."):
            head = split_top_level(content, ":")
            cond.append((m.group("kind"), m.group("arg"), len(head) - 1))
            continue
        m = _REF_RE.match(content)
        if m:
            form = m.group("form")
            refs.append((m.group("head"), int(form) if form else None))
    links = [(m.group(1), int(m.group(2)) if m.group(2) else None)
             for m in re.finditer(r"[lL]ink(?:\[[^\]]*\])?\(([A-Z0-9_]+)(?:,(\d+))?[^)]*\)", s)]
    icons = re.findall(r"icon\(([^)]*)\)", s)
    hotkeys = re.findall(r"hotkey\(([^)]*)\)", s)
    tags = [re.sub(r"=.*", "=", t) for t in re.findall(r"<(/?[A-Za-z_.0-9]+(?:=[^>]*)?)>", s)]
    return {
        "refs": refs, "cond": cond, "simple": simple, "links": links,
        "icons": icons, "hotkeys": hotkeys, "tags": tags,
    }


def forms(text):
    """Number of '~' separated forms."""
    return text.count("~") + 1 if text else 0
