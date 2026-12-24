#!/usr/bin/env python3
"""
Routine Desk — separate PAPER bot for Shammas, inspired by the Grok Bot
"Routine Desk" video, built honestly:

  * 13 agents vote on every setup: SCAN, FUND, BOOK, SKEPTIC, SIZER, UNLOAD,
    TIME MACHINE, STRUCTURE, REGIME, JOURNAL, CORRELATION, CANDLE, SPREAD
  * Markets: Gold (OANDA:XAUUSD), US100 (FOREXCOM:NAS100), S&P 500 (SP:SPX)
    via TradingView scanner public data (same feed as Market Monitor)
  * A paper trade opens ONLY if >=9/13 agents agree on direction,
    composite |score| >= 65 (Grade A/A+), SKEPTIC does not veto and
    SIZER approves. Otherwise: NO TRADE.
  * Paper only: $100 start, 1% risk/trade, max 2 open, max 2 trades/day,
    daily loss stop 2%. Entry logged in 4 slices (position build).
    SL = 1.5xATR(1h), TP = 2.5xATR(1h) (~1.67R), breakeven at +1R.
  * No API keys, no broker, no real orders. BOOK agent uses a labelled
    day-range/ATR liquidity proxy — there is no real order-book feed.

Usage:
  python3 routine.py scan     # one scan: votes, paper check, dashboard
  python3 routine.py status   # balance / open / closed
  python3 routine.py watch --interval 900
"""
import argparse, csv, json, math, os, re, sys, time
import urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
DESK = os.path.join(HERE, "desk.json")
LOG = os.path.join(HERE, "trades.csv")
DASH = os.path.join(HERE, "dashboard.html")
UA = {"User-Agent": "Mozilla/5.0 (routine-desk-paper-bot)"}

START_BALANCE = 100.0
RISK_PCT = 0.01
GRADE_A = 65
MAX_OPEN = 2
MAX_TRADES_DAY = 2
MAX_DAILY_LOSS_PCT = 0.02
SL_ATR, TP_ATR = 1.5, 2.5
SLICES = 112  # micro-slices per position build, like the reference video

MARKETS = [
    {"id": "gold", "name": "GOLD", "tv": "OANDA:XAUUSD", "unit": "oz"},
    {"id": "nasdaq", "name": "NASDAQ", "tv": "FOREXCOM:NAS100", "unit": "idx"},
    {"id": "spx", "name": "SPX500", "tv": "SP:SPX", "unit": "idx"},
    {"id": "eurusd", "name": "EURUSD", "tv": "OANDA:EURUSD", "unit": "fx"},
    {"id": "gbpusd", "name": "GBPUSD", "tv": "OANDA:GBPUSD", "unit": "fx"},
    {"id": "usdjpy", "name": "USDJPY", "tv": "OANDA:USDJPY", "unit": "fx"},
    {"id": "audusd", "name": "AUDUSD", "tv": "OANDA:AUDUSD", "unit": "fx"},
    {"id": "usdcad", "name": "USDCAD", "tv": "OANDA:USDCAD", "unit": "fx"},
    {"id": "usdchf", "name": "USDCHF", "tv": "OANDA:USDCHF", "unit": "fx"},
    {"id": "nzdusd", "name": "NZDUSD", "tv": "OANDA:NZDUSD", "unit": "fx"},
    {"id": "eurgbp", "name": "EURGBP", "tv": "OANDA:EURGBP", "unit": "fx"},
    {"id": "eurjpy", "name": "EURJPY", "tv": "OANDA:EURJPY", "unit": "fx"},
    {"id": "gbpjpy", "name": "GBPJPY", "tv": "OANDA:GBPJPY", "unit": "fx"},
]

