#!/usr/bin/env python3
"""List untranslated tier-1 short terms for glossary work.

Usage: python3 tools/termlist.py [--stats] [--file text-unit.po] [--offset N] [--limit N]

Prints TSV: ztype, layout guess, English, German. Layout guess: 'noun' when the
term is a link() target or has English forms, 'group' for nations, families,
tribes and religions, otherwise 'none'.
"""
import argparse
import collections
import csv
import os
import re

import glossary
import owtext as ow

GROUP_FILES = {"text-nation.po", "text-family.po", "text-tribe.po", "text-religion.po"}


def link_targets():
    targets = set()
    for p in ow.source_files():
        for e in ow.read_source(p):
            for m in re.finditer(r"[lL]ink(?:\[[^\]]*\])?\(([A-Z0-9_]+)", e.en):
                targets.add("TEXT_" + m.group(1))
    return targets


def candidates():
    done = {r["ztype"] for r in glossary.read_terms()}
    targets = link_targets()
    out = []
    for p in ow.in_scope_files():
        fname = os.path.basename(p)
        if ow.classify(fname)[2] != 1:
            continue
        po_name = fname[:-4] + ".po"
        en_of = {}
        for e in ow.read_po(ow.po_path_for(fname))[1]:
            en_of[e.ctx] = e.msgid
        src = {s.ztype: s for s in ow.read_source(p)}
        for ctx, en in en_of.items():
            first = en.split("~")[0]
            plain = re.sub(r"\{[^{}]*\}|link\([^)]*\)|icon\([^)]*\)", "", first)
            if len(plain.split()) > 4 or ctx in done:
                continue
            if ctx.endswith("_F") and en_of.get(ctx[:-2]) == en:
                continue  # twin, gets the base translation
            if re.sub(r"-(btt|sap|wog|eoti|hittite(-2)?|wd)(?=\.po$)", "", po_name) in GROUP_FILES and "~" in en:
                layout = "group"
            elif ctx in targets or "~" in en:
                layout = "noun"
            else:
                layout = "none"
            de = src[ctx].refs.get("de", "") if ctx in src else ""
            out.append((po_name, ctx, layout, en, de))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--file")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=100000)
    a = ap.parse_args()
    rows = [r for r in candidates() if not a.file or r[0] == a.file]
    if a.stats:
        c = collections.Counter((r[0], r[2]) for r in rows)
        per = collections.defaultdict(dict)
        for (f, l), n in c.items():
            per[f][l] = n
        for f, d in sorted(per.items(), key=lambda x: -sum(x[1].values())):
            print(f, d)
        print("total", len(rows), collections.Counter(r[2] for r in rows))
        return
    for po, ctx, layout, en, de in rows[a.offset:a.offset + a.limit]:
        print(f"{ctx}\t{layout}\t{en}\t{de}")


if __name__ == "__main__":
    main()
