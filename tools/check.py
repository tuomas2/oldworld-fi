#!/usr/bin/env python3
"""Lint Finnish translations against their English source.

Usage: python3 tools/check.py [--errors-only] [--file text-ui.po ...] [--ctx PREFIX]

Errors break the build; warnings are for review. Exit code 1 on errors.
A deliberate deviation is accepted with a translator comment in the PO entry,
e.g. "# check-ignore: missing arguments" (matches the start of the message).
"""
import argparse
import collections
import csv
import os
import re
import sys

import grammar
import owtext as ow

GLOSSARY = os.path.join(ow.ROOT, "glossary", "terms.tsv")
GLOSSARY_LAYOUTS = {}
ENGLISH_HINT = re.compile(r"\b(the|and|of|with|your|you|is|are|will|has)\b")


def arg_id(head):
    """Argument identity: CHARACTER-SHORT-POSS-1 -> CHARACTER-1, S2.PRIEST -> S2."""
    m = re.match(r"^([A-Z]+)-(?:[A-Z]+-)*([A-Z0-9]+)$", head)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.match(r"^(S\d+)\.", head)
    if m:
        return m.group(1)
    return head


def is_block_tag(tag):
    t = tag.lstrip("/")
    return (t in ("else", "end", "false") or t.startswith(("p=", "p.", "true_", "if_", "gender")))


def is_case_tag(tag):
    return tag.lstrip("/") in ("uppercase", "lowercase", "sentencecase")


def load_glossary():
    """[(english, [finnish forms])] from glossary/terms.tsv if present."""
    if not os.path.exists(GLOSSARY):
        return []
    terms = []
    with open(GLOSSARY, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            en = (row.get("en") or "").strip()
            fi = (row.get("forms") or row.get("fi") or "").replace("*", "").replace("(pl)", "")
            if row.get("layout") in ("none", "group"):
                continue
            if en and fi.strip():
                terms.append((en, [x for x in fi.split("~") if x]))
    return terms


def load_glossary_layouts():
    if not os.path.exists(GLOSSARY):
        return {}
    with open(GLOSSARY, encoding="utf-8") as f:
        return {r["ztype"]: r.get("layout") for r in csv.DictReader(f, delimiter="\t")}


def load_glossary_keys():
    if not os.path.exists(GLOSSARY):
        return frozenset()
    with open(GLOSSARY, encoding="utf-8") as f:
        keys = {r["ztype"] for r in csv.DictReader(f, delimiter="\t")}
    return frozenset(keys | {k + "_F" for k in keys})



# Event-text placeholder lints (from the review of the first bulk batches).
_TYPED_REF = re.compile(r"^(PLAYER|NATION|FAMILY|TRIBE|RELIGION|LAW|UNIT)(_F)?-\d+$")
_SENTENCE_START = re.compile(
    r"(?:^|[.!?:]\s+|\n|[”\"]\s*)\{((?:CHARACTER|FAMILY|TRIBE|RELIGION|TITLE|UNIT|LAW)(?:_F)?-\d+"
    r"(?:,\d+)?|(?:PLAYER|NATION)(?:_F)?-\d+,(?:1[1-9]|2\d|3[0-2]))\}")
_APPOSITION = re.compile(
    r"\b(kaupun\w*|suku\w*|suvu\w*|heimo\w*|uskon\w*|laki\w*|lain|lakia|lais\w*|"
    r"valtakun\w*|kansakun\w*|hahmo\w*|henkilö\w*) \{((?:CITY|FAMILY|TRIBE|RELIGION|LAW|PLAYER|NATION|CHARACTER(?:-SHORT)?)-\d+)\}",
    re.I)


_GROUP_SG_BEFORE_PLURAL = re.compile(
    r"\{((?:PLAYER|NATION|FAMILY|TRIBE|RELIGION)(?:_F)?-\d+,(?:1[1-9]|2[01]))\}\s+"
    r"([a-zåäö]+(?:t|ien|iden|itten))\b")


def placeholder_lints(m_en, m_fi, fi):
    for m in _GROUP_SG_BEFORE_PLURAL.finditer(fi):
        yield "error", (f"singular adjective {{{m.group(1)}}} before plural '{m.group(2)}': "
                        "use the plural forms 22-32 (translator-guide.md section 2)")
    en_forms = {(h, f) for h, f in m_en["refs"] if f}
    for h, f in m_fi["refs"]:
        if f and (h, f) in en_forms and _TYPED_REF.match(h):
            yield "error", (f"English index kept: {{{h},{f}}}; choose the Finnish case index "
                            "(translator-guide.md section 2)")
    for m in _SENTENCE_START.finditer(fi):
        yield "error", f"sentence starts with lowercase-capable {{{m.group(1)}}}: wrap it in {{sentencecase:...}}"
    for m in _APPOSITION.finditer(fi):
        yield "error", (f"apposition '{m.group(1)} {{{m.group(2)}}}': inflect the placeholder "
                        "instead (e.g. {CITY-1,3})")


_GLOSSARY_INDEX = {}


def _glossary_index(glossary):
    """One compiled alternation over all glossary terms (cached per list)."""
    key = id(glossary)
    if key not in _GLOSSARY_INDEX:
        by_en = collections.defaultdict(list)
        for term_en, term_fi in glossary:
            by_en[term_en.lower()].append((term_en, term_fi))
        names = sorted(by_en, key=len, reverse=True)
        rx = re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")s?\b", re.I)
        _GLOSSARY_INDEX[key] = {"re": rx, "by_en": by_en}
    return _GLOSSARY_INDEX[key]

