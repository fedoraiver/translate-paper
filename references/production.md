# Production and delivery

Read when the reviewed translation is complete. The producer owns staging outputs;
the coordinator owns accepted inputs, packaging, and Zotero writes.
Read [rendering-contract.md](rendering-contract.md) for native math, preserved
visuals/front/tail, and the `zh-academic-v1` layout requirements.

## Export, render, and validate

Before translation dispatch and again after affected source/math/engine changes:

```powershell
uv run --script <skill-dir>\scripts\paper_preflight.py `
  --manifest <work-dir>\manifest.json `
  --report <work-dir>\paper-preflight.json
```

Inspect its source diagnostic sample for source structures present in this paper.
The complete mathematical inventory uses the actual production preamble and font
checks. Both sample and math compile are diagnostics, not Chinese translations
or visual acceptance. A changed input invalidates readiness; unchanged compile
inputs may reuse their verified artifacts. Packet creation, batch readiness and
formal export use the same readiness assertion.

First run `translation_checkpoint.py --manifest <manifest> --translations
<translations> --require-complete`. This is a text checkpoint gate, not a
substitute for source, math, or visual review. Use `zh-academic-v1` and native
LuaLaTeX mathematics:

```powershell
uv run --script <skill-dir>\scripts\render_translation.py `
  --manifest <work-dir>\manifest.json `
  --translations <work-dir>\translations.jsonl `
  --output <staging-dir>\中文翻译.pdf

uv run --script <skill-dir>\scripts\check_translation.py `
  --source <source.pdf> `
  --translated <staging-dir>\中文翻译.pdf `
  --manifest <work-dir>\manifest.json `
  --translations <work-dir>\translations.jsonl `
  --preview-dir <work-dir>\translated-preview `
  --strict-invariants
```

Require passing strict and quick reports, then assign mandatory independent visual review
using [visual-review.md](visual-review.md). The reviewer
must actually open the contact sheet and **every page image of the final Chinese
PDF** at readable resolution, with source comparisons for complex content.
Save `visual-review.json` bound to the reviewed PDF hash and containing per-page
observations. Fix defects, rerender, and repeat review before delivery. Automated
checks or a contact sheet alone cannot establish visual acceptance.

Before assigning that review, the producer opens the risk pages and each prior
repair location in the new candidate. Record stable defect IDs, category, source
units, current output/image locations, regression evidence and actual local
inspection. For a systemic defect, check all its instances, including list
continuations and post-list paragraphs. Repeated failure of the same class must
trigger focused diagnosis of the full source-to-PDF path before another full
review. Unit tests of the final formatting function alone are insufficient.

The reviewer may report serious findings promptly, but the producer waits for
the complete consolidated defect list before rerendering. Do not spend a new
full review on a candidate whose previously reported defect still reproduces.

Use `review_readiness.py --translated <candidate.pdf> --prior-review <prior.json>`
to list stable defect IDs. The producer authors a JSON inspection record with
`translated_sha256`, ordered `prior_review_sha256`, current `risk_images`, and
`repairs`: each has `defect_id`, `status: resolved`, and absolute
`inspected_images`. Systemic classes also record `scope` and
`related_occurrence_images`; repeated failures record `regression_evidence` paths.
Run the same command with `--repairs <producer-inspection.json> --report
<producer-readiness.json>` before independent review. Repeat `--prior-review` for
earlier relevant rounds. With no prior defects the risk-page inspection is still
required. The checker validates identities and recorded coverage, not whether
the producer actually opened an image. Do not fabricate inspection records.

Use `\qquad(n)`, not `\tag{n}`, for display-equation numbering. Prefer reviewed
TeX such as `\vec{...}`, `\gg`, `\mathfrak{n}`, and `\leftrightarrow`; resolve
any unit-specific unsupported-Unicode error before rerendering.

Run the fast structural check and save its report:

```powershell
uv run --script <skill-dir>\scripts\quick_validate.py `
  --source <source.pdf> `
  --translated <staging-dir>\中文翻译.pdf `
  --expected-source-sha256 <source-sha256> `
  --report <work-dir>\quick-validation.json
