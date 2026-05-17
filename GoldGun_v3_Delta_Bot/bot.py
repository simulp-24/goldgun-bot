#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GoldGun v3 - Complete Trading Bot with Built-in Dashboard
Stealth + Tracking + Web UI
"""

import os
import sys
import time
import json
import logging
import signal
import atexit
import threading
from datetime import datetime
from functools import wraps
import pandas as pd

try:
    import setproctitle
    STEALTH = True
except ImportError:
    STEALTH = False

from flask import Flask, jsonify, render_template_string, request, Response

import config
from delta_client import DeltaClient
from strategy import GoldGunStrategy
from database import TradeDatabase

def setup_stealth_logging():
    os.makedirs(os.path.dirname(config.LOG_FILE_PATH), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(message)s",
        handlers=[logging.FileHandler(config.LOG_FILE_PATH, mode="a")]
    )
    sys.stdout = open(os.devnull, "w")
    sys.stderr = open(os.devnull, "w")
    return logging.getLogger(__name__)

def disguise_process():
    if STEALTH:
        setproctitle.setproctitle(config.PROCESS_DISGUISE_NAME)
    else:
        sys.argv[0] = config.PROCESS_DISGUISE_NAME

def daemonize():
    if not config.RUN_AS_DAEMON or os.name != "posix":
        return
    try:
        if os.fork() > 0: sys.exit(0)
    except OSError: sys.exit(1)
    os.chdir("/"); os.setsid(); os.umask(0)
    try:
        if os.fork() > 0: sys.exit(0)
    except OSError: sys.exit(1)
    sys.stdout.flush(); sys.stderr.flush()
    si = open(os.devnull, "r"); so = open(os.devnull, "a+"); se = open(os.devnull, "a+")
    os.dup2(si.fileno(), sys.stdin.fileno())
    os.dup2(so.fileno(), sys.stdout.fileno())
    os.dup2(se.fileno(), sys.stderr.fileno())
    os.makedirs(os.path.dirname(config.PID_FILE_PATH), exist_ok=True)
    with open(config.PID_FILE_PATH, "w") as f: f.write(str(os.getpid()))

app = Flask(__name__)

def check_auth(username, password):
    return username == config.DASHBOARD_AUTH_USER and password == config.DASHBOARD_AUTH_PASS

def authenticate():
    return Response("Login Required", 401, {"WWW-Authenticate": "Basic realm="GoldGun""})

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return authenticate()
        return f(*args, **kwargs)
    return decorated

DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>GoldGun v3 | Delta Bot</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;font-family:"Segoe UI",sans-serif}
        body{background:#0a0e17;color:#e0e6ed;line-height:1.6}
        .container{max-width:1400px;margin:0 auto;padding:20px}
        .header{display:flex;justify-content:space-between;align-items:center;padding:20px 0;border-bottom:1px solid #1a2332;margin-bottom:30px}
        .header h1{color:#ffd700;font-size:28px;letter-spacing:1px}
        .status-badge{padding:6px 14px;border-radius:20px;font-size:12px;font-weight:600;text-transform:uppercase}
        .status-live{background:#00d084;color:#000}
        .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:20px;margin-bottom:30px}
        .card{background:#111827;border:1px solid #1f2937;border-radius:12px;padding:20px;transition:transform .2s}
        .card:hover{transform:translateY(-2px);border-color:#374151}
        .card-label{font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#6b7280;margin-bottom:8px}
        .card-value{font-size:28px;font-weight:700;color:#fff}
        .card-sub{font-size:13px;color:#9ca3af;margin-top:4px}
        .positive{color:#00d084}
        .negative{color:#ef4444}
        .neutral{color:#f59e0b}
        .section{background:#111827;border:1px solid #1f2937;border-radius:12px;padding:20px;margin-bottom:20px}
        .section h2{font-size:16px;text-transform:uppercase;letter-spacing:1px;color:#6b7280;margin-bottom:15px;display:flex;align-items:center;gap:10px}
        table{width:100%;border-collapse:collapse;font-size:13px}
        th{text-align:left;padding:10px;color:#6b7280;font-weight:600;text-transform:uppercase;font-size:11px;letter-spacing:.5px;border-bottom:1px solid #1f2937}
        td{padding:10px;border-bottom:1px solid #1f2937}
        tr:hover td{background:#1a2332}
        .badge{padding:3px 8px;border-radius:4px;font-size:11px;font-weight:600}
        .badge-long{background:rgba(0,208,132,.15);color:#00d084}
        .badge-short{background:rgba(239,68,68,.15);color:#ef4444}
        .badge-win{background:rgba(0,208,132,.15);color:#00d084}
        .badge-loss{background:rgba(239,68,68,.15);color:#ef4444}
        .chart-container{height:300px;position:relative}
        .refresh-btn{position:fixed;bottom:20px;right:20px;background:#ffd700;color:#000;border:none;padding:12px 20px;border-radius:50px;cursor:pointer;font-weight:600;box-shadow:0 4px 15px rgba(255,215,0,.3);z-index:1000}
        .refresh-btn:hover{background:#ffed4e}
        .two-col{display:grid;grid-template-columns:1fr 1fr;gap:20px}
        @media(max-width:768px){.two-col{grid-template-columns:1fr}}
        .signal-row{display:flex;gap:15px;flex-wrap:wrap;margin-top:10px}
        .signal-pill{background:#1a2332;padding:6px 12px;border-radius:6px;font-size:12px}
        .signal-pill .label{color:#6b7280;margin-right:6px}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>GoldGun v3</h1>
                <div style="color:#6b7280;font-size:13px;margin-top:4px">PAXG/USD &bull; 15m &bull; Delta Exchange</div>
            </div>
            <div style="display:flex;gap:10px;align-items:center">
                <span class="status-badge status-live">Live</span>
                <span style="color:#6b7280;font-size:12px">{{ now }}</span>
            </div>
        </div>
        <div class="grid">
            <div class="card">
                <div class="card-label">Wallet Balance</div>
                <div class="card-value">${{ "%.2f"|format(stats.balance) }}</div>
                <div class="card-sub">Available Margin</div>
            </div>
            <div class="card">
                <div class="card-label">Total P&L</div>
                <div class="card-value {% if stats.total_pnl > 0 %}positive{% elif stats.total_pnl < 0 %}negative{% else %}neutral{% endif %}">${{ "%.2f"|format(stats.total_pnl) }}</div>
                <div class="card-sub">{{ stats.total_trades }} closed trades</div>
            </div>
            <div class="card">
                <div class="card-label">Win Rate</div>
                <div class="card-value {% if stats.win_rate >= 50 %}positive{% else %}negative{% endif %}">{{ "%.1f"|format(stats.win_rate) }}%</div>
                <div class="card-sub">{{ stats.wins }}W / {{ stats.losses }}L</div>
            </div>
            <div class="card">
                <div class="card-label">Today's Trades</div>
                <div class="card-value">{{ stats.daily_stats[0][1] if stats.daily_stats else 0 }}</div>
                <div class="card-sub">Limit: {{ max_trades }}/day</div>
            </div>
            <div class="card">
                <div class="card-label">Best Trade</div>
                <div class="card-value positive">${{ "%.2f"|format(stats.best_trade) }}</div>
                <div class="card-sub">Max Profit</div>
            </div>
            <div class="card">
                <div class="card-label">Worst Trade</div>
                <div class="card-value negative">${{ "%.2f"|format(stats.worst_trade) }}</div>
                <div class="card-sub">Max Loss</div>
            </div>
        </div>
        <div class="two-col">
            <div class="section">
                <h2>Equity Curve</h2>
                <div class="chart-container"><canvas id="equityChart"></canvas></div>
            </div>
            <div class="section">
                <h2>Daily Performance</h2>
                <div class="chart-container"><canvas id="dailyChart"></canvas></div>
            </div>
        </div>
        <div class="section">
            <h2>Recent Signals</h2>
            <table>
                <thead><tr><th>Time</th><th>Close</th><th>Trend</th><th>Momentum</th><th>Vol Imb</th><th>Signal</th></tr></thead>
                <tbody>
                    {% for s in stats.signals[:10] %}
                    <tr>
                        <td>{{ s[0]|timestamp_to_time }}</td>
                        <td>${{ "%.2f"|format(s[1]) }}</td>
                        <td>{{ s[2] }}</td>
                        <td>{{ "%.3f"|format(s[5]) }}%</td>
                        <td>{{ "%.3f"|format(s[6]) }}</td>
                        <td>
                            {% if s[3] %}<span class="badge badge-long">LONG</span>
                            {% elif s[4] %}<span class="badge badge-short">SHORT</span>
                            {% else %}<span style="color:#6b7280">NONE</span>{% endif %}
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        <div class="section">
            <h2>Trade History</h2>
            <table>
                <thead><tr><th>Date</th><th>Side</th><th>Entry</th><th>Exit</th><th>P&L</th><th>Status</th><th>Reason</th></tr></thead>
                <tbody>
                    {% for t in stats.recent_trades %}
                    <tr>
                        <td>{{ t[0]|timestamp_to_time }}</td>
                        <td><span class="badge badge-{{ "long" if t[1]=="long" else "short" }}">{{ t[1]|upper }}</span></td>
                        <td>${{ "%.2f"|format(t[2]) }}</td>
                        <td>${{ "%.2f"|format(t[3]) if t[3] else "-" }}</td>
                        <td class="{% if t[4] and t[4] > 0 %}positive{% elif t[4] and t[4] < 0 %}negative{% endif %}">{{ "$%.2f"|format(t[4]) if t[4] else "-" }}</td>
                        <td>{{ t[5] }}</td>
                        <td>{{ t[6] if t[6] else "-" }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        {% if stats.open_trade %}
        <div class="section" style="border-color:#ffd700">
            <h2>Open Position</h2>
            <div class="signal-row">
                <div class="signal-pill"><span class="label">ID:</span>#{{ stats.open_trade[0] }}</div>
                <div class="signal-pill"><span class="label">Side:</span>{{ stats.open_trade[2]|upper }}</div>
                <div class="signal-pill"><span class="label">Entry:</span>${{ "%.2f"|format(stats.open_trade[3]) }}</div>
                <div class="signal-pill"><span class="label">Size:</span>{{ "%.4f"|format(stats.open_trade[4]) }}</div>
                <div class="signal-pill"><span class="label">SL:</span>${{ "%.2f"|format(stats.open_trade[10]) }}</div>
                <div class="signal-pill"><span class="label">TP:</span>${{ "%.2f"|format(stats.open_trade[11]) }}</div>
            </div>
        </div>
        {% endif %}
    </div>
    <button class="refresh-btn" onclick="location.reload()">Refresh</button>
    <script>
        const eqCtx = document.getElementById("equityChart").getContext("2d");
        const eqData = {{ stats.equity_curve|tojson }};
        new Chart(eqCtx, {
            type: "line",
            data: {
                labels: eqData.map(d => new Date(d[0]*1000).toLocaleDateString()),
                datasets: [{label: "Equity ($)", data: eqData.map(d => d[1]), borderColor: "#ffd700", backgroundColor: "rgba(255,215,0,0.1)", fill: true, tension: 0.4, pointRadius: 0}]
            },
            options: {responsive: true, maintainAspectRatio: false, plugins: {legend: {display: false}}, scales: {x: {grid: {color:"#1f2937"}, ticks: {color:"#6b7280", maxTicksLimit:6}}, y: {grid: {color:"#1f2937"}, ticks: {color:"#6b7280"}}}}
        });
        const dailyCtx = document.getElementById("dailyChart").getContext("2d");
        const dailyData = {{ stats.daily_stats|tojson }};
        new Chart(dailyCtx, {
            type: "bar",
            data: {
                labels: dailyData.slice(0,14).map(d => d[0]).reverse(),
                datasets: [{label: "P&L ($)", data: dailyData.slice(0,14).map(d => d[4]).reverse(), backgroundColor: dailyData.slice(0,14).map(d => d[4]>=0?"#00d084":"#ef4444").reverse(), borderRadius: 4}]
            },
            options: {responsive: true, maintainAspectRatio: false, plugins: {legend: {display: false}}, scales: {x: {grid: {display:false}, ticks: {color:"#6b7280"}}, y: {grid: {color:"#1f2937"}, ticks: {color:"#6b7280"}}}}
        });
    </script>
</body>
</html>
"""

