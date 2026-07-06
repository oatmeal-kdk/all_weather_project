# All Weather Portfolio Backtest

All Weather 포트폴리오와 주요 벤치마크 전략을 같은 조건에서 비교하는 백테스트 프로젝트입니다.

## 구조

```text
all_weather_project/
├── config/
│   └── fixed_all_weather.yaml      # 백테스트 설정
├── data/
│   ├── raw/                        # 원천 가격 데이터 캐시
│   └── processed/                  # 수익률 데이터 캐시
├── results/
│   ├── reports/                    # 성과 요약 CSV
│   ├── daily/                      # 전략별 일별 결과 CSV
│   ├── weights/                    # 전략별 비중 CSV
│   └── figures/                    # 그래프 이미지
├── src/
│   ├── backtest/                   # 백테스트 엔진, 리밸런싱 로직
│   ├── data/                       # 가격 다운로드, 저장, 캐시 검증
│   ├── evaluation/                 # 성과지표, 전략 비교
│   ├── strategies/                 # Fixed Weight, Risk Parity, HRP 등 전략
│   ├── tools/                      # 데이터 저장용 CLI
│   ├── utils/                      # 설정 로더, 파일명 유틸
│   ├── visualization/              # 성과/비중 그래프
│   └── main.py                     # 백테스트 실행 진입점
├── tests/                          # pytest 회귀 테스트
├── requirements.txt
└── README.md
```

## 현재 전략

- Fixed All Weather
- SPY 100%
- 60/40
- Equal Weight
- Risk Parity
- HRP

## TODO

- Risk Parity, HRP 성능 추가 최적화
- 캐시 메타데이터 저장 방식 도입
- 설정 검증 강화
- 거래비용 모델 세분화
- 월별/연도별 성과 리포트 추가
- benchmark/strategy 결과 비교 시각화 개선
- 테스트 커버리지 확대
