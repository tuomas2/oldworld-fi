#!/usr/bin/env python3
"""Maintain glossary/terms.tsv: generate Finnish forms and apply them to PO files.

Usage:
  .venv/bin/python tools/glossary.py generate   # fill the forms column (needs uralicNLP)
  python3 tools/glossary.py apply                # write glossary terms into translations/fi
  (generate/apply take --only batch.tsv: restrict to that batch; the full run
   overwrites later PO fixes such as capitalisation, so use --only for new terms)
  python3 tools/glossary.py review > docs/glossary-review.md
  python3 tools/glossary.py add batch.tsv        # merge ztype<TAB>fi<TAB>notes[<TAB>layout]

terms.tsv columns:
  ztype   text key (an _F twin with the same English is updated too)
  en      English (first form), for reading
  fi      Finnish base form. The last word inflects. Earlier words that agree
          with it (adjectives) are marked with '*': "*pyhä kaupunki".
          Plural-only words are marked with '(pl)': "sotavaunut(pl)".
  layout  noun | name | group | none (none = not inflected)
  status  draft | approved
  notes   free text
  forms   generated '~'-joined forms (do not edit by hand unless locked=1)
  locked  1 = forms were edited by hand, generate leaves them alone
"""
import csv
import re
import os
import sys

import grammar
import owtext as ow

TSV = os.path.join(ow.ROOT, "glossary", "terms.tsv")
COLUMNS = ["ztype", "en", "fi", "layout", "status", "notes", "forms", "locked"]
CASE_TAGS = ["Nom", "Gen", "Par", "Ine", "Ela", "Ill", "Ade", "Abl", "All", "Ess", "Tra"]


def read_terms():
    if not os.path.exists(TSV):
        return []
    with open(TSV, encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f, delimiter="\t")]


def write_terms(rows):
    os.makedirs(os.path.dirname(TSV), exist_ok=True)
    with open(TSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter="\t", lineterminator="\n",
                           extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})


# ---------------------------------------------------------------------------
# Form generation
# ---------------------------------------------------------------------------

_cache = {}

# Common words used by analogy for unknown words with the same ending.
ANALOGS = ["ammattilainen", "työläinen", "ihminen", "kaunis", "vieras", "mies",
           "rakennus", "kysymys", "vapaus", "tyytyväisyys", "kuningas", "rikas",
           "puhelin", "avain", "lämmin", "kaupunki", "soturi", "kivi", "vesi",
           "uusi", "sisar", "tytär", "työ", "maa", "puu", "tie", "kirje", "huone",
           "laite", "vaunu", "laiva", "talo", "kylä", "pöytä", "silta", "kauppa",
           "pappi", "ruhtinas", "jumala", "temppeli", "linna", "torni", "muuri",
           "pyramidi", "metodi", "kassiitti", "kreikkalainen", "egyptiläinen",
           "radio", "kolibri", "kamari", "pakana", "eliitti", "kalastaja", "probleemi", "kela"]


