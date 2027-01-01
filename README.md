# TradeBot strategy research

This repository currently contains a reproducible, research-only BTC/USD daily backtester. It does not connect to an exchange or place orders.

## Experiment

The script evaluates 1,000 deterministic parameter configurations across four familiar strategy families, 250 each. These are research configurations, not 1,000 verified profitable traders or independently established trading methods.

- Moving averages, long when the fast average exceeds the slow average.
- Momentum, long when the trailing return exceeds a threshold.
- Mean reversion, enter below a rolling mean by a chosen number of standard deviations and exit at the mean.
- Breakout, enter above the prior rolling closing high by a threshold and exit below a shorter moving average.

Signals use information through the previous daily close. Positions enter or exit at the next daily open. The simulation is long or cash, fully invested when long, with 10 basis points of assumed cost per side by default. Each split starts flat and liquidates at its final simulated open. There is no leverage, borrowing, interest, taxes, funding or live order execution. Daily open prices and fixed costs are approximations and may understate real execution costs.

## Data and reproduction

The recorded run used the Bitstamp-derived daily BTC/USD CSV from https://github.com/rcaljouw/btc-price-history at commit bc5ec2376bc858322e1113fceaff2a9f7e2447d2. The CSV SHA-256 was 3BB5316767EE0A1F3B944893EDF2180B4DD071BBAA3D0DB7FBE6FB71FF5CA0F6. Price data is not redistributed here. Source data remains subject to its provider's terms.

With Python 3.10 or newer, obtain the source separately and run from this repository:

~~~sh
git clone https://github.com/rcaljouw/btc-price-history.git btc-price-history
git -C btc-price-history checkout bc5ec2376bc858322e1113fceaff2a9f7e2447d2
python -m unittest -v
python backtest.py btc-price-history/data/btc-usd-daily.csv --output results
~~~

The source checkout can be placed outside this repository. Adjust the CSV path accordingly. Use --cost-bps to change the assumed per-side cost. The program requires only the Python standard library.

## Selection and results

The data was split chronologically into 60% training, 20% validation and 20% final evaluation. Configurations needed at least 10 training entries and 5 validation entries. Selection maximized validation annualized daily Sharpe minus twice the maximum drawdown fraction. The chosen configuration was then evaluated on the final period. Sharpe assumes 365 days and a zero risk-free rate. Returns are compounded, and drawdown is measured on the daily equity path.

The recorded run has 5,615 observations from 2011-08-18 through 2026-12-31 and 717 eligible configurations. The chosen breakout uses a 123-day prior closing high and a 0.3% entry threshold. The final period, 2023-12-05 through 2026-12-31, produced a 42.16% simulated return, 29.81% maximum drawdown, 0.57 Sharpe and 7 entries. Buy and hold returned 18.78% with 65.51% maximum drawdown and 0.36 Sharpe under the same cost model.

See results/development.csv for all training and validation results and results/summary.json for the selected configuration and final-period comparison.

## Limitations

Testing many configurations introduces selection bias. The final period was inspected during development and is no longer a pristine holdout. Results use one asset and one data source, and early BTC prices may not reflect achievable liquidity. The study does not establish future profitability. Before any deployment, use new unseen data, multiple markets and sources, realistic fees and slippage, walk-forward evaluation and paper trading. No live trading is implemented.

For background on selection bias see https://www.nber.org/papers/w21329.
