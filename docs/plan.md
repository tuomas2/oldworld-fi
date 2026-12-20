# Plan: Finnish translation of Old World

Status: **approved 2026-12-18** (phase 0 in progress). Each later phase starts only
after the user approves the previous gate.
Background: [research-language-mod.md](research-language-mod.md), sizes:
[inventory.md](inventory.md).

## 1. Goal and scope

* A translation mod `Translations/Finnish` that adds Finnish (`fi`) through the
  `LANGUAGE_TRANSLATION` slot. The in-game test of `mod/Finnish` passed on macOS
  (language selectable, menu texts changed, `ÅÄÖ åäö` rendered).
* **Scope: base game only** (no DLC owned): ~367,000 words, ~32,000 entries.
  DLC files, scenarios/tutorials (`XML/Mods`) and tool strings are out of scope.
* Untranslated entries fall back to English, so the mod is usable and releasable
  after every phase.

## 2. Repository layout

```
source/Reference/        game files, read-only (updated on game patches)
translations/fi/*.po     translation source of truth, one PO file per text-*.xml
glossary/terms.tsv       approved terminology with Finnish form paradigms
docs/style-guide.md      tone, address form, punctuation, markup rules
tools/                   extract / build / check / stats scripts (Python, stdlib)
mod/Finnish/             static mod files (ModInfo.xml, language-change.xml)
dist/                    build output (git-ignored): Translations/Finnish + zip
```

**PO files** (gettext, decided): `msgctxt` = `zType`, `msgid` = English, `msgstr` =
Finnish. Standard format with editors (Poedit on macOS) for human review;
`#, fuzzy` marks entries whose English changed in a game patch; comments carry
notes and the German/Russian reference text for context. Entries keep the
order of the source file, which keeps event chains together.

## 3. Tooling (phase 0)

| Script | Function |
|---|---|
| `tools/extract.py` | `text-*.xml` -> `translations/fi/*.po`; on re-run merges, keeps translations, marks changed English as fuzzy, drops removed keys. Adds `de`/`ru` text as extracted comments (they show how others split forms). |
| `tools/build.py` | PO -> `dist/Translations/Finnish/text-*-change.xml` (only `zType` + `<fi>`), copies static files, writes `dist/Finnish.zip`. Skips empty and fuzzy entries. |
| `tools/check.py` | Lint every Finnish string against its English source: same `{…}` placeholders and argument indices, `link(...)`, `icon(...)`, `<color>` / `<link>` tags, `{br}`, balanced braces, `~` form count matches the paradigm defined for that entry, glossary terms used consistently, no leftover English. Used by humans, agents and the build (build fails on errors). |
| `tools/inventory.py` | Existing; extended with translated / fuzzy / reviewed progress per file and tier. |

Acceptance: `build.py` reproduces the current test mod from PO files, `check.py`
runs clean on it.

## 4. Grammar design (phase 0, before any terminology)

Old World picks inflected forms by index: `{CITY-0,5}`, `link(CONCEPT_CITY,2)`.
Each language defines its own form layout per word. Finnish layout:

**Nouns, concepts, units, buildings etc. (22 forms):**

| Index | Singular | Index | Plural |
|---|---|---|---|
| 0 | nominatiivi (kaupunki) | 11 | nominatiivi (kaupungit) |
| 1 | genetiivi (kaupungin) | 12 | genetiivi (kaupunkien) |
| 2 | partitiivi (kaupunkia) | 13 | partitiivi (kaupunkeja) |
| 3 | inessiivi (kaupungissa) | 14 | inessiivi |
| 4 | elatiivi (kaupungista) | 15 | elatiivi |
| 5 | illatiivi (kaupunkiin) | 16 | illatiivi |
| 6 | adessiivi (kaupungilla) | 17 | adessiivi |
| 7 | ablatiivi (kaupungilta) | 18 | ablatiivi |
| 8 | allatiivi (kaupungille) | 19 | allatiivi |
| 9 | essiivi (kaupunkina) | 20 | essiivi |
| 10 | translatiivi (kaupungiksi) | 21 | translatiivi |

* **Names** (characters, cities, places, gods): singular forms 0-10 only.
* **Nations, families, tribes, religions**: forms 0-21 for the noun plus extra
  slots for adjective/demonym ("assyrialainen", "assyrialaiset"), layout fixed
  in phase 0 by studying how `ru` and `de` use those entries.
