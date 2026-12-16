# macro-regime-agent 작업 지침

## 월간 실행 (예약 작업이 이 순서로 실행)
판단 월 = 지난달(YYYY-MM), 판단일 T = 지난달 말.

1. `pip install -r requirements.txt` → 브랜치 `monthly/<YYYY-MM>` 생성
2. **자동 검증 1**: `python3 scripts/monthly.py` (복원 → 수집 → 판단 기록 → 채점 → 리포트·V3). 실패하면 실패 로그만 커밋하고 PR 본문에 실패 단계를 적는다.
3. **독립 재계산과 관문**: `python3 scripts/recheck.py --T <T>`, `python3 scripts/gate.py --T <T>`
4. **사람 중간 확인 (HITL 1)**: recheck가 불일치이거나 gate가 exit 2이면 여기서 멈춘다.
   이 스레드에서 준오에게 `outputs/gate_<YYYY-MM>.json`의 `stop` 항목을 그대로 보여 주고 decision card로
   "계속 진행 / 보류(이번 달 발행 안 함)"를 묻는다. 답을 받기 전에는 5단계로 넘어가지 않는다.
   `notice` 항목은 멈추지 않고 PR 본문에만 적는다. 답은 PR 본문 '중간 확인' 칸에 그대로 적는다. 보류면 실패 로그와 gate 파일만 커밋하고 초안 PR을 연다.
5. **analyst** 서브에이전트 → `outputs/commentary_<YYYY-MM>.md` → `python3 scripts/report.py --T <T>` (V3 통과 필수)
   → `python3 scripts/charts.py --T <T>` → `python3 scripts/pdf_report.py --T <T>` (PDF 안 숫자 출처 검사 V3-PDF 통과 필수)
6. **verifier**(1차) 서브에이전트 → `outputs/review_<YYYY-MM>.md`.
   FAIL이면 analyst에게 FAIL 사유만 전달해 한 번 고치게 하고 verifier를 한 번 더 돌린다(최대 2회).
7. **rechecker**(2차) 서브에이전트 → `outputs/recheck_<YYYY-MM>.md`
8. `python3 scripts/ai_case.py`
9. 커밋·푸시 후 `.github/pull_request_template.md` 양식으로 **초안(draft) PR**을 연다. 체크박스는 비워 둔다.
10. **PDF 전달**: `outputs/pdf/매크로국면리포트_<YYYY-MM>.pdf`를 `/mnt/project-files/portfolio-project/monthly/`에 복사하고, 이 스레드의 마지막 메시지에 그 파일을 첨부(attached_outputs)해 준오에게 보낸다. 메시지 첫 줄은 이번 달 국면·확신도, 다음 줄은 PR 링크.
11. **사람 최종 확인 (HITL 2)**: 준오가 체크리스트를 모두 체크하고 Ready → 병합. 에이전트는 병합하지 않는다.

서브에이전트에게 지시할 때는 `docs/프롬프트_양식.md`의 양식을 쓴다.

## 지켜야 할 것
- `rules/사전등록_규칙.md`와 `mra/config.py`의 PARAMS는 월간 실행에서 바꾸지 않는다.
- `ledger/live_calls.csv`의 판단 칸은 기록 후 수정 금지. 채점 칸만 `scripts/score.py`가 채운다.
- 리포트·해석의 숫자는 factstore의 fact_id로만 쓴다.
- 실행 로그를 손으로 만들거나 합치지 않는다. 모든 시도는 `outputs/run_logs/`에 남는다.
- API 키는 환경변수 `ECOS_API_KEY`, `FRED_API_KEY`에서만 읽고 출력하지 않는다.
