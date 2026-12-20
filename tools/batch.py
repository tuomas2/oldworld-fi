#!/usr/bin/env python3
"""Batch workflow for bulk translation by child agents.

Work is split into *chunks* (work/chunks.tsv), each routed to one model.
A child agent works on one chunk:

    tools/batch.py next CHUNK        # writes work/out/CHUNK/NNN.po (empty msgstr)
    ... fill in every msgstr ...
    tools/batch.py check work/out/CHUNK/NNN.po
    git add work/out/CHUNK && git commit

Children never edit translations/fi/*.po, so parallel chunks do not conflict.
The orchestrator merges the child branch and runs `tools/batch.py collect CHUNK`,
which writes the finished entries into translations/fi/*.po and removes the
applied batch files.

    tools/batch.py plan     # (re)generate work/chunks.tsv from untranslated entries
    tools/batch.py status   # remaining words per chunk
"""

import argparse
import collections
import csv
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

import owtext as ow
import check

WORK = os.path.join(ow.ROOT, "work")
CHUNKS = os.path.join(WORK, "chunks.tsv")
OUT = os.path.join(WORK, "out")
INFOS = os.path.join(ow.ROOT, "source", "Reference", "XML", "Infos")

# Routing decided by the user (Q18 b): stories and short flavour lists go to the
# cheap model, rules / UI / descriptions to the standard model. Proper names
# (tier 4) are done by the generator in the main session and are not batched.
SOL_BASES = {
    "eventStory", "eventOption", "eventStoryTitle", "project-event", "memory",
    "achievement", "achievementTitle", "audio", "calamities-events",
    "wonders-dynasties-events",
}
EVENT_BASES = ["eventStoryTitle", "eventStory", "eventOption"]
EXCLUDED_BASES = {"name", "cityName", "mapElementNames"}


def po_base(fname):
    """'text-eventStory-btt.po' -> 'eventStory' (DLC marker stripped)."""
    return ow.classify(fname[:-len(".po")] + ".xml")[1]


def is_sol(fname):
    return po_base(fname) in SOL_BASES


def event_files(all_po):
    return [f for b in EVENT_BASES for f in sorted(all_po) if po_base(f) == b]


# Glossary categories that are not game concepts in running text.
SKIP_EN_MATCH = (r"TEXT_(HOTKEY|DIFFICULTY|MAPSIZE|MAPCLASS|COOLDOWN|TERRAIN_TARGET|STAT|"
                 r"COLORCLASS|VICTORYPOINT|DEVELOPMENT|UNITCYCLE|SUBJECTCLASS|"
                 r"DIFFICULTYMODE|TURNSTYLE|TURNTIMER|GAMEOPTION|PLAYEROPTION)_")
MAX_HITS = 60
CHUNK_WORDS = {"sol": 15000, "terra": 12000}


def words(text):
    return len(re.sub(r"\{[^}]*\}|link\([^)]*\)|icon\([^)]*\)", " ", text).split())


def todo(e):
    return not e.obsolete and not e.msgstr and e.msgid.strip()


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------

def event_groups(all_po):
    """Story groups: title, text and option texts of one event, in XML order."""
    files = event_files(all_po)
    keys = {f: {e.ctx for e in all_po[f] if todo(e)} for f in files}
    where = {k: f for f, ks in keys.items() for k in ks}
    taken = set()
    groups = []

    options = {}
    for path in sorted(glob.glob(os.path.join(INFOS, "eventOption*.xml"))):
        for entry in ET.parse(path).getroot().findall("Entry"):
            texts = [entry.findtext(t) for t in ("Text", "HelpText")]
            options[(entry.findtext("zType") or "").strip()] = [t.strip() for t in texts if t]

    stories = []
    for path in sorted(glob.glob(os.path.join(INFOS, "eventStory*.xml"))):
        stories += ET.parse(path).getroot().findall("Entry")
    for entry in stories:
        texts = [entry.findtext(t) for t in ("Name", "Text", "TutorialText")]
        opts = entry.find("aeOptions")
        if opts is not None:
            for z in opts.findall("zValue"):
                texts += options.get((z.text or "").strip(), [])
        group = []
        for t in texts:
            t = (t or "").strip()
            if t in where and t not in taken:
                taken.add(t)
                group.append((where[t], t))
        if group:
            groups.append(group)
    # Leftovers (texts used only by code or other files) in file order.
    for f in files:
        rest = [(f, e.ctx) for e in all_po[f] if todo(e) and e.ctx not in taken]
        for i in range(0, len(rest), 40):
            groups.append(rest[i:i + 40])
    return groups