```

## Package

Packaging requires a passing final visual review and `check_visual_review.py`
check in addition to the strict and quick checks. Do not export translation
Markdown, draft a Chinese summary, run summary validation, or copy the original
PDF into the final bundle. The immutable source remains an input for identity
and visual checks; a necessary chapter excerpt is a working input, not a deliverable.
For Zotero paper delivery, use this original input as `--source-pdf` and retain it
as the paper's original attachment. For a book with its full PDF already attached,
deliver only each chapter's translation PDF and source ZIP.

Write original-language `zotero-item.json` with item type, title, creators,
date, publication fields, DOI/arXiv/URL, and language. Require DOI, arXiv ID, or
exact title plus year. Set `_sourceParentKey` only when the run began from that
known parent.

Use `output/pdf/<slug>` as the default final directory. Honor project rules that
separate final PDFs from supporting artifacts; do not create a second bundle in
the default directory. Chapter source provenance is defined in
[chapter-workflow.md](chapter-workflow.md). The standard bundle includes:

- `中文翻译.pdf` and `zotero-item.json`;
- `LaTeX源码包.zip`, the editable source of the exact accepted PDF;
- `中文翻译.layout.json`, `translation-validation.json`;
- `quick-validation.json`;
- `visual-review.json` with final PDF hash and complete page coverage;
- `source-review-report.json` when review operations were applied.

Verify the source input's SHA-256 and the delivered PDF's exact match to the visual
report. If a final bundle already exists, identify its owned files from its
checkpoint or manifest before replacement; do not recursively delete a guessed
directory. Keep unrelated files. A fresh translation uses separate staging until
all gates pass.

### Rebuildable LaTeX source

After acceptance, export from the actual `native-latex` production inputs, without
rerendering or replacing the accepted PDF:

```powershell
uv run --script <skill-dir>\scripts\export_latex_project.py `
  --manifest <work-dir>\manifest.json `
  --translations <work-dir>\translations.jsonl `
  --translated <staging-dir>\中文翻译.pdf `
  --layout <staging-dir>\中文翻译.layout.json `
  --output <staging-dir>\LaTeX源码包.zip
```

The exporter packages editable `body.tex`, every referenced image/code asset,
only the accepted original front/tail PDF pages, and standalone `build.py`.
`body.tex` alone compiles the Chinese body; `build.py` runs LuaLaTeX twice and
assembles the complete PDF with PyMuPDF. It copies the canonical translation
snapshot for provenance; editing this independent TeX project never writes back
to canonical `translations.jsonl`, which remains the translation authority.

The exporter builds in a separate temporary directory and requires identical
page count, extracted text and 96dpi rendered pixels to the accepted PDF.
`source-manifest.json` records source/accepted-PDF/canonical-input hashes, each
package member's hash, and per-page rebuild evidence. Packaging and ingestion
reject source/output identity mismatches, unsafe relative paths, and changed
members. The source ZIP is required for complete local bundles as well as Zotero.

Include build instructions and font dependencies, normally SimSun, SimHei,
Segoe UI Symbol and Latin Modern fonts. Do not distribute unlicensed system
fonts, credentials, caches, or the whole source book. Fonts and the LuaLaTeX
environment must be installed separately; changing them can change pagination.
A lone `.tex` file without its dependencies is not a complete deliverable.

Complete requested/project-required course or index links only after the final
PDF passes validation. Check every matching entry, use paths to the actual final
files, and preserve existing resource and completion-checkbox behavior. These
are conditional project integration steps, not a requirement to create an index.

## Cleanup after delivery

Close every successful run by deleting its intermediates. Start after the final
PDF and portable ZIP pass verification, required project links resolve, in-scope
Zotero readback passes, and any batch audit passes. Wait for workers to finish.
Keep the work directory while any of these steps is pending or failed, or when
the user or project explicitly requests working files.

