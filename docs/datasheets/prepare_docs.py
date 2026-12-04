#!/usr/bin/env python3
"""Convert datasheet PDF(s) to heading-preserving Markdown.

    pip install pymupdf4llm tqdm

    # Convert all PDFs next to this script (default):
    python3 prepare_docs.py

    # Convert specific file(s), relative to CWD:
    python3 prepare_docs.py docs/datasheets/BMA400.pdf

    # Wildcards anywhere (quote them so Python's glob handles the pattern):
    python3 prepare_docs.py "docs/**/BMA*.pdf" other/*.pdf
"""
import argparse
import glob
import pathlib
import sys

import pymupdf4llm
from tqdm import tqdm


def resolve_pdfs(patterns: list[str]) -> list[pathlib.Path]:
    if not patterns:
        return sorted(pathlib.Path(__file__).parent.glob("*.pdf"))

    matches: set[pathlib.Path] = set()
    for pattern in patterns:
        for match in glob.glob(pattern, recursive=True):
            if match.lower().endswith(".pdf"):
                matches.add(pathlib.Path(match))
    return sorted(matches)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "patterns",
        nargs="*",
        help=(
            "Relative path(s) or glob(s) to PDF(s). Supports * and ** anywhere, "
            "resolved relative to the current working directory. Defaults to all "
            "PDFs beside this script."
        ),
    )
    args = parser.parse_args()

    pdfs = resolve_pdfs(args.patterns)
    if not pdfs:
        print(
            f"No PDF files matched: {args.patterns or '(default folder)'}",
            file=sys.stderr,
        )
        return 1

    for pdf in tqdm(pdfs, desc="Converting", unit="pdf"):
        md = pdf.with_suffix(".md")
        md.write_text(pymupdf4llm.to_markdown(str(pdf)), encoding="utf-8")
        tqdm.write(f"{pdf} -> {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
