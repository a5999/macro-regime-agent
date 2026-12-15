# 매크로 국면 리포트 · {{label:month}} 판단

> 교육·연구 목적의 모의 판단이며 투자 권유가 아닙니다. 모든 숫자는 Fact Store에서 자동으로 채워졌습니다 (실행 {{label:run}}).

## 결론
- **국면**: {{label:regime}} (한국 수출 {{label:g_k}}, 미국 산업생산 {{label:g_u}}, 한국 물가 {{label:infl}}, 금융여건 {{label:stress}})
- **확신도**: {{label:confidence}}
- **행동 시사점**: 규칙상 모의 배분은 주식 {{live.w_eq:pctv}}, 채권 {{live.w_bd:pctv}}, 현금 {{live.w_cs:pctv}}입니다. 다만 이 배분표를 그대로 따르는 것은 근거가 부족합니다. 홀드아웃 검증에서 이 규칙의 위험 대비 성과(샤프 {{holdout.strat_sharpe:f2}})는 60/40 고정 배분({{holdout.b6040_sharpe:f2}})보다 낮았습니다. 그래서 실무 판단으로 쓴다면 "60/40에서 어느 쪽으로 기울일지"의 참고 근거 정도로만 쓰는 것이 맞습니다.
- **틀렸다고 볼 조건**: 다음 달 성장(한국 수출·미국 산업생산)이나 물가의 방향 신호가 바뀌거나, Baa 신용스프레드가 경보선({{live.credit_p80:f2}}%p, 현재 {{live.credit:f2}}%p)을 넘으면 판단을 바꿉니다. 다음 {{rule.window:int}}개월 동안 주식이 채권보다 못하면 이번 판단은 오답으로 기록합니다.

## 가장 크게 움직인 지표
과거 변동 폭 대비 가장 크게 움직인 지표는 **{{label:mover_name}}**입니다. {{rule.window:int}}개월 평균이 {{live.MOVER_prev3m:pctv}}에서 {{live.MOVER_3m:pctv}}로 {{label:mover_dir}} (변화 크기 {{live.MOVER_z:f2}} 표준편차).

| 지표 | 최신 | {{rule.window:int}}개월 평균 | 직전 {{rule.window:int}}개월 | 방향 |
|---|---|---|---|---|
| 한국 수출 전년비 | {{live.k_exp_yoy:pctv}} | {{live.k_exp_yoy_3m:pctv}} | {{live.k_exp_yoy_prev3m:pctv}} | {{label:g_k}} |
| 미국 산업생산 전년비 (당시 발표값) | {{live.u_ip_yoy:pctv}} | {{live.u_ip_yoy_3m:pctv}} | {{live.u_ip_yoy_prev3m:pctv}} | {{label:g_u}} |
| 한국 소비자물가 전년비 | {{live.k_cpi_yoy:pctv}} | {{live.k_cpi_yoy_3m:pctv}} | {{live.k_cpi_yoy_prev3m:pctv}} | {{label:infl}} |
| 원/달러 {{rule.window:int}}개월 변화 | {{live.fx_3m:pctv}} | | | 경보 없음 |

## 이 규칙은 믿을 만한가: 의사 실시간 백테스트
판단할 때마다 그 시점에 공개돼 있던 값만 썼습니다. 규칙은 홀드아웃(2016~2026) 실행 전에 GitHub에 먼저 올렸습니다.

| 항목 | 설계 구간 2005~2015 | **홀드아웃 2016~2026** |
|---|---|---|
| 판단 횟수 | {{design.n_calls:int}} | {{holdout.n_calls:int}} |
| 성장↑ 국면 다음 달 주식−채권 | {{design.up_ex:pp}} | **{{holdout.up_ex:pp}}** |
| 성장↓ 국면 다음 달 주식−채권 | {{design.down_ex:pp}} | **{{holdout.down_ex:pp}}** |
| 두 국면 차이 (p값) | {{design.spread:pp}} (p={{design.spread_p:f2}}) | **{{holdout.spread:pp}} (p={{holdout.spread_p:f2}})** |
| {{rule.window:int}}개월 방향 적중률 / 기저율 | {{design.hit_rate:pct}} / {{design.base_rate:pct}} | {{holdout.hit_rate:pct}} / {{holdout.base_rate:pct}} |
| 샤프: 전략 / 60/40 / 평균비중 고정 | {{design.strat_sharpe:f2}} / {{design.b6040_sharpe:f2}} / {{design.static_sharpe:f2}} | {{holdout.strat_sharpe:f2}} / {{holdout.b6040_sharpe:f2}} / {{holdout.static_sharpe:f2}} |
| 최대낙폭: 전략 / 60/40 | {{design.strat_mdd:pct}} / {{design.b6040_mdd:pct}} | {{holdout.strat_mdd:pct}} / {{holdout.b6040_mdd:pct}} |
| 미래정보를 썼다면 연수익 차이 | {{design.leak_ann:pp}} | {{holdout.leak_ann:pp}} |

**읽는 법 (결론, 2026-12-15 홀드아웃 실행 기준)**
1. **국면 분류는 홀드아웃에서도 방향이 맞았다.** 성장↑ 국면 다음 달 주식은 채권보다 월 {{holdout.up_ex:pp}} 앞섰고, 성장↓ 국면에서는 {{holdout.down_ex:pp}}였다. 다만 p={{holdout.spread_p:f2}}라 통계적으로 확정할 수준은 아니다.
2. **배분 규칙은 기준선을 이기지 못했다.** 설계 구간의 좋은 성과(샤프 {{design.strat_sharpe:f2}})는 홀드아웃에서 재현되지 않았다.
3. **원인은 금융여건 경보였다.** 경보가 켜진 다음 달 주식−채권은 설계 구간에서 {{design.ex_stress:pp}}(경보가 도움)였지만, 홀드아웃에서는 {{holdout.ex_stress:pp}}였다. 즉 위기 직후 반등기에 주식을 줄였다. 2008년형 장기 위기에는 맞고, 2020년형 급반등에는 틀리는 구조다.
4. **다음 개선 가설**: 경보를 "켜진 순간"이 아니라 "지속될 때"만 쓰는 방식. 홀드아웃은 이미 썼으므로, 이 가설은 앞으로의 라이브 판단에서만 검증한다.

## 검증 기록
- V1 데이터: 원/달러를 ECOS와 FRED에서 따로 받아 날짜별 대조. ECOS 매매기준율이 전 영업일 기준이라는 시차를 찾아 맞춘 뒤 중앙 오차 {{v1.fx_median:pct2}}. 이상 변화일은 사람 검토 목록으로 분리(금리 결정일·금융위기일과 일치 확인).
- V2 계산: 성과 지표를 별도 반복문으로 재계산해 일치 확인.
- V3 주장: 이 리포트의 숫자는 전부 Fact Store에서 채웠고, 손으로 쓴 숫자가 있으면 발행이 막힙니다.
- 규칙 결함 하나를 발견·수정(v0.2): 미국 신호가 배분에 반영되지 않던 문제. 홀드아웃 실행 전 수정, 변경 이력 공개.

## 방법론의 한계 (한 번만)
한국 거시지표는 과거 발표치 이력이 없어 최신 수정치에 발표 시차를 적용했고, 주식 수익은 배당을 뺀 KOSPI 가격지수, 채권 수익은 금리로 근사했습니다.