def check_entry(e, form_counts, glossary, po_name=None, glossary_keys=frozenset()):
    """Yield (level, message) for one PO entry with a translation."""
    en, fi = e.msgid, e.msgstr
    m_en, m_fi = ow.parse_markup(en), ow.parse_markup(fi)

    # Braces and parentheses balance.
    for o, c in ("{}", "()"):
        if fi.count(o) != fi.count(c):
            yield "error", f"unbalanced {o}{c}: {fi.count(o)} vs {fi.count(c)}"

    # Argument / text references. Variants such as CHARACTER-SHORT-1 and
    # CHARACTER-1 refer to the same argument, so arguments are compared by id.
    en_args = {arg_id(h) for h, _ in m_en["refs"]} | {arg_id(a) for _, a, _ in m_en["cond"]}
    fi_args = {arg_id(h) for h, _ in m_fi["refs"]} | {arg_id(a) for _, a, _ in m_fi["cond"]}
    missing = {arg_id(h) for h, _ in m_en["refs"]} - fi_args
    if missing:
        yield "error", f"missing arguments: {sorted(missing)}"
    extra = fi_args - en_args
    if extra:
        yield "error", f"arguments not in English: {sorted(extra)}"
    variants = {h for h, _ in m_en["refs"]} - {h for h, _ in m_fi["refs"]}
    variants = {v for v in variants if arg_id(v) in fi_args}
    # -POSS variants append an English "'s"; Finnish uses the genitive (index 1)
    # of the plain variant instead, so that replacement is expected.
    fi_heads = {h for h, _ in m_fi["refs"]}
    variants = {v for v in variants if v.replace("-POSS", "") not in fi_heads}
    poss = sorted(h for h, _ in m_fi["refs"] if "-POSS" in h)
    if poss:
        yield "error", f"-POSS variants add an English 's, use the genitive ,1 instead: {poss}"
    if variants:
        yield "warning", f"reference variants changed: {sorted(variants)}"
    yield from placeholder_lints(m_en, m_fi, fi)
    for h, form in m_fi["refs"]:
        if form is not None and form >= grammar.MAX_FORMS:
            yield "error", f"form index {form} out of range in {{{h},{form}}}"

    # Conditionals keep their option counts.
    for kind, arg, n in m_fi["cond"]:
        # Option text may itself contain ':', so only too few options is an error.
        if kind in ("G", "masculine_", "singular_") and n < 2:
            yield "error", f"{{{kind}{arg}:...}} needs 2 options, has {n}"
        if kind == "true_" and n < 1:
            yield "error", f"{{true_{arg}:...}} needs at least 1 option"

    # Links, icons, hotkeys. Missing ones lose a hyperlink (warning); unknown
    # ones are usually typos (error).
    en_links = {l for l, _ in m_en["links"]}
    fi_links = {l for l, _ in m_fi["links"]}
    if fi_links - en_links:
        yield "error", f"links not in English: {sorted(fi_links - en_links)}"
    if en_links - fi_links:
        yield "warning", f"links missing: {sorted(en_links - fi_links)}"
    for target, form in m_fi["links"]:
        if form is None:
            continue
        count = form_counts.get("TEXT_" + target)
        if count and count > 1 and form >= count:
            yield "error", f"link({target},{form}): term has only {count} forms"
        elif count == 1 and form > 0:
            yield "warning", f"link({target},{form}): term is not inflected yet"
    # Multi-form terms: English icon forms (Food~icon(YIELD_FOOD)Food) have no
    # Finnish counterpart; Finnish texts write icon(...) next to the link.
    is_term = "~" in en or "~" in fi
    for kind in ("hotkeys",) if is_term else ("icons", "hotkeys"):
        if collections.Counter(m_en[kind]) != collections.Counter(m_fi[kind]):
            yield "warning", f"{kind} differ: en {m_en[kind]} fi {m_fi[kind]}"

    # Angle-bracket tags: block conditionals must match, formatting may vary.
    en_block = collections.Counter(t for t in m_en["tags"] if is_block_tag(t))
    fi_block = collections.Counter(t for t in m_fi["tags"] if is_block_tag(t))
    if en_block != fi_block:
        yield "error", f"conditional tags differ: en {sorted(en_block.elements())} fi {sorted(fi_block.elements())}"
    en_fmt = collections.Counter(t for t in m_en["tags"] if not is_block_tag(t) and not is_case_tag(t))
    fi_fmt = collections.Counter(t for t in m_fi["tags"] if not is_block_tag(t) and not is_case_tag(t))
    if en_fmt != fi_fmt:
        yield "warning", f"formatting tags differ: en {sorted(en_fmt.elements())} fi {sorted(fi_fmt.elements())}"
    if collections.Counter(m_en["simple"]) != collections.Counter(m_fi["simple"]):
        yield "warning", f"{{br}}/{{bullet}} differ: en {m_en['simple']} fi {m_fi['simple']}"
    if en.count("\n") != fi.count("\n"):
        yield "warning", f"line breaks differ: en {en.count(chr(10))} fi {fi.count(chr(10))}"

    # Inflection forms.
    n = ow.forms(fi)
    if n > 1:
        layout = GLOSSARY_LAYOUTS.get(e.ctx) or GLOSSARY_LAYOUTS.get(e.ctx[:-2] if e.ctx.endswith("_F") else "")
        if layout in (None, "", "none"):
            layout = grammar.layout_for(e.ctx, po_name)
        if layout and n != grammar.LAYOUT_SIZES[layout]:
            yield "error", f"{n} forms, layout '{layout}' needs {grammar.LAYOUT_SIZES[layout]}"
        elif not layout and n not in grammar.VALID_SIZES and n != ow.forms(en):
            # Free variants (long~short title) are fine when they mirror English.
            yield "error", f"{n} forms, expected one of {sorted(grammar.VALID_SIZES)}"
        if any(not f.strip() for f in fi.split("~")):
            yield "error", "empty inflection form"

    # Leftover English.
    words = re.findall(r"[A-Za-z]{2,}", re.sub(r"\{[^{}]*\}|link\([^)]*\)|icon\([^)]*\)|<[^>]*>", "", fi))
    if fi == en and len(words) >= 3:
        yield "warning", "identical to English"
    elif len(ENGLISH_HINT.findall(fi)) >= 2:
        yield "warning", "looks like English"

    # Glossary consistency (not for the term entries themselves).
    if not (is_term or e.ctx in glossary_keys) and glossary:
        index = _glossary_index(glossary)
        low = fi.lower()
        seen = set()
        for m in index["re"].finditer(en):
            for term_en, term_fi in index["by_en"].get(m.group(1).lower(), ()):
                if term_en in seen:
                    continue
                seen.add(term_en)
                if not any(f.lower() in low for f in term_fi):
                    yield "warning", f"glossary: '{term_en}' -> '{term_fi[0]}' not used"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--errors-only", action="store_true")
    ap.add_argument("--file", action="append", help="PO file names to check")
    ap.add_argument("--ctx", help="only entries whose msgctxt starts with this")
    args = ap.parse_args()

    all_po = ow.load_all_po()
    form_counts = {e.ctx: ow.forms(e.msgstr) for entries in all_po.values()
                   for e in entries if e.msgstr and not e.obsolete}
    glossary = load_glossary()
    glossary_keys = load_glossary_keys()
    GLOSSARY_LAYOUTS.update(load_glossary_layouts())

    counts = collections.Counter()
    for po_name, entries in all_po.items():
        if args.file and po_name not in args.file:
            continue
        for e in entries:
            if e.obsolete or not e.msgstr:
                continue
            if args.ctx and not e.ctx.startswith(args.ctx):
                continue
            counts["checked"] += 1
            ignored = [c.split(":", 1)[1].strip() for c in e.translator_comments
                       if c.startswith("check-ignore:")]
            for level, msg in check_entry(e, form_counts, glossary, po_name, glossary_keys):
                if any(msg.startswith(i) for i in ignored):
                    counts["ignored"] += 1
                    continue
                counts[level] += 1
                if level == "error" or not args.errors_only:
                    print(f"{po_name}:{e.ctx}: {level}: {msg}")
    print(f"checked {counts['checked']} entries: {counts['error']} errors, "
          f"{counts['warning']} warnings", file=sys.stderr)
    sys.exit(1 if counts["error"] else 0)


if __name__ == "__main__":
    main()
