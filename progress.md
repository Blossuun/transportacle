# Progress

새 항목은 맨 위에 추가한다.

## 2026-12-13 — incremental-build 도입
- 한 일: 기존 프로젝트에 도입. `SPEC.md`(목표·고정 제약은 개인정보·약관 데이터 비공개 하나), `feature_list.json` 18개(통과 4, 깨짐 3, 남음 11), `init.ps1`, `CLAUDE.md` 개발 방식 절. `TASKS.md`는 보관 문서로 표시.
- 도입 시점 현황:
  - 동작: 편 판단 시험 12개 OK. gold/prediction_m2 12-10 1,701행·12-11 1,548행, gold/live_label 정답 편 7·7. `live_lookup.py` 12-11 18:30 실행 종료 코드 0, 편 5·확률 편 1, `--json` counts.trips 5 일치.
  - 깨짐: 편 분할 규칙 두 벌(F005), 회차점 편 시작(F006), 원본 중복이 파생 표에 섞임(F007). 서빙 날씨 항상 결측(F011).
  - 진행 중: F008 VM 측정은 사용자 실행 대기(절차 설계 0012). F009 설계 0012 승인.
  - 수동: 예측·정답은 PC에서 사람이 실행(12-10·12-11만 처리).
- 검증: `powershell -ExecutionPolicy Bypass -File init.ps1` → 시험 12 OK, exit 0. 린트는 uvx ruff 설치 실패(os error 32, troubleshooting #123)로 경고만.
- 다음 세션이 알아야 할 것: 다음 기능은 F005. `CLAUDE.md`·`TASKS.md`·`docs/troubleshooting.md`에는 이 도입 전부터 다른 세션의 미커밋 변경(에이전트 구조 철거 등)이 섞여 있다.
