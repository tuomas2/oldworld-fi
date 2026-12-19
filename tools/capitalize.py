#!/usr/bin/env python3
"""Capitalise game terms like the other localisations do (Q21 a, Q22 a).

1. Term entries whose English name starts with a
   capital get a capital first letter in every form (families: base forms
   0-10 only; titles, religions and tribes stay lowercase).
2. Mid-sentence references to those terms (link(KEY...), typed arguments such
   as {1_trait} and {UNIT-0}) are wrapped in {lowercase:...}, as ru/es do.

Idempotent: python3 tools/capitalize.py [--dry-run]
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import owtext as ow  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PO_GLOB = os.path.join(ROOT, "translations", "fi", "*.po")
SRC_GLOB = os.path.join(ROOT, "source", "Reference", "XML", "Infos", "text-*.xml")
GLOSSARY = os.path.join(ROOT, "glossary", "terms.tsv")
# Keys capitalised on the first run (they no longer look lowercase afterwards).
TERMS_FILE = os.path.join(ROOT, "glossary", "capitalised-terms.txt")

# Lowercase in Finnish on purpose: titles before names, religions, peoples.
# Character titles are capitalised (Q23 a); epithets such as "nuorempi" are not.
TITLES = "TEXT_CHARACTER_TITLE_"
KEEP_LOWER = ("TEXT_CHARACTER_", "TEXT_TRIBE_", "TEXT_RELIGION_", "TEXT_NATION_")
FAMILY = "TEXT_FAMILY_"  # dynasties: base forms 0-10 capitalised, adjectives not
TYPED_ARGS = ("trait", "yield", "unit", "opinion", "improvement", "effect", "law",
              "diplomacy", "council", "resource", "rating", "vegetation", "project",
              "tech", "theology", "occurrence", "culture", "mission", "luxury",
              "terrain", "specialist", "promotion", "title", "improvementClass")
UPPER_ARGS = ("UNIT", "LAW", "RESOURCE", "TECH", "IMPROVEMENT", "TRAIT", "THEOLOGY",
              "OCCURRENCE", "CULTURE", "TITLE")

ENTRY = re.compile(r'(msgctxt "([^"]*)"\nmsgid "((?:[^"\\]|\\.)*)"\nmsgstr ")((?:[^"\\]|\\.)*)(")')


def source_names():
    out = {}
    for f in glob.glob(SRC_GLOB):
        text = open(f, encoding="utf-8-sig").read()
        for e in re.finditer(r"<zType>([^<]+)</zType>(.*?)</Entry>", text, re.S):
            body = e.group(2)
            vals = []
            for tag in ("en-US", "es", "ru"):
                m = re.search(f"<{tag}>([^<]*)</{tag}>", body)
                vals.append(m.group(1) if m else "")
            out[e.group(1)] = vals
    return out


def is_term(key, en, fi, src):
    if not fi or (key.startswith(KEEP_LOWER) and not key.startswith(TITLES)):
        return False
    fi = re.sub(r"^(?:icon\([^()]*\))+", "", fi)
    if not fi or not (fi[0].islower() or fi.startswith("link(")):
        return False
    if "~" not in fi and len(en.split()) > 4:
        return False
    if key.startswith(("TEXT_TURNSCALE_", "TEXT_LANGUAGE_")):
        return False  # units after numbers, language names: lowercase in Finnish
    names = src.get(key)
    return bool(names) and re.sub(r"^(?:icon\([^()]*\))+", "", names[0])[:1].isupper()


def cap_form(f):
    m = re.match(r"(?:icon\([^()]*\))+", f)
    if m:  # icon(X)text: capitalise the text after the icons
        return m.group(0) + cap_form(f[m.end():])
    if f.startswith("link("):
        return "L" + f[1:]
    if f[:1].islower():
        return f[0].upper() + f[1:]
    return f


def capitalise(key, fi):
    forms = fi.split("~")
    n = 11 if key.startswith(FAMILY) else len(forms)
    return "~".join(cap_form(f) if i < n else f for i, f in enumerate(forms))


_TRAILING_MARKUP = re.compile(r"(?:<[^<>]*>|\{(?:/?[a-z_]+=?[^{}:]*|/?(?:if|else|end|p)[^{}]*)\}|\s)+$")


def at_sentence_start(pre):
    """pre is unescaped msgstr text before the reference."""
    pre = _TRAILING_MARKUP.sub(lambda m: "\n" if "\n" in m.group(0) else "", pre)
    pre = re.sub(r"icon\(bullet\)\s*$", "\n", pre).rstrip(" \t")
    if not pre or pre.endswith("\n"):
        return True  # start of text, of a line or of a bullet item
    return pre.endswith((".", "!", "?", ":", "•", "-", "–", "\"", "»", "”",
                         "{sentencecase:", "{uppercase:"))


def match_paren(s, i):
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "(":
            depth += 1
        elif s[j] == ")":
            depth -= 1
            if depth == 0:
                return j + 1
    return -1


def wrap_refs(fi, terms):
    out, i, changed = [], 0, 0
    ref = re.compile(r"link\(([A-Z0-9_]+)|\{(\d+(?:,\d+)?_(?:%s)|(?:%s)-\d+(?:,\d+)?)\}" % (
        "|".join(TYPED_ARGS), "|".join(UPPER_ARGS)))
    for m in ref.finditer(fi):
        if m.start() < i:
            continue
        if m.group(1):
            if "TEXT_" + m.group(1) not in terms:
                continue
            end = match_paren(fi, m.start() + 4)
            if end < 0:
                continue
        else:
            end = m.end()
        before = fi[:m.start()]
        w = len("{lowercase:")
        if before.endswith("{lowercase:"):
            # wrapped earlier: unwrap if it actually starts a sentence or line
            if at_sentence_start(before[:-w]) and fi[end:end + 1] == "}":
                out.append(fi[i:m.start() - w])
                out.append(fi[m.start():end])
                i = end + 1
                changed += 1
            continue
        if at_sentence_start(before):
            continue
        out.append(fi[i:m.start()])
        out.append("{lowercase:" + fi[m.start():end] + "}")
        i = end
        changed += 1
    out.append(fi[i:])
    return "".join(out), changed


def main():
    dry = "--dry-run" in sys.argv
    src = source_names()
    pos = {p: ow.read_po(p) for p in sorted(glob.glob(PO_GLOB))}
    terms = set()
    if os.path.exists(TERMS_FILE):
        terms = set(open(TERMS_FILE, encoding="utf-8").read().split())
    for _, entries in pos.values():
        for e in entries:
            if is_term(e.ctx, e.msgid, e.msgstr, src) or (
                    e.ctx.startswith(FAMILY) and e.msgstr[:1].islower()):
                terms.add(e.ctx)
    if not dry:
        open(TERMS_FILE, "w", encoding="utf-8").write("\n".join(sorted(terms)) + "\n")
    link_terms = {k for k in terms if not k.startswith(FAMILY)}
    ncap = nwrap = 0
    capped = {}
    for p, (header, entries) in pos.items():
        changed = False
        for e in entries:
            if e.obsolete or not e.msgstr:
                continue
            new = e.msgstr
            if e.ctx in terms:
                new = capitalise(e.ctx, new)
                if new != e.msgstr:
                    ncap += 1
                    capped[e.ctx] = new
            parts = []
            for form in new.split("~"):  # each form starts its own text
                form, n = wrap_refs(form, link_terms)
                parts.append(form)
                nwrap += n
            new = "~".join(parts)
            if new != e.msgstr:
                e.msgstr = new
                changed = True
        if changed and not dry:
            ow.write_po(p, entries, header)
    if not dry and os.path.exists(GLOSSARY):
        rows = open(GLOSSARY, encoding="utf-8").read().split("\n")
        for i, row in enumerate(rows):
            c = row.split("\t")
            if len(c) > 6 and c[0] in capped:
                forms = capped[c[0]]
                c[6] = forms
                c[2] = ("*" if c[2].startswith("*") else "") + forms.split("~")[0]
                rows[i] = "\t".join(c)
        open(GLOSSARY, "w", encoding="utf-8").write("\n".join(rows))
    print(f"{len(terms)} term entries, {ncap} capitalised, {nwrap} references wrapped in lowercase")


if __name__ == "__main__":
    main()
