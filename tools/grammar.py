"""Finnish inflection form layouts (see docs/grammar.md).

A translated term lists its forms separated by '~'. Texts pick a form by index:
{CITY-0,3}, link(CONCEPT_CITY,13). An index beyond the available forms falls
back to form 0 in the game, so an uninflected word is always safe.
"""
import re

CASES = ["nominatiivi", "genetiivi", "partitiivi", "inessiivi", "elatiivi",
         "illatiivi", "adessiivi", "ablatiivi", "allatiivi", "essiivi",
         "translatiivi"]
N_CASES = len(CASES)  # 11

# Index helpers: singular case i -> i, plural case i -> 11 + i.
SG = {c: i for i, c in enumerate(CASES)}
PL = {c: N_CASES + i for i, c in enumerate(CASES)}

LAYOUTS = {
    # Common nouns, concepts, units, buildings, yields: 11 sg + 11 pl.
    "noun": [f"sg {c}" for c in CASES] + [f"pl {c}" for c in CASES],
    # Personal and place names: singular only.
    "name": [f"sg {c}" for c in CASES],
    # Nations, families, tribes, religions: name (sg) + member noun (sg + pl).
    # e.g. Assyria / assyrialainen / assyrialaiset. Provisional, fixed in phase 1.
    "group": ([f"name sg {c}" for c in CASES] + [f"member sg {c}" for c in CASES]
              + [f"member pl {c}" for c in CASES]),
}
LAYOUT_SIZES = {name: len(forms) for name, forms in LAYOUTS.items()}
VALID_SIZES = set(LAYOUT_SIZES.values())
MAX_FORMS = max(VALID_SIZES)

# PO file -> layout for its inflected entries. Unknown files may use any
# valid size. Group layout applies to multi-form names of nations etc.
_FILE_RULES = {
    "text-name.po": "name",
    "text-cityName.po": "name",
    "text-nation.po": "group",
    "text-family.po": "group",
    "text-tribe.po": "group",
    "text-religion.po": "group",
}
_ZTYPE_RULES = [
    (r"^TEXT_(NAME|CITYNAME)_", "name"),
]


def layout_for(ztype, po_name=None):
    if po_name in _FILE_RULES:
        return _FILE_RULES[po_name]
    for pat, layout in _ZTYPE_RULES:
        if re.match(pat, ztype):
            return layout
    return None
