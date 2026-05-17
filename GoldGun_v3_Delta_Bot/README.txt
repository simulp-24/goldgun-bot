GOLDGUN v3 DELTA BOT - DEPLOYMENT GUIDE
========================================

1. CONFIGURE API KEYS
   Edit config.py:
   API_KEY = "your_delta_api_key"
   API_SECRET = "your_delta_api_secret"

2. INSTALL DEPENDENCIES
   pip3 install -r requirements.txt

3. TEST RUN (no daemon)
   Edit config.py: RUN_AS_DAEMON = False
   python3 bot.py

4. ACCESS DASHBOARD
   http://your-server-ip:8080
   Login: admin / goldgun123 (change in config.py)

5. STEALTH MODE (server with terminal access)
   sudo chmod +x setup_stealth.sh
   sudo ./setup_stealth.sh

6. NO-COMMAND-LINE HOSTING
   - PythonAnywhere: Upload files, start Bash console in browser, run "python3 bot.py"
   - cPanel: Use Cron Jobs GUI to run bot.py every 15 minutes
   - Render/Railway: Connect GitHub repo with these files

STRATEGY SETTINGS (Exact from Screenshot)
-----------------------------------------
Threshold: 0.0014
Signal Length: 2
Use ATR Filter: True (checked)
ATR Period: 15
ATR Multiplier: 1.5
Use Session Filter: False (unchecked)
Timeframe: 15m
Symbol: PAXGUSD
Capital per trade: $10
Leverage: 10x

IMPORTANT
---------
- Change DASHBOARD_AUTH_PASS in config.py
- Test on Delta Testnet first
- PAXG price ~$2300. $10*10x = $100 position = ~0.04 PAXG
  If minimum lot size is higher, increase LEVERAGE or TRADE_CAPITAL_USD
- Logs: /tmp/.cache/.syslog
- Database: /tmp/.cache/.goldgun.db
