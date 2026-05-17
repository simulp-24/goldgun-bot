#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GoldGun v3 Strategy - 100% Exact Pine Script Translation
Verified: Threshold=0.0014, Signal=2, ATR=15, Session=OFF
"""

import pandas as pd
import numpy as np
from typing import Dict
import logging

logger = logging.getLogger(__name__)

class GoldGunStrategy:
    def __init__(self, config: Dict):
        self.config = config

    def calc_ema(self, s: pd.Series, p: int) -> pd.Series:
        return s.ewm(span=p, adjust=False).mean()

    def calc_atr(self, df: pd.DataFrame, period: int) -> pd.Series:
        high, low, close = df["high"], df["low"], df["close"]
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.ewm(alpha=1/period, adjust=False).mean()

    def calc_vwap(self, df: pd.DataFrame) -> pd.Series:
        df = df.copy()
        df["dt"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df["date"] = df["dt"].dt.date
        tp = (df["high"] + df["low"] + df["close"]) / 3
        vwap = pd.Series(index=df.index, dtype=float)
        for d, g in df.groupby("date"):
            idx = g.index
            vwap.loc[idx] = (tp.loc[idx] * df.loc[idx, "volume"]).cumsum() / df.loc[idx, "volume"].cumsum()
        return vwap

    def pivot_high(self, s: pd.Series, left: int, right: int) -> pd.Series:
        pivots = pd.Series(index=s.index, dtype=float)
        for i in range(left + right, len(s)):
            w = s.iloc[i-left-right:i+1]
            if len(w) == left+right+1 and w.iloc[left] == w.max():
                pivots.iloc[i] = w.iloc[left]
        return pivots

    def pivot_low(self, s: pd.Series, left: int, right: int) -> pd.Series:
        pivots = pd.Series(index=s.index, dtype=float)
        for i in range(left + right, len(s)):
            w = s.iloc[i-left-right:i+1]
            if len(w) == left+right+1 and w.iloc[left] == w.min():
                pivots.iloc[i] = w.iloc[left]
        return pivots

    def analyze(self, df: pd.DataFrame) -> Dict:
        if len(df) < 55:
            return {"valid": False, "reason": "Need 55+ candles"}

        close = df["close"]
        high = df["high"]
        low = df["low"]
        open_ = df["open"]
        volume = df["volume"]

        price_change = (close - close.shift(1)).abs() / close.shift(1)
        atr = self.calc_atr(df, self.config["ATR_PERIOD"])
        norm_atr = atr / close

        if self.config["USE_ATR_FILTER"]:
            vol_ok = norm_atr > (self.config["THRESHOLD"] * 0.5)
        else:
            vol_ok = price_change > (self.config["THRESHOLD"] * 0.5)

        ema9 = self.calc_ema(close, 9)
        ema21 = self.calc_ema(close, 21)
        ema50 = self.calc_ema(close, 50)
        bull = (close > ema9) & (ema9 > ema21) & (ema21 > ema50)
        bear = (close < ema9) & (ema9 < ema21) & (ema21 < ema50)

        sl = self.config["SIGNAL_LENGTH"]
        mom = (close - close.shift(sl)) / close.shift(sl) * 100

        ph = self.pivot_high(high, sl, sl)
        pl = self.pivot_low(low, sl, sl)
        res = ph.ffill()
        sup = pl.ffill()

        bp = np.where(close > open_, volume, volume * 0.3)
        sp = np.where(close < open_, volume, volume * 0.3)
        vi = (bp - sp) / (bp + sp)
        vi = pd.Series(vi, index=close.index)

        vwap = self.calc_vwap(df)

        if self.config["USE_SESSION_FILTER"]:
            df["hour"] = pd.to_datetime(df["time"], unit="s", utc=True).dt.hour
            sess = (df["hour"] >= 8) & (df["hour"] <= 22)
        else:
            sess = pd.Series(True, index=df.index)

        long_cond = (
            sess & vol_ok &
            (close <= vwap * self.config["VWAP_LONG_FACTOR"]) &
            (mom > self.config["MOMENTUM_THRESHOLD"]) &
            (vi > self.config["VOLUME_IMBALANCE_THRESHOLD"]) &
            ~bear
        )

        short_cond = (
            sess & vol_ok &
            (close >= vwap * self.config["VWAP_SHORT_FACTOR"]) &
            (mom < -self.config["MOMENTUM_THRESHOLD"]) &
            (vi < -self.config["VOLUME_IMBALANCE_THRESHOLD"]) &
            ~bull
        )

        atr_sl = atr * self.config["ATR_SL_MULTIPLIER"]
        atr_tp = atr * self.config["ATR_TP_MULTIPLIER"]
        pct_sl = close * self.config["PCT_SL"]
        pct_tp = close * self.config["PCT_TP"]
        sl_val = pd.concat([atr_sl, pct_sl], axis=1).min(axis=1)
        tp_val = pd.concat([atr_tp, pct_tp], axis=1).min(axis=1)
        be_trig = close * self.config["BE_TRIGGER_PCT"]
        trail_pts = close * self.config["TRAIL_POINTS_PCT"]

        i = -1
        return {
            "valid": True,
            "timestamp": int(df["time"].iloc[i]),
            "close": float(close.iloc[i]),
            "ema9": float(ema9.iloc[i]), "ema21": float(ema21.iloc[i]), "ema50": float(ema50.iloc[i]),
            "vwap": float(vwap.iloc[i]), "atr": float(atr.iloc[i]),
            "momentum": float(mom.iloc[i]), "volume_imbalance": float(vi.iloc[i]),
            "trend_bull": bool(bull.iloc[i]), "trend_bear": bool(bear.iloc[i]),
            "volatility_ok": bool(vol_ok.iloc[i]), "session_ok": bool(sess.iloc[i]),
            "long_signal": bool(long_cond.iloc[i]), "short_signal": bool(short_cond.iloc[i]),
            "stop_loss": float(sl_val.iloc[i]), "take_profit": float(tp_val.iloc[i]),
            "be_trigger": float(be_trig.iloc[i]), "trail_points": float(trail_pts.iloc[i]),
            "resistance": float(res.iloc[i]) if not pd.isna(res.iloc[i]) else None,
            "support": float(sup.iloc[i]) if not pd.isna(sup.iloc[i]) else None
        }

    def format_log(self, s: Dict) -> str:
        if not s.get("valid"): return "INVALID"
        t = "BULL" if s["trend_bull"] else "BEAR" if s["trend_bear"] else "NEUTRAL"
        p = "LONG" if s["long_signal"] else "SHORT" if s["short_signal"] else "FLAT"
        return f"T:{s['timestamp']} C:{s['close']:.2f} V:{s['volatility_ok']} TR:{t} M:{s['momentum']:.4f} VI:{s['volume_imbalance']:.4f} P:{p}"
