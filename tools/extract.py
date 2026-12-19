#!/usr/bin/env python3
"""Create or update translations/fi/*.po from the game's text-*.xml files.

Usage: python3 tools/extract.py [--src DIR] [--file text-ui.xml ...]

* New entries get an empty msgstr.
* Existing translations are kept. If the English text changed, the entry is
  marked fuzzy and the old English is stored as "#| msgid".
* Entries removed from the game become obsolete ("#~") at the end of the file.
* Extracted comments ("#.") with the German and Russian text are regenerated.
"""
import argparse
import os
import sys

import owtext as ow

HEADER = [
    "Project-Id-Version: Old World Finnish translation",
    "Language: fi",
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=UTF-8",
    "Content-Transfer-Encoding: 8bit",
    "Plural-Forms: nplurals=2; plural=(n != 1);",
]

MAX_REF_LEN = 400  # keep reference comments readable in long stories


def ref_comment(lang, text):
    text = text.replace("\n", "\\n")
    if len(text) > MAX_REF_LEN:
        text = text[:MAX_REF_LEN] + " [...]"
    return f"{lang}: {text}"


def extract_file(path):
    fname = os.path.basename(path)
    po_path = ow.po_path_for(fname)
    old = {}
    if os.path.exists(po_path):
        _, old_entries = ow.read_po(po_path)
        old = {e.ctx: e for e in old_entries}

    stats = {"new": 0, "changed": 0, "kept": 0, "obsolete": 0}
    out = []
    seen = set()
    for src in ow.read_source(path):
        if ow.is_skipped(fname, src) or src.ztype in seen:
            continue
        seen.add(src.ztype)
        prev = old.get(src.ztype)
        e = ow.PoEntry(src.ztype, src.en, "")
        e.references = [fname]
        e.extracted_comments = [ref_comment(l, src.refs[l]) for l in ow.REFERENCE_LANGS
                                if src.refs[l].strip()]
        if prev is None or prev.obsolete:
            if prev is not None:
                e.msgstr = prev.msgstr
                e.translator_comments = prev.translator_comments
                e.set_fuzzy(bool(prev.msgstr))
            stats["new"] += 1
        else:
            e.msgstr = prev.msgstr
            e.translator_comments = prev.translator_comments
            e.flags = list(prev.flags)
            e.previous_msgid = prev.previous_msgid
            if prev.msgid != src.en:
                if prev.msgstr:
                    e.set_fuzzy(True)
                    e.previous_msgid = prev.msgid
                stats["changed"] += 1
            else:
                stats["kept"] += 1
            if not e.fuzzy:
                e.previous_msgid = None
        out.append(e)

    for ctx, prev in old.items():
        if ctx not in seen and prev.msgstr:
            prev.obsolete = True
            prev.extracted_comments = []
            prev.previous_msgid = None
            out.append(prev)
            stats["obsolete"] += 1

    ow.write_po(po_path, out, HEADER)
    return po_path, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=ow.SOURCE_DIR)
    ap.add_argument("--file", action="append", help="only these source files")
    args = ap.parse_args()

    paths = ow.in_scope_files(args.src)
    if args.file:
        paths = [p for p in paths if os.path.basename(p) in args.file]
        if not paths:
            sys.exit("no matching in-scope source files")
    total = {"new": 0, "changed": 0, "kept": 0, "obsolete": 0}
    for path in paths:
        po_path, stats = extract_file(path)
        for k in total:
            total[k] += stats[k]
        if stats["new"] or stats["changed"] or stats["obsolete"]:
            print(f"{os.path.relpath(po_path, ow.ROOT)}: {stats}")
    print(f"{len(paths)} files, total {total}")


if __name__ == "__main__":
    main()
