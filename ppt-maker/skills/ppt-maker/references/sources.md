# Provenance and adoption

The runtime points to one pinned upstream directory, `~/.claude/skill-runtimes/ppt-maker/upstream`. `scripts/run.py setup` downloads the three repositories below from their own GitHub pages at the listed commits and checks each tree against a digest recorded in `run.py`. Source trees, examples, prompts, templates and gallery assets are preserved there. This skill carries no copy of them, and they are not duplicated into each deck project. The original repositories are research/design references; only this skill's workflow is registered.

| Source | Pinned commit | Used directly |
|---|---|---|
| https://github.com/Phlegonlabs/Powerpoint-fancy-design | d6167dbc5d1ee9a0f3b2b90b399156322e9178ae | style tokens, original layout/shell renderers and original gallery compositions |
| https://github.com/Kuneosu/make-slide | 3b58beb0f0409889866dd4c18b1736cb9878a4ad | exact theme color tokens, roles, layout and presentation guidance |
| https://github.com/ningzimu/codex-ppt-skill | 85d4e629275e6c5793a33801d29b364383ea4c1e | 12 style-brief references and planning/reuse/asset-mapping principles |

Original make-slide/codex-ppt LICENSE files (MIT) stay at their canonical paths in the downloaded trees. Fancy has no LICENSE file in the inspected revision; no additional license grant is asserted here, which is why each machine downloads it from the source instead of receiving a redistributed copy.

The common source-intake, validation, state machine, gallery interaction, layout-to-native compiler, OOXML adapter and QA pipeline are new. PptxGenJS, Playwright and the Python libraries are installed by `run.py setup` into the same runtime folder at pinned versions. No page-image PPT engines or remote generation services are installed.

Fidelity: original Fancy CSS controls measured geometry. Native PowerPoint conversion preserves actual objects and represents supported solid shapes, gradients, clipping polygons, text, tables, charts and connections. Fonts use installed Korean families. Browser-only textures/effects cannot be assumed identical; inspect warnings and actual PowerPoint renders. make themes and codex briefs are native adaptations informed by source tokens/rules, not original image templates. Native component pages use explicit planned geometry; they never auto-invent data to fill a visual slot.

This is the Claude Code edition of the Codex `ppt-maker` plugin (1.1.1). The Codex plugin, its runtime and its saved styles are separate and unchanged; custom styles saved here live in `~/.claude/skill-runtimes/ppt-maker/styles`.
