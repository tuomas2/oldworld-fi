# Style guide: Old World in Finnish

For everyone translating: the main session, subagents and the bulk translation
runs. Grammar mechanics are in [grammar.md](grammar.md).

## 1. Voice and address

* **The player is addressed with `sinä`** (decided 2026-12-18). No `te`-form,
  no majestic plural. English "you/your" -> sinä/sinun/-si.
  *Your people rejoice* -> *Kansasi riemuitsee*.
* Courtiers may use respectful vocatives where English has them:
  *My liege* -> *Herrani*, *Your Majesty* -> *Majesteetti*. The verb stays in the
  sinä-form: *Majesteetti, kuulitko uutiset?*
* Event options are what the ruler says or decides. Keep the person of the
  English: *I will think on this* -> *Mietin asiaa vielä.*; imperative options
  stay imperative: *Arrest him!* -> *Pidättäkää hänet!* (an order to many) or
  *Pidätä hänet!* (to one), as the situation implies.
* Narration is past or present tense as in English; keep it consistent within
  one story.

## 2. Tone

* **Events:** literary but readable Finnish with an antique feel. Avoid modern
  slang, anglicisms and bureaucratic language. Prefer verbs to noun chains
  (*Kun kaupunki kasvoi* rather than *Kaupungin kasvun seurauksena*).
* **UI, help and rules texts:** plain, short, modern Finnish. Consistent terms
  matter more than variety.
* Translate the meaning, not the words. Rewriting a sentence is fine when the
  English structure does not work in Finnish, as long as all markup survives.

## 3. Names and terminology

* **Place and people names:** use the established Finnish form when one exists
  (Ateena, Rooma, Karthago, Egypti, Persia, Babylon, Niinive, Sparta, Teeba);
  otherwise keep the English/transliterated form.
* Historical persons: established Finnish forms (Aleksanteri Suuri,
  Nebukadnessar, Kyyros, Dareios, Hannibal); otherwise unchanged.
* Gods: established Finnish forms (Zeus, Athene, Ishtar -> Ištar), otherwise unchanged.
* **Terminology comes from the glossary** (`glossary/terms.tsv`). Never invent a
  second translation for a glossary term. If a term is missing, add a
  `# glossary?` translator comment instead of guessing silently.

## 4. Capitalisation

Finnish rules, not English title case:

* UI labels and buttons: only the first word capitalised (*Päätä vuoro*).
* Nationalities, demonyms, adjectives, religions, languages: lowercase
  (*assyrialainen*, *zarathustralaisuus*, *kreikka*).
* Titles before names: lowercase (*kuningas Hammurabi*, *kuningatar Puabi*).
* Game concepts inside sentences: lowercase (*rakenna kaupunki*). Use `Link(...)`
  (capital L) or `{sentencecase:...}` when a term starts a sentence.

## 5. Punctuation and numbers

* Quotation marks: ” ” (same character on both sides), e.g. ”Tervetuloa.”
* Dashes: en dash with spaces – like this. Ranges: 3–5.
* Ellipsis: … (one character).
* Numbers: `1 000` (thousands separator is set by the language definition),
  decimal comma `2,5`, percent with space `50 %`.
* Ordinals for rulers: roman numerals as in English (*Hammurabi II*).

## 6. Gender

* Finnish `hän` covers both genders. `{G0:he:she}` -> `hän` (switch dropped).
* Keep the switch where Finnish words differ: *kuningas/kuningatar*,
  *prinssi/prinsessa*, *veli/sisar*, *poika/tytär*, *isä/äiti*:
  `{G0:kuningas:kuningatar}`.

## 7. Markup rules (checked by tools/check.py)

* Keep every `{…}` argument, `link(…)`, `icon(…)`, `hotkey(…)`, `<…>` tag and
  `{br}`. They may be moved within the sentence.
* Choose form indices from the Finnish layout ([grammar.md](grammar.md)), never
  copy the English index (English `{PLAYER-0,3}` = "Assyrians", Finnish needs 22).
* `{true_1:A:B}`, `{singular_1:A:B}`, `<p=…>…<else>…<end>`: translate each
  branch, keep the structure.
* Line breaks (`\n`): keep the paragraph structure of the English.
* A deliberate deviation (e.g. a name dropped because Finnish repeats it
  awkwardly) is marked with a translator comment
  `# check-ignore: missing arguments`.

## 8. Workflow markers in PO files

* Empty `msgstr` = not translated (English is shown in game).
* `#, fuzzy` = English changed after translation, or a draft that needs review.
  Fuzzy entries are not built into the mod.
* `# glossary? …` = term missing from the glossary.
* `# review: …` = question for a human reviewer.
