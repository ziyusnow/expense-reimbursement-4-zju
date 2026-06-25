---
name: expense-reimbursement
description: Organize travel reimbursement materials and generate reimbursement DOCX files from templates. Use when Codex needs to classify receipts and itineraries in folders, extract amounts from PDF/ZIP/XML attachments, rename or group evidence files, calculate travel/ride/lodging/meal totals, render original receipt pages into images, and insert those original-document page images into Word reimbursement documents without fabricated image content.
---

# Expense Reimbursement

## Core Rules

- Use the user's provided reimbursement template or target DOCX first. Do not invent a new visual format unless no template exists.
- Treat original attachments as evidence. Receipt images must come only from original PDF/OFD/document pages through rendering, screenshots, or lossless page composition.
- Do not use image generation, AI repair, redrawing, text reconstruction, or content completion for receipt evidence.
- Use dry-run previews before any original-file rename or move. Apply destructive or hard-to-undo file operations only when the user explicitly requests them.
- Keep a traceable source manifest for rendered pages and renamed files.
- At the start of each reimbursement task, ask whether there are paper receipts, offline tickets, unscanned invoices, handwritten notes, missing itinerary pages, or other materials not present in the folder.
- Keep conservative system redundancy: do not treat "not found in the folder" as "does not exist" until the user confirms no extra materials remain.
- When the user confirms paper/offline materials exist, record the amount, category, and whether to include them before scanning. If included, add them to the relevant category total and mark them as paper/offline evidence pending scan.

## Workflow

1. Intake and inspect the folder.
   - Ask the user whether any paper receipts or extra materials exist outside the digital folder, and whether they should be listed as pending, scanned first, or excluded.
   - Identify the template DOCX, target DOCX, PDFs, ZIPs, OFDs, XML files, images, and any spreadsheets.
   - Extract PDF text and ZIP-contained PDF/XML metadata before asking classification questions.
   - If a ZIP contains PDF and XML for the same invoice, prefer the PDF for page rendering and XML for structured amount/date checks.
2. Classify expenses.
   - Travel: high-speed rail, flights, train, long-distance transit.
   - Local transport: ride-hailing invoices, ride itineraries, taxis, metro, bus, tolls/highway fees unless the user says otherwise.
   - Meal allowance: calculate only from trip dates or user-specified days/rate, for example `100*3=300`; do not use meal or catering invoice amounts as meal allowance.
   - Lodging: hotel/accommodation invoices.
   - Other: meal/catering invoices, fixed-amount meal receipts, substitute receipts, office supplies, equipment, consumables, and any reimbursement items outside the four categories above.
   - If a ride-hailing platform has both invoice and itinerary, include both and keep them adjacent.
   - Put confirmed paper/offline items into their expense category when the user confirms they should be counted; keep a pending-scan note instead of inserting a receipt image.
   - Keep a `pending-paper-or-extra-materials` note only for paper/offline items whose category, amount, or inclusion status is not yet confirmed.
3. Confirm or infer totals.
   - Prefer exact decimal arithmetic.
   - Show formulas in the same compact style as the template when appropriate, for example `166.56+121.03+3+4=294.59`.
   - Ask only for policy choices that cannot be inferred, such as whether metro belongs to travel or local transport, whether paper receipts should be included before scanning, or whether substitute receipts count toward `other`.
   - List included paper/offline items separately in the summary and final answer, for example taxi paper receipts in `local-transport` or fixed-amount meal invoices in `other`.
   - State when meal/catering invoices are substitute/supporting receipts and exclude their amounts from the reimbursement total unless the user explicitly says to count them under `other`.
4. Prepare evidence images.
   - Render original PDF pages or ZIP-contained PDFs to PNG.
   - Only allow proportional scaling, blank-margin cropping, and page concatenation that does not alter receipt content.
   - Preserve a manifest mapping each image to its original source path, archive entry, and page number.
5. Build the DOCX.
   - Preserve the provided template/target document geometry and simple paragraph style unless the user asks for redesign.
   - Insert summary lines first, then receipt images in category order: `travel`, `local-transport`, `lodging`, `meal-allowance`, included `other`, then substitute or non-included supporting receipts at the end.
   - Keep ride-hailing invoice and itinerary pairs together.
6. Verify before delivery.
   - Read the DOCX back and confirm summary text, image count, and order.
   - Recalculate totals with decimal arithmetic.
   - Render or export a preview when possible and inspect every page for clipping, overlap, blank pages, and missing evidence.

## Reusable Scripts

- `scripts/classify_attachments.py`: scan a folder, extract visible/structured receipt metadata, propose categories and safe rename operations. Defaults to dry-run; use `--apply` only after the user confirms.
- `scripts/render_receipt_pages.py`: render original PDF pages and ZIP-contained PDF pages to PNG with a source manifest. It does not generate or repair receipt content.
- `scripts/build_reimbursement_docx.py`: write summary lines into a target DOCX and insert rendered receipt images in manifest order.

Use the scripts as accelerators, not as a substitute for judgment. Read generated manifests and resolve ambiguous categories before producing the final document.

## Attachment Naming

Default rename format:

```text
NN_category_subtype_amount_date_source.ext
```

Use ASCII category tokens in filenames for cross-platform safety:

- `travel`
- `local-transport`
- `lodging`
- `meal-allowance`
- `other`
- `template`
- `target-docx`
- `unknown`

When preserving Chinese names is more useful to the user, keep the original basename in the `source` token after sanitizing path separators and unsafe punctuation.

## Quality Gates

- Every inserted receipt image must trace to an original attachment.
- Every ride-hailing invoice must have its itinerary included when available.
- The final answer must mention any skipped visual QA, ambiguous classification, missing counterpart evidence, included-but-unscanned paper/offline materials, pending paper/extra materials, substitute receipt amounts excluded from totals, included other expenses, or files intentionally left unrenamed.
