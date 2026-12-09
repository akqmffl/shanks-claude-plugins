# shanks-personal: 개인용 Claude Code 플러그인

> **라이선스: 비상업 라이선스 (Non-Commercial)**
> 개인·비영리 용도로는 누구나 무료로 설치, 사용, 수정, 비상업적 재배포할 수 있습니다. 상업적 이용(판매, 유료 제품·서비스에 포함, 영리 기업의 업무 사용 등)은 저작권자의 사전 서면 허락이 필요합니다. 전문은 [LICENSE](LICENSE)에 있습니다.

Codex 개인 마켓플레이스에 있던 두 플러그인을 Claude Code용으로 옮긴 것입니다.

| 플러그인 | 스킬 | 하는 일 |
|---|---|---|
| `ppt-maker` | `/ppt-maker:ppt-maker` | 자료 분석 → 제작 계획 → 전체 디자인 갤러리에서 선택 → 편집 가능한 PPTX 제작과 PowerPoint 검증 |
| `rfp-response-checker-plus` | `/rfp-response-checker-plus:rfp-response-checker-plus` | RFP 요구사항 추출 → 대응 검사 → 근거 기반 제안서 작성 → 경쟁 비교 → Word·PDF·Excel 내보내기 |

두 스킬은 표의 `/` 명령으로 부를 때만 로드됩니다. 평소 대화에서는 스킬 설명이 컨텍스트에 들어가지 않고, Claude가 스스로 실행하지도 않습니다.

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

공개 저장소라서 GitHub 로그인은 필요 없습니다. git만 설치돼 있으면 됩니다. 상업적으로 쓰려면 먼저 허락을 받아야 합니다(아래 "라이선스" 절).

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

Copyright (c) 2026 Shanks (GitHub: akqmffl).

- 이 저장소의 모든 파일(두 플러그인, 스킬, 스크립트, 문서, 마켓플레이스 정의)은 비상업 라이선스를 따릅니다. 전문은 [LICENSE](LICENSE)이고, 같은 파일이 각 플러그인 폴더에도 들어 있습니다.
- 허용: 개인 용도(학습, 연구, 취미, 개인 문서 작성)와 비영리 용도(학교, 공공 연구 기관, 비영리 단체, 공공 기관)로 설치, 실행, 수정, 비상업적 재배포를 자유롭게 할 수 있습니다.
- 금지(사전 서면 허락 필요): 판매·대여·유료 배포, 유료 제품·서비스·컨설팅에 포함, 대가를 받는 결과물 제작, 영리 기업·개인 사업자의 영업 활동(제안서·발표 자료 작성, 입찰 대응 등)에 사용, 상업적 AI 학습 데이터로 사용.
- 재배포할 때는 LICENSE 전문과 저작권 표시를 그대로 넣고, 수정했으면 그 사실을 밝히며, 같은 조건(상업적 이용 금지)으로 넘겨야 합니다.
- 설치 때 내려받는 외부 저장소, 패키지, 글꼴은 이 저장소에 들어 있지 않으며 각자의 라이선스를 따릅니다.
- 상업적 이용 허락은 이 저장소의 이슈로 문의합니다.

Free for personal and non-profit use, including modification and non-commercial redistribution under the same terms. **Commercial use requires the copyright holder's prior written permission.** See [LICENSE](LICENSE).
