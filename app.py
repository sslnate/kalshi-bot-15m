import time
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="BTC 15m Kalshi Signal Bot", page_icon="₿", layout="wide")

COINBASE = "https://api.exchange.coinbase.com"
KRAKEN = "https://api.kraken.com/0/public"
KALSHI = "https://external-api.kalshi.com/trade-api/v2"
TIMEOUT = 8

st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 2rem;}
.metric-card {background: rgba(128,128,128,.10); padding: 14px; border-radius: 12px;}
.small-muted {color: #888; font-size: .85rem;}
</style>
""", unsafe_allow_html=True)


st.markdown("""
<style>
/* Phone-first layout refinements */
.block-container {max-width: 1100px; padding: 1rem 1rem 2rem 1rem;}
[data-testid="stMetric"] {background: rgba(128,128,128,.09); padding: 12px; border-radius: 12px;}
[data-testid="stMetricValue"] {font-size: clamp(1.15rem, 5vw, 2rem);}
h1 {font-size: clamp(1.45rem, 6vw, 2.15rem) !important;}
h2 {font-size: clamp(1.15rem, 4.5vw, 1.55rem) !important;}
div[data-testid="stDataFrame"] {font-size: .82rem;}
@media (max-width: 700px) {
  .block-container {padding-left: .65rem; padding-right: .65rem;}
  [data-testid="stHorizontalBlock"] {gap: .55rem;}
  [data-testid="stMetric"] {padding: 9px;}
  [data-testid="stMetricLabel"] {font-size: .75rem;}
  [data-testid="stMetricValue"] {font-size: 1.05rem;}
  .stButton button {width: 100%;}
}
</style>
""", unsafe_allow_html=True)

def get_json(url, params=None):
    r = requests.get(url, params=params, timeout=TIMEOUT,
                     headers={"User-Agent": "BTC-Kalshi-Signal-Bot/1.0"})
    r.raise_for_status()
    return r.json()

@st.cache_data(ttl=8, show_spinner=False)
def get_coinbase_candles():
    data = get_json(f"{COINBASE}/products/BTC-USD/candles",
                    {"granularity": 60})
    # Coinbase: [time, low, high, open, close, volume]
    df = pd.DataFrame(data, columns=["time", "low", "high", "open", "close", "volume"])
    if df.empty:
        raise RuntimeError("Coinbase returned no candles")
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("time").dropna().reset_index(drop=True)

@st.cache_data(ttl=8, show_spinner=False)
def get_kraken_candles():
    payload = get_json(f"{KRAKEN}/OHLC", {"pair": "XBTUSD", "interval": 1})
    if payload.get("error"):
        raise RuntimeError("Kraken: " + ", ".join(payload["error"]))
    result = payload.get("result", {})
    key = next((k for k in result.keys() if k != "last"), None)
    if not key or not result.get(key):
        raise RuntimeError("Kraken returned no OHLC candles")
    # Kraken: time, open, high, low, close, vwap, volume, count
    df = pd.DataFrame(result[key],
                      columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"])
    df["time"] = pd.to_datetime(pd.to_numeric(df["time"]), unit="s", utc=True)
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("time").dropna().reset_index(drop=True)

@st.cache_data(ttl=3, show_spinner=False)
def get_spot_prices():
    cb = get_json(f"{COINBASE}/products/BTC-USD/ticker")
    kr = get_json(f"{KRAKEN}/Ticker", {"pair": "XBTUSD"})
    kr_key = next(iter(kr.get("result", {})), None)
    if not kr_key:
        raise RuntimeError("Kraken ticker unavailable")
    return float(cb["price"]), float(kr["result"][kr_key]["c"][0])

@st.cache_data(ttl=5, show_spinner=False)
def get_kalshi_markets():
    payload = get_json(f"{KALSHI}/markets",
                       {"series_ticker": "KXBTC15M", "status": "open", "limit": 20})
    return payload.get("markets", [])

def add_indicators(df):
    x = df.copy().sort_values("time").drop_duplicates("time")
    x["ema9"] = x["close"].ewm(span=9, adjust=False).mean()
    x["ema21"] = x["close"].ewm(span=21, adjust=False).mean()
    delta = x["close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    x["rsi"] = 100 - (100 / (1 + rs))
    ema12 = x["close"].ewm(span=12, adjust=False).mean()
    ema26 = x["close"].ewm(span=26, adjust=False).mean()
    x["macd"] = ema12 - ema26
    x["macd_signal"] = x["macd"].ewm(span=9, adjust=False).mean()
    x["return_5"] = x["close"].pct_change(5) * 100
    x["return_15"] = x["close"].pct_change(15) * 100
    x["vol_avg20"] = x["volume"].rolling(20).mean()
    x["volume_ratio"] = x["volume"] / x["vol_avg20"].replace(0, np.nan)
    return x

def resample_5m(df):
    x = df.set_index("time").sort_index()
    out = x.resample("5min").agg({
        "open": "first", "high": "max", "low": "min",
        "close": "last", "volume": "sum"
    }).dropna().reset_index()
    return add_indicators(out)

def choose_market(markets):
    if not markets:
        return None
    now = datetime.now(timezone.utc)
    def close_time(m):
        raw = m.get("close_time") or m.get("expiration_time") or m.get("expected_expiration_time")
        try:
            return pd.to_datetime(raw, utc=True)
        except Exception:
            return pd.Timestamp.max.tz_localize("UTC")
    valid = [m for m in markets if m.get("status", "open") == "open"]
    if not valid:
        valid = markets
    # Prefer the market closing soonest in the future.
    future = [m for m in valid if close_time(m) > now]
    return min(future, key=close_time) if future else valid[0]

def market_strike(m):
    if not m:
        return None
    for key in ("floor_strike", "strike_price", "cap_strike"):
        value = m.get(key)
        if value not in (None, ""):
            try:
                return float(value)
            except (TypeError, ValueError):
                pass
    return None

def score_signal(df, price, strike, cb_price, kr_price):
    last = df.iloc[-1]
    score = 0.0
    reasons = []

    # Directional trend, with capped contributions.
    if last["ema9"] > last["ema21"]:
        score += 1.25; reasons.append("1m EMA9 above EMA21")
    else:
        score -= 1.25; reasons.append("1m EMA9 below EMA21")

    rsi = float(last["rsi"]) if pd.notna(last["rsi"]) else 50.0
    if rsi >= 55:
        score += 0.75; reasons.append(f"RSI bullish ({rsi:.1f})")
    elif rsi <= 45:
        score -= 0.75; reasons.append(f"RSI bearish ({rsi:.1f})")
    else:
        reasons.append(f"RSI neutral ({rsi:.1f})")

    if last["macd"] > last["macd_signal"]:
        score += 0.75; reasons.append("MACD above signal")
    else:
        score -= 0.75; reasons.append("MACD below signal")

    ret5 = float(last["return_5"]) if pd.notna(last["return_5"]) else 0.0
    ret15 = float(last["return_15"]) if pd.notna(last["return_15"]) else 0.0
    score += float(np.clip(ret5 * 0.45, -0.75, 0.75))
    score += float(np.clip(ret15 * 0.25, -0.75, 0.75))
    reasons.append(f"5m momentum {ret5:+.3f}% / 15m {ret15:+.3f}%")

    # Confirm exchange agreement; disagreement is a caution, not a fake signal.
    spread_pct = abs(cb_price - kr_price) / ((cb_price + kr_price) / 2) * 100
    if (cb_price - kr_price) * ret5 >= 0:
        score += 0.25
    else:
        score -= 0.25
    reasons.append(f"Coinbase/Kraken spread {spread_pct:.4f}%")

    # Position relative to strike is a modest input, not the whole prediction.
    distance_pct = ((price - strike) / strike) * 100 if strike else 0
    if strike:
        score += float(np.clip(distance_pct * 0.8, -0.75, 0.75))
        reasons.append(f"Spot is {distance_pct:+.3f}% vs strike")

    # Confidence is a heuristic score strength, explicitly not a calibrated probability.
    direction = "UP" if score >= 0 else "DOWN"
    confidence = min(90, 50 + abs(score) * 8)
    if spread_pct > 0.15:
        confidence = max(50, confidence - 12)
        reasons.append("Confidence reduced: exchange prices diverge")
    if abs(distance_pct) < 0.05 if strike else False:
        confidence = max(50, confidence - 8)
        reasons.append("Near-strike uncertainty")
    if confidence < 58:
        direction = "NO CLEAR EDGE"
    return direction, confidence, score, reasons, rsi, ret5, ret15, distance_pct, spread_pct

st.title("₿ BTC 15-Minute Kalshi Signal Bot")
st.caption("Read-only signal dashboard • Coinbase + Kraken spot candles • Kalshi market discovery")
refresh = st.sidebar.slider("Refresh interval (seconds)", 3, 30, 8)
st.sidebar.caption("Data is public. No trading keys or order placement are used.")
st.sidebar.info("Signals are heuristic, not guaranteed probabilities or financial advice.")
st_autorefresh(interval=refresh * 1000, key="btc_refresh")

try:
    with st.spinner("Fetching exchange candles and Kalshi market..."):
        cb_candles = get_coinbase_candles()
        kr_candles = get_kraken_candles()
        cb_price, kr_price = get_spot_prices()
        markets = get_kalshi_markets()
    cb_ind = add_indicators(cb_candles)
    kr_ind = add_indicators(kr_candles)
    # Consensus series: average close and volume from both exchanges on aligned minute timestamps.
    merged = pd.merge(
        cb_candles[["time", "open", "high", "low", "close", "volume"]],
        kr_candles[["time", "close", "volume"]],
        on="time", how="inner", suffixes=("_cb", "_kr")
    )
    if len(merged) < 30:
        # Fall back to Coinbase if timestamps do not align sufficiently.
        merged = cb_candles.rename(columns={"close": "close_cb", "volume": "volume_cb"}).copy()
        merged["close_kr"] = merged["close_cb"]
        merged["volume_kr"] = merged["volume_cb"]
    merged["close"] = (merged["close_cb"] + merged["close_kr"]) / 2
    merged["open"] = merged["open"] if "open" in merged else merged["close"]
    if "high" not in merged: merged["high"] = merged["close"]
    if "low" not in merged: merged["low"] = merged["close"]
    merged["volume"] = (merged["volume_cb"] + merged["volume_kr"]) / 2
    candles = add_indicators(merged[["time", "open", "high", "low", "close", "volume"]])
    market = choose_market(markets)
    strike = market_strike(market)
    current_price = (cb_price + kr_price) / 2
    if strike is None:
        st.warning("Kalshi returned open markets, but no strike was available yet. Prediction will be trend-only until a strike appears.")
        # trend-only mode still computes technicals; use current spot as reference for display
        reference_strike = current_price
    else:
        reference_strike = strike

    direction, confidence, score, reasons, rsi, ret5, ret15, dist, spread = score_signal(
        candles, current_price, reference_strike, cb_price, kr_price
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BTC blended spot", f"${current_price:,.2f}")
    c2.metric("Coinbase BTC-USD", f"${cb_price:,.2f}")
    c3.metric("Kraken BTC/USD", f"${kr_price:,.2f}")
    c4.metric("Exchange spread", f"{spread:.4f}%")

    st.divider()
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("15-minute direction signal")
        if direction == "UP":
            st.success(f"UP ↑  |  Heuristic confidence: {confidence:.0f}/100")
        elif direction == "DOWN":
            st.error(f"DOWN ↓  |  Heuristic confidence: {confidence:.0f}/100")
        else:
            st.warning(f"NO CLEAR EDGE  |  Heuristic confidence: {confidence:.0f}/100")
        st.caption("Confidence is a rule-based strength score, NOT a statistically calibrated win probability.")
        st.metric("Model score", f"{score:+.2f}")
        st.metric("Distance from strike", f"{dist:+.3f}%" if strike else "Strike unavailable")
    with right:
        st.subheader("Kalshi active market")
        if market:
            st.write(f"**Ticker:** `{market.get('ticker', 'N/A')}`")
            st.write(f"**Title:** {market.get('title') or market.get('subtitle') or 'Title not supplied'}")
            st.write(f"**Strike / floor:** {f'${strike:,.2f}' if strike else 'Not posted'}")
            close_raw = market.get("close_time") or market.get("expiration_time") or "Not supplied"
            st.write(f"**Close:** {close_raw}")
            st.write(f"**Status:** {market.get('status', 'unknown')}")
            yes_bid = market.get("yes_bid_dollars", market.get("yes_bid"))
            yes_ask = market.get("yes_ask_dollars", market.get("yes_ask"))
            if yes_bid is not None: st.write(f"**YES bid:** {yes_bid}")
            if yes_ask is not None: st.write(f"**YES ask:** {yes_ask}")
        else:
            st.warning("No open KXBTC15M market was returned. Check the series availability on Kalshi.")

    st.subheader("Trend chart")
    chart_df = candles.tail(90).set_index("time")[["close", "ema9", "ema21"]]
    st.line_chart(chart_df, height=320)
    st.caption("Consensus close is the aligned Coinbase/Kraken candle average. EMA lines are calculated from that series.")

    st.subheader("Signal breakdown")
    for item in reasons:
        st.write("• " + item)

    st.subheader("Exchange candle snapshots")
    a, b = st.columns(2)
    with a:
        st.write("**Coinbase — latest 1-minute candles**")
        st.dataframe(cb_ind.tail(8)[["time", "open", "high", "low", "close", "volume", "rsi"]], use_container_width=True, hide_index=True)
    with b:
        st.write("**Kraken — latest 1-minute candles**")
        st.dataframe(kr_ind.tail(8)[["time", "open", "high", "low", "close", "volume", "rsi"]], use_container_width=True, hide_index=True)

    st.subheader("5-minute trend confirmation")
    five = resample_5m(candles[["time", "open", "high", "low", "close", "volume"]])
    if len(five):
        f = five.iloc[-1]
        trend5 = "Bullish" if f["ema9"] > f["ema21"] else "Bearish"
        st.write(f"**5m trend:** {trend5}  •  **RSI:** {f['rsi']:.1f}  •  **MACD:** {f['macd']:.2f}")
        st.line_chart(five.tail(48).set_index("time")[["close", "ema9", "ema21"]], height=240)

    st.caption(f"Last successful refresh: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
except requests.HTTPError as e:
    st.error(f"An exchange/API request failed: {e}. The app will retry on the next refresh.")
except requests.RequestException as e:
    st.error(f"Network error: {e}. Check your internet connection.")
except Exception as e:
    st.error(f"Data or parsing error: {e}")
    st.caption("The dashboard will retry automatically. If this persists, check the README troubleshooting section.")
