#!/usr/bin/env python
"""Build a reimbursement DOCX by writing summary lines and inserting receipt page images."""

from __future__ import annotations

import argparse
import json
import shutil
from decimal import Decimal
from pathlib import Path

from docx import Document
from docx.shared import Inches


def clear_body(doc: Document) -> None:
    body = doc._body._element
    for child in list(body):
        body.remove(child)


def parse_summary(values: list[str]) -> list[str]:
    if values:
        return values
    return []


def verify_total(parts: list[str], expected: str | None) -> None:
    if not expected:
        return
    total = sum((Decimal(x) for x in parts), Decimal("0"))
    if total != Decimal(expected):
        raise ValueError(f"Total mismatch: computed {total}, expected {expected}")


def load_images(manifest: Path | None, images: list[str]) -> list[Path]:
    if manifest:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        return [Path(item["image"]).resolve() for item in data]
    return [Path(x).resolve() for x in images]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="DOCX to overwrite with reimbursement content.")
    parser.add_argument("--template", help="Optional DOCX template to copy over target before writing.")
    parser.add_argument("--summary", action="append", default=[], help="Summary line. Repeat in display order.")
    parser.add_argument("--manifest", help="Rendered page manifest JSON.")
    parser.add_argument("--image", action="append", default=[], help="Image path. Repeat in insertion order.")
    parser.add_argument("--image-width", type=float, default=5.77, help="Inserted image width in inches.")
    parser.add_argument("--verify-part", action="append", default=[], help="Amount part for expected total verification.")
    parser.add_argument("--expected-total", help="Expected total for --verify-part values.")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if args.template:
        shutil.copyfile(Path(args.template).resolve(), target)

    verify_total(args.verify_part, args.expected_total)
    summary = parse_summary(args.summary)
    images = load_images(Path(args.manifest).resolve() if args.manifest else None, args.image)

    doc = Document(target)
    clear_body(doc)
    for line in summary:
        doc.add_paragraph(line)
    doc.add_paragraph("")
    doc.add_paragraph("")
    for image in images:
        para = doc.add_paragraph()
        para.add_run().add_picture(str(image), width=Inches(args.image_width))
    doc.save(target)

    readback = Document(target)
    print(f"Saved: {target}")
    print(f"Summary lines: {len(summary)}")
    print(f"Inserted images: {len(images)}")
    print(f"DOCX inline shapes: {len(readback.inline_shapes)}")
    if len(readback.inline_shapes) != len(images):
        raise ValueError("Inserted image count does not match DOCX inline shape count.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
