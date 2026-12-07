# Tool and file contracts · 1.1

Use ppt_read/ppt_write with `{workspace,action,data}`. CLI fallback: save that object as a request file and run `python <skill>/scripts/run.py <request.json>` (see SKILL.md, Running the tools). capabilities/catalog/doctor need no workspace. Every mutation after prepare requires expected_revision, except patch_existing in a fresh output directory. Errors are explicit; never bypass a gate. Run long command-line calls (gallery, sample, build, Office verification) in the background. Keep project outputs outside the skill, `~/.claude` and the upstream directories.

## Source analysis

prepare: `{prompt,sources:[absolute paths]}`. Source IDs are prompt, src1, src2…; preserve exact locators. Inputs: TXT/MD/HTML, CSV/TSV, JSON, DOCX, XLSX, PPTX, PDF and images. XLSX preserves formulas, cached values, number formats and merge metadata. PDF pages without text and embedded document/deck images require visual inspection; never interpret them as blank. Explicit Slide N or 슬라이드 N script sections are returned with optional stable IDs. Align sections with page IDs before recording notes; do not guess ambiguous mappings.

save_analysis: `{expected_revision,analysis}`. Required:
- purpose, audience, decision, language, story_strategy: substantive strings.
- input_modes: nonempty subset of topic/material/script; modes may coexist.
- success_criteria, content_structure: nonempty lists. constraints, data_assessment: detailed structured analysis.
- requirements: `[{id,text,priority,source_refs:[source IDs]}]`.
- facts: `[{id,statement,protected,evidence:[{source_id,locator,quote}],value?,category?,series_name?,unit?}]`. Quotes must occur exactly at the source locator. Numeric/context fields must occur in evidence.
- contradictions, gaps: `[{description,blocking,resolution}]`; unresolved blocking gaps fail.

A calculated fact supplies `derivation:{operation:'sum'|'difference'|'ratio'|'percent_change',inputs:[primary fact IDs],precision:0..8}` and its checked value. Difference is input[1] minus input[0]; ratio/change use input[0] as denominator. The tool recomputes with decimal rounding. Other calculations need a traceable derived source file. Never invent a source quote.

## Page plan and provenance

save_plan: `{expected_revision,plan}`. Required fields: title, narrative, analysis_hash, slides, feature_decisions, excluded_facts, design_recommendations, acceptance_checks. At least two distinct style recommendations `{style_id,reason}` are required. aspect_ratio is 16:9 (default) or 4:3; unknown ratios fail. The latter requires explicit component reflow on a 1200×900 canvas; 16:9 uses 1600×900.

Each slide: `{id,title,message,role,layout,why_layout,notes,requirement_ids,evidence_ids,timing_seconds,bindings,components?,layout_data?}`. IDs are stable. Timing is finite and positive. Notes must be nonblank if notes is selected and blank otherwise. Every mandatory requirement is mapped. Protected facts must be visibly bound or explicitly excluded in `excluded_facts:[{id,reason}]`.

Every catalog feature has `{id,use:boolean,reason,slide_ids}`. Core roles/quality/outline/state/assets.mapping and active intake modes cannot be disabled. Tables/diagrams require geometry; images require image.assets. Selected style family/profile/template must agree with the feature map. The model does the semantic planning; validation is not proof that its reasoning is correct.

Bindings are JSON pointers relative to a slide, e.g. `{path:'/components/0/rows/1/1',fact_id:'f1',field:'value'}`. Every numerical text/table value and every chart category, series name, axis label and unit needs a binding. Fields: value, statement, category, series_name, unit, quote. quote also requires an exact quote substring in that fact's evidence. `mode:'contains'` supports prose, but all numerical tokens must be covered. `format:'comma'` is the supported numerical formatting conversion. Context-only quotes do not count as displaying a protected fact's value/statement. Chart series values additionally require their exact fact_ids. Content is checked again after DOM conversion and in the actual PPTX.

Fancy layout_data uses the selected original renderer's real fields: eyebrow/body/items, notes, metric, columns, events, cards, steps, cells, pillars, commentary and so on. Read that renderer before authoring. Do not populate irrelevant fields or rely on sample fallbacks. Capacity overflow and any authored item missing from output block generation; split or replan.

Blueprints: catalog contains all 35 source section maps. Set blueprint_id and `blueprint_mapping:[{section:0,component_ids:[...],reason},…]` in source section order. Explain optional/decorative omissions. Provide `style_rule_applications:[{rule,implementation}]` for brief/custom styles. These are adapted source briefs, not pre-existing finished editable templates. For a five/ten-page template, each page also needs `template_fields:{input_name:'/pointer/to/authored/content'}` covering that template's catalog sections.

Optional `quality.safe_zone:[left,top,right,bottom]` enforces bounds (upstream stage y=108..804). `brand:{fonts:[faces],colors:[hex values],required_logo:absolute_path}` enforces explicit locks. Do not remove a required constraint to hide a QA failure.

## Editable components

