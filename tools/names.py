#!/usr/bin/env python3
"""Phase 3: proper names (character names, city names, map element names).

    tools/names.py propose   # work/names/proposals.tsv: Finnish nominative proposals
    (a reviewer edits the `fi` column: established Finnish exonyms, compounds)
    tools/names.py apply     # 11-form `name` paradigms -> translations/fi/*.po

`fi` may be a nominative (the paradigm is generated) or a full paradigm of
11 forms separated by `~` (taken as is, for plurals and irregular words).
Map names ending in a geographic head noun inflect only the head:
Indusjoki -> Indusjoen, Rio Grande -joki -> Rio Grande -joen.
"""

import csv
import glob
import os
import re
import sys

import owtext as ow

BASES = ("text-name", "text-cityName", "text-mapElementNames")
# Base-game files plus their DLC variants (text-name-wd.po, ...).
FILES = sorted(os.path.basename(p) for b in BASES
               for p in glob.glob(os.path.join(ow.PO_DIR, b + "*.po"))
               if re.fullmatch(re.escape(b) + r"(-[a-z0-9-]+)?\.po", os.path.basename(p)))


def is_map(f):
    return f.startswith("text-mapElementNames")
PROPOSALS = os.path.join(ow.ROOT, "work", "names", "proposals.tsv")
CASES = ["Nom", "Gen", "Par", "Ine", "Ela", "Ill", "Ade", "Abl", "All", "Ess", "Tra"]

