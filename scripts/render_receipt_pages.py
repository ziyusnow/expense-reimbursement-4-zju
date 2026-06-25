#!/usr/bin/env python
"""Render original PDF pages and ZIP-contained PDFs to PNG evidence images."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageChops


@dataclass
class RenderedPage:
    image: str
    source: str
    archive_entry: str
    page: int


def add_pdfium_path(path: str | None) -> None:
    if path:
        sys.path.insert(0, path)
    temp_path = Path(os.environ.get("TEMP", "")) / "codex_pypdfium2"
    if temp_path.exists():
        sys.path.insert(0, str(temp_path))


def import_pdfium():
    try:
        import pypdfium2 as pdfium
        return pdfium
    except Exception as exc:
        raise RuntimeError(
            "pypdfium2 is required. Install it into the active environment or pass --pdfium-path."
        ) from exc


def safe_stem(text: str) -> str:
    text = re.sub(r"[\\/:*?\"<>|\s]+", "-", text.strip())
    text = re.sub(r"-+", "-", text).strip("-_.")
    return text[:100] or "receipt"


def trim_whitespace(img: Image.Image, pad: int = 12) -> Image.Image:
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg)
    bbox = diff.getbbox()
    if not bbox:
        return rgb
    left, top, right, bottom = bbox
    return rgb.crop((max(0, left - pad), max(0, top - pad), min(rgb.width, right + pad), min(rgb.height, bottom + pad)))


def render_pdf_bytes(pdfium, data: bytes, source: str, entry: str, out_dir: Path, prefix: str, scale: float, crop: bool) -> list[RenderedPage]:
    doc = pdfium.PdfDocument(data)
    rendered: list[RenderedPage] = []
    for index in range(len(doc)):
        img = doc[index].render(scale=scale).to_pil().convert("RGB")
        if crop:
            img = trim_whitespace(img)
        out_path = out_dir / f"{prefix}_p{index + 1}.png"
        img.save(out_path, "PNG", optimize=True)
        rendered.append(RenderedPage(str(out_path), source, entry, index + 1))
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", help="PDF or ZIP files to render.")
    parser.add_argument("--out-dir", default="_receipt_pages", help="Output directory for PNG pages.")
    parser.add_argument("--manifest", default=None, help="Manifest JSON path. Defaults to <out-dir>/manifest.json.")
    parser.add_argument("--scale", type=float, default=2.2, help="PDF render scale.")
    parser.add_argument("--no-crop", action="store_true", help="Do not crop blank margins.")
    parser.add_argument("--pdfium-path", help="Directory containing pypdfium2 if not importable.")
    args = parser.parse_args()

    add_pdfium_path(args.pdfium_path)
    pdfium = import_pdfium()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(args.manifest).resolve() if args.manifest else out_dir / "manifest.json"

    rendered: list[RenderedPage] = []
    for raw in args.inputs:
        path = Path(raw).resolve()
        if path.suffix.lower() == ".pdf":
            rendered.extend(
                render_pdf_bytes(pdfium, path.read_bytes(), str(path), "", out_dir, safe_stem(path.stem), args.scale, not args.no_crop)
            )
        elif path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as zf:
                for info in zf.infolist():
                    if info.filename.lower().endswith(".pdf"):
                        prefix = safe_stem(f"{path.stem}_{Path(info.filename).stem}")
                        rendered.extend(
                            render_pdf_bytes(pdfium, zf.read(info), str(path), info.filename, out_dir, prefix, args.scale, not args.no_crop)
                        )
        else:
            print(f"SKIP unsupported input: {path}", file=sys.stderr)

    manifest_path.write_text(json.dumps([asdict(x) for x in rendered], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Rendered {len(rendered)} page image(s).")
    print(f"Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