1. Keep the final bundle, immutable source, delivery receipts, and any batch
   ledger, scope file, and audit. Keep source provenance needed to identify a
   chapter excerpt or reproduce a requested range. Confirm the ZIP's verified
   translation snapshot and that every upload receipt path still points to
   surviving, hash-matched inputs. Bind receipts to the actual final paths.
2. Resolve the run's owned work and staging paths. Preview the deletion list
   against the retained paths, including files packed beside scratch. On Windows,
   verify the absolute targets and their containment in the named run, reject
   linked or reparse-point paths, and use the same shell with literal paths for
   listing and deletion. Preserve anything whose ownership cannot be established.
3. Delete obsolete revisions, worker packets and outputs, loose translation
   checkpoints, rendered previews and contact sheets, candidate PDFs, transient
   excerpts or input copies, build trees, and disposable logs or tool copies.
   Remove active work pointers or replace them with a terminal record that names
   the final bundle and receipts. Keep closed-run reports byte-identical even
   when they refer to images viewed during the run.
4. Verify the retained hashes and delivery status after deletion. In batch mode,
   confirm that the [final audit](batch-workflow.md#commands) still passes with
   the working manifests removed. For a later content repair, create fresh work
   from the exact source. Reconcile the ZIP's archived translation snapshot with
   the regenerated units before reusing it.

## Repair scope

Do not restart the whole workflow after a local defect. A report is reusable only
while its relevant inputs and validator are unchanged; a failure is never cached
as acceptance.

| Change | Required rerun |
| --- | --- |
| Source PDF, boundary, extraction classification or protected tokens | Replay preparation; reconcile existing translations; revise only affected prose; run all downstream gates. |
| Chinese prose or reviewed native TeX | Checkpoint; render; strict and quick checks; full independent visual review. No new OCR/extraction when source metadata is unchanged. |
| Visual size/spacing or paragraph-flow renderer | Render; strict and quick checks; full visual review. |
| Validator-only correction with byte-identical PDF | Regression-test the correction; rerun affected checks. Do not recompile or restart a completed visual review solely for that change. |
| Byte-identical packaging or Zotero upload | Verify hashes/identity and destination; retain the accepted PDF review. |

For code corrections, reproduce the general failure and run focused regression
tests. Run the relevant broader suite once after related edits are settled; do
not repeatedly rerun an unchanged passing suite. No tests are needed merely to
restyle instruction prose. Treat nonzero process exit codes as failures; do not
let a successful later command obscure an earlier failure in a chained shell.

Formula ownership is explicit: the reviewed `source_ids` determine logical
displays for PDF and validation. Suppressed extraction fragments do
not authorize merging independently reviewed rules. Layout output records every
consumed review and source ID; missing, duplicate or overlapping ownership blocks
export even if compilation succeeds.

Before freezing a candidate, inspect compiler findings and compare risk pages
with the source. Prioritize first/last body pages, crops at column and tail
boundaries, formula-led numbered items, proof ends followed by new paragraphs,
and continuations across full-page floats. Check literal code and mathematical
glyphs at the affected locations. Follow with independent all-page review.

Use reviewed native `\mdlgwhtsquare` for a hollow proof-end square with this
unicode-math stack; `\square` is not guaranteed to exist. Preserve the semantics
when the source extracts a square as `⊓⊔`, and preserve the paragraph after it.
For an overflowing inline list, an appropriate reviewed `\allowbreak` after a
comma can preserve notation while permitting wrapping. For a multiline visual
caption, a source-hash-bound `visual-layout.json` entry may set
`layout_needspace_pt` to reserve the measured group height. Inspect the result;
do not copy another paper's height or reduce font size to conceal clipping.

Keep full logs during production and repair. The producer's single completion handoff contains PDF
path/hash/page count, strict/quick report paths and status, preview directory,
and unresolved findings. Freeze both PDF and previews until the reviewer finishes;
return to production only after the coordinator has integrated the repair set.
