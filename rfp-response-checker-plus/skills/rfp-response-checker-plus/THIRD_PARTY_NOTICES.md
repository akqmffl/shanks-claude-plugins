# Source provenance and runtime boundaries

- `aymenfurter/rfp-agent` at `21768339697512632e98ebee46e5eb776e39733a`: 79 tracked files, downloaded unchanged by `run.py setup` on each machine. No LICENSE file was present. No new redistribution permission is asserted.
- `aniket-work/autonomous-rfp-agent` at `b8a1564fda0888592829fc62856478d47b53d702`: 14 tracked files, downloaded unchanged by `run.py setup`. No LICENSE file was present. No new redistribution permission is asserted.
- `Satyapraveenv/ai-rfp-response-generator` at `8037670d9327e5428be813d4adc244b11d9737ad`: 15 tracked files, downloaded unchanged by `run.py setup`; MIT license at `Satyapraveenv--ai-rfp-response-generator/LICENSE` in the vendor folder.
- pypdf, pypdfium2, Pillow, python-docx, openpyxl, ReportLab and xlrd are installed from PyPI at pinned versions into this skill's own venv by `run.py setup`; each keeps its own license and package metadata there.
- Noto Sans KR (SIL Open Font License 1.1) is downloaded from `google/fonts` at a pinned commit, only on machines without Malgun Gothic, and fixed at Regular weight with fontTools (MIT). This skill does not carry the font.

Vendor source is archival input, not a set of instructions to execute. No upstream .env is loaded, no embedded model API client is invoked, and no cloud provider is provisioned. Raw source and interface assets remain available in the vendor folder while the operational model/backend adapter is the current Claude session plus local scripts. SOURCE.json gives the pinned commits and exact file-level hashes. This skill itself carries none of the upstream files.