# Hand-checked paradigms of geographic head nouns (generator mistakes: lahti, vuori).
HEADS = {h.split("~")[0]: h.split("~") for h in [
    "joki~joen~jokea~joessa~joesta~jokeen~joella~joelta~joelle~jokena~joeksi",
    "saari~saaren~saarta~saaressa~saaresta~saareen~saarella~saarelta~saarelle~saarena~saareksi",
    "saaret~saarten~saaria~saarissa~saarista~saariin~saarilla~saarilta~saarille~saarina~saariksi",
    "vuori~vuoren~vuorta~vuoressa~vuoresta~vuoreen~vuorella~vuorelta~vuorelle~vuorena~vuoreksi",
    "vuoret~vuorten~vuoria~vuorissa~vuorista~vuoriin~vuorilla~vuorilta~vuorille~vuorina~vuoriksi",
    "vuoristo~vuoriston~vuoristoa~vuoristossa~vuoristosta~vuoristoon~vuoristolla~vuoristolta~vuoristolle~vuoristona~vuoristoksi",
    "metsä~metsän~metsää~metsässä~metsästä~metsään~metsällä~metsältä~metsälle~metsänä~metsäksi",
    "metsät~metsien~metsiä~metsissä~metsistä~metsiin~metsillä~metsiltä~metsille~metsinä~metsiksi",
    "metsämaa~metsämaan~metsämaata~metsämaassa~metsämaasta~metsämaahan~metsämaalla~metsämaalta~metsämaalle~metsämaana~metsämaaksi",
    "ylänkö~ylängön~ylänköä~ylängössä~ylängöstä~ylänköön~ylängöllä~ylängöltä~ylängölle~ylänkönä~ylängöksi",
    "ylängöt~ylänköjen~ylänköjä~ylängöissä~ylängöistä~ylänköihin~ylängöillä~ylängöiltä~ylängöille~ylänköinä~ylängöiksi",
    "laakso~laakson~laaksoa~laaksossa~laaksosta~laaksoon~laaksolla~laaksolta~laaksolle~laaksona~laaksoksi",
    "meri~meren~merta~meressä~merestä~mereen~merellä~mereltä~merelle~merenä~mereksi",
    "valtameri~valtameren~valtamerta~valtameressä~valtamerestä~valtamereen~valtamerellä~valtamereltä~valtamerelle~valtamerenä~valtamereksi",
    "tasanko~tasangon~tasankoa~tasangossa~tasangosta~tasankoon~tasangolla~tasangolta~tasangolle~tasankona~tasangoksi",
    "tasangot~tasankojen~tasankoja~tasangoissa~tasangoista~tasankoihin~tasangoilla~tasangoilta~tasangoille~tasankoina~tasangoiksi",
    "alanko~alangon~alankoa~alangossa~alangosta~alankoon~alangolla~alangolta~alangolle~alankona~alangoksi",
    "autiomaa~autiomaan~autiomaata~autiomaassa~autiomaasta~autiomaahan~autiomaalla~autiomaalta~autiomaalle~autiomaana~autiomaaksi",
    "aavikko~aavikon~aavikkoa~aavikossa~aavikosta~aavikkoon~aavikolla~aavikolta~aavikolle~aavikkona~aavikoksi",
    "lahti~lahden~lahtea~lahdessa~lahdesta~lahteen~lahdella~lahdelta~lahdelle~lahtena~lahdeksi",
    "järvi~järven~järveä~järvessä~järvestä~järveen~järvellä~järveltä~järvelle~järvenä~järveksi",
    "harju~harjun~harjua~harjussa~harjusta~harjuun~harjulla~harjulta~harjulle~harjuna~harjuksi",
    "selänne~selänteen~selännettä~selänteessä~selänteestä~selänteeseen~selänteellä~selänteeltä~selänteelle~selänteenä~selänteeksi",
    "suisto~suiston~suistoa~suistossa~suistosta~suistoon~suistolla~suistolta~suistolle~suistona~suistoksi",
    "salmi~salmen~salmea~salmessa~salmesta~salmeen~salmella~salmelta~salmelle~salmena~salmeksi",
    "kanaali~kanaalin~kanaalia~kanaalissa~kanaalista~kanaaliin~kanaalilla~kanaalilta~kanaalille~kanaalina~kanaaliksi",
    "nummi~nummen~nummea~nummessa~nummesta~nummeen~nummella~nummelta~nummelle~nummena~nummeksi",
    "painanne~painanteen~painannetta~painanteessa~painanteesta~painanteeseen~painanteella~painanteelta~painanteelle~painanteena~painanteeksi",
    "kukkula~kukkulan~kukkulaa~kukkulassa~kukkulasta~kukkulaan~kukkulalla~kukkulalta~kukkulalle~kukkulana~kukkulaksi",
    "kukkulat~kukkuloiden~kukkuloita~kukkuloissa~kukkuloista~kukkuloihin~kukkuloilla~kukkuloilta~kukkuloille~kukkuloina~kukkuloiksi",
    "niemi~niemen~niemeä~niemessä~niemestä~niemeen~niemellä~niemeltä~niemelle~niemenä~niemeksi",
    "lähde~lähteen~lähdettä~lähteessä~lähteestä~lähteeseen~lähteellä~lähteeltä~lähteelle~lähteenä~lähteeksi",
    "keidas~keitaan~keidasta~keitaassa~keitaasta~keitaaseen~keitaalla~keitaalta~keitaalle~keitaana~keitaaksi",
    "tulivuori~tulivuoren~tulivuorta~tulivuoressa~tulivuoresta~tulivuoreen~tulivuorella~tulivuorelta~tulivuorelle~tulivuorena~tulivuoreksi",
    "aro~aron~aroa~arossa~arosta~aroon~arolla~arolta~arolle~arona~aroksi",
    "suo~suon~suota~suossa~suosta~suohon~suolla~suolta~suolle~suona~suoksi",
    "kosket~koskien~koskia~koskissa~koskista~koskiin~koskilla~koskilta~koskille~koskina~koskiksi",
]}

# English head word -> Finnish head noun (proposal only; the reviewer may change it).
EN_HEADS = {
    "River": "joki", "Island": "saari", "Islands": "saaret", "Mountains": "vuoret",
    "Mountain": "vuori", "Range": "vuoristo", "Forest": "metsä", "Forests": "metsät",
    "Woodland": "metsämaa", "Woodlands": "metsämaa", "Plateau": "ylänkö",
    "Highlands": "ylängöt", "Upland": "ylänkö", "Uplands": "ylängöt", "Valley": "laakso",
    "Sea": "meri", "Ocean": "valtameri", "Plain": "tasanko", "Plains": "tasangot",
    "Lowland": "alanko", "Lowlands": "alanko", "Desert": "autiomaa", "Gulf": "lahti",
    "Bay": "lahti", "Lake": "järvi", "Ridge": "selänne", "Delta": "suisto",
    "Strait": "salmi", "Channel": "kanaali", "Heath": "nummi", "Depression": "painanne",
    "Hills": "kukkulat", "Hill": "kukkula", "Cape": "niemi", "Oasis": "keidas",
    "Volcano": "tulivuori", "Steppe": "aro", "Marsh": "suo", "Swamp": "suo",
}


def _glossary():
    # Lazy import: glossary.py needs the uralicNLP venv only for name_form helpers.
    sys.path.insert(0, os.path.dirname(__file__))
    import glossary as g
    return g


def name_paradigm(fi, geo):
    """11 forms for a Finnish nominative (or a given ~ paradigm)."""
    if "~" in fi:
        forms = fi.split("~")
        if len(forms) != 11:
            raise ValueError(f"{fi!r}: needs 11 forms, has {len(forms)}")
        return forms
    if geo:
        for head in sorted(HEADS, key=len, reverse=True):
            prefix = fi[:-len(head)]
            if fi.endswith(head) and len(prefix.strip(" -")) >= 2:
                return [prefix + f for f in HEADS[head]]
    g = _glossary()
    # Multi-word names inflect the last word only (Monte Imperatore -> Monte Imperatoren).
    head, sep, last = fi.rpartition(" ")
    pre = head + sep
    return [pre + g.name_form(last, c) for c in CASES]


def join(name, head):
    """Indus + joki -> Indusjoki; Rio Grande + joki -> Rio Grande -joki."""
    if " " in name:
        return f"{name} -{head}"
    if "-" in name or name[-1].lower() == head[0]:
        return f"{name}-{head}"
    return name + head


def propose_map(en, g):
    words = en.split()
    if words[0] == "The":
        words = words[1:]
    m = re.match(r"^(Gulf|Bay|Lake|Sea|Strait) of (.+)$", " ".join(words))
    if m and EN_HEADS.get(m.group(1)):
        name = m.group(2)
        last = name.split()[-1]
        gen = name[: -len(last)] + g.name_form(last, "Gen")
        return join(gen, EN_HEADS[m.group(1)]), "of"
    if words[0] == "Lake" and len(words) > 1:
        return join(" ".join(words[1:]), "järvi"), "lake"
    if len(words) > 1 and words[-1] in EN_HEADS:
        return join(" ".join(words[:-1]), EN_HEADS[words[-1]]), "head"
    return " ".join(words), "keep"


def cmd_propose():
    g = _glossary()
    rows = []
    for f in FILES:
        for e in ow.read_po(os.path.join(ow.PO_DIR, f))[1]:
            if e.obsolete or e.msgstr or not e.msgid.strip():
                continue
            if is_map(f):
                fi, rule = propose_map(e.msgid, g)
            else:
                fi, rule = e.msgid, "keep"
            rows.append({"po": f, "ctx": e.ctx, "en": e.msgid, "fi": fi, "rule": rule, "note": ""})
    os.makedirs(os.path.dirname(PROPOSALS), exist_ok=True)
    with open(PROPOSALS, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["po", "ctx", "en", "fi", "rule", "note"], delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} proposals -> {os.path.relpath(PROPOSALS, ow.ROOT)}")


def cmd_apply():
    with open(PROPOSALS, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    by_file = {}
    for r in rows:
        by_file.setdefault(r["po"], {})[r["ctx"]] = r
    done = 0
    for f, items in by_file.items():
        path = os.path.join(ow.PO_DIR, f)
        header, entries = ow.read_po(path)
        for e in entries:
            r = items.get(e.ctx)
            if not r or e.obsolete or not r["fi"].strip():
                continue
            e.msgstr = "~".join(name_paradigm(r["fi"].strip(), is_map(f)))
            done += 1
        ow.write_po(path, entries, header)
    print(f"applied {done} name paradigms")


if __name__ == "__main__":
    {"propose": cmd_propose, "apply": cmd_apply}[sys.argv[1]]()