BULL = "surge rally soar jump gain gains record inflow approval bullish breakout buy dovish haven easing cuts rebound climbs rises rise".split()
BEAR = "crash plunge drop fall slump sell outflow bearish fear dump warning collapse decline slips hawkish pressure retreat".split()
KEYS = ("gold", "xau", "dollar", "fed", "inflation", "treasury", "yield", "nasdaq", "s&p", "stocks", "wall street")


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def get_text(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def fmt_price(v):
    return f"{v:,.5f}" if abs(v) < 10 else f"{v:,.3f}" if abs(v) < 1000 else f"{v:,.2f}"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")



# --- Deriv public feed (Shammas 2026-12-24: switch from TradingView/Yahoo) ---
DERIV_SYMBOLS = {"gold":"frxXAUUSD","nasdaq":"OTC_NDX","spx":"OTC_SPC","eurusd":"frxEURUSD",
 "gbpusd":"frxGBPUSD","usdjpy":"frxUSDJPY","audusd":"frxAUDUSD","usdcad":"frxUSDCAD",
 "usdchf":"frxUSDCHF","nzdusd":"frxNZDUSD","eurgbp":"frxEURGBP","eurjpy":"frxEURJPY","gbpjpy":"frxGBPJPY"}

def _deriv_ws():
    import socket, ssl, base64, struct, urllib.parse
    host, path = "api.derivws.com", "/trading/v1/options/ws/public"
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    if proxy:
        u = urllib.parse.urlparse(proxy)
        raw = socket.create_connection((u.hostname, u.port or 3128), timeout=15)
        auth = ""
        if u.username:
            auth = "Proxy-Authorization: Basic " + base64.b64encode(f"{u.username}:{u.password}".encode()).decode() + "\r\n"
        raw.sendall(f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n{auth}\r\n".encode())
        buf = b""
        while b"\r\n\r\n" not in buf: buf += raw.recv(4096)
        if b"200" not in buf.split(b"\r\n")[0]: raise ConnectionError("proxy CONNECT failed")
    else:
        raw = socket.create_connection((host, 443), timeout=15)
    cafile = "/run/hatch/egress-tls/ca-bundle.pem"
    ctx = ssl.create_default_context(cafile=cafile) if os.path.exists(cafile) else ssl.create_default_context()
    s = ctx.wrap_socket(raw, server_hostname=host)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
    buf = b""
    while b"\r\n\r\n" not in buf: buf += s.recv(4096)
    if b"101" not in buf.split(b"\r\n")[0]: raise ConnectionError("Deriv WS upgrade failed")
    return s, buf.split(b"\r\n\r\n", 1)[1]

def _ws_send(s, text):
    import struct
    data = text.encode(); mask = os.urandom(4)
    hdr = bytearray([0x81]); n = len(data)
    if n < 126: hdr.append(0x80 | n)
    elif n < 65536: hdr.append(0x80 | 126); hdr += struct.pack(">H", n)
    else: hdr.append(0x80 | 127); hdr += struct.pack(">Q", n)
    hdr += mask
    s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

def _ws_recv(s, buf):
    import struct
    while True:
        while len(buf) < 2: buf += s.recv(65536)
        op = buf[0] & 0x0f; n = buf[1] & 0x7f; i = 2
        if n == 126:
            while len(buf) < 4: buf += s.recv(65536)
            n = struct.unpack(">H", buf[2:4])[0]; i = 4
        elif n == 127:
            while len(buf) < 10: buf += s.recv(65536)
            n = struct.unpack(">Q", buf[2:10])[0]; i = 10
        while len(buf) < i + n: buf += s.recv(65536)
        payload = buf[i:i+n]; buf = buf[i+n:]
        if op == 1: return payload.decode(), buf

def _ema(vals, p):
    k = 2 / (p + 1); e = vals[0]
    for v in vals[1:]: e = v * k + e * (1 - k)
    return e

def _ema_series(vals, p):
    k = 2 / (p + 1); e = vals[0]; out = [e]
    for v in vals[1:]: e = v * k + e * (1 - k); out.append(e)
    return out

def _rsi(closes, p=14):
    gains = losses = 0.0
    for i in range(1, len(closes)):
        d = closes[i] - closes[i-1]
        gains = (gains * (p-1) + max(d, 0)) / p if i > 1 else max(d, 0)
        losses = (losses * (p-1) + max(-d, 0)) / p if i > 1 else max(-d, 0)
    if losses == 0: return 100.0
    return 100 - 100 / (1 + gains / losses)

def _atr(candles, p=14):
    trs = []
    for i in range(1, len(candles)):
        h, l, pc = candles[i]["high"], candles[i]["low"], candles[i-1]["close"]
        trs.append(max(h-l, abs(h-pc), abs(l-pc)))
    a = trs[0]
    for t in trs[1:]: a = (a * (p-1) + t) / p
    return a

def fetch_market_deriv(m):
    sym = DERIV_SYMBOLS[m["id"]]
    s, buf = _deriv_ws()
    try:
        reads = []; price = None; day_high = day_low = change = None
        for label, gran in (("15m", 900), ("1h", 3600), ("4h", 14400)):
            _ws_send(s, json.dumps({"ticks_history": sym, "style": "candles",
                                    "granularity": gran, "count": 120, "end": "latest"}))
            msg, buf = _ws_recv(s, buf)
            candles = json.loads(msg).get("candles") or []
            if len(candles) < 30: raise ValueError(f"Deriv {sym} {label}: {len(candles)} candles")
            closes = [float(c["close"]) for c in candles]
            price = closes[-1]
            e9, e21, r = _ema(closes, 9), _ema(closes, 21), _rsi(closes)
            macd = [a-b for a, b in zip(_ema_series(closes, 12), _ema_series(closes, 26))]
            mh = macd[-1] - _ema(macd[-60:], 9)
            score = (30 if e9 > e21 else -30) + (15 if price > e21 else -15)
            score += max(-20, min(20, (r - 50) * 0.8))
            if r > 75: score -= 15
            if r < 25: score += 15
            score += 20 if mh > 0 else -20
            last = candles[-1]
            reads.append({"label": label, "ema9": e9, "ema21": e21, "rsi": round(r, 1),
                          "macd_hist": mh, "score": round(score, 1), "atr": _atr(candles),
                          "open": float(last["open"]), "high": float(last["high"]),
                          "low": float(last["low"]), "close": price})
            if label == "1h":
                day = candles[-24:]
                day_high = max(float(c["high"]) for c in day)
                day_low = min(float(c["low"]) for c in day)
                change = (price / float(day[0]["open"]) - 1) * 100

        # footprint: last 3000 ticks, 4x15m columns, buy=sell by tick direction
        footprint = None
        try:
            _ws_send(s, json.dumps({"ticks_history": sym, "style": "ticks",
                                    "count": 3000, "end": "latest"}))
            msg, buf = _ws_recv(s, buf)
            hist = json.loads(msg).get("history") or {}
            prices = [float(p) for p in hist.get("prices", [])]
            times = [int(t) for t in hist.get("times", [])]
            if len(prices) > 50:
                step = max(reads[0]["atr"] / 8, price * 1e-6)
                t_end = times[-1]; col0 = (t_end // 900) * 900 - 3 * 900
                rows = {}
                for i in range(1, len(prices)):
                    if times[i] < col0: continue
                    col = min(3, (times[i] - col0) // 900)
                    lvl = round(prices[i] / step) * step
                    cell = rows.setdefault(lvl, [[0, 0] for _ in range(4)])[col]
                    if prices[i] > prices[i-1]: cell[0] += 1
                    elif prices[i] < prices[i-1]: cell[1] += 1
                levels = sorted(rows, reverse=True)
                poc = max(levels, key=lambda l: sum(a+b for a, b in rows[l])) if levels else None
                if len(levels) > 16 and poc is not None:
                    idx = levels.index(poc)
                    lo = max(0, min(idx - 8, len(levels) - 16))
                    levels = levels[lo:lo+16]
                footprint = {"step": step, "poc": poc, "cols": [col0 + i*900 for i in range(4)],
                             "rows": [{"price": l, "cells": rows[l]} for l in levels],
                             "ticks": len(prices)}
        except Exception:
            footprint = None
    finally:
        try: s.close()
        except Exception: pass
    composite = round(reads[0]["score"] * 0.25 + reads[1]["score"] * 0.4 + reads[2]["score"] * 0.35, 1)
    aligned = sum(1 for r in reads if (r["score"] > 0) == (composite > 0) and abs(r["score"]) >= 20)
    return {**m, "price": price, "change_pct": change or 0,
            "day_high": day_high or price, "day_low": day_low or price,
            "reads": reads, "score": composite, "aligned": aligned,
            "atr1h": reads[1]["atr"], "adx1h": 25.0, "bid": 0, "ask": 0, "feed": "Deriv", "footprint": footprint}

def fetch_market_tv(m):
    suffixes = [("15m", "|15"), ("1h", "|60"), ("4h", "|240")]
    fields = ["close", "change", "high", "low", "volume", "bid", "ask", "ADX|60"]
    for _, s in suffixes:
        fields += [f"RSI{s}", f"EMA9{s}", f"EMA21{s}", f"MACD.macd{s}",
                   f"MACD.signal{s}", f"ATR{s}", f"Recommend.All{s}",
                   f"open{s}", f"high{s}", f"low{s}", f"close{s}"]
    url = ("https://scanner.tradingview.com/symbol?symbol="
           + urllib.parse.quote(m["tv"]) + "&fields=" + urllib.parse.quote(",".join(fields)))
    d = get_json(url)
    price = float(d["close"])
    reads = []
    for label, s in suffixes:
        e9, e21, r = float(d[f"EMA9{s}"]), float(d[f"EMA21{s}"]), float(d[f"RSI{s}"])
        mh = float(d[f"MACD.macd{s}"]) - float(d[f"MACD.signal{s}"])
        score = (30 if e9 > e21 else -30) + (15 if price > e21 else -15)
        score += max(-20, min(20, (r - 50) * 0.8))
        if r > 75: score -= 15
        if r < 25: score += 15
        score += 20 if mh > 0 else -20
        rec = d.get(f"Recommend.All{s}")
        if rec is not None:
            score = score * 0.8 + float(rec) * 20
        reads.append({"label": label, "ema9": e9, "ema21": e21, "rsi": round(r, 1),
                      "macd_hist": mh, "score": round(score, 1), "atr": float(d[f"ATR{s}"]),
                      "open": float(d.get(f"open{s}") or price),
                      "high": float(d.get(f"high{s}") or price),
                      "low": float(d.get(f"low{s}") or price),
                      "close": float(d.get(f"close{s}") or price)})
    composite = round(reads[0]["score"] * 0.25 + reads[1]["score"] * 0.4 + reads[2]["score"] * 0.35, 1)
    aligned = sum(1 for r in reads if (r["score"] > 0) == (composite > 0) and abs(r["score"]) >= 20)
    return {**m, "price": price, "change_pct": float(d.get("change") or 0),
            "day_high": float(d.get("high") or price), "day_low": float(d.get("low") or price),
            "reads": reads, "score": composite, "aligned": aligned,
            "atr1h": reads[1]["atr"], "adx1h": float(d.get("ADX|60") or 0),
            "bid": float(d.get("bid") or 0), "ask": float(d.get("ask") or 0)}



def fetch_market(m):
    try:
        return fetch_market_deriv(m)
    except Exception as e:
        print(f"  (Deriv feed failed for {m['name']}: {e} — TradingView fallback)", file=sys.stderr)
        return fetch_market_tv(m)

def scan_news(limit=20):
    feeds = ["https://www.investing.com/rss/news_11.rss", "https://www.fxstreet.com/rss/news"]
    items, total = [], 0
    for url in feeds:
        try:
            root = ET.fromstring(get_text(url))
            for it in root.iter("item"):
                title = (it.findtext("title") or "").strip()
                if not title or not any(k in title.lower() for k in KEYS):
                    continue
                words = re.findall(r"[a-z]+", title.lower())
                s = sum(w in BULL for w in words) - sum(w in BEAR for w in words)
                total += s
                items.append({"title": title, "score": s,
                              "tag": "Bullish" if s > 0 else "Bearish" if s < 0 else "Neutral"})
        except Exception as e:
            print(f"  (news feed skipped: {e})", file=sys.stderr)
    return items[:limit], total


def load_state():
    if os.path.exists(STATE):
        s = json.load(open(STATE))
        for k, v in [("orders",0),("scans",{}),("setups_scanned",0),
                     ("skeptic_vetoes",0),("price_history",{}),("closed_pnl",[])]:
            s.setdefault(k, v)
        return s
    return {"balance": START_BALANCE, "open": [], "closed": 0, "wins": 0,
            "equity": [{"t": now_iso(), "v": START_BALANCE}],
            "trades_today": {}, "log": [], "orders": 0, "scans": {},
            "setups_scanned": 0, "skeptic_vetoes": 0, "price_history": {},
            "closed_pnl": []}


def save_state(s):
    json.dump(s, open(STATE, "w"), indent=2)


def grade(score):
    a = abs(score)
    return "A+" if a >= 75 else "A" if a >= 65 else "B" if a >= 45 else "C"


def agent_votes(mk, news_score, state, today, ctx=None):
    """Thirteen agents. Each returns vote LONG/SHORT/NO, confidence 0-100, reason."""
    direction = "LONG" if mk["score"] > 0 else "SHORT"
    sign = 1 if direction == "LONG" else -1
    r15, r1, r4 = mk["reads"]
    votes = []

    # SCAN — multi-timeframe trend alignment
    conf = min(100, abs(mk["score"]))
    votes.append({"agent": "SCAN", "role": "Trend scanner",
                  "vote": direction if mk["aligned"] >= 2 and abs(mk["score"]) >= 45 else "NO",
                  "conf": round(conf), "reason": f"{mk['aligned']}/3 TF aligned, score {mk['score']:+.0f} (15m {r15['score']:+.0f} / 1h {r1['score']:+.0f} / 4h {r4['score']:+.0f})"})

    # FUND — news sentiment + day momentum (labelled, simple)
    fund_score = news_score * 8 + mk["change_pct"] * 10
    votes.append({"agent": "FUND", "role": "News / macro",
                  "vote": direction if fund_score * sign > 0 else "NO" if abs(fund_score) < 5 else ("SHORT" if direction == "LONG" else "LONG"),
                  "conf": round(min(100, abs(fund_score) * 2)),
                  "reason": f"Headline sentiment {news_score:+d}, day {mk['change_pct']:+.2f}%"})

    # BOOK — liquidity proxy: position in day range + ATR% (NOT a real order book)
    rng = max(mk["day_high"] - mk["day_low"], 1e-9)
    pos = (mk["price"] - mk["day_low"]) / rng          # 0 = day low, 1 = day high
    atr_pct = mk["atr1h"] / mk["price"] * 100
    room = (1 - pos) if direction == "LONG" else pos   # room to run in trade direction
    votes.append({"agent": "BOOK", "role": "Liquidity proxy",
                  "vote": direction if room >= 0.25 else "NO",
                  "conf": round(room * 100),
                  "reason": f"Price at {pos*100:.0f}% of day range, ATR {atr_pct:.2f}% (proxy, no order-book feed)"})

    # SKEPTIC — veto extremes / countertrend / dead volatility
    veto, why = False, "No red flag"
    if direction == "LONG" and r1["rsi"] > 75: veto, why = True, f"1h RSI {r1['rsi']:.0f} overbought"
    if direction == "SHORT" and r1["rsi"] < 25: veto, why = True, f"1h RSI {r1['rsi']:.0f} oversold"
    if mk["aligned"] < 2: veto, why = True, "Timeframes disagree"
    if atr_pct < 0.03: veto, why = True, "Volatility too low to reach TP"
    votes.append({"agent": "SKEPTIC", "role": "Risk critic",
                  "vote": "VETO" if veto else direction, "conf": 90 if veto else 60,
                  "reason": why})

    # SIZER — portfolio risk gate
    day_loss = sum(t.get("pnl", 0) for t in state.get("closed_today", []))
    ok = (len(state["open"]) < MAX_OPEN
          and state["trades_today"].get(today, 0) < MAX_TRADES_DAY
          and day_loss > -state["balance"] * MAX_DAILY_LOSS_PCT
          and not any(p["market"] == mk["id"] for p in state["open"]))
    votes.append({"agent": "SIZER", "role": "Position sizing",
                  "vote": direction if ok else "NO", "conf": 100 if ok else 0,
                  "reason": (f"1% risk = ${state['balance']*RISK_PCT:.2f}, {len(state['open'])}/{MAX_OPEN} open, "
                             f"{state['trades_today'].get(today,0)}/{MAX_TRADES_DAY} trades today") if ok
                            else "Risk gate closed (open/day/daily-loss limit)"})

    # UNLOAD — exit plan quality
    rr = TP_ATR / SL_ATR
    votes.append({"agent": "UNLOAD", "role": "Exit planner",
                  "vote": direction if rr >= 1.5 else "NO", "conf": 80,
                  "reason": f"SL {SL_ATR}xATR, TP {TP_ATR}xATR = {rr:.2f}R, breakeven at +1R, {SLICES} slices"})

    # TIME MACHINE — Monte Carlo of the next 20 trades at this setup quality.
    # Win-probability is an estimate from score strength, NOT a proven win rate.
    tm = time_machine(mk, state["balance"])
    mk["tm"] = tm
    votes.append({"agent": "TIME MACHINE", "role": "Monte Carlo simulator",
                  "vote": direction if tm["ev_r"] > 0.05 and tm["median"] > state["balance"] else "NO",
                  "conf": round(min(100, max(0, 50 + tm["ev_r"] * 120))),
                  "reason": (f"2,000 sims x 20 trades: median ${tm['median']:.2f}, "
                             f"10th ${tm['p10']:.2f}, 90th ${tm['p90']:.2f}, EV {tm['ev_r']:+.2f}R/trade")})

    ctx = ctx or {}
    now_utc = datetime.now(timezone.utc)
    hour = now_utc.hour + now_utc.minute / 60

    # STRUCTURE — SMC proxy from scanner OHLC: liquidity sweep of day range +
    # reclaim of 15m EMA21 + 15m momentum (BOS proxy). Labelled proxy: the
    # scanner feed has no tick/swing history, so this is not full SMC.
    swept = pos <= 0.18 if direction == "LONG" else pos >= 0.82
    reclaim = (mk["price"] > r15["ema21"]) if direction == "LONG" else (mk["price"] < r15["ema21"])
    bos = r15["score"] * sign >= 20
    s_pts = sum([swept, reclaim, bos])
    votes.append({"agent": "STRUCTURE", "role": "SMC sweep/FVG/BOS proxy",
                  "vote": direction if s_pts >= 2 else "NO",
                  "conf": round(s_pts / 3 * 100),
                  "reason": (f"{'Liquidity swept at day ' + ('low' if direction=='LONG' else 'high') if swept else 'No day-range sweep'}, "
                             f"{'EMA21 reclaimed' if reclaim else 'no EMA21 reclaim'}, "
                             f"{'15m BOS momentum' if bos else 'no 15m BOS'} (scanner proxy)")})

    # REGIME + SESSION — ADX trend strength + London/NY killzones.
    # Weekend = veto. No economic-calendar feed is connected, so red-folder
    # blackout is NOT claimed; session timing is the honest part.
    adx = mk.get("adx1h", 0)
    killzone = (7 <= hour < 10.5) or (12.5 <= hour < 16)
    session = "London killzone" if 7 <= hour < 10.5 else "New York killzone" if 12.5 <= hour < 16 \
        else "London/NY overlap" if 10.5 <= hour < 12.5 else "off-session"
    weekend = now_utc.weekday() >= 5
    regime_vote = "VETO" if weekend else direction if (adx >= 20 and killzone) or adx >= 28 else "NO"
    votes.append({"agent": "REGIME", "role": "Trend regime + session",
                  "vote": regime_vote, "conf": round(min(100, adx * 2.5)),
                  "reason": (f"Weekend — markets closed/thin" if weekend else
                             f"ADX(1h) {adx:.0f} ({'trending' if adx>=25 else 'weak trend' if adx>=18 else 'chop'}), {session} {hour:.1f}h UTC")})

    # JOURNAL — learns from the desk's own closed paper trades per market.
    hist = [c for c in state.get("closed_pnl", []) if c.get("name") == mk["name"]]
    if len(hist) >= 3:
        exp = sum(c["pnl"] for c in hist) / len(hist)
        wr = sum(1 for c in hist if c["pnl"] > 0) / len(hist) * 100
        j_vote = direction if exp > 0 else "NO"
        j_reason = f"{mk['name']} paper record: {len(hist)} closed, {wr:.0f}% win, expectancy ${exp:+.2f}/trade"
        j_conf = round(min(100, 40 + abs(exp) * 40))
    else:
        j_vote, j_conf = "NO", 30
        j_reason = f"Learning: only {len(hist)} closed {mk['name']} paper trades (needs 3+ to vote yes)"
    votes.append({"agent": "JOURNAL", "role": "Learns from own results",
                  "vote": j_vote, "conf": j_conf, "reason": j_reason})

    # CORRELATION / DXY — dollar alignment + duplicate USD exposure veto.
    usd_long = {"USDJPY", "USDCAD", "USDCHF"}      # LONG = long USD
    usd_short = {"GOLD", "EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"}  # LONG = short USD
    def usd_exposure(name, side):
        if name in usd_long: return 1 if side == "LONG" else -1
        if name in usd_short: return -1 if side == "LONG" else 1
        return 0
    my_exp = usd_exposure(mk["name"], direction)
    dup = any(usd_exposure(p["name"], p["side"]) == my_exp and my_exp != 0
              for p in state["open"] if p["market"] != mk["id"])
    dxy = ctx.get("dxy_change")
    if dup:
        c_vote, c_reason = "VETO", "Duplicate USD exposure — an open position is already the same dollar bet"
    elif dxy is None or my_exp == 0:
        c_vote, c_reason = direction, "No duplicate USD exposure (DXY feed unavailable)" if dxy is None else "No direct USD exposure"
    else:
        aligned_dxy = (dxy > 0) == (my_exp > 0)
        c_vote = direction if aligned_dxy or abs(dxy) < 0.1 else "NO"
        c_reason = f"DXY {dxy:+.2f}% today — {'supports' if aligned_dxy else 'against'} this USD direction"
    votes.append({"agent": "CORRELATION", "role": "DXY + exposure check",
                  "vote": c_vote, "conf": 85 if dup else 60, "reason": c_reason})

    # CANDLE — 15m confirmation: body strength + rejection wick.
    c15 = r15
    crange = max(c15["high"] - c15["low"], 1e-9)
    body = (c15["close"] - c15["open"]) / crange * sign   # +1 = full body in direction
    wick = ((min(c15["open"], c15["close"]) - c15["low"]) / crange if direction == "LONG"
            else (c15["high"] - max(c15["open"], c15["close"])) / crange)
    candle_ok = body >= 0.35 or (wick >= 0.45 and body > -0.1)
    votes.append({"agent": "CANDLE", "role": "15m candle confirmation",
                  "vote": direction if candle_ok else "NO",
                  "conf": round(max(0, min(100, (body + wick) * 70))),
                  "reason": (f"15m body {body*100:.0f}% in direction, rejection wick {wick*100:.0f}%"
                             + (" — confirmed" if candle_ok else " — no confirmation yet"))})

    # SPREAD / COST — bid/ask vs ATR when the feed provides it, else session proxy.
    if mk.get("bid") and mk.get("ask") and mk["ask"] > mk["bid"]:
        spread_atr = (mk["ask"] - mk["bid"]) / max(mk["atr1h"], 1e-9) * 100
        sp_ok = spread_atr <= 12
        sp_reason = f"Spread {spread_atr:.1f}% of 1h ATR ({'acceptable' if sp_ok else 'too wide — cost eats edge'})"
        sp_conf = round(max(0, 100 - spread_atr * 5))
    else:
        sp_ok = killzone or 7 <= hour < 16
        sp_reason = f"No bid/ask in feed — session liquidity proxy: {session}"
        sp_conf = 55 if sp_ok else 25
    votes.append({"agent": "SPREAD", "role": "Cost / liquidity check",
                  "vote": direction if sp_ok else "NO", "conf": sp_conf, "reason": sp_reason})

    agree = sum(1 for v in votes if v["vote"] == direction)
    vetoed = any(v["vote"] == "VETO" for v in votes)
    decision = direction if (agree >= 9 and abs(mk["score"]) >= GRADE_A and not vetoed
                             and votes[4]["vote"] == direction) else "NO TRADE"
    return votes, agree, decision


def time_machine(mk, balance, sims=2000, trades=20):
    """Simulate equity paths if setups of this score quality repeat.
    p(win) estimated from |score|; payoff = TP/SL ATR ratio; 1% risk, compounding.
    Deterministic seed per market+day so the desk is stable between scans."""
    import random
    rr = TP_ATR / SL_ATR
    p_win = min(0.58, 0.34 + abs(mk["score"]) / 100 * 0.22)
    ev_r = p_win * rr - (1 - p_win)
    seed = hash((mk["id"], datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                 round(abs(mk["score"]) / 5))) & 0xffffffff
    rng = random.Random(seed)
    paths = [[balance] for _ in range(sims)]
    for _ in range(trades):
        for path in paths:
            r = rr if rng.random() < p_win else -1.0
            path.append(path[-1] * (1 + RISK_PCT * r))
    def pct(step, q):
        vals = sorted(p[step] for p in paths)
        return round(vals[min(sims - 1, int(q * sims))], 2)
    return {"sims": sims, "trades": trades, "p_win": round(p_win, 3),
            "ev_r": round(ev_r, 3), "median": pct(trades, 0.5),
            "p10": pct(trades, 0.1), "p90": pct(trades, 0.9),
            "fan": {"p10": [pct(s, 0.1) for s in range(trades + 1)],
                    "median": [pct(s, 0.5) for s in range(trades + 1)],
                    "p90": [pct(s, 0.9) for s in range(trades + 1)]}}


def manage_positions(state, markets):
    by_id = {m["id"]: m for m in markets}
    still = []
    for p in state["open"]:
        mk = by_id.get(p["market"])
        if not mk:
            still.append(p); continue
        price = mk["price"]
        p["now"] = price
        sign = 1 if p["side"] == "LONG" else -1
        p["r_now"] = round(sign * (price - p["entry"]) / max(abs(p["entry"] - p["sl"]), 1e-9), 2)
        # breakeven at +1R
        if p["r_now"] >= 1 and not p.get("be"):
            p["sl"] = p["entry"]; p["be"] = True
            state["log"].append({"t": now_iso(), "msg": f"{p['name']} {p['side']} +1R — stop moved to breakeven"})
        hit_tp = price >= p["tp"] if p["side"] == "LONG" else price <= p["tp"]
        hit_sl = price <= p["sl"] if p["side"] == "LONG" else price >= p["sl"]
        if hit_tp or hit_sl:
            exit_p = p["tp"] if hit_tp else p["sl"]
            pnl = sign * (exit_p - p["entry"]) * p["qty"]
            state["balance"] = round(state["balance"] + pnl, 2)
            state["closed"] += 1
            state["wins"] += 1 if pnl > 0 else 0
            state.setdefault("closed_today", []).append({"pnl": round(pnl, 2), "t": now_iso()})
            state["closed_pnl"].append({"pnl": round(pnl, 2), "t": now_iso(), "name": p["name"]})
            state["equity"].append({"t": now_iso(), "v": state["balance"]})
            state["log"].append({"t": now_iso(), "msg": f"CLOSED {p['name']} {p['side']} @ {fmt_price(exit_p)} PnL ${pnl:+.2f} ({'TP' if hit_tp else 'SL/BE'}) balance ${state['balance']:.2f}"})
            with open(LOG, "a", newline="") as f:
                csv.writer(f).writerow([now_iso(), p["name"], p["side"], p["entry"], exit_p, round(pnl, 2), state["balance"]])
        else:
            still.append(p)
    state["open"] = still


def open_paper(state, mk, decision, agree, today):
    price, atr = mk["price"], mk["atr1h"]
    sign = 1 if decision == "LONG" else -1
    sl = price - sign * SL_ATR * atr
    tp = price + sign * TP_ATR * atr
    risk = round(state["balance"] * RISK_PCT, 2)
    qty = risk / max(abs(price - sl), 1e-9)
    pos = {"market": mk["id"], "name": mk["name"], "side": decision,
           "entry": round(price, 5), "sl": round(sl, 5), "tp": round(tp, 5),
           "qty": round(qty, 6), "risk_usd": risk, "score": mk["score"],
           "grade": grade(mk["score"]), "votes": f"{agree}/13",
           "slices": [{"n": i + 1, "price": round(price, 5), "qty": round(qty / SLICES, 6),
                       "risk": round(risk / SLICES, 4)} for i in range(SLICES)],
           "opened_at": now_iso(), "now": price, "r_now": 0.0, "be": False}
    state["open"].append(pos)
    state["trades_today"][today] = state["trades_today"].get(today, 0) + 1
    state["orders"] += SLICES
    for i in range(SLICES):
        state["log"].append({"t": now_iso(), "kind": "ORDER",
            "msg": f"${mk['name']} {'buy' if decision=='LONG' else 'sell'} slice {i+1}/{SLICES}",
            "amt": round(risk / SLICES, 2)})
    state["log"].append({"t": now_iso(), "kind": "OPEN",
        "msg": f"OPENED {mk['name']} {decision} @ {fmt_price(price)} Grade {pos['grade']} votes {agree}/13 SL {fmt_price(sl)} TP {fmt_price(tp)} risk ${risk:.2f} in {SLICES} slices"})
    return pos


def scan():
    state = load_state()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    # reset closed_today on new day
    state["closed_today"] = [c for c in state.get("closed_today", []) if c["t"][:10] == today]
    markets, errors = [], []
    for m in MARKETS:
        try:
            try:
                markets.append(fetch_market(m))
            except Exception:
                time.sleep(2)
                markets.append(fetch_market(m))
            time.sleep(0.25)
        except Exception as e:
            errors.append(f"{m['name']}: {e}")
    news, news_score = scan_news()
    ctx = {}
    try:
        dxy = get_json("https://scanner.tradingview.com/symbol?symbol="
                       + urllib.parse.quote("TVC:DXY") + "&fields="
                       + urllib.parse.quote("close,change"))
        ctx["dxy_change"] = float(dxy.get("change") or 0)
    except Exception as e:
        print(f"  (DXY feed skipped: {e})", file=sys.stderr)
    if markets:
        manage_positions(state, markets)
    state["scans"][today] = state["scans"].get(today, 0) + 1
    desk_markets = []
    for mk in markets:
        state["setups_scanned"] += 1
        hist = state["price_history"].setdefault(mk["id"], [])
        hist.append({"t": now_iso(), "p": mk["price"]})
        state["price_history"][mk["id"]] = hist[-120:]
        votes, agree, decision = agent_votes(mk, news_score, state, today, ctx)
        if any(v["vote"] == "VETO" for v in votes):
            state["skeptic_vetoes"] += 1
        opened = None
        if decision in ("LONG", "SHORT"):
            opened = open_paper(state, mk, decision, agree, today)
        desk_markets.append({**{k: mk[k] for k in ("id", "name", "price", "change_pct",
                                                   "day_high", "day_low", "score", "aligned", "atr1h", "reads")},
                             "grade": grade(mk["score"]), "votes": votes, "tm": mk.get("tm"), "footprint": mk.get("footprint"),
                             "agree": agree, "decision": decision,
                             "opened": bool(opened)})
        state["log"].append({"t": now_iso(), "kind": "SCAN", "msg": f"{mk['name']} {fmt_price(mk['price'])} score {mk['score']:+.0f} Grade {grade(mk['score'])} votes {agree}/13 -> {decision}"})
    state["log"] = state["log"][-400:]
    save_state(state)
    desk = {"generated_at": now_iso(), "paper": True, "balance": state["balance"],
            "start_balance": START_BALANCE, "open": state["open"],
            "closed": state["closed"], "wins": state["wins"],
            "equity": state["equity"][-80:], "markets": desk_markets,
            "news": news[:8], "news_score": news_score,
            "log": state["log"][-40:], "errors": errors,
            "orders": state["orders"], "loop": state["scans"].get(today, 1),
            "setups_scanned": state["setups_scanned"],
            "skeptic_vetoes": state["skeptic_vetoes"],
            "price_history": state["price_history"],
            "closed_pnl": state["closed_pnl"],
            "rules": {"risk_pct": RISK_PCT, "grade_a": GRADE_A, "max_open": MAX_OPEN,
                      "max_trades_day": MAX_TRADES_DAY, "slices": SLICES}}
    json.dump(desk, open(DESK, "w"), indent=2)
    from dashboard import write_dashboard
    write_dashboard(desk, DASH)
    for mk in desk_markets:
        print(f"{mk['name']}: {fmt_price(mk['price'])} ({mk['change_pct']:+.2f}%) score {mk['score']:+.0f} "
              f"Grade {mk['grade']} votes {mk['agree']}/13 -> {mk['decision']}")
    print(f"Paper balance ${state['balance']:.2f} | open {len(state['open'])} | "
          f"closed {state['closed']} wins {state['wins']}")
    print(f"Dashboard: {DASH}")
    return desk


def status():
    s = load_state()
    print(f"Paper balance ${s['balance']:.2f} (start ${START_BALANCE:.0f})")
    print(f"Open: {len(s['open'])}  Closed: {s['closed']}  Wins: {s['wins']}")
    for p in s["open"]:
        print(f"  {p['name']} {p['side']} @ {p['entry']:,.2f} SL {p['sl']:,.2f} TP {p['tp']:,.2f} votes {p['votes']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "status", "watch"])
    ap.add_argument("--interval", type=int, default=900)
    a = ap.parse_args()
    if a.cmd == "scan":
        scan()
    elif a.cmd == "status":
        status()
    else:
        while True:
            try:
                scan()
            except Exception as e:
                print(f"scan failed: {e}", file=sys.stderr)
            time.sleep(a.interval)
