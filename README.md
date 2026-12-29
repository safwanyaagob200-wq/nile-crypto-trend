# nile-crypto-trend
[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/safwanyaagob200-wq/nile-crypto-trend/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/safwanyaagob200-wq/nile-crypto-trend/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Nile Crypto Trend paper trading only. EMA12/48 hourly trend long/short BTC/ETH/SOL perps, vol-scaled, 20% per-symbol cap, 60% gross cap, drawdown guard, staged 5% tranches.

MPPM(gamma=10) rationale: steady concentrated trend exposure.

Run: set CT_API_KEY, RACE_COMMIT8; DRY_RUN=1 first; python3 bot.py; python3 -m unittest.

Bind: set env and run python3 bind.py. Sandbox: python3 main.py.

Never commit keys.

Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards
