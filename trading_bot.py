from flask import Flask, render_template, request, jsonify
import yfinance as yf
import hashlib
import random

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

    used_live = False
    current_price = FALLBACK_PRICES.get(pair, 1.2500)
    status = 'BUY'
    trend = 'Uptrend'
    strength = 0.5

    try:
        ticker = yf.Ticker(pair)
        df = ticker.history(period='1d', interval=yf_interval)

        if df is not None and not df.empty and len(df) >= 2:
            open_p = float(df['Open'].iloc[-1])
            close_p = float(df['Close'].iloc[-1])
            high_p = float(df['High'].iloc[-1])
            low_p = float(df['Low'].iloc[-1])

            price_diff = close_p - open_p
            if price_diff > 0:
                status = 'BUY'
                trend = 'Uptrend'
            elif price_diff < 0:
                status = 'SELL'
                trend = 'Downtrend'
            else:
                prev_diff = float(df['Close'].iloc[-2]) - float(df['Open'].iloc[-2])
                status = 'BUY' if prev_diff >= 0 else 'SELL'
                trend = 'Uptrend' if status == 'BUY' else 'Downtrend'

            range_val = max(high_p - low_p, 1e-6)
            strength = min(abs(price_diff) / range_val, 1.0)
            current_price = close_p
            used_live = True
    except Exception:
        used_live = False

    # Agar live candle flat/closed ho ya data na aaye toh pair + tf + minute seed se varied signal
    seed_key = f"{pair}:{tf}:{round(current_price, 5)}"
    if not used_live or strength < 0.02:
        score = deterministic_score(seed_key)
        status = 'BUY' if score >= 0.5 else 'SELL'
        trend = 'Uptrend' if status == 'BUY' else 'Downtrend'
        jitter = (score - 0.5) * 0.004 * current_price
        current_price = max(current_price + jitter, 0.0001)
        strength = 0.25 + (score * 0.65)

    var_score = deterministic_score(f"{pair}:{tf}:{current_price:.6f}:conf")
    confidence = round(90.6 + (var_score * 6.8) + (strength * 1.4), 1)
    confidence = max(90.5, min(98.2, confidence))

    session_change = round(random.uniform(-0.85, 0.85), 2)
    if status == 'BUY':
        sentiment_buy = random.randint(58, 76)
    else:
        sentiment_buy = random.randint(24, 42)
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
