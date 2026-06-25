#!/usr/bin/env python
"""Classify reimbursement attachments and optionally rename them in place.

Default mode is dry-run. Use --apply only after reviewing the proposed mapping.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from io import BytesIO
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - dependency availability is environment-specific
    PdfReader = None


SKIP_DIRS = {
    ".git",
    "__pycache__",
    "_receipt_pages",
    "_reimbursement_preview",
    "_报销凭证页面图_原文档渲染",
    "_报销DOCX预览检查",
}


@dataclass
class Attachment:
    index: int
    path: str
    kind: str
    category: str
    subtype: str
    amount: str
    date: str
    source: str
    proposed_name: str
    notes: list[str]


def iter_files(root: Path) -> Iterable[Path]:
    for p in sorted(root.iterdir(), key=lambda x: x.name.lower()):
        if p.is_dir():
            if p.name not in SKIP_DIRS:
                continue
            continue
        if p.suffix.lower() in {".pdf", ".zip", ".docx", ".ofd", ".xml", ".png", ".jpg", ".jpeg"}:
            yield p


def read_pdf_text(path: Path) -> str:
    if PdfReader is None:
        return ""
    try:
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:
        return ""


def read_zip_text(path: Path) -> tuple[str, list[str]]:
    chunks: list[str] = []
    entries: list[str] = []
    try:
        with zipfile.ZipFile(path) as zf:
            infos = sorted(zf.infolist(), key=lambda i: 0 if i.filename.lower().endswith(".xml") else 1)
            for info in infos:
                entries.append(info.filename)
                lower = info.filename.lower()
                if lower.endswith(".xml"):
                    chunks.append(zf.read(info).decode("utf-8", errors="ignore"))
                elif lower.endswith(".pdf") and PdfReader is not None:
                    try:
                        reader = PdfReader(BytesIO(zf.read(info)))
                        chunks.append("\n".join((page.extract_text() or "") for page in reader.pages))
                    except Exception:
                        pass
    except Exception:
        pass
    return "\n".join(chunks), entries


def normalize_text(path: Path) -> tuple[str, list[str]]:
    lower = path.suffix.lower()
    if lower == ".pdf":
        return read_pdf_text(path), []
    if lower == ".zip":
        return read_zip_text(path)
    if lower == ".xml":
        return path.read_text(encoding="utf-8", errors="ignore"), []
    return "", []


def format_decimal(value: Decimal) -> str:
    text = format(value.quantize(Decimal("0.01")), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def extract_amount(text: str, name: str) -> str:
    joined = text + "\n" + name
    compact_joined = re.sub(r"(?<=[0-9.])\s+(?=[0-9.])", "", joined)

    def as_amount(raw: str) -> Decimal | None:
        try:
            value = Decimal(raw)
        except InvalidOperation:
            return None
        if value <= 0 or value > Decimal("100000"):
            return None
        return value

    priority_patterns = [
        r"发票金额\s*([0-9]+(?:\.[0-9]+)?)\s*元",
        r"^([0-9]+(?:\.[0-9]+)?)_",
        r"<TotalTax-includedAmount>\s*([0-9]+(?:\.[0-9]+)?)\s*</TotalTax-includedAmount>",
        r"价税合计[^\n¥￥]{0,80}[¥￥]\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"（小写）\s*[¥￥]\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"\(小写\)\s*[¥￥]\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"票价\s*[:：]?\s*[¥￥]\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"合计\s*([0-9]+(?:\.[0-9]{1,2})?)\s*元",
    ]
    extra_priority_patterns = [
        r"小\s*写\s*[）)]\s*([0-9]+(?:\.[0-9]{1,2})?)\s*[¥￥]",
    ]
    for source in (joined, compact_joined):
        for pattern in priority_patterns + extra_priority_patterns:
            for m in re.finditer(pattern, source, re.I | re.S):
                value = as_amount(m.group(1))
                if value is not None:
                    return format_decimal(value)

    candidates: list[Decimal] = []
    for pattern in [
        r"[¥￥]\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"CNY\s*([0-9]+(?:\.[0-9]{1,2})?)",
        r"([0-9]+(?:\.[0-9]{1,2})?)\s*元",
    ]:
        for source in (joined, compact_joined):
            for m in re.finditer(pattern, source, re.I):
                value = as_amount(m.group(1))
                if value is not None:
                    candidates.append(value)
    if not candidates:
        return ""
    return format_decimal(max(candidates))


def extract_date(text: str, name: str) -> str:
    joined = text + "\n" + name
    priority_patterns = [
        r"<IssueTime>\s*(20\d{2})-(\d{1,2})-(\d{1,2})\s*</IssueTime>",
        r"<RequestTime>\s*(20\d{2})-(\d{1,2})-(\d{1,2})",
        r"<Remark>.*?(20\d{2})-(\d{1,2})-(\d{1,2})",
        r"开票日期\s*[:：]?\s*(20\d{2})\s*[年/-]\s*(\d{1,2})\s*[月/-]\s*(\d{1,2})",
        r"填开日期\s*[:：]?\s*(20\d{2})\s*[年/-]\s*(\d{1,2})\s*[月/-]\s*(\d{1,2})",
    ]
    fallback_patterns = [
        r"(20\d{2})\s*[年/-]\s*(\d{1,2})\s*[月/-]\s*(\d{1,2})",
        r"(20\d{2})(\d{2})(\d{2})",
    ]
    for pattern in priority_patterns + fallback_patterns:
        m = re.search(pattern, joined)
        if m:
            y, mo, d = m.groups()
            return f"{int(y):04d}{int(mo):02d}{int(d):02d}"
    return ""


def classify(path: Path, text: str, entries: list[str]) -> tuple[str, str, str, list[str]]:
    hay = (path.name + "\n" + text + "\n" + "\n".join(entries)).lower()
    notes: list[str] = []
    if path.suffix.lower() == ".docx":
        if "模板" in path.name:
            return "template", "docx-template", "docx", notes
        return "target-docx", "docx", "docx", notes
    if "行程单" in hay and ("高德" in hay or "滴滴" in hay or "打车" in hay or "amap" in hay or "didi" in hay):
        return "local-transport", "ride-itinerary", "pdf", notes
    if "客运服务费" in hay or "客运服" in hay or "滴滴" in hay or "didi" in hay or "火箭出行" in hay or "阳光出行" in hay or "打车" in hay:
        return "local-transport", "ride-invoice", "pdf", notes
    if "通行费" in hay or "高速" in hay:
        return "local-transport", "toll", path.suffix.lower().lstrip("."), notes
    if "地铁" in hay:
        return "local-transport", "metro", "pdf", notes
    if "住宿" in hay or "酒店" in hay:
        return "lodging", "hotel", "pdf", notes
    if "航空运输" in hay or "机票" in hay or "航班" in hay:
        return "travel", "flight", "pdf", notes
    if "铁路" in hay or "高铁" in hay or "电子客票" in hay or "12306" in hay:
        return "travel", "rail", "pdf", notes
    if "定额餐饮" in hay or "定额发票" in hay:
        return "other", "fixed-amount-meal-receipt", "pdf", notes
    if "餐饮" in hay or "餐饮服务" in hay:
        return "other", "meal-substitute", "pdf", notes
    if "计算机外部设备" in hay or "办公用品" in hay or "耗材" in hay:
        return "other", "office-supplies", path.suffix.lower().lstrip(".") or "file", notes
    if "设备" in hay:
        return "other", "equipment", path.suffix.lower().lstrip(".") or "file", notes
    notes.append("needs-review")
    return "unknown", "unknown", path.suffix.lower().lstrip(".") or "file", notes


def safe_token(text: str, default: str = "unknown") -> str:
    text = re.sub(r"[\\/:*?\"<>|\s]+", "-", text.strip())
    text = re.sub(r"-+", "-", text).strip("-_.")
    return text[:80] or default


def unique_name(root: Path, desired: str, original: Path, used: set[str]) -> str:
    candidate = desired
    stem = Path(desired).stem
    suffix = Path(desired).suffix
    counter = 2
    while candidate.lower() in used or ((root / candidate).exists() and (root / candidate).resolve() != original.resolve()):
        candidate = f"{stem}-{counter}{suffix}"
        counter += 1
    used.add(candidate.lower())
    return candidate


def build_plan(root: Path) -> list[Attachment]:
    used: set[str] = set()
    rows: list[Attachment] = []
    for idx, path in enumerate(iter_files(root), start=1):
        text, entries = normalize_text(path)
        category, subtype, kind, notes = classify(path, text, entries)
        amount = extract_amount(text, path.name)
        date = extract_date(text, path.name)
        source = safe_token(path.stem)
        amount_token = amount.replace(".", "p") if amount else "na"
        date_token = date or "nodate"
        desired = f"{idx:02d}_{category}_{subtype}_{amount_token}_{date_token}_{source}{path.suffix.lower()}"
        proposed = unique_name(root, desired, path, used)
        rows.append(
            Attachment(
                index=idx,
                path=path.name,
                kind=kind,
                category=category,
                subtype=subtype,
                amount=amount,
                date=date,
                source=source,
                proposed_name=proposed,
                notes=notes,
            )
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", help="Folder containing reimbursement files.")
    parser.add_argument("--apply", action="store_true", help="Rename files in place. Default is dry-run.")
    parser.add_argument("--json", dest="json_path", help="Write classification manifest JSON.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    rows = build_plan(root)

    for row in rows:
        action = "RENAME" if row.path != row.proposed_name else "KEEP"
        print(f"{row.index:02d} {action}: {row.path} -> {row.proposed_name}")
        print(f"    {row.category}/{row.subtype} amount={row.amount or '-'} date={row.date or '-'} notes={','.join(row.notes) or '-'}")

    if args.json_path:
        Path(args.json_path).write_text(json.dumps([asdict(r) for r in rows], ensure_ascii=False, indent=2), encoding="utf-8")

    if args.apply:
        for row in rows:
            src = root / row.path
            dst = root / row.proposed_name
            if src.name != dst.name:
                src.rename(dst)
        print("Applied renames.")
    else:
        print("Dry-run only. Re-run with --apply after confirming the mapping.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
