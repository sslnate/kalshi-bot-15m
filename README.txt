# BTC 15-Minute Kalshi Signal Bot (Windows)

A read-only Streamlit dashboard that polls public market-data endpoints and produces a rule-based UP / DOWN / NO CLEAR EDGE signal.

## What it uses

- Coinbase Exchange public REST candles and ticker (`BTC-USD`)
- Kraken public REST OHLC and ticker (`XBTUSD`)
- Kalshi public Trade API market discovery for series `KXBTC15M`
- 1-minute EMA 9/21, RSI(14), MACD, 5/15-minute momentum, exchange price agreement, and distance from the Kalshi strike

No API keys are required. This project does not submit orders, connect to account balances, or execute trades.

## Install and run (Windows)

1. Install Python 3.11+ from https://www.python.org/downloads/windows/
   - During installation, enable **Add Python to PATH**.
2. Extract the ZIP to a normal folder, such as `C:\BTC-Kalshi-Bot`.
3. Double-click `START_BOT.bat`.
4. The first launch creates a local virtual environment and installs dependencies.
5. Streamlit opens the dashboard in your browser, usually at `http://localhost:8501`.

To stop the bot, close the terminal window or press `Ctrl+C`.

## Signal interpretation

- **UP**: current weighted technical/price score is positive.
- **DOWN**: current weighted technical/price score is negative.
- **NO CLEAR EDGE**: score strength is too weak to clear the threshold.
- The displayed confidence is a heuristic strength score, **not a calibrated probability of winning**. It has not been backtested or validated for profitability.

The engine treats the Kalshi strike as one input, not as the sole direction signal. If Kalshi has not published a strike, the dashboard warns and temporarily uses trend-only reference mode. Do not treat that temporary signal as a valid strike-based Kalshi prediction.

## Important market/settlement caveat

The code discovers the open `KXBTC15M` series and reads the `floor_strike` field when supplied. Always confirm the market's exact title, settlement source, strike, and close time on Kalshi before relying on a signal. Coinbase and Kraken are spot-market indicators and may differ from the settlement index.

## Troubleshooting

- **No Kalshi market:** The series may be temporarily unavailable, the ticker may have changed, or the API response may not include an open market. Confirm the live market on Kalshi.
- **No strike:** Kalshi may not have populated the strike yet. Wait for the field to appear; do not rely on trend-only mode for a strike-based contract.
- **HTTP 429 / rate limit:** Increase the refresh interval in the sidebar to 15–30 seconds.
- **Python not found:** Reinstall Python 3.11+ and enable Add Python to PATH.
- **Windows blocks the script:** Right-click `START_BOT.bat` and choose Run.

## Model limitations

This is a transparent technical heuristic, not machine learning and not a promise of predictive accuracy. It does not yet incorporate historical backtesting, order-book imbalance, funding rates, news, macro events, or a calibrated probability model. Paper-test and record results before considering any financial use.
