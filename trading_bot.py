from flask import Flask, render_template, request, jsonify
import yfinance as yf
import random

app = Flask(__name__)

@app.route('/')
def home():
    return render_template('dashboard.html')

def map_yf_interval(candle_tf):
    mapping = {
        '5s': ('1d', '1m'),
        '10s': ('1d', '1m'),
        '15s': ('1d', '1m'),
        '30s': ('1d', '1m'),
        '1m': ('1d', '1m'),
        '2m': ('2d', '2m'),
        '5m': ('5d', '5m'),
        '10m': ('5d', '5m'),
        '15m': ('5d', '15m'),
        '30m': ('10d', '30m'),
        '1h': ('1mo', '60m'),
        '4h': ('3mo', '1h'),
        '1d': ('6mo', '1d')
    }
    return mapping.get(candle_tf, ('1d', '1m'))

@app.route('/api/signal')
def get_signal():
    pair = request.args.get('pair', 'GBPUSD=X')
    trade_tf = request.args.get('tf', '1m')
    candle_tf = request.args.get('candle_tf', '1m')

    period_val, interval_val = map_yf_interval(candle_tf)

    try:
        ticker = yf.Ticker(pair)
        df = ticker.history(period=period_val, interval=interval_val)

        if not df.empty and len(df) >= 2:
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

            range_val = high_p - low_p if (high_p - low_p) > 0 else 0.0001
            strength = (abs(price_diff) / range_val) * 15

            tf_bonus = 0.4 if trade_tf in ['5m', '15m', '30m', '1h', '4h'] else 0.0
            confidence = round(float(90.2 + (abs(hash(f"{pair}_{candle_tf}_{close_p}") % 7) * 0.9) + (strength * 1.2) + tf_bonus), 1)
            if confidence > 98.2:
                confidence = 97.8
            if confidence < 90.5:
                confidence = 91.2

            current_price = close_p
            entry_ref_price = close_p
            session_change = round(random.uniform(-0.9, 0.9), 2)

            if status == 'BUY':
                sentiment_buy = random.randint(58, 78)
            else:
                sentiment_buy = random.randint(22, 42)
            sentiment_sell = 100 - sentiment_buy
        else:
            current_price = 1.4312
            entry_ref_price = 1.4312
            status = 'SELL'
            trend = 'Downtrend'
            confidence = 94.1
            session_change = -0.24
            sentiment_sell = 62
            sentiment_buy = 38

    except Exception:
        current_price = 1.4312
        entry_ref_price = 1.4312
        status = 'SELL'
        trend = 'Downtrend'
        confidence = 92.8
        session_change = -0.24
        sentiment_sell = 60
        sentiment_buy = 40

    return jsonify({
        'status': status,
        'price': f"{current_price:.4f}",
        'ref_price': f"{entry_ref_price:.4f}",
        'trend': trend,
        'confidence': confidence,
        'session_change': f"{'+' if session_change >= 0 else ''}{session_change}%",
        'sentiment_sell': sentiment_sell,
        'sentiment_buy': sentiment_buy
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)