def _rank(cands, lemma, number, case):
    """Pick the standard written form among generator variants."""
    has_isiin = number == "Pl" and case == "Ill" and any(c.endswith(("isiin", "isiin")) for c in cands)
    harm = _harmony(lemma)

    def score(c):
        pen = 0
        if has_isiin and not c.endswith("isiin"):
            pen += 1          # alueihin -> alueisiin
        if ("ae" in c and "ae" not in lemma) or ("äe" in c and "äe" not in lemma):
            pen += 2          # laen, laessa -> lain, laissa
        if "’" in c or "'" in c:
            pen += 10
        ch = re.sub(r"h[aeiouyäö]n$", "", c) if case == "Ill" else c
        if ch.count("h") > lemma.count("h"):
            pen += 5          # archaic h-forms: tietehien, aluehia
        if c.endswith(("tten", "tten")):
            pen += 3          # teitten -> teiden
        if number == "Pl" and case == "Gen" and c.endswith("in") \
                and not c.endswith(("ien", "jen", "den", "ten", "sen", "nen")):
            pen += 3          # käskyin -> käskyjen
        if c.endswith(("isien", "sien")) and lemma.endswith(("nen", "s")):
            pen += 1          # hovilaisien -> hovilaisten
        if lemma[-1:] in "oö" and c.endswith(("oita", "öitä")):
            pen += 2          # neuvostoita -> neuvostoja
        if case == "Par" and number == "Sg" and c.endswith(("ata", "ätä")) \
                and lemma.endswith(("a", "ä")):
            pen += 2          # satamata -> satamaa
        if case == "Ess" and c.endswith(("snä", "sna", "ssä", "ssa")) and lemma.endswith("s"):
            pen += 6          # miesnä -> miehenä (outweighs the h penalty)
        if number == "Pl" and case == "Gen" and lemma[-2:] in ("aa", "ee", "ii", "oo", "uu", "yy", "ää", "öö") \
                and c.endswith("ien") and not c.endswith("iden"):
            pen += 2          # teien -> teiden
        if c.endswith(("tonten", "tönten")):
            pen += 4          # armotonten -> armottomien
        if number == "Pl" and lemma.endswith("a"):
            groups = re.findall("[aeiouyäö]+", lemma)
            if len(groups) == 2:
                o_plural = bool(re.search(r"o[ij]", c[len(lemma) - 2:]))
                # kala -> kaloja, steela -> steeloja; sota -> sotia, kulta -> kultia
                if o_plural != (groups[0][0] in "aei"):
                    pen += 2
        prefix = 0
        for a, b in zip(c, lemma):
            if a != b:
                break
            prefix += 1
        tail = c[prefix:]
        if any(ch in ("äöy" if harm == "a" else "aou") for ch in tail):
            pen += 1          # polyteismista/-iltä mix -> one harmony
        return (pen, -prefix, len(c), c)
    return sorted({c for c in cands}, key=score)[0]


def _gen(word, number, case, pos_list=("N", "A", "N+Prop")):
    from uralicNLP import uralicApi  # imported lazily: optional dependency
    for pos in pos_list:
        key = (word, pos, number, case)
        if key not in _cache:
            res = uralicApi.generate(f"{word}+{pos}+{number}+{case}", "fin")
            cands = [r[0] for r in res] if res else []
            if number == "Pl" and len(set(cands)) > 1:
                # Drop variants identical to the singular (lakia as Pl+Par of laki).
                sg = _gen(word, "Sg", case, (pos,))
                cands = [c for c in cands if c != sg] or cands
            _cache[key] = _rank(cands, word, number, case) if cands else None
        if _cache[key]:
            return _cache[key]
    return None


def _known(word, plural_only=False):
    number = "Pl" if plural_only else "Sg"
    return _gen(word, number, "Nom") == (word if not plural_only else word + "t")


def _split(lemma, plural_only):
    """Longest known tail of a (compound) word: 'keihäsmies' -> ('keihäs', 'mies')."""
    for i in range(0, len(lemma) - 1):
        head, tail = lemma[:i], lemma[i:]
        if _known(tail, plural_only):
            return head, tail
    return None


def _analog_forms(lemma, numbers, min_suffix=3):
    """Inflect an unknown word like a known word with the same ending."""
    best = None
    for a in ANALOGS:
        s = 0
        while s < min(len(a), len(lemma)) and a[-1 - s] == lemma[-1 - s]:
            s += 1
        if s >= min_suffix and (best is None or s > best[1]):
            best = (a, s)
    if not best:
        return None
    a, s = best
    pa, pl = a[:len(a) - s], lemma[:len(lemma) - s]
    out = {}
    for number in numbers:
        for case in CASE_TAGS:
            f = _gen(a, number, case)
            if f is None or not f.startswith(pa):
                return None
            out[(number, case)] = pl + _reharmonize(f[len(pa):], _harmony(lemma))
    return out


def _reharmonize(suffix, a):
    table = str.maketrans("äöy", "aou") if a == "a" else str.maketrans("aou", "äöy")
    return suffix.translate(table)


