# Local tool contract

The workbench takes `{workspace: absolute_path, action, data}`. Run it through the launcher (see SKILL.md, Entry and execution):

```
python "<skill>/scripts/run.py" --workspace "C:/path/project" --action status
```

For payloads add `--input "C:/path/request.json"`. UTF-8 JSON only. Use returned revision as `data.expected_revision` for every state mutation except init. Do not pass revision from an earlier read after a write. New output folders are exclusive; exports do not overwrite previous artifacts. State lives in `.rfp/state.json`, immutable history in `.rfp/history`, and exports in `output`.

| Action | Required/optional data |
| --- | --- |
| init | `title` |
| capabilities/status/history/snapshot/review/checker_input | `{}` |
| read | `key` of state; optional `offset`, `limit` (1..1000), exact `filters:{category,priority,status,...}` for record lists; use `read documents` to obtain document IDs/units |
| ingest | `paths:[absolute filenames]`, `role:rfp/knowledge/company/competitor`, optional `kind` |
| add_source | `name`, `text`, `role`, optional `url`, `retrieved_at`, `kind`; text must be actual observed source content |
| render_pdf | `document_id`, optional `pages:[zero-based indexes]`; returns PNG paths for Claude visual inspection |
| ocr | `document_id`, existing `location` such as `page:1`, `text` from actual visual transcription |
| requirements | `items:[{id,text,category,priority,status,evidence:{document_id,quote,location},notes}]`; upserts, never drops unmentioned requirements |
| review_requirements | `ids:[...]`, `updates:{status,category,priority,notes}`; only supplied fields change |
| profile | `fields:{field_name:{value,evidence:[ref]}}`; missing value=null; explicitly user-provided value may use `user_supplied:true` |
| settings | `requested_sections:[titles]`, `forbidden_terms:[text]`, `require_ai_attribution:boolean`; optional exact overrides |
| prepare | `stage:analysis/summary/profile/draft/review/validate/competitive`, optional `offset`, `limit` for input chunks, `top_k` for evidence retrieval |
| company_plan | public `url`; returns candidate URLs, then Claude must actually fetch and register source text |
| search | `query`, optional `roles:[...]`, `limit` (1..100); results include exact text/source/location/score |
| section | `id`, `title`, `markdown`, `requirement_ids:[...]`, `evidence:[ref]`; `acknowledge_inputs:true` only after reviewing all changes to inputs |
| coverage | `items:[{requirement_id,status:addressed/partially_addressed/not_addressed,response_evidence,gap}]`, optional `engine`; all active IDs exactly once; addressed/partial quotes must occur literally in stored proposal |
| checker_result | Compatibility import of a previously saved hosted result only; no service call or app dependency. Exact texts and unique requirement mapping checked |
| assessment | `entity`, `requirement_id`, `status:met/partial/not_met/unknown`, `explanation`, `evidence:[ref]`; non-unknown decisions require source citations |
| remove_assessments | `entity`; removes its current comparison assessments, retaining earlier history |
| remove_section | `id`; removes current section, invalidates coverage, retains earlier history |
| summary | `text`, `evidence:[ref]`; source-level/consolidated summaries remain context |
| record_review | `cycle` (default), `findings:[...]`; fourth review in one cycle fails; record review after actual semantic checks |
| archive_document | `document_id`; fails while active requirements, sections, profile, summaries or assessments cite the document |
| restore | earlier `revision`; append-only restoration with new current revision |
| import_snapshot | `snapshot:{state,sha256}` from snapshot/export; validates integrity and all source/requirement/proposal references |
| export | optional `formats:[md,html,docx,pdf,csv,xlsx,json]`; returns folder, actual file paths, outstanding review issues |

Requirements use categories `technical, security, performance, support, compliance, integration, financial, other`, priorities `critical, high, medium, low`, and review statuses `extracted, approved, modified, rejected, pending`. Requirement review approval only marks the extraction reviewed; it never proves supplier compliance.

The unified workflow uses `prepare analysis` → actual Claude extraction → `requirements`, and `prepare review` → actual Claude semantic review → `coverage`. `checker_input` is an optional full-text view; `checker_result` accepts historical offline imports only. Unsupported/empty/invalid inputs, duplicate IDs, false quotes, stale revisions, source tampering and partial coverage lists fail explicitly.

`export` retains draft findings rather than claiming that a package is submission-ready. Local snapshots contain original source text; keep them in the user's chosen workspace and share only when requested.
