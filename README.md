# Routine Desk — separate paper bot

Built 2026-12-21 for Shammas, inspired by the Grok Bot "Routine Desk" video.
Separate from Market Monitor. **Paper only — no broker, no API keys, no real orders.**

## How it decides
13 agents vote on Gold, Nasdaq (US100), S&P 500 and 10 forex pairs (EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD, EURGBP, EURJPY, GBPJPY) every scan:
SCAN (trend), FUND (news/macro), BOOK (liquidity proxy — day range/ATR, not a
real order book), SKEPTIC (veto on RSI extremes / TF disagreement),
SIZER (1% risk gate), UNLOAD (exit plan), TIME MACHINE (2,000 Monte Carlo
simulations of the next 20 trades; win probability estimated from score
strength, not a proven win rate), STRUCTURE (SMC sweep/reclaim/BOS proxy from
scanner OHLC), REGIME (ADX trend + London/NY killzones, weekend veto),
JOURNAL (expectancy from the desk's own closed paper trades per market),
CORRELATION (DXY alignment + duplicate USD exposure veto), CANDLE (15m body/
rejection-wick confirmation), SPREAD (bid/ask vs ATR cost check).

A paper trade opens only if: composite |score| ≥ 65 (Grade A/A+), ≥9/13 agents
agree on direction, no agent vetoes, SIZER approves.
$100 start, 1% risk/trade, max 2 open, max 2 trades/day, 2% daily-loss stop.
Entry logged in 112 micro-slices (position build). SL 1.5×ATR(1h), TP 2.5×ATR(1h), breakeven at +1R.

## Run
```
python3 routine.py scan      # votes + paper check + dashboard.html
python3 routine.py status
python3 routine.py watch --interval 900   # every 15 min
```

Files: `state.json` (paper account), `desk.json` (latest scan),
`trades.csv` (closed trades), `dashboard.html` (open in browser).
Data: TradingView scanner public feed + RSS headlines.

Dashboard layout matched to the reference video on 2026-12-21 at Shammas's request ("exactly like i uploaded"): light mint desk, Radar/Agent Room/chart top row, Position Build + Equity left, Vortex centre with green strands, Heatmap + Night Tape right, Wallet + Routine Log full width. Branding is Routine Bot (not Grok) and all numbers are honest paper state.

Hosted: https://shammashamza.github.io/routine-desk-bot/ (repo shammashamza/routine-desk-bot, GitHub Actions scan every 15 minutes).
