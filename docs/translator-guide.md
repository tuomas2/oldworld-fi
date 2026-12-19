# Translator guide: bulk batches

For the agents that translate batches (event stories, UI, help texts). Read
this first, then [style-guide.md](style-guide.md) and section 2 of
[grammar.md](grammar.md) (form layouts and case indices).

## 1. Workflow

You are assigned one chunk (e.g. `S03`). Repeat until `next` says *nothing left*:

```bash
python3 tools/batch.py next S03          # -> work/out/S03/NNN.po
# fill in every msgstr of that file (do not change msgctxt / msgid / references)
python3 tools/batch.py check work/out/S03/NNN.po    # must report 0 errors
git add work/out/S03 && git commit -m "S03: batch NNN"
```

* Edit only `work/out/<your chunk>/`. Never edit `translations/fi/*.po`,
  `glossary/` or tools; the orchestrator merges batch files into the PO files.
* The batch header lists the glossary terms found in the batch: Finnish
  nominative, layout and genitive. Use those words. If you need a game term that
  is not listed, look it up in `glossary/terms.tsv` (column `en` -> `forms`).
  Never invent a second translation for a glossary term.
* `#. de:` / `#. ru:` comments show the official German / Russian text. They help
  with meaning and show how other languages restructured a sentence; the
  English `msgid` is the source.
* Commit after every batch, so progress survives an interruption. `check` must
  pass before each commit (use `--warnings` to see warnings too; fix the ones
  that are real mistakes).
* If an entry is unclear, translate it as well as you can and add a translator
  comment line `# review: <question>` above `#.` in the batch file.

## 2. Placeholders in event texts

A placeholder resolves to a game text whose **Finnish** forms are listed in a
fixed layout. Choose the index by the Finnish case you need; never copy the
English index. An index past the last form silently falls back to form 0.

Cases: 0 nom, 1 gen, 2 part, 3 iness (-ssa), 4 elat (-sta), 5 ill (-an), 6 adess
(-lla), 7 ablat (-lta), 8 allat (-lle), 9 ess (-na), 10 transl (-ksi).
Plural layouts add 11 to these.

| Placeholder | Text | Finnish layout and indices |
|---|---|---|
| `{CHARACTER-n}` | full name, may start with a title (*kuningas Kyros*) | name: 0-10 |
| `{CHARACTER-SHORT-n}` | first name (*Kyros*) | name: 0-10 |
| `{CHARACTER-POSS-n}`, `{CHARACTER-SHORT-POSS-n}`, `{PLAYER-POSS-n}` | English adds *'s* | **never use**: write `{CHARACTER-n,1}`, `{CHARACTER-SHORT-n,1}`, `{PLAYER-n,1}` |
| `{CITY-n}` | city name | name: 0-10 |
| `{PLAYER-n}`, `{NATION-n}` | nation (*Assyria*) | group: 0-10 country (*Assyriassa*), 11-21 adjective / one member (*assyrialainen*), 22-32 the people (*assyrialaiset*) |
| `{FAMILY-n}` | family (*sargonidit*) | group: 0-10 the family as a plural (*sargonidien*), 11-21 one member / adjective (*sargonidi*), 22-32 members |
| `{TRIBE-n}` | tribe (*gallialaiset*) | group: 0-10 the tribe as a people, 11-21 adjective / member, 22-32 members |
| `{RELIGION-n}` | religion (*zarathustralaisuus*) | group: 0-10 the religion, 11-21 adherent / adjective (*zarathustralainen*), 22-32 adherents |
| `{TITLE-n}`, `{UNIT-n}`, `{LAW-n}`, `{RESOURCE-n}`, `{THEOLOGY-n}`, `{TRAIT-n}` | glossary noun | noun: 0-10 singular, 11-21 plural |
| `{RELATIVE-n}` | relation to you (*puolisosi*, *poikasi*) | name: 0-10, already has the possessive suffix |
| `{GOAL-n}`, `{TECH-n}`, `{IMPROVEMENT-n}`, `{OCCURRENCE-n}` | glossary term | check its layout in `glossary/terms.tsv`; layout `none` = one form, use no index |
| `{Sn.PRIEST}` | priest of a religion | noun: 0-10, plural 11-21 |
| `{Sn.GOD}`, `{Sn.PAGANGOD}`, `{Sn.LOVEGOD}`, `{Sn.HERO}`, `{Sn.HOLYTEXT}`, `{Sn.LANGUAGE}`, `{Sn.ICON}` | name / word | **singular only, 0-10** (some have only 11 forms) |
| `{Sn.WEAPON}` | weapon | noun: 0-10, plural 11-21 |
| `{0}`, `{1}`... numbers | number | use `{singular_N:a:b}` for agreement: 1 + nominative, otherwise partitive |

English index → Finnish index for the frequent cases:

| English | Meaning | Finnish |
|---|---|---|
| `{PLAYER-0,1}` | *Assyrian* (adjective) | `{PLAYER-0,11}` (+ case: `,14` = *assyrialaisessa*) |
| `{PLAYER-0,3}` | *Assyrians* | `{PLAYER-0,22}` (+ case) |
| `{RELIGION-1,1}` | *Zoroastrian* | `{RELIGION-1,11}` (+ case) |
| `{RELIGION-1,3}` | *Zoroastrians* | `{RELIGION-1,22}` (+ case) |
| `{FAMILY-1,1}` | *Sargonids* | `{FAMILY-1}` (+ case 0-10) |
| `{FAMILY-1,2}` | *Sargonid* (adjective) | `{FAMILY-1,11}` (+ case) |
| `{TRIBE-1,1}` | *Gallic* | `{TRIBE-1,11}` (+ case) |
| `{UNIT-1,2}` | plural | `{UNIT-1,11}` (+ case) |

