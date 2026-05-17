#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GoldGun v3 Delta Bot - Configuration
EXACT settings from screenshot + Dashboard config
"""

# ==========================================
# STEALTH CONFIGURATION
# ==========================================
PROCESS_DISGUISE_NAME = "systemd-journald"
LOG_FILE_PATH = "/tmp/.cache/.syslog"
PID_FILE_PATH = "/tmp/.cache/.pid"
DB_PATH = "/tmp/.cache/.goldgun.db"
RUN_AS_DAEMON = True

# ==========================================
# DELTA EXCHANGE API
# ==========================================
API_KEY = "B8VpzXnlG5zwfyNyTIpfOOiS7DqkTU"
API_SECRET = "wC0VjmMSHOc2Iogqw2FwxKB0hB7aNho4cWKobsGHfBBB2sMYT8wcRtveNIvn"
BASE_URL = "https://api.india.delta.exchange/v2"
SYMBOL = "PAXGUSD"
TIMEFRAME = "15"
TIMEFRAME_SECONDS = 900

# ==========================================
# STRATEGY INPUTS (EXACT FROM SCREENSHOT)
# ==========================================
THRESHOLD = 0.0014
SIGNAL_LENGTH = 2
USE_ATR_FILTER = True
ATR_PERIOD = 15
ATR_MULTIPLIER = 1.5
USE_SESSION_FILTER = False  # SCREENSHOT: UNCHECKED

# ==========================================
# CAPITAL & RISK
# ==========================================
TRADE_CAPITAL_USD = 10.0
LEVERAGE = 10
MAX_TRADES_PER_DAY = 5
MAX_DAILY_LOSS_USD = 30.0
SPLIT_TRADES = False

# ==========================================
# PINE SCRIPT DERIVED CONSTANTS
# ==========================================
MOMENTUM_THRESHOLD = 0.08
VOLUME_IMBALANCE_THRESHOLD = 0.20
VWAP_LONG_FACTOR = 1.003
VWAP_SHORT_FACTOR = 0.997

ATR_SL_MULTIPLIER = 0.95
ATR_TP_MULTIPLIER = 3.5
PCT_SL = 0.004
PCT_TP = 0.008
BE_TRIGGER_PCT = 0.002
TRAIL_POINTS_PCT = 0.004

# ==========================================
# DASHBOARD CONFIG
# ==========================================
DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_PORT = 8080
DASHBOARD_AUTH_USER = "admin"
DASHBOARD_AUTH_PASS = "goldgun123"
