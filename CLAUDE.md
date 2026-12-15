# macro-regime-agent 작업 지침

## 월간 실행 (예약 작업이 이 순서로 실행)
1. `pip install -r requirements.txt` (필요 시)
2. 브랜치 `monthly/<YYYY-MM>` 생성 (YYYY-MM = 판단 월 = 지난달)
3. `python3 scripts/monthly.py` → 실패하면 4~6을 건너뛰고 실패 로그만 커밋
4. **analyst** 서브에이전트로 `outputs/commentary_<YYYY-MM>.md` 작성 → `python3 scripts/report.py --T <지난달 말>` 다시 실행(V3 통과해야 함)
5. **verifier** 서브에이전트로 `outputs/review_<YYYY-MM>.md` 작성
6. 바뀐 파일(ledger, outputs)을 커밋하고 PR을 연다. PR 본문 첫 줄에 verifier 판정을 쓴다. **main에 직접 병합하지 않는다**(사람 검토 V6).

## 지켜야 할 것
- `rules/사전등록_규칙.md`와 `mra/config.py`의 PARAMS는 월간 실행에서 바꾸지 않는다. 바꾸려면 변경 이력에 남기고 사람 승인.
- `ledger/live_calls.csv`의 판단 칸은 기록 후 수정 금지. 채점 칸만 `scripts/score.py`가 채운다.
- 리포트·해석의 숫자는 factstore의 fact_id로만 쓴다.
- API 키는 환경변수 `ECOS_API_KEY`, `FRED_API_KEY`에서만 읽고 출력하지 않는다.
