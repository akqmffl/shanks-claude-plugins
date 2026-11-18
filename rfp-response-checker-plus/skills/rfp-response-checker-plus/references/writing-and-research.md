# Writing and research modes

Upstream prompt/template paths are relative to the vendor folder that `run.py check` reports (`~/.claude/skill-runtimes/rfp-response-checker-plus/vendor`), not to this reference:

- `Satyapraveenv--ai-rfp-response-generator/prompts/bcg_system_prompt.md`: conclusion-first, MECE, client terminology, specific evidence, readable executive summary, Markdown tables.
- `Satyapraveenv--ai-rfp-response-generator/prompts/rfp-response-system-prompt.md`: outlines, healthcare/managed-services/regulated-sector variations, evaluation coverage and customization markers.
- `Satyapraveenv--ai-rfp-response-generator/templates/rfp-response-template.md`: nine detailed section structures, team roles, phases, governance, pricing tables and case-study structure.
- `Satyapraveenv--ai-rfp-response-generator/examples/`: sample RFP and generated response. These are fictional examples; their company facts are never reusable evidence for another supplier.
- `SOURCE.json` (in this skill's base directory): inline source prompts with path/line provenance from all Python modules, including Azure extraction, classification, summary, product validation and website profile extraction.

Treat archived prompts as source material to adapt. Do not adopt their assertions of 15/20 years of experience or contract wins as the assistant's or supplier's actual biography. Quantify only where evidence exists. The “73%” improvement example is illustrative. AI-native QE framing applies only when requested and supported by supplier offerings and RFP scope; do not force it on unrelated procurement.

Use the user's language. Korean proposals should preserve the issuer's requirement numbers, submission terminology and evaluation labels. A proposed design, delivery commitment, past performance and verified product feature are distinct claim types. Label them clearly. Regulatory requirements quoted in the RFP are requirements; interpretations that need legal expertise must not be presented as verified legal compliance.

Pricing sections use user-supplied rates/quantities or clearly marked blanks. Do not fabricate competitive pricing, staffing availability, certifications, customer contacts, uptime guarantees or reference permissions. Additional risk analysis is advice, not an extracted RFP obligation.

For a company website, fetch actual useful pages (home/about/services/industries/case-studies, up to five successes by default). Capture URL, retrieval timestamp and source text. Don't claim every candidate URL exists. Keep fields null when sources conflict or omit them; report the conflict for review. Preserve user corrections with explicit provenance.

For standard product checks, use authoritative product documentation with full URLs and relevant version/date. Deep research examines each disputed criterion, searches alternative sources and reconciles conflicts. Record each entity under the same set of requirements. Report unknown evidence rather than inventing a binary conclusion. Evidence quotes demonstrate source presence; Claude still must evaluate what those quotes actually establish.

Review whole compound obligations, negation, proposed versus existing capability, case studies, deadlines, evidence validity, cross-section budget/time consistency and scope exclusions. Record gaps and revise the specific affected sections. The deterministic checker is an additional gate; keyword presence, an arbitrary self-rating or the absence of forbidden words does not prove quality. Report coverage percentage and unresolved gaps separately from editorial assessment.
