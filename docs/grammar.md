# Finnish grammar in Old World texts

How Finnish inflection is expressed with the game's text engine. Machine-readable
counterpart: [tools/grammar.py](../tools/grammar.py). Engine facts are from
`source/Reference/Source/Base/Game/GameCore/Text/TextEntry.cs`.

## 1. Engine rules (verified in the C# source)

1. A text whose value contains `~` has numbered forms: `kaupunki~kaupungin~...`.
2. A reference picks a form: `{CITY-0,3}`, `{1,7_religion}`, `link(CONCEPT_CITY,3)`.
   Without an index form 0 is used.
3. **An index past the last form falls back to form 0.** An uninflected word is
   therefore always safe; it just shows the nominative.
4. **The index is passed down into composed texts** unless the inner reference
   sets its own index. `TEXT_CHARACTER_TITLE_NAME` = `{0_title} {1_name}` asked
   for form 3 gives form 3 of both the title and the name.
5. The game code never chooses a form index itself; all indices are in the text
   files. Each language defines its own layout, so the Finnish layout is free.
6. `link(X,n,F)` has a gender parameter for gendered languages; Finnish ignores it.
7. `{G0:his:her}`, `{masculine_0:..:..}` switch on a character's gender.
   `{singular_1:a:b}` switches on number using the language's `zSingularExpression`
   (`x==1`). `{true_1:a:b}` switches on a boolean argument.
8. `zPossessiveMethod` is not set for Finnish, so the engine adds no possessive
   suffix; texts use the genitive form instead (`{CHARACTER-0,1}`).

## 2. Form layouts

Cases in this order everywhere (index = position):

| # | Case | # | Case |
|---|---|---|---|
| 0 | nominatiivi | 6 | adessiivi |
| 1 | genetiivi | 7 | ablatiivi |
| 2 | partitiivi | 8 | allatiivi |
| 3 | inessiivi | 9 | essiivi |
| 4 | elatiivi | 10 | translatiivi |
| 5 | illatiivi | | |

| Layout | Forms | Used for | Indices |
|---|---:|---|---|
| `noun` | 22 | units, buildings, concepts, yields, specialists, traits, laws... | 0-10 singular, 11-21 plural |
| `name` | 11 | character names, city names, place names, gods | 0-10 singular |
| `group` | 33 | nations, families, tribes, religions (**provisional**) | 0-10 name, 11-21 member/adjective sg, 22-32 member pl |

Example `noun` (CONCEPT_CITY): `kaupunki~kaupungin~kaupunkia~kaupungissa~kaupungista~kaupunkiin~kaupungilla~kaupungilta~kaupungille~kaupunkina~kaupungiksi~kaupungit~kaupunkien~kaupunkeja~kaupungeissa~kaupungeista~kaupunkeihin~kaupungeilla~kaupungeilta~kaupungeille~kaupunkeina~kaupungeiksi`

Example `group` (NATION_ASSYRIA): forms 0-10 `Assyria~Assyrian~Assyriaa~Assyriassa~...`,
11-21 `assyrialainen~assyrialaisen~assyrialaista~...`, 22-32
`assyrialaiset~assyrialaisten~assyrialaisia~...`. The member form doubles as the
adjective: "assyrialaisessa kaupungissa" = `{PLAYER-0,14} {CITY-1,3}` (14 = member sg inessive).

**Open for phase 1:** exact `group` semantics for families (the English layout is
`Sargonid~Sargonids~Sargonid`), tribes (`Rebels~Rebel~a Rebel~Rebels~Rebel`) and
religions (`Zoroastrianism~Zoroastrian~...`), and the `_F` variants (female
demonyms, identical in Finnish).

### Frequently used indices

| Need | Index |
|---|---|
| after a numeral (3 kaupunkia) | 2 (partitive sg) |
| "in X" / "from X" / "to X" (inside) | 3 / 4 / 5 |
| "at/on X" / "from X" / "to X" (surface, also people: "kuninkaalla") | 6 / 7 / 8 |
| possessive "X's" | 1 |
| object of a completed action (total object) | 0 or 1, as Finnish requires |
| "as X" / "becomes X" | 9 / 10 |
| plural subject (the Assyrians) | 11 (noun) / 22 (group member pl) |

### Forms outside the layout

Some English terms carry extra forms (verbs, adjectives, icon variants):
`Tribe~a Tribe~Tribes~Tribal`, `Heal~Healing~Heals`, `Food~icon(YIELD_FOOD)Food`.
Finnish terms keep the plain case layout. A Finnish text that needs another word
form uses a link with display text, `link[heimojen](CONCEPT_TRIBE)`, and icons are
written explicitly next to the link: `icon(YIELD_FOOD)link(YIELD_FOOD,2)`.
English fallback texts that still use the English indices show a Finnish case
form instead until they are translated.

## 3. Composition rules

Finnish inflects only the last word of a name phrase: *kuningas Hammurabin*,
*Aleksanteri Suuren*. Composite templates therefore pin the leading parts to form 0
and let the head inherit the index:

| Key | English | Finnish |
|---|---|---|
| `TEXT_CHARACTER_TITLE_NAME` | `{0_title} {1_name}` | `{0,0_title} {1_name}` |
| `TEXT_CHARACTER_OF_NATION` | `{0_name} of {1_nation}` | `{1,1_nation} {0_name}` |
| `TEXT_CHARACTER_NAME_WITH_SUFFIX` | `{0_name} {1_suffix}` | to decide in phase 3 (roman numeral suffix: "Hammurabi II:n") |

Cognomens (`TEXT_COGNOMEN_*`, "Suuri") are `noun`-like adjectives with 22 forms
when they come last.

## 4. Number agreement

Finnish: 1 + nominative singular, other numerals + partitive singular.
English templates often use plural forms; Finnish uses
`{singular_N:{0} kaupunki:{0} kaupunkia}` or `link(X,2)` after a number.

## 5. Generating paradigms

* Common Finnish nouns: `uralicNLP` with the Giellatekno `fin` model, installed
  in `.venv` (`kaupunki+N+Sg+Ine` -> `kaupungissa`).
* Foreign names (Hammurabi, Assur) are not in the model. A rule-based name
  inflector (vowel harmony, consonant-final names take `-i-`: Assur -> Assurin)
  is built in phase 3; the output is checked by eye.
* `tools/check.py` enforces the layout sizes and that every `link(X,n)` index
  exists in the Finnish term.