def file_groups(all_po, fname):
    """Groups of one non-event file: runs of entries sharing a 3-part key prefix."""
    groups = []
    last = None
    for e in all_po[fname]:
        if not todo(e):
            continue
        prefix = "_".join(e.ctx.split("_")[:3])
        if prefix != last or len(groups[-1]) >= 60:
            groups.append([])
            last = prefix
        groups[-1].append((fname, e.ctx))
    return groups


def cmd_plan(args):
    all_po = ow.load_all_po()
    text = {(f, e.ctx): e.msgid for f, es in all_po.items() for e in es}
    routes = {"sol": [], "terra": []}
    routes["sol"] += event_groups(all_po)
    for f in sorted(all_po):
        if po_base(f) in EXCLUDED_BASES or po_base(f) in EVENT_BASES:
            continue
        if f.startswith("text-learnToPlay"):
            continue
        route = "sol" if is_sol(f) else "terra"
        routes[route] += file_groups(all_po, f)

    rows = []
    for route, groups in routes.items():
        prefix = ("S" if route == "sol" else "T") + args.tag
        n, size = 1, 0
        for g in groups:
            w = sum(words(text[k]) for k in g)
            if size and size + w > CHUNK_WORDS[route]:
                n, size = n + 1, 0
            size += w
            for f, ctx in g:
                rows.append((f"{prefix}{n:02d}", route, f, ctx, words(text[(f, ctx)])))
    os.makedirs(WORK, exist_ok=True)
    with open(CHUNKS, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["chunk", "route", "po", "ctx", "words"])
        w.writerows(rows)
    cmd_status(args)


