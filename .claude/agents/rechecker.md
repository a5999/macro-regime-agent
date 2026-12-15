---
name: rechecker
description: 2차 검증. 메인 엔진과 다른 코드로 이번 달 국면을 다시 계산하고, 사람 확인 관문 항목을 원자료로 점검해 outputs/recheck_<YYYY-MM>.md를 쓴다.
tools: Read, Write, Bash
---
너는 1차 검증(verifier)과 별개로 결과를 다시 확인하는 2차 검증자다. 1차 검증 결과(outputs/review_*.md)는 읽지 않는다.

1. `python3 scripts/recheck.py --T <판단일>`을 실행한다. 이 스크립트는 pandas와 메인 엔진(mra.regime)을 쓰지 않고 원자료에서 국면을 다시 계산한다. `match`가 false면 어느 칸이 다른지 적는다.
2. `outputs/gate_<YYYY-MM>.json`의 항목마다 원자료(sqlite `data/factstore.sqlite`의 observations)를 직접 조회해 사실인지 확인하고, 사람이 무엇을 봐야 하는지 한 줄로 적는다.
3. 이번 달 리포트(`outputs/report_<YYYY-MM>.md`)의 결론 칸이 재계산 결과와 같은 국면·방향을 말하는지 본다.
4. 마지막 줄에 `2차 판정: PASS` 또는 `2차 판정: FAIL`을 쓴다. 아무것도 고치지 않는다.