def _harmony(word):
    """'a' for back-vowel words, 'ä' for front-vowel words."""
    for ch in reversed(word.lower()):
        if ch in "aou":
            return "a"
        if ch in "äöy":
            return "ä"
    return "ä"


def name_form(name, case):
    """Rule-based singular cases for foreign proper names: Babylonia, Aksum, Julius."""
    a = _harmony(name)
    o = "o" if a == "a" else "ö"
    vowels = "aeiouyäö"
    last = name[-1].lower()
    if last == "s" and name[-2:-1].lower() in "aeiouy":
        # Julius -> Juliuksen, Juliusta, Juliukseen
        stem = name[:-1] + "kse"
        table = {"Nom": name, "Gen": stem + "n", "Par": name + "t" + a,
                 "Ine": stem + "ss" + a, "Ela": stem + "st" + a, "Ill": stem + "en",
                 "Ade": stem + "ll" + a, "Abl": stem + "lt" + a, "All": stem + "lle",
                 "Ess": stem + "n" + a, "Tra": stem + "ksi"}
        return table[case]
    stem = name if last in vowels else name + "i"
    sl = stem[-1].lower()
    long_end = stem[-2:].lower() in ("aa", "ee", "ii", "oo", "uu", "yy", "ää", "öö") \
        or (stem[-2:-1].lower() in vowels and sl in vowels and stem[-2:].lower() not in ("ia", "iä", "ea", "eä", "oa", "ua"))
    par = stem + ("t" + a if long_end else a)
    if long_end:
        ill = stem + "h" + sl + "n"
    else:
        ill = stem + sl + "n"
    table = {"Nom": name, "Gen": stem + "n", "Par": par, "Ine": stem + "ss" + a,
             "Ela": stem + "st" + a, "Ill": ill, "Ade": stem + "ll" + a,
             "Abl": stem + "lt" + a, "All": stem + "lle", "Ess": stem + "n" + a,
             "Tra": stem + "ksi"}
    return table[case]


def name_plural_form(name, case):
    """Plural of -us proper names: Julius -> Juliukset, Juliusten, Juliuksia."""
    if not (name.endswith("s") and name[-2:-1] in "aeiouy"):
        return None
    a = _harmony(name)
    st = name[:-1] + "ksi"
    table = {"Nom": name[:-1] + "kset", "Gen": name + "ten", "Par": st + a,
             "Ine": st + "ss" + a, "Ela": st + "st" + a, "Ill": st + "in",
             "Ade": st + "ll" + a, "Abl": st + "lt" + a, "All": st + "lle",
             "Ess": st + "n" + a, "Tra": st + "ksi"}
    return table[case]


def loan_plural_form(word, case):
    """Plural of consonant-final loanwords: odeion -> odeionit, odeioneja."""
    if word[-1].lower() in "aeiouyäö":
        return None
    a = _harmony(word)
    st = word + "ei"
    table = {"Nom": word + "it", "Gen": word + "ien", "Par": word + "ej" + a,
             "Ine": st + "ss" + a, "Ela": st + "st" + a, "Ill": st + "hin",
             "Ade": st + "ll" + a, "Abl": st + "lt" + a, "All": st + "lle",
             "Ess": st + "n" + a, "Tra": st + "ksi"}
    return table[case]


def _plural_lemma(word):
    """Singular lemma of a plural-only word: kapinalliset -> kapinallinen,
    kassiitit -> kassiitti (strong grade)."""
    if word.endswith("set"):
        return word[:-3] + "nen"
    if not word.endswith("t"):
        return word
    try:
        from uralicNLP import uralicApi
        for a, _w in uralicApi.analyze(word, "fin"):
            lem = a.split("+")[0]
            if ("+N+Pl+Nom" in a or "+A+Pl+Nom" in a) and "#" not in a and lem != word:
                return lem
    except ImportError:
        pass
    cands = [word[:-1]]
    if len(word) > 3 and word[-3] in "tkp":
        cands.append(word[:-2] + word[-3] + word[-2])
    for c in cands:
        try:
            if _gen(c, "Pl", "Nom") == word:
                return c
        except ImportError:
            break
    return cands[-1] if len(cands) > 1 and word[-3] == word[-4:-3] else cands[0]


