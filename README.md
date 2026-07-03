# All Weather Portfolio Backtest

확장 가능한 올웨더 포트폴리오 백테스트 파이프라인입니다. 현재는 고정 비중 올웨더 전략과 기본 벤치마크 전략을 같은 엔진에서 실행하며, 이후 Risk Parity, HRP, MVO, Tangency Portfolio를 쉽게 추가할 수 있도록 전략 클래스를 분리했습니다.

## 현재 구현된 기능

- ETF 가격 데이터 다운로드
- 일별 수익률 계산
- 고정 비중 올웨더 포트폴리오 백테스트
- SPY 100%, 60/40, Equal Weight 벤치마크 비교
- 월말 리밸런싱
- 거래비용 반영
- 성과 지표 계산
- 전략별 목표 비중 기반 초기 진입
- 결과 CSV 저장
- 누적수익률 그래프 저장
- 수중 플롯 저장
- 날짜별 비중 저장

## 기본 포트폴리오

- SPY: 30%
- TLT: 40%
- IEF: 15%
- GLD: 7.5%
- DBC: 7.5%

기본 기간은 2007-01-01부터 2026-01-01까지이며, 거래비용은 0.0005, 무위험수익률은 0입니다.

## 벤치마크

- SPY 100%
- 60/40: SPY 60%, TLT 40%
- Equal Weight: SPY, TLT, IEF, GLD, DBC 각 20%

## 초기 비중과 Turnover

Fixed All Weather, SPY 100%, 60/40, Equal Weight처럼 과거 데이터가 필요 없는 전략은 첫날부터 전략별 목표 비중으로 시작합니다. Risk Parity, HRP, MVO처럼 과거 데이터가 필요한 전략은 lookback window가 부족할 경우 동일가중 fallback weight를 사용합니다.

Turnover 지표는 다음 세 가지로 분리했습니다.

- Average Daily Turnover
- Average Rebalance Turnover
- Annualized Turnover

## 폴더 구조

```text
all_weather_project/
├─ config/
│  └─ fixed_all_weather.yaml
├─ data/
│  ├─ raw/
│  └─ processed/
├─ results/
│  ├─ reports/
│  ├─ daily/
│  ├─ weights/
│  └─ figures/
├─ src/
│  ├─ main.py
│  ├─ data/
│  ├─ strategies/
│  ├─ backtest/
│  ├─ evaluation/
│  ├─ visualization/
│  └─ utils/
├─ requirements.txt
└─ README.md
```

## 실행 방법

```bash
pip install -r requirements.txt
python -m src.main
```

## 결과 저장 위치

실행 후 성과 비교표와 전략별 일별 결과, 비중, 그래프가 저장됩니다.

- `results/reports/performance_summary.csv`
- `results/daily/fixed_all_weather_daily.csv`
- `results/daily/spy_100_daily.csv`
- `results/daily/60_40_daily.csv`
- `results/daily/equal_weight_daily.csv`
- `results/weights/*_weights.csv`
- `results/figures/cumulative_return.png`
- `results/figures/underwater_plot.png`
- `results/figures/*_weights.png`

## 향후 확장 계획

- Risk Parity 실제 구현
- HRP 실제 구현
- MVO / Tangency Portfolio 구현
- 거래비용 민감도 분석
- 월별 / 분기별 / 연별 리밸런싱 비교
- 경제성장률, 물가, 금리 등 거시경제 지표와 성과 비교