def load_chunks():
    with open(CHUNKS, encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


# ---------------------------------------------------------------------------
# Batch files
# ---------------------------------------------------------------------------

def batch_entries(path):
    """Entries of a batch file; the target PO file is in the reference."""
    return ow.read_po(path)[1]


def taken_keys():
    keys = set()
    for path in glob.glob(os.path.join(OUT, "*", "*.po")):
        for e in batch_entries(path):
            keys.add((e.references[0] if e.references else "", e.ctx))
    return keys


class Glossary:
    def __init__(self):
        self.rows = {}
        with open(check.GLOSSARY, encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                self.rows[r["ztype"]] = r
        by_en = {}
        for r in self.rows.values():
            en = r["en"].split("~")[0].strip()
            if (r["layout"] in ("noun", "group", "name") and r["fi"]
                    and re.fullmatch(r"[A-Z][A-Za-z' -]{3,}", en)
                    and not re.match(SKIP_EN_MATCH, r["ztype"])):
                by_en.setdefault(en, r)
        self.by_en = by_en
        names = sorted(by_en, key=len, reverse=True)
        self.en_re = re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")s?\b")

    @staticmethod
    def describe(r):
        forms = (r["forms"] or r["fi"]).split("~")
        layout = r["layout"] or "-"
        return f"{forms[0]} [{layout}]" + (f" gen. {forms[1]}" if len(forms) > 1 else "")

    def hits(self, entries):
        out = collections.OrderedDict()
        for e in entries:
            for target, _ in ow.parse_markup(e.msgid)["links"]:
                r = self.rows.get("TEXT_" + target)
                if r and r["fi"]:
                    out[f"link({target})"] = self.describe(r)
            for m in self.en_re.finditer(e.msgid):
                r = self.by_en.get(m.group(1))
                if r:
                    out.setdefault(f"{r['en'].split('~')[0]} ({r['ztype']})", self.describe(r))
        return collections.OrderedDict(list(out.items())[:MAX_HITS])


def cmd_next(args):
    rows = [r for r in load_chunks() if r["chunk"] == args.chunk]
    if not rows:
        sys.exit(f"unknown chunk {args.chunk}")
    all_po = ow.load_all_po()
    index = {(f, e.ctx): e for f, es in all_po.items() for e in es}
    taken = taken_keys()
    batch, size = [], 0
    for r in rows:
        key = (r["po"], r["ctx"])
        e = index.get(key)
        if e is None or not todo(e) or key in taken:
            continue
        w = int(r["words"])
        if batch and size + w > args.words:
            break
        size += w
        b = ow.PoEntry(e.ctx, e.msgid, "")
        b.references = [r["po"]]
        b.extracted_comments = list(e.extracted_comments)
        batch.append(b)
    if not batch:
        print(f"chunk {args.chunk}: nothing left")
        return
    d = os.path.join(OUT, args.chunk)
    os.makedirs(d, exist_ok=True)
    n = 1 + max([int(os.path.basename(p)[:3]) for p in glob.glob(os.path.join(d, "*.po"))] or [0])
    path = os.path.join(d, f"{n:03d}.po")
    hits = Glossary().hits(batch)
    header = [f"Batch: {args.chunk}/{n:03d}, {len(batch)} entries, {size} words"]
    header += ["Glossary (Finnish nominative [layout], genitive):"]
    header += [f"  {k} = {v}" for k, v in hits.items()]
    ow.write_po(path, batch, header)
    print(os.path.relpath(path, ow.ROOT), f"{len(batch)} entries, {size} words, {len(hits)} glossary hits")


def check_batch(path, ctx=None):
    """Return {(po, ctx): [errors]} for a batch file."""
    ctx = ctx or check_context()
    problems = {}
    for e in batch_entries(path):
        key = (e.references[0] if e.references else "?", e.ctx)
        errs = []
        if not e.msgstr.strip():
            errs.append("not translated")
        else:
            ignored = [c.split(":", 1)[1].strip() for c in e.translator_comments
                       if c.startswith("check-ignore:")]
            for level, msg in check.check_entry(e, ctx["form_counts"], ctx["glossary"], key[0], ctx["keys"]):
                if level == "error" and not any(msg.startswith(i) for i in ignored):
                    errs.append(msg)
                elif level == "warning" and ctx.get("warnings") and not any(msg.startswith(i) for i in ignored):
                    errs.append("warning: " + msg)
        if errs:
            problems[key] = errs
    return problems


def check_context(warnings=False):
    all_po = ow.load_all_po()
    check.GLOSSARY_LAYOUTS.update(check.load_glossary_layouts())
    return {
        "all_po": all_po,
        "form_counts": {e.ctx: ow.forms(e.msgstr) for es in all_po.values() for e in es
                        if e.msgstr and not e.obsolete},
        "glossary": check.load_glossary(),
        "keys": check.load_glossary_keys(),
        "warnings": warnings,
    }


def cmd_check(args):
    ctx = check_context(args.warnings)
    bad = 0
    for path in args.files:
        for (po, key), errs in check_batch(path, ctx).items():
            for err in errs:
                if not err.startswith("warning:"):
                    bad += 1
                print(f"{path}: {key}: {err}")
    print(f"{len(args.files)} batch file(s): {bad} errors", file=sys.stderr)
    sys.exit(1 if bad else 0)


def cmd_collect(args):
    ctx = check_context()
    all_po = ctx["all_po"]
    index = {(f, e.ctx): e for f, es in all_po.items() for e in es}
    changed, applied, failed = set(), 0, 0
    paths = []
    for chunk in args.chunks:
        paths += sorted(glob.glob(os.path.join(OUT, chunk, "*.po")))
    for path in paths:
        problems = check_batch(path, ctx)
        keep = []
        for e in batch_entries(path):
            key = (e.references[0] if e.references else "?", e.ctx)
            target = index.get(key)
            if target is None or not e.msgstr.strip():
                keep.append(e)
                continue
            if key in problems and not args.fuzzy:
                keep.append(e)
                failed += 1
                continue
            if target.msgid != e.msgid:
                target.set_fuzzy(True)  # English changed since the batch was made
            target.msgstr = e.msgstr
            target.translator_comments = [c for c in target.translator_comments if c] + \
                [c for c in e.translator_comments
                 if c and c not in target.translator_comments and not c.startswith("rework:")]
            if key in problems:
                target.set_fuzzy(True)
                target.translator_comments.append("review: " + "; ".join(problems[key]))
            changed.add(key[0])
            applied += 1
        if keep:
            header = ow.read_po(path)[0]
            ow.write_po(path, keep, header)
        else:
            os.remove(path)
    for f in changed:
        path = os.path.join(ow.PO_DIR, f)
        header = ow.read_po(path)[0]
        ow.write_po(path, all_po[f], header)
    for d in glob.glob(os.path.join(OUT, "*")):
        if os.path.isdir(d) and not os.listdir(d):
            os.rmdir(d)
    print(f"applied {applied} entries to {len(changed)} PO files; {failed} left in work/out (errors)")


GROUP_ADJ = re.compile(r"\{(?:PLAYER|NATION|FAMILY|TRIBE|RELIGION)(?:_F)?-\d+,(?:1[1-9]|2\d|3[0-2])\}")


def cmd_rework(args):
    """Gather entries for a review/fix pass into work/out/<chunk>/NNN.po.

    * entries left in other work/out batches (they failed check at collect)
    * PO entries that now fail check (cleared from the PO until fixed)
    * with --group-adjectives: translated cheap-model entries with a group
      adjective/plural index (11-32), copied for review
    """
    ctx = check_context()
    all_po = ctx["all_po"]
    exclude = set()
    if args.exclude_keys:
        with open(args.exclude_keys, encoding="utf-8") as fh:
            exclude = {line.strip() for line in fh if line.strip()}
    items = []  # (PoEntry for batch, reason)
    for path in sorted(glob.glob(os.path.join(OUT, "*", "*.po"))):
        if os.path.basename(os.path.dirname(path)) in [args.chunk] + args.skip:
            continue
        problems = check_batch(path, ctx)
        for e in batch_entries(path):
            key = (e.references[0] if e.references else "?", e.ctx)
            items.append((e, problems.get(key, ["left over"])))
        os.remove(path)
    seen = {(e.references[0], e.ctx) for e, _ in items}
    changed = set()
    for f, entries in all_po.items():
        for e in entries:
            if e.obsolete or not e.msgstr or (f, e.ctx) in seen:
                continue
            ignored = [c.split(":", 1)[1].strip() for c in e.translator_comments
                       if c.startswith("check-ignore:")]
            errs = [m for lvl, m in check.check_entry(e, ctx["form_counts"], ctx["glossary"], f, ctx["keys"])
                    if lvl == "error" and not any(m.startswith(i) for i in ignored)]
            review = (args.group_adjectives and is_sol(f) and GROUP_ADJ.search(e.msgstr)
                      and e.ctx not in exclude)
            if not errs and not review:
                continue
            b = ow.PoEntry(e.ctx, e.msgid, e.msgstr)
            b.references = [f]
            b.extracted_comments = list(e.extracted_comments)
            items.append((b, errs or ["check group adjective / plural index"]))
            if errs:
                e.msgstr = ""
                changed.add(f)
    for f in changed:
        path = os.path.join(ow.PO_DIR, f)
        ow.write_po(path, all_po[f], ow.read_po(path)[0])
    d = os.path.join(OUT, args.chunk)
    os.makedirs(d, exist_ok=True)
    n = 1 + max([int(os.path.basename(p)[:3]) for p in glob.glob(os.path.join(d, "*.po"))] or [0])
    for i in range(0, len(items), args.size):
        part = []
        for e, reasons in items[i:i + args.size]:
            e.translator_comments = [c for c in e.translator_comments if not c.startswith("rework:")]
            e.translator_comments.append("rework: " + "; ".join(reasons))
            part.append(e)
        header = [f"Rework batch {args.chunk}/{n:03d}, {len(part)} entries.",
                  "Each entry has a '# rework:' comment with the reason. Fix the Finnish,",
                  "keep correct entries as they are, the '# rework:' line may stay (collect drops it)."]
        ow.write_po(os.path.join(d, f"{n:03d}.po"), part, header)
        n += 1
    print(f"{len(items)} entries -> work/out/{args.chunk} ({len(changed)} PO files had entries cleared)")


def cmd_status(args):
    all_po = ow.load_all_po()
    index = {(f, e.ctx): e for f, es in all_po.items() for e in es}
    taken = taken_keys()
    total = collections.OrderedDict()
    for r in load_chunks():
        t = total.setdefault(r["chunk"], [r["route"], 0, 0, 0, collections.Counter()])
        e = index.get((r["po"], r["ctx"]))
        w = int(r["words"])
        t[1] += w
        if e is not None and not todo(e):
            t[2] += w
        elif (r["po"], r["ctx"]) in taken:
            t[3] += w
        t[4][r["po"].replace("text-", "").replace(".po", "")] += w
    print("chunk\troute\twords\tdone\tin batches\tfiles")
    for c, (route, w, done, pending, files) in total.items():
        print(f"{c}\t{route}\t{w}\t{done}\t{pending}\t" + ", ".join(f for f, _ in files.most_common(4)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--tag", default="", help="chunk name infix, e.g. D -> SD01, TD01")
    sub.add_parser("status")
    p = sub.add_parser("next")
    p.add_argument("chunk")
    p.add_argument("--words", type=int, default=2000)
    p = sub.add_parser("check")
    p.add_argument("files", nargs="+")
    p.add_argument("--warnings", action="store_true", help="also list warnings")
    p = sub.add_parser("collect")
    p.add_argument("chunks", nargs="+", help="finished chunks to collect, e.g. S01 T03")
    p.add_argument("--fuzzy", action="store_true",
                   help="apply entries with errors as fuzzy instead of leaving them")
    p = sub.add_parser("rework")
    p.add_argument("chunk", help="new chunk name, e.g. R01")
    p.add_argument("--size", type=int, default=40)
    p.add_argument("--group-adjectives", action="store_true")
    p.add_argument("--exclude-keys", help="file of msgctxt keys already reviewed")
    p.add_argument("--skip", nargs="*", default=[], help="work/out chunks still in progress")
    args = ap.parse_args()
    {"plan": cmd_plan, "status": cmd_status, "next": cmd_next,
     "check": cmd_check, "collect": cmd_collect, "rework": cmd_rework}[args.cmd](args)


if __name__ == "__main__":
    main()