* **Code-defined layouts are kept as-is**: some entries are read by the game
  code with a fixed index (e.g. `TEXT_YIELD_*` = `text~icon+text`). Phase 0
  identifies them from the C# source and from entries where every official
  language keeps the English form count; `check.py` enforces them.
* Paradigms are generated with a Finnish morphology generator (Omorfi /
  Giellatekno FST via `uralicNLP`, run locally) where possible, otherwise by the
  model; all checked by `check.py` and spot-checked by the user.
* `{G0:his:her}` switches: Finnish uses `hän` for both, so the switch usually
  collapses; it is kept where Finnish wording differs (e.g. kuningas/kuningatar).

## 5. Phases

| Phase | Content | Words | Done by | Gate |
|---|---|---:|---|---|
| 0 | Tooling, grammar design, style guide | - | main session | user approves style guide and form layout |
| 1 | Terminology: 3,452 short tier-1 terms -> `glossary/terms.tsv` + PO (first a 50-term draft for review) | ~5,700 | main session (Opus) | user reviews glossary; in-game test |
| 2 ✅ | UI, rules, help texts (tier 2) + tier-1 descriptions: chunks `T01`-`T04` | ~46,000 | orchestration, codex/sonnet (gpt-6.1-terra) | in-game test of a full turn cycle |
| 3 ✅ | Proper names: tier 4 paradigms and exonyms | ~3,000 | generator + main session | spot check |
| 4 ✅ | Event stories + short flavour lists (memory, achievements, audio): chunks `S01`-`S19` | ~284,000 | orchestration, codex/haiku (sol), see 6 | sample review per round |
| 5 | QA and release | - | scripts + user playtest | release zip |

The mod is rebuilt and can be tested after every phase. Phases 2 and 4 run in
parallel (user go-ahead 2026-12-19); phase 3 (names) stays in the main session.

**Model routing (Q18 b, 2026-12-19):** event stories, options, titles, memories,
achievements and audio texts -> cheap model (codex/haiku, *sol*); rules, help,
UI and descriptions -> standard model (codex/sonnet, *terra*). Routing per PO
file is in `tools/batch.py` (`SOL_FILES`).

## 6. Bulk workflow (phases 2 and 4)

* `tools/batch.py plan` splits all untranslated tier 1-3 entries into chunks
  (`work/chunks.tsv`): `S01`-`S19` for the cheap model (~15k words each),
  `T01`-`T04` for the standard model (~12k words each). Event stories are
  grouped by story (title, text, options and option help from
  `eventStory.xml` / `eventOption.xml`), other files by key prefix.
* One child container per chunk, at most 4 running (grant limit). The child
  loops `batch.py next` -> translate -> `batch.py check` -> commit, writing only
  `work/out/<chunk>/NNN.po` (~2,000 words per batch). Children never edit
  `translations/fi/*.po`, so parallel chunks cannot conflict.
* Briefing: [translator-guide.md](translator-guide.md) (workflow, placeholder
  layouts, conditionals), [style-guide.md](style-guide.md),
  [grammar.md](grammar.md); each batch header lists the glossary terms it uses.
* On `done` the orchestrator merges the child branch, runs `batch.py collect`
  (applies entries that pass `check.py`; failures stay in `work/out`), rebuilds,
  spot-checks a sample and commits. `batch.py status` shows progress.
* Review: the orchestrator reads a sample of every chunk; the user reviews a
  random sample per round in game. Systematic errors go back as rework chunks.

## 7. Style guide (to be written in phase 0)

* The player is addressed with **sinä** (decided; te-form feels artificial in Finnish).
* Historical tone in events, plain modern Finnish in UI and help texts.
* Finnish number format (`1 000`, `2,5`), ruler numbering `Hammurabi II`.
* Capitalisation: Finnish sentence case in UI (`Päätä vuoro`, not `Päätä Vuoro`).
* Exonyms: established Finnish names where they exist (Ateena, Babylon, Rooma,
  Karthago, Egypti, Persia); others unchanged (decided).

## 8. Game updates

On a new game version: replace `source/Reference`, run `extract.py` (new
entries appear empty, changed entries become fuzzy), translate the delta, rebuild.

