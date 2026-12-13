# Treasury yield forecasting

A next-session forecast for the 10-year Treasury yield. Each observation has its own momentum, reversion, volatility and duration inputs. This project reproduces the Excel formulas and checks whether the model beats a forecast of no change.

**The model predicted direction slightly better than a constant upward call, but its estimated moves were small.** The mean absolute forecast was 0.116 basis points, about 2.5% of the observed average magnitude of 4.552 bp. Errors were nearly identical to predicting no change.

![Annual comparison of forecast and observed absolute changes](magnitude.svg)

## What was tested

The workbook labels its history synthetic, although a tab is named FRED DATA FEED. This is a demonstration using the saved values. No external market history or live performance is claimed.

The 957 rows run from December 27, 2022 through October 23, 2026. Five rows initialize the model. Each forecast is scored against the next available observation, including across weekends and holidays. The last forecast has no subsequent value, leaving 951 scored dates.

| Error measure in basis points | Model | No change | Lower error |
| --- | ---: | ---: | --- |
| Mean absolute error | 4.558 | 4.552 | No change |
| Root mean squared error | 5.818 | 5.823 | Model |

The direction test excludes 53 unchanged outcomes and 23 near-zero forecasts. The model got 458 of 875 calls right (52.34%). Always predicting an increase got 447 of those same calls right (51.09%). The difference is 11 calls. The original Excel signal assigns −1 to nonpositive forecasts and +1 otherwise. Retaining its saved signs, including rounding noise, gives 469 correct calls out of 898 non-flat outcomes (52.23%).

| Target year | Observations | Model MAE | No-change MAE | Directional hits |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 248 | 6.022 | 6.028 | 126 / 232 |
| 2024 | 250 | 4.502 | 4.480 | 113 / 227 |
| 2025 | 249 | 3.953 | 3.944 | 111 / 228 |
| 2026 through Oct 23 | 204 | 3.585 | 3.588 | 108 / 188 |

## How the estimate works

Only the 10-year series enters the forecast. The 2-, 5- and 30-year yields provide context. The curve spread and ten-session change displayed in Excel do not drive the estimate.

1. **Momentum.** Multiply the five-session yield change in basis points by 0.50 and divide by five.
2. **Reversion.** Multiply the current yield minus its trailing five-observation average in basis points by −0.20.
3. **Blend.** Multiply momentum by 0.10 and reversion by 0.25, then add them. The weights sum to 0.35 and are used as supplied.
4. **Dampen.** Divide the blend by one plus 0.08 times the sample standard deviation of the last five daily changes in basis points.
5. **Translate.** Add forecast basis points divided by 100 to the current yield in percent. Approximate the bond price change in percent as −8 times forecast basis points divided by 100.

The duration estimate is a first-order approximation that omits convexity, coupon income and transaction costs. Duration affects only the price estimate. Although parameters can change daily, every forecastable row used the same settings. The first three rows used different inputs during initialization.

## Validation and next experiment

Python checked all four yield columns and all 952 forecasts, intermediate components and duration estimates against the saved workbook within 1e−10. It also changes the final yield to check that earlier forecasts remain fixed. Directional scoring treats magnitudes below 1e−10 bp as neutral.

The small average move suggests testing the scale separately from direction. Fit a single scaling coefficient on an earlier period, freeze it, then compare later errors with both the original and no-change forecasts. The reported scores use the original parameters. This review does not establish when the parameters were selected or demonstrate an out-of-sample advantage.

## Run the project

Download [treasury.py](treasury.py) and use Python 3.10 or later.

```bash
python -m pip install numpy pandas matplotlib openpyxl XlsxWriter
python treasury.py
```

The default run generates a synthetic series. For local data run `python treasury.py yields.csv` with ascending unique Date and 10Y columns. Enter 4.25 for a yield of 4.25%. Optional columns are Momentum weight, Reversion weight, Momentum multiplier, Reversion multiplier, Dampener and Duration.

For replication with the original private workbook, pass the quoted XLSX path. The saved Market Data and FRED DATA FEED tabs are required. Each run replaces **Treasury_Review.xlsx**, **forecast.png** and **forecasts.csv**. The spreadsheet contains the evaluation dashboard and row-level forecasts. Forecasts are indexed by calculation date and annual results by target date.
