# All Weather Portfolio Backtest

All Weather 포트폴리오와 기본 벤치마크 전략을 같은 엔진에서 비교하는 백테스트 프로젝트입니다. 데이터 다운로드/저장은 백테스트 실행과 분리되어 있으며, 저장된 CSV가 있으면 백테스트는 해당 데이터를 우선 사용합니다.

## 주요 기능

- Yahoo Finance 기반 ETF 가격 데이터 다운로드
- 가격 데이터와 일별 수익률 CSV 저장/로드
- Fixed All Weather 전략 백테스트
- SPY 100%, 60/40, Equal Weight 벤치마크 비교
- 월말 리밸런싱
- 거래비용 반영
- 성과 지표 계산 및 CSV 저장
- 전략별 daily 결과 CSV 저장
- 전략별 weights CSV 저장
- 누적수익률 그래프 저장
- underwater plot 저장
- config 기반 선택적 weight plot 저장

## 기본 포트폴리오

`config/fixed_all_weather.yaml`의 기본 Fixed All Weather 비중은 다음과 같습니다.

- SPY: 30%
- TLT: 40%
- IEF: 15%
- GLD: 7.5%
- DBC: 7.5%

기본 백테스트 기간은 `2007-01-01`부터 `2026-01-01`까지이며, 거래비용은 `0.0005`, 무위험수익률은 `0.0`입니다.

## 벤치마크

- SPY 100%
- 60/40: SPY 60%, TLT 40%
- Equal Weight: SPY, TLT, IEF, GLD, DBC 각 20%

## 프로젝트 구조

```text
all_weather_project/
├── config/
│   └── fixed_all_weather.yaml
├── data/
│   ├── raw/
│   │   └── prices.csv
│   └── processed/
│       └── returns.csv
├── results/
│   ├── reports/
│   ├── daily/
│   ├── weights/
│   └── figures/
├── src/
│   ├── main.py
│   ├── backtest/
│   ├── data/
│   │   ├── price_data.py
│   │   └── storage.py
│   ├── evaluation/
│   ├── strategies/
│   ├── tools/
│   │   └── save_data.py
│   ├── utils/
│   └── visualization/
├── requirements.txt
└── README.md
```

`data/`와 `results/`는 실행 산출물이므로 git에서 제외됩니다.

## 설치

```bash
pip install -r requirements.txt
```

## 데이터 저장

config의 `tickers`, `start_date`, `end_date`를 사용해 가격 데이터를 다운로드하고 CSV로 저장합니다.

```bash
python -m src.tools.save_data
```

저장 위치:

- `data/raw/prices.csv`
- `data/processed/returns.csv`

## 백테스트 실행

```bash
python -m src.main
```

실행 흐름:

1. `data/processed/returns.csv`가 있으면 해당 파일을 로드합니다.
2. 파일이 없으면 Yahoo Finance에서 가격 데이터를 다운로드합니다.
3. 다운로드한 가격과 수익률을 각각 `data/raw/prices.csv`, `data/processed/returns.csv`에 저장합니다.
4. 전략 비교 백테스트를 실행합니다.
5. CSV 결과와 그래프를 저장합니다.

## 결과 저장 위치

- `results/reports/performance_summary.csv`
- `results/daily/*_daily.csv`
- `results/weights/*_weights.csv`
- `results/figures/cumulative_return.png`
- `results/figures/underwater_plot.png`

## Weight Plot 설정

개별 전략의 weight PNG는 기본적으로 저장하지 않습니다. 동적 비중 전략 등 필요한 전략만 `config/fixed_all_weather.yaml`에서 선택합니다.

```yaml
plots:
  save_equity_curve: true
  save_underwater: true
  plot_weight_strategies: []
```

예를 들어 Risk Parity와 HRP만 weight plot을 저장하려면 다음처럼 설정합니다.

```yaml
plots:
  save_equity_curve: true
  save_underwater: true
  plot_weight_strategies:
    - Risk Parity
    - HRP
```

현재 기본 설정에서는 Fixed All Weather, SPY 100%, 60/40, Equal Weight의 개별 weight PNG가 저장되지 않습니다. 단, 전략별 weights CSV는 계속 저장됩니다.

## 향후 확장 아이디어

- Risk Parity 전략 추가 또는 고도화
- HRP 전략 추가 또는 고도화
- MVO / Tangency Portfolio 비교
- 거래비용 민감도 분석
- 월별, 분기별, 연별 리밸런싱 비교
- 거시경제 지표 기반 성과 비교