## 9. Installation (macOS)

User folder: `~/Library/Application Support/OldWorld/`. Copy
`dist/Translations/Finnish` to `~/Library/Application Support/OldWorld/Translations/Finnish`,
enable it in Mods -> Translations, choose Suomi in Options. (Windows:
`Documents/My Games/OldWorld/Translations/`.)

## 10. Phase 0 deliverables

* [x] `tools/extract.py`, `tools/build.py`, `tools/check.py`, `tools/owtext.py`
* [x] `translations/fi/*.po` for 48 base-game files (30,973 entries)
* [x] `check.py` validated against the official de/ru/fr/es translations
* [x] [grammar.md](grammar.md): engine rules, form layouts (group layout provisional)
* [x] [style-guide.md](style-guide.md)
* [x] Paradigm generation feasibility: uralicNLP works for common nouns
* [x] User approval of style guide and form layout -> phase 1 (2026-12-18)

## 11. Phase 1 status

* [x] 62-term core draft approved (Q15)
* [x] All tier-1 short terms in `glossary/terms.tsv` (2,870 rows from
  `glossary/batches/01..12`), applied to PO: 3,464 translated entries,
  `check.py` 0 errors / 0 warnings
* [x] Generator: group layout, proper names, plural-only words, markup
  prefixes, roman numerals; hand-locked paradigms where the analyser fails
  (relations with possessive suffix, *vuori*, *tee*, *peltasti*, ...)
* [ ] User review of `docs/glossary-review.md` and in-game test
* Left on purpose: `TEXT_CHARACTER_POSSESSIVE_SUFFIX` (unused, Finnish has no
  `zPossessiveMethod`)

## 11b. Bulk translation status (2026-12-19)

* [x] All chunks `S01`-`S19` (sol) and `T01`-`T04` (terra) collected
* [x] Phase 3: 2,203 name entries via `tools/names.py` (proposals reviewed by terra, chunk `N01`)
* [x] Quality: sample review of sol output found 13 % serious errors in round 1
  and 8 % in round 2 (mostly placeholder case / group adjective number);
  fixed by lints in `check.py` plus terra rework chunks `R01`-`R03` (~735 entries)
* [x] 30,972 translated entries, `check.py` 0 errors; only
  `TEXT_CHARACTER_POSSESSIVE_SUFFIX` left empty on purpose
* [x] Tutorials (Q24/Q25, 2026-12-20): `text-learnToPlay5.po` translated, but the
  game does not load translation-mod files inside the LearnToPlay scenarios
  (mod listed as active, language slot falls back to the unnamed base
  `LANGUAGE_TRANSLATION`). Tried: change files, `<Translation>` field, `Infos/`
  copy, overlay in `StreamingAssets/Mods/LearnToPlay5`. Tutorial POs are kept but
  not built; tutorials are played in English.
* [ ] Phase 5: user in-game test, fixes from findings, release zip

## 12. Risks

* Code-defined form indices not found in phase 0 -> wrong word forms in some
  messages. Mitigation: grep of C# source + in-game testing per phase.
* Names inside character name chains (cognomen, title, nation) may compose in
  ways that clash with case endings. Mitigation: phase 3 tests in game.
* Machine translation quality in events. Mitigation: glossary, style guide,
  review pass, user samples; mod can ship with events partly in English.

## 11c. Playtest fixes, grammar passes and DLC (2026-12-20)

* Playtest fixes (maineikas, karttatyyppi, imperative objects, opinion duration).
* Grammar pass A (UI/help/terms, 177 fixes) and B (stories, 302 fixes) by sonnet
  proofreaders; 662 `henkilö {CHARACTER}` appositions replaced by inflected names
  (check.py lints the apposition now).
* Q32: all DLC texts in scope (7,777 entries): glossary batches 13-14, 209 names,
  chunks SD01-SD07 (sol) and TD01-TD02 (terra), grammar pass C (157 fixes).
  English keys that pack two concepts (Coalition~Supremacy, Family Control~Control)
  use 0-10 / 11-21 in Finnish.
* `glossary.py generate/apply` must be run with `--only batch.tsv`: a full run
  overwrites later PO fixes.
* Total 38,750 translated entries, check.py 0 errors.