Examples:

* *The followers of {RELIGION-1} are ill at ease.* → *{sentencecase:{RELIGION-1,22}} ovat levottomia.*
* *in {CITY-2}* → *{CITY-2,3}*; *to {CITY-2}* → *{CITY-2,5}*; *from {PLAYER-0}* (the nation) → *{PLAYER-0,4}*
* *{CHARACTER-0}'s time in {CITY-1}* → *{CHARACTER-0,1} oleskelu {CITY-1,3}*
* *We must weather {S1.PAGANGOD,1} disfavor.* → *Meidän on kestettävä {S1.PAGANGOD,1} epäsuosio.*

Inflect the placeholder itself; do not dodge the case with an apposition.
Write *{CITY-1,3}* (*Babylonissa*), not *kaupungissa {CITY-1}*; *{PLAYER-4,5}*
(*Assyriaan*), not *valtakuntaan {PLAYER-4}*. Every name has all eleven cases.

Frequent case choices that go wrong:

| Meaning | Case | Example |
|---|---|---|
| from a person ("a gift from X", "word from X") | ablative 7 | `{CHARACTER-0,7}` *Kyrokselta* |
| from a place / out of | elative 4 | `{CITY-1,4}` *Babylonista* |
| to a person | allative 8 | `{CHARACTER-0,8}` |
| into a place / relations *with* a nation | illative 5 / `{PLAYER-1,1} kanssa` | `{CITY-1,5}`, *suhteet {PLAYER-1,1} kanssa* |
| addressing someone (vocative) | nominative 0 | *{CHARACTER-SHORT-1}, kuuntele!* |
| object of a law/religion (*tunnustaa X*, *vastustaa X*) | partitive 2 | `{RELIGION-1,2}`, `{LAW-3,2}` |

* A family or tribe in forms 0-10 is a **plural** people (*sargonidit*, *gallialaiset*): the verb is plural (*{sentencecase:{FAMILY-1}} ovat ...*).
* An adjective from a group placeholder agrees with its noun **in number and case**.
  Singular noun -> 11-21, plural noun -> 22-32 (most common error so far):

  | Finnish | Index | | Finnish | Index |
  |---|---|---|---|---|
  | assyrialainen lähettiläs | 11 | | assyrialaiset lähettiläät | 22 |
  | assyrialaisen lähettilään | 12 | | assyrialaisten lähettiläiden | 23 |
  | assyrialaista lähettilästä | 13 | | assyrialaisia lähettiläitä | 24 |
  | assyrialaisella lähettiläällä | 17 | | assyrialaisilla lähettiläillä | 28 |
  | assyrialaiselta lähettiläältä | 18 | | assyrialaisilta lähettiläiltä | 29 |
  | assyrialaiselle lähettiläälle | 19 | | assyrialaisille lähettiläille | 30 |

  *hienoja karthagolaisia tavaroitamme* = `{PLAYER-0,24}`. A possessive "the
  Assyrians' X" is the genitive plural 23 (*assyrialaisten sotilaat*) or the
  country genitive 1 (*Assyrian sotilaat*).
* `{random_...}` branches must each fit the same Finnish sentence frame (same case).
* Keys whose English text is a placeholder or dummy (`placeholder`, `n/a`, `TBD`) are copied unchanged.
* `check` reports *English index kept* when a group/law/unit placeholder keeps the English index. If the Finnish case really is the same number, add `# check-ignore: English index kept` above the entry.
* Before committing a batch, reread every sentence with a placeholder and say the rendered Finnish to yourself with a real name (*Babylon*, *Assyria*, *sargonidit*, *orjuus*). Fix anything that sounds wrong.

## 3. Conditionals and modifiers

* `{G0:he:she}` → *hän*: drop the switch when both branches are the same in
  Finnish. Keep it where Finnish differs: `{G0:kuningas:kuningatar}`,
  `{G0:poika:tytär}`. `{masculine_0:a:b}` works the same way.
* `{random_R0:a:b:c}` picks one branch at random: translate every branch, keep
  the number of branches, and make every branch fit the same sentence.
* `{singular_0:a:b}`: translate both branches.
* `{lowercase:...}`, `{uppercase:...}`, `{sentencecase:...}` change the case of
  the first letter / everything; markup is skipped. Finnish nationalities,
  religion adherents, families, tribes and titles are **lowercase** in the
  layout, so a sentence that starts with one of them needs
  `{sentencecase:...}`: *{sentencecase:{PLAYER-0,22}} hyökkäävät!*.
  A sentence that starts with `{CHARACTER-n}` also needs it, because the full
  name may begin with a lowercase title.
* Keep every `{...}`, `link(...)`, `icon(...)`, `<...>` tag and `\n`. Their
  order may change. `link(X)` takes a case index like a placeholder:
  `link(CONCEPT_CITY,3)` = *kaupungissa*.

## 4. Language

* Natural Finnish, not word-for-word English. Restructure sentences freely as
  long as every placeholder survives. Avoid English possessive chains
  (*X's Y's Z*) and long noun strings.
* Address the player as *sinä* (*kansasi*, *sinun hovisi*). Courtiers may say
  *Herrani* / *Majesteetti*.
* Options (`TEXT_EVENTOPTION_*`) are short decisions; keep them short. Option
  help texts (`*_HELP`) are rules text: plain and precise.
* Titles (`*_TITLE`) are short headlines, first word capitalised only.
* Quotation marks ” ”, en dash –, ellipsis ….