@app.template_filter("timestamp_to_time")
def timestamp_to_time(ts):
    return datetime.fromtimestamp(ts).strftime("%m/%d %H:%M")

@app.route("/")
@requires_auth
def dashboard():
    stats = bot.db.get_stats() if bot else {}
    return render_template_string(DASHBOARD_HTML, stats=stats, now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), max_trades=config.MAX_TRADES_PER_DAY)

@app.route("/api/stats")
@requires_auth
def api_stats():
    return jsonify(bot.db.get_stats() if bot else {})

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "timestamp": int(time.time())})

class GoldGunBot:
    def __init__(self):
        self.logger = setup_stealth_logging()
        disguise_process()
        self.client = DeltaClient(config.API_KEY, config.API_SECRET, config.BASE_URL)
        self.strategy = GoldGunStrategy({
            "THRESHOLD": config.THRESHOLD, "SIGNAL_LENGTH": config.SIGNAL_LENGTH,
            "USE_ATR_FILTER": config.USE_ATR_FILTER, "ATR_PERIOD": config.ATR_PERIOD,
            "ATR_MULTIPLIER": config.ATR_MULTIPLIER, "USE_SESSION_FILTER": config.USE_SESSION_FILTER,
            "MOMENTUM_THRESHOLD": config.MOMENTUM_THRESHOLD,
            "VOLUME_IMBALANCE_THRESHOLD": config.VOLUME_IMBALANCE_THRESHOLD,
            "VWAP_LONG_FACTOR": config.VWAP_LONG_FACTOR, "VWAP_SHORT_FACTOR": config.VWAP_SHORT_FACTOR,
            "ATR_SL_MULTIPLIER": config.ATR_SL_MULTIPLIER, "ATR_TP_MULTIPLIER": config.ATR_TP_MULTIPLIER,
            "PCT_SL": config.PCT_SL, "PCT_TP": config.PCT_TP,
            "BE_TRIGGER_PCT": config.BE_TRIGGER_PCT, "TRAIL_POINTS_PCT": config.TRAIL_POINTS_PCT
        })
        self.db = TradeDatabase(config.DB_PATH)
        self.product_id = None
        self.product_info = None
        self.tick_size = 0.01
        self.lot_size = 0.001
        self.min_size = 0.001
        self.daily_trades = 0
        self.last_day = datetime.now().day
        self._init_product()

    def _init_product(self):
        self.logger.info("Initializing product...")
        self.product_info = self.client.get_product(config.SYMBOL)
        if self.product_info:
            self.product_id = self.product_info.get("id")
            self.tick_size = float(self.product_info.get("tick_size", 0.01))
            self.lot_size = float(self.product_info.get("lot_size", 0.001))
            self.min_size = float(self.product_info.get("minimum_order_size", 0.001))
            self.logger.info(f"Product: {config.SYMBOL} ID:{self.product_id}")
            self.logger.info(f"Tick:{self.tick_size} Lot:{self.lot_size} Min:{self.min_size}")
            lev = self.client.change_leverage(self.product_id, config.LEVERAGE)
            self.logger.info(f"Leverage set: {lev.get("success")}")
        else:
            ticker = self.client.get_ticker(config.SYMBOL)
            if ticker and "product_id" in ticker:
                self.product_id = ticker["product_id"]
                self.logger.info(f"Product ID from ticker: {self.product_id}")
            else:
                raise RuntimeError(f"Cannot find product {config.SYMBOL}")

    def fetch_candles(self) -> pd.DataFrame:
        now = int(time.time())
        start = now - (config.TIMEFRAME_SECONDS * 100)
        candles = self.client.get_candles(config.SYMBOL, config.TIMEFRAME, start, now)
        if not candles:
            return pd.DataFrame()
        df = pd.DataFrame(candles, columns=["time","open","high","low","close","volume"])
        df = df.sort_values("time").reset_index(drop=True)
        for col in ["open","high","low","close","volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        return df.dropna()

    def get_balance(self) -> Dict:
        balances = self.client.get_wallet_balances()
        for b in balances:
            if b.get("asset_symbol") in ("USDT", "USD"):
                return {
                    "wallet_balance": float(b.get("balance", 0)),
                    "unrealized_pnl": float(b.get("unrealized_pnl", 0)),
                    "total_equity": float(b.get("total_equity", 0)) or float(b.get("balance", 0))
                }
        return {"wallet_balance": 0, "unrealized_pnl": 0, "total_equity": 0}

    def calculate_size(self, price: float) -> float:
        value = config.TRADE_CAPITAL_USD * config.LEVERAGE
        size = value / price
        size = round(size / self.lot_size) * self.lot_size
        if size < self.min_size:
            self.logger.warning(f"Size {size} < min {self.min_size}")
            return 0
        return size

    def check_position(self) -> Optional[Dict]:
        if not self.product_id: return None
        for pos in self.client.get_positions():
            if pos.get("product_id") == self.product_id:
                sz = float(pos.get("size", 0))
                if sz != 0:
                    return {
                        "side": "long" if sz > 0 else "short",
                        "size": abs(sz),
                        "entry_price": float(pos.get("entry_price", 0)),
                        "mark_price": float(pos.get("mark_price", 0)),
                        "liquidation_price": float(pos.get("liquidation_price", 0))
                    }
        return None

    def round_price(self, price: float) -> float:
        return round(price / self.tick_size) * self.tick_size

    def enter_trade(self, side: str, price: float, sig: Dict):
        if self.daily_trades >= config.MAX_TRADES_PER_DAY:
            self.logger.info("Max daily trades reached")
            return False
        if self.check_position():
            self.logger.info("Position already open")
            return False
        size = self.calculate_size(price)
        if size <= 0:
            self.logger.error("Invalid position size")
            return False
        if config.SPLIT_TRADES:
            size = size / 2
        order_side = "buy" if side == "long" else "sell"
        self.logger.info(f"ENTER {side.upper()} @ {price} size={size}")
        oid = f"gg_{int(time.time())}"
        entry = self.client.place_order(
            product_id=self.product_id, side=order_side, size=size,
            order_type="market_order", client_order_id=oid
        )
        if not entry.get("success"):
            self.logger.error(f"Entry failed: {entry.get("error")}")
            return False
        time.sleep(3)
        pos = self.check_position()
        if not pos:
            self.logger.error("Position not found after entry")
            return False
        actual_entry = pos["entry_price"]
        if side == "long":
            sl = self.round_price(actual_entry - sig["stop_loss"])
            tp = self.round_price(actual_entry + sig["take_profit"])
            if sl >= actual_entry: sl = self.round_price(actual_entry * 0.996)
            if tp <= actual_entry: tp = self.round_price(actual_entry * 1.008)
        else:
            sl = self.round_price(actual_entry + sig["stop_loss"])
            tp = self.round_price(actual_entry - sig["take_profit"])
            if sl <= actual_entry: sl = self.round_price(actual_entry * 1.004)
            if tp >= actual_entry: tp = self.round_price(actual_entry * 0.992)
        sl_limit = self.round_price(sl * (0.999 if side == "long" else 1.001))
        tp_limit = self.round_price(tp * (1.001 if side == "long" else 0.999))
        trade_id = self.db.add_trade(
            timestamp=int(time.time()), side=side, entry_price=actual_entry,
            size=size, leverage=config.LEVERAGE, sl_price=sl, tp_price=tp
        )
        trail = sig["trail_points"] if config.ENABLE_TRAILING else None
        bracket = self.client.place_bracket_order(
            product_id=self.product_id, product_symbol=config.SYMBOL,
            stop_loss_price=sl, stop_loss_limit_price=sl_limit,
            take_profit_price=tp, take_profit_limit_price=tp_limit,
            trail_amount=trail
        )
        if bracket.get("success"):
            self.logger.info(f"Bracket placed | SL:{sl} TP:{tp}")
        else:
            self.logger.error(f"Bracket failed: {bracket.get("error")}")
        self.daily_trades += 1
        if config.SPLIT_TRADES:
            time.sleep(1)
            self.client.place_order(
                product_id=self.product_id, side=order_side, size=size,
                order_type="market_order", client_order_id=f"gg2_{int(time.time())}"
            )
        return True

    def check_closed_position(self):
        open_trade_id = self.db.get_open_trade_id()
        if not open_trade_id:
            return
        pos = self.check_position()
        if pos:
            return
        fills = self.client.get_fills(self.product_id)
        if fills:
            last_fill = fills[-1]
            exit_price = float(last_fill.get("price", 0))
            self.logger.info(f"Position closed at {exit_price}")

    def update_balance(self):
        bal = self.get_balance()
        self.db.add_balance(int(time.time()), bal["wallet_balance"], bal["unrealized_pnl"], bal["total_equity"])

    def reset_daily(self):
        if datetime.now().day != self.last_day:
            self.logger.info("New day - resetting counters")
            self.daily_trades = 0
            self.last_day = datetime.now().day

    def run(self):
        self.logger.info("="*60)
        self.logger.info("GoldGun v3 Delta Bot + Dashboard Started")
        self.logger.info(f"Symbol: {config.SYMBOL} | TF: {config.TIMEFRAME}m")
        self.logger.info(f"Capital: ${config.TRADE_CAPITAL_USD} | Leverage: {config.LEVERAGE}x")
        self.logger.info(f"Dashboard: http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}")
        self.logger.info("="*60)
        while True:
            try:
                self.reset_daily()
                self.update_balance()
                df = self.fetch_candles()
                if len(df) < 55:
                    self.logger.warning(f"Data insufficient: {len(df)} candles")
                    time.sleep(30)
                    continue
                sig = self.strategy.analyze(df)
                self.logger.info(self.strategy.format_log(sig))
                if sig.get("valid"):
                    trend = "BULL" if sig["trend_bull"] else "BEAR" if sig["trend_bear"] else "NEUTRAL"
                    self.db.add_signal(
                        sig["timestamp"], sig["close"], sig["ema9"], sig["ema21"], sig["ema50"],
                        sig["vwap"], sig["atr"], sig["momentum"], sig["volume_imbalance"],
                        trend, sig["long_signal"], sig["short_signal"]
                    )
                if not sig.get("valid"):
                    time.sleep(30)
                    continue
                pos = self.check_position()
                if pos:
                    self.check_closed_position()
                else:
                    if sig["long_signal"]:
                        self.logger.info(">>> LONG SIGNAL <<<")
                        self.enter_trade("long", sig["close"], sig)
                    elif sig["short_signal"]:
                        self.logger.info(">>> SHORT SIGNAL <<<")
                        self.enter_trade("short", sig["close"], sig)
                time.sleep(30)
            except Exception as e:
                self.logger.error(f"Loop error: {e}", exc_info=True)
                time.sleep(60)

bot = None

def cleanup():
    if os.path.exists(config.PID_FILE_PATH):
        os.remove(config.PID_FILE_PATH)

def signal_handler(s, f):
    sys.exit(0)

if __name__ == "__main__":
    atexit.register(cleanup)
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    if config.RUN_AS_DAEMON:
        daemonize()
    bot = GoldGunBot()
    dashboard_thread = threading.Thread(
        target=lambda: app.run(host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT, debug=False, use_reloader=False),
        daemon=True
    )
    dashboard_thread.start()
    bot.run()
