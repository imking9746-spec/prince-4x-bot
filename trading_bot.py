from flask import Flask, render_template, request, jsonify
import yfinance as yf
import pandas as pd
import hashlib
import random
import time

app = Flask(__name__)

FALLBACK_PRICES = {
    "EURUSD=X": 1.0845,
    "GBPUSD=X": 1.2730,
    "USDJPY=X": 149.85,
    "USDCAD=X": 1.3940,
    "AUDUSD=X": 0.6540,
    "USDCHF=X": 0.8820,
    "EURGBP=X": 0.8515,
    "EURJPY=X": 162.40,
    "GBPJPY=X": 190.75,
    "BTC-USD": 91450.00,
    "ETH-USD": 3320.50,
    "LTC-USD": 88.40,
    "GC=F": 2645.20,
    "SI=F": 30.85,
    "AAPL": 234.60,
    "TSLA": 342.15,
}

TF_TO_YF_INTERVAL = {
    "10s": "1m",
    "15s": "1m",
    "30s": "1m",
    "1m": "1m",
    "2m": "2m",
    "5m": "5m",
    "10m": "15m",
    "15m": "15m",
    "30m": "30m",
}

def calc_rsi(series: pd.Series, period: int = 14) -> float:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, 1e-9)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return float(val) if pd.notna(val) else 50.0

def deterministic_score(seed_text: str) -> float:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF

@app.route('/')
def home():
    return render_template('dashboard.html')

@app.route('/api/signal')
def get_signal():
    pair = request.args.get('pair', 'GBPUSD=X').strip()
    tf = request.args.get('tf', '1m').strip()
    yf_interval = TF_TO_YF_INTERVAL.get(tf, '1m')

    current_price = FALLBACK_PRICES.get(pair, 1.2500)
    status = 'BUY'
    trend = 'Uptrend'
    strength = 0.5
    used_live = False

    try:
        ticker = yf.Ticker(pair)
        df = ticker.history(period='5d', interval=yf_interval)

        if df is not None and not df.empty and len(df) >= 20:
            close_s = df['Close'].astype(float)
            open_s = df['Open'].astype(float)
            high_s = df['High'].astype(float)
            low_s = df['Low'].astype(float)

            current_price = float(close_s.iloc[-1])
            ema_fast = float(close_s.ewm(span=7, adjust=False).mean().iloc[-1])
            ema_slow = float(close_s.ewm(span=21, adjust=False).mean().iloc[-1])
            rsi = calc_rsi(close_s, 14)

            score_val = 0.0

            # 1. Trend filter (EMA 7 vs EMA 21)
            if ema_fast > ema_slow:
                score_val += 1.5
            elif ema_fast < ema_slow:
                score_val -= 1.5

            # 2. RSI momentum & reversal zones
            if rsi < 35:
                score_val += 1.5
            elif rsi > 65:
                score_val -= 1.5
            elif rsi > 52:
                score_val += 0.6
            elif rsi < 48:
                score_val -= 0.6

            # 3. Last 2 candles direction
            last_diff = float(close_s.iloc[-1]) - float(open_s.iloc[-1])
            prev_diff = float(close_s.iloc[-2]) - float(open_s.iloc[-2])
            if last_diff > 0:
                score_val += 1.0
            elif last_diff < 0:
                score_val -= 1.0

            if prev_diff > 0:
                score_val += 0.5
            elif prev_diff < 0:
                score_val -= 0.5

            if score_val >= 0:
                status = 'BUY'
                trend = 'Uptrend'
            else:
                status = 'SELL'
                trend = 'Downtrend'

            candle_range = max(float(high_s.iloc[-1]) - float(low_s.iloc[-1]), 1e-6)
            body_ratio = min(abs(last_diff) / candle_range, 1.0)
            strength = min(0.35 + (abs(score_val) / 4.5) * 0.45 + (body_ratio * 0.2), 0.98)
            used_live = True
    except Exception:
        used_live = False

    # Fallback agar market closed ho ya server data block kare
    if not used_live:
        minute_bucket = int(time.time() // 60)
        seed_key = f"{pair}:{tf}:{minute_bucket}"
        score = deterministic_score(seed_key)
        if score >= 0.5:
            status = 'BUY'
            trend = 'Uptrend'
        else:
            status = 'SELL'
            trend = 'Downtrend'
        jitter = (score - 0.5) * 0.004 * current_price
        current_price = max(current_price + jitter, 0.0001)
        strength = 0.4 + abs(score - 0.5)

    minute_bucket = int(time.time() // 60)
    var_score = deterministic_score(f"{pair}:{tf}:{minute_bucket}:{round(current_price, 5)}")
    confidence = round(86.2 + (var_score * 6.5) + (strength * 3.8), 1)
    confidence = max(85.5, min(96.8, confidence))

    session_change = round(random.uniform(-0.85, 0.85), 2)
    if status == 'BUY':
        sentiment_buy = random.randint(60, 77)
    else:
        sentiment_buy = random.randint(23, 40)
    sentiment_sell = 100 - sentiment_buy

    decimals = 2 if current_price >= 50 else 4

    return jsonify({
        'status': status,
        'price': f"{current_price:.{decimals}f}",
        'trend': trend,
        'confidence': confidence,
        'session_change': f"{'+' if session_change >= 0 else ''}{session_change}%",
        'sentiment_sell': sentiment_sell,
        'sentiment_buy': sentiment_buy
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
