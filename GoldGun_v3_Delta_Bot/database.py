#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SQLite Database Manager
Tracks: Balance, P&L, Win Rate, History, Equity Curve, Signals
"""

import sqlite3
import os
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class TradeDatabase:
    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_tables()

    def _init_tables(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        c.execute("""CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER,
            side TEXT,
            entry_price REAL,
            exit_price REAL,
            size REAL,
            leverage REAL,
            pnl REAL,
            pnl_percent REAL,
            status TEXT DEFAULT "OPEN",
            sl_price REAL,
            tp_price REAL,
            close_reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS balance_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER,
            wallet_balance REAL,
            unrealized_pnl REAL,
            total_equity REAL
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER,
            close REAL,
            ema9 REAL,
            ema21 REAL,
            ema50 REAL,
            vwap REAL,
            atr REAL,
            momentum REAL,
            volume_imbalance REAL,
            trend TEXT,
            long_signal INTEGER,
            short_signal INTEGER,
            executed INTEGER DEFAULT 0
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS daily_stats (
            date TEXT PRIMARY KEY,
            trades_count INTEGER DEFAULT 0,
            wins INTEGER DEFAULT 0,
            losses INTEGER DEFAULT 0,
            total_pnl REAL DEFAULT 0,
            win_rate REAL DEFAULT 0
        )""")

        conn.commit()
        conn.close()

    def add_trade(self, timestamp: int, side: str, entry_price: float, size: float,
                  leverage: float, sl_price: float, tp_price: float) -> int:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""INSERT INTO trades (timestamp, side, entry_price, size, leverage, status, sl_price, tp_price)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (timestamp, side, entry_price, size, leverage, "OPEN", sl_price, tp_price))
        trade_id = c.lastrowid
        conn.commit()
        conn.close()
        return trade_id

    def close_trade(self, trade_id: int, exit_price: float, pnl: float, close_reason: str):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""UPDATE trades SET exit_price=?, pnl=?, pnl_percent=?, status="CLOSED", close_reason=?
            WHERE id=?""", (exit_price, pnl, (pnl/(exit_price*0.1))*100 if exit_price else 0, close_reason, trade_id))
        conn.commit()
        conn.close()

    def add_signal(self, timestamp: int, close: float, ema9: float, ema21: float, ema50: float,
                   vwap: float, atr: float, momentum: float, volume_imbalance: float,
                   trend: str, long_signal: bool, short_signal: bool):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""INSERT INTO signals 
            (timestamp, close, ema9, ema21, ema50, vwap, atr, momentum, volume_imbalance, trend, long_signal, short_signal)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (timestamp, close, ema9, ema21, ema50, vwap, atr, momentum, volume_imbalance,
             trend, int(long_signal), int(short_signal)))
        conn.commit()
        conn.close()

    def add_balance(self, timestamp: int, wallet_balance: float, unrealized_pnl: float, total_equity: float):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""INSERT INTO balance_history (timestamp, wallet_balance, unrealized_pnl, total_equity)
            VALUES (?, ?, ?, ?)""", (timestamp, wallet_balance, unrealized_pnl, total_equity))
        conn.commit()
        conn.close()

    def update_daily_stats(self, date: str, pnl: float, win: bool):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("""INSERT INTO daily_stats (date, trades_count, wins, losses, total_pnl, win_rate)
            VALUES (?, 1, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
            trades_count = daily_stats.trades_count + 1,
            wins = daily_stats.wins + ?,
            losses = daily_stats.losses + ?,
            total_pnl = daily_stats.total_pnl + ?""",
            (date, 1 if win else 0, 0 if win else 1, pnl,
             1 if win else 0, 0 if win else 1, pnl))
        c.execute("""UPDATE daily_stats SET win_rate = 
            CAST(wins * 100.0 / NULLIF(trades_count, 0) AS REAL) WHERE date=?""", (date,))
        conn.commit()
        conn.close()

    def get_stats(self) -> Dict:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        c.execute("""SELECT COUNT(*), SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END), 
            SUM(CASE WHEN pnl < 0 THEN 1 ELSE 0 END), SUM(pnl), AVG(pnl),
            MAX(CASE WHEN pnl > 0 THEN pnl ELSE 0 END),
            MIN(CASE WHEN pnl < 0 THEN pnl ELSE 0 END)
            FROM trades WHERE status="CLOSED" """)
        row = c.fetchone()
        total_trades, wins, losses, total_pnl, avg_pnl, best_trade, worst_trade = row
        total_trades = total_trades or 0
        wins = wins or 0
        losses = losses or 0
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0

        c.execute("""SELECT wallet_balance, unrealized_pnl, total_equity 
            FROM balance_history ORDER BY timestamp DESC LIMIT 1""")
        bal_row = c.fetchone()

        c.execute("""SELECT * FROM trades WHERE status="OPEN" ORDER BY timestamp DESC LIMIT 1""")
        open_trade = c.fetchone()

        c.execute("""SELECT timestamp, side, entry_price, exit_price, pnl, status, close_reason 
            FROM trades ORDER BY timestamp DESC LIMIT 20""")
        recent_trades = c.fetchall()

        c.execute("""SELECT date, trades_count, wins, losses, total_pnl, win_rate 
            FROM daily_stats ORDER BY date DESC LIMIT 30""")
        daily_stats = c.fetchall()

        c.execute("""SELECT timestamp, total_equity FROM balance_history ORDER BY timestamp""")
        equity_curve = c.fetchall()

        c.execute("""SELECT timestamp, close, trend, long_signal, short_signal, momentum, volume_imbalance 
            FROM signals ORDER BY timestamp DESC LIMIT 50""")
        signals = c.fetchall()

        conn.close()

        return {
            "total_trades": total_trades,
            "wins": wins,
            "losses": losses,
            "win_rate": round(win_rate, 2),
            "total_pnl": round(total_pnl or 0, 4),
            "avg_pnl": round(avg_pnl or 0, 4),
            "best_trade": round(best_trade or 0, 4),
            "worst_trade": round(worst_trade or 0, 4),
            "profit_factor": abs((wins * (best_trade or 1)) / (losses * (abs(worst_trade) or 1))) if losses > 0 else float("inf"),
            "balance": round(bal_row[0], 4) if bal_row else 0,
            "unrealized_pnl": round(bal_row[1], 4) if bal_row else 0,
            "equity": round(bal_row[2], 4) if bal_row else 0,
            "open_trade": open_trade,
            "recent_trades": recent_trades,
            "daily_stats": daily_stats,
            "equity_curve": equity_curve,
            "signals": signals
        }

    def get_open_trade_id(self) -> Optional[int]:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT id FROM trades WHERE status="OPEN" LIMIT 1")
        row = c.fetchone()
        conn.close()
        return row[0] if row else None
