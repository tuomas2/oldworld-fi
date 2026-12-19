#!/usr/bin/env python3
"""Refresh the public repository (submodule public/) from this private repo.

Copies only what may be published (Q26-Q28): the built mod (Finnish text only),
the tools, the translator docs and the glossary. Never the game files
(source/Reference) or the PO files (they carry the English source and the
official de/ru texts).

Usage: python3 tools/build.py && python3 tools/export_public.py
Then commit inside public/ and update the submodule pointer here.
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")

TOOLS = ["owtext.py", "extract.py", "check.py", "build.py", "capitalize.py",
         "glossary.py", "grammar.py", "names.py", "termlist.py", "inventory.py",
         "batch.py", "export_public.py"]
DOCS = ["style-guide.md", "grammar.md", "translator-guide.md",
        "research-language-mod.md", "plan.md"]
FILES = [("glossary/terms.tsv", "glossary/terms.tsv"),
         ("glossary/capitalised-terms.txt", "glossary/capitalised-terms.txt")]
MOD_SRC = os.path.join(ROOT, "dist", "Translations", "Finnish")


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def main():
    if not os.path.isdir(PUBLIC):
        sys.exit("public/ not found (the public repository submodule)")
    if not os.path.isdir(MOD_SRC):
        sys.exit("run tools/build.py first")
    for sub in ("Finnish", "tools", "docs", "glossary"):
        shutil.rmtree(os.path.join(PUBLIC, sub), ignore_errors=True)
    for name in sorted(os.listdir(MOD_SRC)):
        copy(os.path.join(MOD_SRC, name), os.path.join(PUBLIC, "Finnish", name))
    for name in TOOLS:
        copy(os.path.join(ROOT, "tools", name), os.path.join(PUBLIC, "tools", name))
    for name in DOCS:
        copy(os.path.join(ROOT, "docs", name), os.path.join(PUBLIC, "docs", name))
    for src, dst in FILES:
        copy(os.path.join(ROOT, src), os.path.join(PUBLIC, dst))
    print(f"exported to {os.path.relpath(PUBLIC, ROOT)}/: Finnish/, tools/, docs/, glossary/")


if __name__ == "__main__":
    main()
