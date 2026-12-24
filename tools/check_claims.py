#!/usr/bin/env python3
"""Fail when a page states a figure that has no row in the claims ledger (step S117).

Usage: python3 tools/check_claims.py

Extracts every figure from the current pages, papers, PDFs and data files (the rules are in
tools/extract_claims.py) and looks each one up in data/claims.csv by its id. The id comes from
the page, the sentence and the figure, so rewording a sentence that holds a figure needs a
new row too. Exits 1 when a figure has no row, or when data/claims-by-page.md does not match
the ledger. Rows whose sentence is no longer on the page, and rows classed only by a keyword
guess, are reported but do not fail the check. Needs pdftotext (poppler-utils).
"""
import collections, csv, pathlib, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import extract_claims as ex

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOW = 40
FIX = """
To fix: with BetterToBest/research-update checked out beside this repository, run

    python3 tools/class_claims.py && python3 tools/claims_by_page.py

then read the new rows in data/claims.csv and commit the data/claims* files. If a new row's
`rule` starts with "g:" or is "default", its class is a keyword guess: add a rule for it in
tools/claims_review.py and run the command again. If the claims files conflict in a merge,
do not merge them by hand: keep either side, then run the command. (CONTRIBUTING.md says more.)"""

def main():
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext not found: install poppler-utils")
    with open(ROOT / "data/claims.csv", newline="", encoding="utf-8") as fh:
        ledger = {r["id"]: r for r in csv.DictReader(fh)}
    now = {r["id"]: r for page, blocks in ex.collect(ROOT) for r in ex.rows_for(page, blocks)}
    missing = [r for i, r in now.items() if i not in ledger]
    stale = collections.Counter(r["page"] for i, r in ledger.items() if i not in now)
    guessed = collections.Counter(r["page"] for i, r in ledger.items()
                                  if i in now and (r["rule"].startswith("g:") or r["rule"] == "default"))
    print(f"{len(now)} figures on the pages, {len(ledger)} rows in the ledger")
    for label, count in (("rows whose figure is no longer on the page", stale),
                         ("rows classed only by a keyword guess", guessed)):
        if count:
            print(f"note: {sum(count.values())} {label}: "
                  + ", ".join(f"{p} {n}" for p, n in count.most_common()))
    if missing:
        print(f"\nFAIL: {len(missing)} figures have no row in data/claims.csv:")
        for r in missing[:SHOW]:
            print(f"  {r['page']} [{r['section']}] {r['figure']}: {r['context'][:140]}")
        if len(missing) > SHOW:
            by = collections.Counter(r["page"] for r in missing)
            print("  ... in all: " + ", ".join(f"{p} {n}" for p, n in by.most_common()))
    table = subprocess.run([sys.executable, str(ROOT / "tools/claims_by_page.py"), "--check"]).returncode
    if table:
        print("\nFAIL: data/claims-by-page.md does not match data/claims.csv")
    if missing or table:
        print(FIX)
        sys.exit(1)
    print("OK: every figure has a row, and the table by page matches the ledger")

if __name__ == "__main__":
    main()
