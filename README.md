# All Weather Portfolio Backtest

All Weather 포트폴리오와 주요 벤치마크 전략을 같은 조건에서 비교하는 백테스트 프로젝트입니다.
기본 5자산 구성과 9자산 확장 구성을 비교하고, 9자산 구성에서는 리밸런싱 주기(월·분기·반기·연)에 따른 차이도 살펴봅니다.

## 구조

```text
all_weather_project/
├── config/
│   ├── fixed_all_weather.yaml                    # 기본 5자산 백테스트 (기본값)
│   └── all_weather_9asset.yaml                   # 9자산 확장 백테스트
├── configs/
│   └── all_weather_9asset_rebalance_sweep.yaml   # 9자산 리밸런싱 주기 비교
├── data/                                         # 가격·수익률 캐시 (git 제외)
├── results/                                      # 실행 결과 (git 제외)
├── src/
│   ├── backtest/                                 # 백테스트 엔진, 리밸런싱 로직
│   ├── data/                                     # 가격 다운로드, 저장, 캐시 검증
│   ├── evaluation/                               # 성과지표, 전략 비교
│   ├── strategies/                               # Fixed Weight, Risk Parity, HRP 등 전략
│   ├── tools/                                    # 데이터 저장용 CLI
│   ├── utils/                                    # 설정 로더, 파일명 유틸
│   ├── visualization/                            # 성과/비중 그래프, 리포트
│   └── main.py                                   # 백테스트 실행 진입점
├── tests/                                        # pytest 회귀 테스트
├── requirements.txt
└── README.md
```

## 실행

```bash
pip install -r requirements.txt

# 기본 5자산 (config/fixed_all_weather.yaml)
python -m src.main

# 9자산 확장
python -m src.main --config config/all_weather_9asset.yaml

# 9자산 리밸런싱 주기 비교 (monthly · quarterly · semiannual · annual)
python -m src.main --config configs/all_weather_9asset_rebalance_sweep.yaml

# 테스트
python -m pytest
```

- 가격 데이터는 yfinance에서 받아 `data/`에 캐시합니다. 캐시가 설정(티커·기간)과 맞지 않으면 다시 받습니다.
- 결과는 설정의 `output_dir`(기본 `results/`) 아래에 저장됩니다: `metrics.csv`, `equity_curves.csv`, `weights.csv`, `turnover.csv`, `config_used.yaml`, 전략별 `daily/`·`weights/`, 그래프.
- 리밸런싱 비교는 주기별 하위 폴더와 `rebalance_sweep_summary.csv`를 만듭니다.
- Risk Parity·HRP의 룩백(252거래일)만큼 워밍업한 뒤, 모든 전략을 같은 날짜(2008-01-04)부터 평가합니다.

## 설정

| 구성 | 자산 | Fixed All Weather 비중 | 거래비용 |
|---|---|---|---|
| 기본 5자산 | SPY · TLT · IEF · GLD · DBC | SPY 30 · TLT 40 · IEF 15 · GLD 7.5 · DBC 7.5 | 0.05% |
| 9자산 | SPY · EFA · VWO · IEF · TIP · LQD · GLD · DBC · VNQ | SPY 20 · EFA 7 · VWO 3 · IEF 20 · TIP 15 · LQD 10 · GLD 10 · DBC 7.5 · VNQ 7.5 | 0.1% |

- 기간: 2007-01-01 ~ 2026-01-01, 초기자본 1,000,000, 무위험수익률 0
- 기본 리밸런싱: 월말

## 전략

- Fixed All Weather (5자산 / 9자산)
- SPY 100%
- 60/40 (SPY 60 · TLT 40, 5자산 구성만)
- Equal Weight
- Risk Parity (252일 룩백)
- HRP (252일 룩백, single linkage)

## 결과 요약

### 기본 5자산 (월간 리밸런싱)

| 전략 | CAGR | 변동성 | Sharpe | MDD |
|---|---|---|---|---|
| Fixed All Weather | 6.1% | 8.4% | 0.74 | -23.8% |
| SPY 100% | 11.1% | 20.0% | 0.63 | -51.9% |
| 60/40 | 8.2% | 11.4% | 0.75 | -30.2% |
| Equal Weight | 5.6% | 8.5% | 0.69 | -21.4% |
| Risk Parity | 5.2% | 7.1% | 0.75 | -18.1% |
| HRP | 4.1% | 6.7% | 0.63 | -20.3% |

### 9자산 (월간 리밸런싱)

| 전략 | CAGR | 변동성 | Sharpe | MDD |
|---|---|---|---|---|
| Fixed All Weather 9 Asset | 6.0% | 9.2% | 0.68 | -29.4% |
| SPY 100% | 11.1% | 20.0% | 0.63 | -51.9% |
| Equal Weight | 5.5% | 11.5% | 0.52 | -37.2% |
| Risk Parity | 4.1% | 6.8% | 0.63 | -20.5% |
| HRP | 3.6% | 6.1% | 0.61 | -17.6% |

### 9자산 리밸런싱 주기 비교

| 전략 | 주기 | CAGR | Sharpe | MDD | 연 회전율 |
|---|---|---|---|---|---|
| Fixed All Weather 9 Asset | 월 | 5.96% | 0.68 | -29.4% | 0.28 |
| | 분기 | 6.12% | 0.70 | -28.2% | 0.18 |
| | 반기 | 6.17% | 0.71 | -28.2% | 0.13 |
| | 연 | 6.08% | 0.72 | -27.7% | 0.09 |
| Risk Parity | 월 | 4.09% | 0.63 | -20.5% | 0.47 |
| | 분기 | 4.14% | 0.63 | -19.9% | 0.34 |
| | 반기 | 4.36% | 0.67 | -20.2% | 0.27 |
| | 연 | 4.43% | 0.67 | -18.2% | 0.22 |
| HRP | 월 | 3.55% | 0.61 | -17.6% | 1.10 |
| | 분기 | 3.52% | 0.60 | -17.6% | 0.74 |
| | 반기 | 3.79% | 0.64 | -17.4% | 0.51 |
| | 연 | 4.10% | 0.68 | -17.7% | 0.32 |

### 관찰

- 5자산 구성에서는 Fixed All Weather·60/40·Risk Parity의 Sharpe가 0.74~0.75로 비슷하고, Risk Parity의 MDD가 가장 작습니다.
- 9자산으로 넓히면 장기채(TLT)가 빠지고 주식성 자산(EFA·VWO·VNQ)이 늘어 Fixed All Weather의 Sharpe가 낮아지고 MDD가 커졌습니다.
- 9자산에서 리밸런싱 주기를 늘리면 회전율이 크게 줄고 Sharpe가 소폭 오릅니다. HRP는 월간 회전율이 연 1.1배로 높아 주기 효과가 가장 큽니다.
- 과거 데이터 기반 백테스트이며 미래 성과를 보장하지 않습니다.

## TODO

- Risk Parity, HRP 성능 추가 최적화
- 캐시 메타데이터 저장 방식 도입
- 거래비용 모델 세분화
- 월별/연도별 성과 리포트 추가
- benchmark/strategy 결과 비교 시각화 개선
- 테스트 커버리지 확대
