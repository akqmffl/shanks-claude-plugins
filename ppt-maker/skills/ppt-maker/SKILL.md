---
name: ppt-maker
disable-model-invocation: true
description: Build editable PowerPoint presentations using a source-grounded planning harness, explicit feature mapping, all-design visual gallery and user design selection. Use for PPT creation, redesign, native tables/charts, speaker notes and presentation exports ("PPT 만들어줘", "발표자료 제작", "PPT Maker").
---

# PPT Maker

Use this single workflow for presentation work. You (the active Claude session) perform the semantic analysis; local tools enforce evidence, plans, revisions, user selection and native output. Do not bypass gates or fabricate approval. Never render a full page to an image for PPT production.

Read [harness.md](references/harness.md) and [contracts.md](references/contracts.md) before starting. Read the catalog references for each shortlisted style and needed source capability. The upstream trees are read-only canonical references, not separately installed skills.

## Running the tools

Use the MCP tools `ppt_read` and `ppt_write` (`{workspace, action, data}`) when they are connected; otherwise use the command line in step 3. Both run the same launcher in this skill's base directory (written `<skill>` below) and return the same JSON. Setup and Office verification always use the command line.

1. **Check the runtime once per session:** `python "<skill>/scripts/run.py" check` (any Python 3.10+: `python`, `python3` or `py -3`). It prints JSON with `ready`.
2. **If `ready` is false,** tell the user that first-time setup on this machine downloads Python and Node packages, a headless Chromium (about 115 MB) and the three pinned upstream repositories from GitHub into `~/.claude/skill-runtimes/ppt-maker` (about 250 MB in all), then run `python "<skill>/scripts/run.py" setup`. It needs Node.js 18+ on PATH and takes a few minutes; run it in the background. Nothing is written into the skill itself, so a plugin update keeps the runtime.
3. **Without the MCP tools, every action** is a UTF-8 JSON file `{"workspace": "<absolute output dir>", "action": "...", "data": {...}}` passed as `python "<skill>/scripts/run.py" <request.json>`. Write the file with the Write tool (never interpolate source text into a shell command) and keep it in the project output directory. The result is JSON on stdout; a failure is `{"error","message"}` with a nonzero exit code. Read actions (`ppt_read`): capabilities, catalog, status, read, doctor; all others belong to `ppt_write`. `capabilities`, `catalog` and `doctor` take `"workspace": ""`.
4. **Office verification** needs Windows with PowerPoint installed (`check` reports `powerpoint_found`): `powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>/scripts/verify_office.ps1" -Deck <deck.pptx> -Output <project>/office`. It can take minutes; run it in the background and read `office-verification.json` in that output folder. `sample_review` and `review` take the path of that file as `native_edit_test`. Without PowerPoint the deck can be built but cannot reach `deliverable`; say so instead of skipping the gate.

## Workflow

1. Establish a project output directory and call `prepare` with the complete prompt and authorized source paths. Read the returned original records. Inspect image/scanned documents visually; request missing essential data rather than guess.
2. Analyze purpose, audience, decision, factual claims, exact numbers/units, constraints, contradictions, omissions, timing and narrative. Save detailed analysis with evidence quotes and source locators. Distinguish source facts from proposed framing.
3. Create page and component plans and decide **every catalog feature**, including skip reasons. Map requirements and facts to stable page IDs. Recommend at least two defensible visual alternatives. Save the plan; show the human-readable plan with the source-to-slide mapping.
4. Generate the entire gallery. Show its `index.html` to the user (open it in the built-in browser pane when one is available, otherwise give the file path to open) and show the recommended previews. All 32 built-in styles, original Fancy gallery variants, 30 layouts, **35 source blueprint section maps**, 3 document structures and 7 element classes must remain accessible. Style/page/layout/background controls show the selected engine combination. Explain what differs and allow alternatives. **Wait for the user's actual choice before final production.** This is the user's requested design-choice gate, not a generic permission request. Never copy a fixture's choice into a real job.
5. Reconcile selected template/layout/elements with content. A new 5/10-page template requires a revised narrative plan; a layout selected for a component page requires new component geometry. Gallery profile requires explicit `gallery_slots` from `gallery-slots.json`; no example words or numbers may remain. Preserve source meaning, totals, hierarchy and connectivity. Show materially changed plans for choice again. Record selection with the current plan/gallery hashes and the user's exact selection message.
6. If `sample` is selected, call `sample`, render that actual PPTX in Office, show it, and record the user's response with `sample_review`. The gate is mandatory when selected. Then `build` the full native PPTX. Fix compiler/structure failures. Text, tables, charts and diagrams remain independently editable. Photographs/illustrations may be image assets; typography, charts and tables may not be page images. Optional presenter HTML is secondary output.
7. Render the actual PPTX with PowerPoint using `verify_office.ps1`, inspect every rendered page, and test native edits on a separate copy. Fix overflow, contrast, substitutions or source discrepancies. Submit the review evidence and deliver only when status is `deliverable`.

## Revisions and reuse

Use stable page/component IDs and `revise` for page or component changes. Preserve manually edited PPTX files; never overwrite external modifications with an old plan. Rebuild from canonical plan, refresh design choice if the plan changes, and reverify the exact new PPTX. Store only generic color/rule tokens with `save_style`; do not store customer content in user styles. Keep all decks, previews and logs in project output, outside this skill, its runtime folder and the upstream trees.

Bind every numerical text/table value and each chart category/name/unit to exact source fields using slide `bindings`. A fact ID alone is not visible evidence. Mapped protected facts must survive plan → scene → PPTX. Reproducible derived facts use an explicit operation and primary fact inputs. Reject dropped items or overloaded layouts; split or replan instead of shrinking/omitting silently.

Use native `slot` mapping to place a component inside an existing Fancy layout region, or specify deliberate `bbox` geometry. A new layout ID alone does not reflow an explicitly positioned page. A 4:3 plan uses a 1200×900 component canvas and requires explicit reflow. Preserve the source blueprint's section intent, map every section to component IDs, and explain adaptations; the source briefs were image prompts, not finished editable templates.

Review the original eight-category rubric (85/100 overall, at least 60% in every category, no hard failures), Office bounds/edit checks and all renderer warning dispositions. Native outer/inner/text shadows and flat multiply ink are supported. Backdrop blur and radial-gradient warnings require explicit visual disposition; do not describe the compiler as universally pixel-identical. `patch_existing` changes named text/table/chart/geometry in a fresh copy and preserves unrelated ZIP entries; re-ingest and reverify edits before delivery.

Read [sources.md](references/sources.md) for adoption boundaries, source licensing, native-conversion fidelity and migration. Preview PNGs are disposable QA artifacts and must never become slide backgrounds in the delivered deck.

Office verification recursively edits grouped text, tables and charts, checks frame width and height, and preserves numeric page order. An empty edit test is a failure. The original make tokens include alpha colors, gradients and serif/monospace families; data and code use contrast-safe native ink. Chart caches and embedded workbook categories, series names and values must agree.