def inflect_word(word, number, case):
    plural_only = word.endswith("(pl)")
    if plural_only:
        word = word[:-4]
        number = "Pl"
    lemma = _plural_lemma(word) if plural_only else word
    cap = lemma[:1].isupper()
    base = lemma.lower() if cap else lemma
    out = None
    # Derivations like hovi+lainen are split wrongly; inflect them by analogy.
    if base.endswith("nen"):
        forms = _analog_forms(base, [number])
        out = forms.get((number, case)) if forms else None
    sp = None if out else (_split(base, False) or (_split(base, True) if plural_only else None))
    if sp:
        head, tail = sp
        f = _gen(tail, number, case)
        out = head + f if f else None
    if out is None:
        forms = _analog_forms(base, [number]) or _analog_forms(base, [number], 2)
        out = forms.get((number, case)) if forms else None
    if out is None and cap:
        return name_form(lemma, case) if number == "Sg" else name_plural_form(lemma, case)
    if out is None and not plural_only and lemma[-1:].isalpha() and lemma[-1] not in "aeiouyäö":
        # Unknown consonant-final loanword (odeion, zikkurat)
        if number == "Sg":
            return name_form(lemma, case)
        return name_plural_form(lemma, case) or loan_plural_form(lemma, case)
    if out and cap:
        out = out[0].upper() + out[1:]
    return out


_MARKUP_PREFIX = re.compile(r"^((?:(?:icon|link|Link)\([^)]*\)|\{[^}]*\})-?)(.*)$")
_FIXED_WORD = re.compile(r"^(?:[IVX]+|\(.*|[^(]*\)|\{[^}]*\}|[-–])$")


def inflect_phrase(fi, number, case):
    words = fi.split(" ")
    out = []
    head = max((i for i, w in enumerate(words) if not _FIXED_WORD.match(w)), default=len(words) - 1)
    for i, w in enumerate(words):
        agree = w.startswith("*")
        w = w.lstrip("*")
        prefix = ""
        m = _MARKUP_PREFIX.match(w)
        if m and m.group(2):
            prefix, w = m.group(1), m.group(2)
        if (i == head or agree) and not _FIXED_WORD.match(w):
            f = inflect_word(w, number, case)
            if f is None:
                return None
            out.append(prefix + f)
        else:
            out.append(prefix + w.replace("(pl)", ""))
    return " ".join(out)


def generate_forms(fi, layout):
    if layout in ("none", "") or not fi:
        return fi.replace("*", "").replace("(pl)", ""), []
    if layout == "group":
        # "Assyria|assyrialainen": name (singular cases, or plural for a
        # plural-only name such as "skyytit(pl)"), then member sg and pl.
        if "|" not in fi:
            return "", ["group layout needs 'name|member'"]
        name, member = fi.split("|", 1)
        a, ma = generate_forms(name, "name")
        b, mb = generate_forms(member, "noun")
        return (a + "~" + b if a and b else ""), ma + mb
    numbers = ["Sg"] if layout == "name" else ["Sg", "Pl"]
    forms, missing = [], []
    for number in numbers:
        for case in CASE_TAGS:
            f = inflect_phrase(fi, number, case)
            if f is None:
                missing.append(f"{number}+{case}")
                f = ""
            forms.append(f)
    return "~".join(forms), missing


def only_keys(argv):
    """`--only batch.tsv` limits generate/apply to the ztypes of that batch.

    The full commands regenerate/overwrite every term; later fixes made directly in
    the PO files (capitalisation, lowercase wraps) are then lost. Use --only for
    new batches.
    """
    if "--only" not in argv:
        return None
    path = argv[argv.index("--only") + 1]
    with open(path, encoding="utf-8") as fh:
        return {line.split("\t")[0].strip() for line in fh if line.strip()}


