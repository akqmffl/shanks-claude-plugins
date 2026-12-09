# shanks-personal: 개인용 Claude Code 플러그인

> **라이선스: 독점 라이선스, 모든 권리 보유 (Proprietary, All Rights Reserved)**
> 이 저장소는 공개되어 있지만 오픈소스가 아닙니다. 저작권자의 사전 서면 허락 없이 설치, 실행, 사용, 복제, 수정, 배포할 수 없습니다. 전문은 [LICENSE](LICENSE)에 있습니다.

Codex 개인 마켓플레이스에 있던 두 플러그인을 Claude Code용으로 옮긴 것입니다.

| 플러그인 | 스킬 | 하는 일 |
|---|---|---|
| `ppt-maker` | `/ppt-maker:ppt-maker` | 자료 분석 → 제작 계획 → 전체 디자인 갤러리에서 선택 → 편집 가능한 PPTX 제작과 PowerPoint 검증 |
| `rfp-response-checker-plus` | `/rfp-response-checker-plus:rfp-response-checker-plus` | RFP 요구사항 추출 → 대응 검사 → 근거 기반 제안서 작성 → 경쟁 비교 → Word·PDF·Excel 내보내기 |

## 다른 PC에 설치

```bash
claude plugin marketplace add akqmffl/shanks-claude-plugins
```

```bash
claude plugin install ppt-maker@shanks-personal --scope user
```

```bash
claude plugin install rfp-response-checker-plus@shanks-personal --scope user
```

공개 저장소라서 GitHub 로그인은 필요 없습니다. git만 설치돼 있으면 됩니다. 단, 설치는 저작권자 본인과 허락받은 사람만 할 수 있습니다(아래 "라이선스" 절).

## 처음 쓸 때 일어나는 일

스킬을 처음 부르면 그 PC에 실행 환경이 있는지 확인하고, 없으면 설치를 안내합니다. 직접 하려면 다음과 같습니다.

```bash
python <스킬 폴더>/scripts/run.py setup
```

- 설치 위치는 `~/.claude/skill-runtimes/<플러그인 이름>`입니다. 플러그인 폴더에는 아무것도 쓰지 않아서, 플러그인을 갱신해도 실행 환경은 남습니다.
- `ppt-maker`: Python 패키지, Node 패키지(pptxgenjs, playwright), 헤드리스 Chromium, 상류 저장소 3개. 모두 합쳐 약 250 MB입니다.
- `rfp-response-checker-plus`: Python 패키지와 상류 저장소 3개. 약 45 MB입니다. 맑은 고딕이 없는 PC(Mac, Linux)에서는 한글 PDF용 글꼴 Noto Sans KR도 받아 약 120 MB가 됩니다.
- `ppt-maker`는 MCP 서버(`ppt_read`, `ppt_write`)도 등록합니다. 이 PC 안에서만 동작하고 `node` 명령이 필요합니다. 서버가 연결되지 않으면 스킬이 명령줄로 같은 기능을 실행합니다.
- 1.2.0 이하에서 올린 PC는 처음 쓸 때 `setup`을 한 번 더 실행합니다(PPTX를 읽는 Python 패키지 추가).
- 상류 저장소는 이 저장소에 들어 있지 않습니다. 설치할 때 각 원본 GitHub에서 고정된 커밋을 내려받고 해시를 확인합니다. 일부 원본에 라이선스 파일이 없어 사본을 다시 배포하지 않기 위해서입니다.

## 필요한 것

- Python 3.10 이상
- `ppt-maker`: Node.js 18 이상. 최종 검증 단계에는 Windows와 PowerPoint가 필요합니다. PowerPoint가 없으면 PPTX는 만들어지지만 `deliverable` 상태까지 가지 못합니다.

## 갱신

이 저장소를 고친 PC에서 커밋하고 푸시한 뒤, 각 PC에서 다음을 실행합니다.

```bash
claude plugin marketplace update shanks-personal
```

```bash
claude plugin update ppt-maker@shanks-personal
```

```bash
claude plugin update rfp-response-checker-plus@shanks-personal
```

플러그인 내용을 바꿀 때는 `.claude-plugin/plugin.json`의 `version`을 올려야 다른 PC에서 새 버전으로 인식합니다.

## 시험

```bash
~/.claude/skill-runtimes/rfp-response-checker-plus/venv/Scripts/python.exe -X utf8 -B rfp-response-checker-plus/skills/rfp-response-checker-plus/tests/test_workbench.py
```

## 라이선스

Copyright (c) 2026 Shanks (GitHub: akqmffl). All rights reserved.

- 이 저장소의 모든 파일(두 플러그인, 스킬, 스크립트, 문서, 마켓플레이스 정의)은 독점 라이선스를 따릅니다. 전문은 [LICENSE](LICENSE)이고, 같은 파일이 각 플러그인 폴더에도 들어 있습니다.
- 저작권자의 사전 서면 허락 없이는 설치, 실행, 사용, 복제, 수정, 배포, 재배포, 다른 제품에 포함, AI 학습 데이터로 사용하는 것을 모두 금지합니다. 개인, 비영리 용도도 마찬가지입니다.
- 저장소가 공개된 것은 저작권자가 여러 PC에 쉽게 설치하기 위해서이며, 사용 허락이 아닙니다. GitHub 이용 약관에 따른 보기와 GitHub 안 포크만 그 약관대로 허용됩니다.
- 설치 때 내려받는 외부 저장소, 패키지, 글꼴은 이 저장소에 들어 있지 않으며 각자의 라이선스를 따릅니다.
- 사용 허락은 이 저장소의 이슈로 문의합니다.

This repository is publicly visible but is **not** open source. All rights reserved. No permission is granted to install, run, use, copy, modify or distribute any part of it without the copyright holder's prior written permission. See [LICENSE](LICENSE).