Common: deck-unique id, type, bbox `[x,y,width,height]`, optional groupId. Components remain separately editable; a component revision regenerates its page, with unchanged pages cached.
- text/code: text, font_size, optional runs `[{text,color,bold,italic,underline,font,font_size}]`. Runs must reconstruct text exactly. Code highlighting uses native runs.
- table: rows of strings or `{text,options:{colspan,rowspan}}`. Omit cells covered by a merge; every logical grid position must be occupied exactly once. columnWidths lists logical column widths in pixels, summing to bbox width. headerFill/headerColor/fill/color/border/font_size are shared by HTML and PPTX.
- chart: chart_type column/bar/line/area/pie/doughnut/scatter/radar/stacked/combo; categories; series `[{name,values,fact_ids}]`; optional title/colors/number_format/unit. Scatter X values are numeric. Pie/doughnut need one nonnegative, nonzero series. Native chart cache and embedded workbook are verified.
- shape/line: shape, fill, line, lineWidth. Diagram: nodes `[{id,label,x,y,w,h}]` relative to bbox, edges `[{from,to}]` linked to native node IDs.
- image: authorized absolute path and alt, for an individual photograph/illustration/logo. Never a page screenshot or rasterized table/chart/text.

To preserve a Fancy composition, all page components may use `slot` selectors instead of explicit geometry, e.g. `.metric-card`. Each must match one existing, nonempty source layout region. Populate structural layout_data containers with empty replacement fields; do not duplicate text that is being replaced. Source title/message remain. The engine measures the original region and inserts native components there; ambiguous slots and discarded authored content fail. Prefer explicit bbox when adapting a composition to a new ratio.

## Design choice and sample gate

recommend_layouts: `{expected_revision,style_ids,slides?}` after analysis. Invokes the original Fancy family/role selector; returns proposals without altering the plan. Assess capacities and content before applying them.

gallery: `{expected_revision}`. Show gallery/index.html to the user, recommended styles and all alternatives: 32 styles, 30 layouts, 35 blueprints, original gallery profiles, 3 structures and 7 element classes. Offline engine combinations update by style/page/layout/background. Shared HTML fragments avoid duplicating every stylesheet. The source-gallery profile is explicitly a reference until its text slots are mapped. PNGs never enter PPT production.

select_design: `{expected_revision,selection:{style_id,profile,background,template_id,layout_overrides,elements,plan_hash,gallery_hash,user_choice,blueprints?}}`. Record the actual user's words. Downloaded gallery JSON lacks gallery_hash; add only the current receipt hash after verifying identity. Native required elements cannot be disabled. Fancy f/h/i preserve dark backgrounds. Changed layouts/blueprints/templates require revised geometry/section mappings first. All relevant asset/renderer/source hashes are frozen; changed dependencies require refreshed gallery and choice.

Fancy gallery profile requires layout_data.gallery_slots matching every slot in gallery-slots.json and preserving the source-grounded title/message. No example data may remain.

When sample is selected, `sample:{expected_revision,slide_ids?:[...]}` writes sample/deck.pptx. Render it in Office, inspect and show it. `sample_review:{expected_revision,review:{user_choice:<actual response>,native_edit_test:<sample Office receipt>,issues:[]}}` binds that native sample to the current plan/selection/PPTX. Full build is blocked until reviewed.

## Production, quality and recovery

build: `{expected_revision}`. Outputs deck.pptx, scene/component-map/content-ledger/page-state JSON, previews, speech.md, optional presenter.html and structural verification. Failure keeps logs and blocked stage/page history with attempt counts. Cache keys include source/engine/font inventory, selected design, asset content bytes and canvas. Manual PPTX edits cannot be overwritten.

Run PowerShell `<skill>/scripts/verify_office.ps1 -Deck <deck> -Output <project>/office` in the background. It checks actual text/table bounds, exports actual pages, edits a separate copy and reopens it. Original bytes remain untouched. Inspect every exported page for clipping, overlaps, fonts, contrast and incorrect decoration.

review: `{expected_revision,review:{pptx_hash,pages:[{slide_id,render_path,passed,notes}],issues:[],native_edit_test:<Office receipt>,rubric,hard_failures:[],warning_dispositions:[]}}`.
Original rubric categories and maxima: narrative 20, scenario 15, brand 15, hierarchy 15, readability 15, data 10, pacing 5, delivery 5. Each is `{score,evidence}`. Total >=85/100 and every category >=60%. Check the original six hard failures: projection contrast, competing focal points, hierarchy, unapproved scenario/style, missing brand lockups, unsafe dark projection. Native/Office checks do not substitute for this visual judgment.

Every scene warning, in page/order sequence, needs `{warning_hash,disposition:'resolved'|'accepted-difference',explanation}`. warning_hash is common.digest of the warning plus slide ID. Soft shadows/blend modes/radial gradients may differ; never claim universal pixel identity. A materially different required effect needs user review. Only a complete current review marks deliverable.

revise: `{expected_revision,slide_id,changes,reason}`; update the targeted component in its current array. Analysis changes require a new plan. Downstream gallery/choice/review is invalidated.

save_style: `{expected_revision,style,expected_style_hash?}`. style has custom:slug id, name, generic rules, bg/fg/accent/panel tokens and optional accent2/muted; typography `{body_font,title_font,label_font,title_size,body_size}`; spacing `{margin,gap,body_y,title_y}`; density `{max_components,min_font_size}`; chart_colors; layout_patterns/image_treatment guidance. Concrete tokens execute; every saved prose rule needs a concrete page application and visual review. Existing styles require their current hash. Merge generic rules in the proposal before saving. Customer content never belongs in style storage.

patch_existing is a fresh-workspace operation: input_pptx, expected_input_hash, reason, edits. Each edit has one-based slide, component_id and kind: text/text; table-cell with zero-based row/column/text; chart-values with zero-based series and same-length numeric values; geometry with x/y/cx/cy in inches. It writes patched.pptx and updates both chart cache and workbook while preserving untouched ZIP entries. It remains `patched-needs-source-and-office-review`; re-ingest changed facts/geometry and reverify. Arbitrary lossless Office round-tripping is not claimed.