def cmd_generate(only=None):
    rows = read_terms()
    problems = 0
    for r in rows:
        if r.get("locked") == "1" or (only is not None and r["ztype"] not in only):
            continue
        forms, missing = generate_forms(r["fi"], r.get("layout") or "noun")
        r["forms"] = forms
        if missing:
            problems += 1
            print(f"{r['ztype']} '{r['fi']}': cannot generate {', '.join(missing[:6])}"
                  f"{' ...' if len(missing) > 6 else ''}")
    write_terms(rows)
    print(f"{len(rows)} terms, {problems} need manual forms", file=sys.stderr)


# ---------------------------------------------------------------------------
# Apply to PO files and review table
# ---------------------------------------------------------------------------

def cmd_apply(only=None):
    rows = read_terms()
    by_type = {r["ztype"]: r for r in rows if (r.get("forms") or r.get("fi"))
               and (only is None or r["ztype"] in only)}
    changed = 0
    for path in sorted(os.listdir(ow.PO_DIR)):
        full = os.path.join(ow.PO_DIR, path)
        header, entries = ow.read_po(full)
        en_of = {e.ctx: e.msgid for e in entries}
        dirty = False
        for e in entries:
            if e.obsolete:
                continue
            r = by_type.get(e.ctx)
            if r is None and e.ctx.endswith("_F"):
                base = by_type.get(e.ctx[:-2])
                if base and en_of.get(e.ctx[:-2]) == e.msgid:
                    r = base
            if r is None:
                continue
            value = r.get("forms") or r["fi"].replace("*", "").replace("(pl)", "")
            if "same in every language" in (r.get("notes") or "") and value == e.msgid:
                tag = "check-ignore: identical to English"
                if tag not in e.translator_comments:
                    e.translator_comments.append(tag)
                    dirty = True
            if value and e.msgstr != value:
                e.msgstr = value
                e.set_fuzzy(False)
                e.previous_msgid = None
                dirty = True
                changed += 1
        if dirty:
            ow.write_po(full, entries, header)
    print(f"applied {changed} glossary entries")


def cmd_review():
    rows = read_terms()
    print("# Glossary review\n")
    print("Generated by `tools/glossary.py review`. Forms shown: nominative, genitive,"
          " partitive, inessive, illative, plural nominative.\n")
    print("| Key | English | Suomi | Muotoja | Status | Notes |")
    print("|---|---|---|---|---|---|")
    pick = [0, 1, 2, 3, 5, 11]
    for r in rows:
        forms = (r.get("forms") or "").split("~")
        shown = ", ".join(forms[i] for i in pick if i < len(forms) and forms[i]) if len(forms) > 1 else r["fi"]
        cell = lambda t: (t or "").replace("|", "\\|").replace("\n", " ")
        print(f"| `{r['ztype'][5:]}` | {cell(r['en'])} | **{cell(r['fi'].replace('*', '').replace('(pl)', ''))}** "
              f"| {cell(shown)} | {r.get('status', '')} | {cell(r.get('notes', ''))} |")


def cmd_add(path):
    """Merge a batch TSV (ztype, fi, notes[, layout]) into terms.tsv."""
    import termlist
    cand = {c[1]: c for c in termlist.candidates()}
    rows = read_terms()
    index = {r["ztype"]: r for r in rows}
    added = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            ztype, fi = parts[0], parts[1]
            notes = parts[2] if len(parts) > 2 else ""
            layout = parts[3] if len(parts) > 3 and parts[3] else None
            c = cand.get(ztype)
            r = index.get(ztype)
            if r is None:
                if c is None:
                    print(f"unknown or already done: {ztype}")
                    continue
                r = {"ztype": ztype, "en": c[3].split("~")[0], "status": "draft"}
                rows.append(r)
                index[ztype] = r
                added += 1
            r["fi"] = fi
            r["notes"] = notes
            r["layout"] = layout or r.get("layout") or (c[2] if c else "noun")
            r["forms"] = ""
    write_terms(rows)
    print(f"added {added}, total {len(rows)}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "add":
        cmd_add(sys.argv[2])
        return
    if cmd == "generate":
        cmd_generate(only_keys(sys.argv))
    elif cmd == "apply":
        cmd_apply(only_keys(sys.argv))
    elif cmd == "review":
        cmd_review()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
