# Macro Regime Agent (매크로 국면 판단 에이전트)

한국은행 ECOS와 미국 FRED 공개 지표로 **매달 경기 국면을 판단하고, 그 판단을 그때 알 수 있던 데이터만으로 채점**하는 프로젝트입니다.
교육·연구 목적의 모의 배분이며 투자 권유가 아닙니다.

## 핵심 원칙
1. **사전 등록**: 국면 규칙·채점 방식은 [rules/v0.1_사전등록_규칙.md](rules/v0.1_사전등록_규칙.md)에 먼저 고정하고, 홀드아웃(2016~2026)은 한 번만 돌립니다.
2. **시점 재현**: 미국 지표는 ALFRED 빈티지, 한국 지표는 발표 시차를 적용해 판단일에 몰랐던 값은 쓰지 않습니다. `tests/test_core.py::test_decision_unchanged_when_future_data_changes`가 이를 검사합니다.
3. **단일 숫자 저장소**: 리포트·콘텐츠의 모든 숫자는 Fact Store의 `fact_id`로만 참조합니다. 손으로 쓴 숫자는 검증(V3)에서 걸립니다.
4. **검증 단계**: V1 데이터(소스 간 대조·이상치) → V2 계산(독립 재계산) → V3 주장(숫자·결론 칸) → V4 결론(홀드아웃·기준선·누수 크기) → V5 라이브 채점 → V6 사람 검토.

## 구조
```
mra/            국면 규칙, 시점 재현, 백테스트, 검증, Fact Store
mra/sources/    ECOS·FRED(ALFRED) 클라이언트
mcp_servers/    ecos (통계 검색·조회), factstore (숫자 조회 전용) MCP 서버
scripts/        fetch.py (수집), backtest.py (의사 실시간 백테스트)
rules/          사전 등록 규칙과 변경 이력
tests/          합성 자료로 로직 검증 (실제 결과 아님)
```

## 실행
```bash
pip install -r requirements.txt
export ECOS_API_KEY=...  FRED_API_KEY=...   # 저장소에 올리지 않음
python scripts/fetch.py
python scripts/backtest.py --period design
python -m pytest
```
