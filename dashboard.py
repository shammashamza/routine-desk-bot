"""Routine Desk dashboard — hosted desk matching Shammas's Muse Space UI.

Static HTML/JS generated for GitHub Pages: light mint desk, Vortex top-left,
dark Radar centre (row-span 2), Chart right, Position Build + Equity left,
Agent Room centre-bottom, Heatmap + Night Tape right, then Time Machine,
Data Flow, Wallet, Headlines + Routine Log. Clicking a market anywhere
(radar blip, heatmap tile, tape row, wallet card, alert row) selects it and
re-renders the focus panels from embedded JSON. Paper only, honest numbers.
"""
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo

AGENT_COLORS = {"SCAN": "#2456e6", "FUND": "#7b3fe4", "BOOK": "#0a9d7a",
                "SKEPTIC": "#e63b4e", "SIZER": "#e67e22", "UNLOAD": "#16a34a",
                "TIME MACHINE": "#0891b2", "STRUCTURE": "#b45309",
                "REGIME": "#0f766e", "JOURNAL": "#9333ea",
                "CORRELATION": "#0369a1", "CANDLE": "#db2777", "SPREAD": "#65a30d"}


def esc(x):
    return html.escape(str(x), quote=True)


def money(v, dec=2):
    try:
        return f"${float(v):,.{dec}f}"
    except (TypeError, ValueError):
        return "$—"


def pf(v):
    """Price format: forex 5dp, JPY crosses 3dp, gold/indices 2dp."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    return f"{v:,.5f}" if abs(v) < 10 else f"{v:,.3f}" if abs(v) < 1000 else f"{v:,.2f}"


def qatar_hm(iso):
    try:
        return datetime.fromisoformat(iso).astimezone(ZoneInfo("Asia/Qatar")).strftime("%H:%M")
    except Exception:
        return "—"


def write_dashboard(desk, path):
    mk = desk.get("markets") or []
    bal = desk.get("balance", 0)
    start = desk.get("start_balance", 100) or 100
    wins, closed = desk.get("wins", 0), desk.get("closed", 0)
    losses = closed - wins
    rules = desk.get("rules") or {}
    max_open = rules.get("max_open", 2)
    slices_total = rules.get("slices", 112)
    open_pos = desk.get("open") or []
    best = max(mk, key=lambda m: abs(m.get("score", 0))) if mk else None
    generated = desk.get("generated_at", "")

    # ---- compact data for JS market selection ----
    hist_all = desk.get("price_history") or {}
    markets_js = []
    for m in mk:
        hist = [h.get("p") for h in hist_all.get(m.get("id"), []) if isinstance(h, dict)]
        markets_js.append({
            "id": m.get("id"), "name": m.get("name"), "price": m.get("price"),
            "change_pct": m.get("change_pct", 0), "score": m.get("score", 0),
            "grade": m.get("grade", "C"), "agree": m.get("agree", 0),
            "decision": m.get("decision", "NO TRADE"),
            "day_low": m.get("day_low"), "day_high": m.get("day_high"),
            "reads": m.get("reads") or [], "votes": m.get("votes") or [],
            "tm": m.get("tm"), "history": hist,
        })
    open_js = []
    for p in open_pos:
        open_js.append({
            "market": p.get("market"), "name": p.get("name"), "side": p.get("side"),
            "entry": p.get("entry"), "sl": p.get("sl"), "tp": p.get("tp"),
            "now": p.get("now", p.get("entry")), "r_now": p.get("r_now", 0),
            "risk_usd": p.get("risk_usd", 0), "slices": len(p.get("slices") or []),
            "opened_at": p.get("opened_at", ""), "be": bool(p.get("be")),
            "grade": p.get("grade"), "score": p.get("score"),
        })
    a_setups = []
    for m in mk:
        if abs(m.get("score", 0)) >= 65:
            pos = next((p for p in open_js if p["market"] == m.get("id")), None)
            a_setups.append({
                "id": m.get("id"), "name": m.get("name"),
                "dir": "LONG" if m.get("score", 0) > 0 else "SHORT",
                "price": pf(m.get("price")), "score": round(m.get("score", 0)),
                "grade": m.get("grade"), "agree": m.get("agree", 0),
                "decision": m.get("decision", "NO TRADE"),
                "change": round(m.get("change_pct", 0), 2),
                "entry": pf(pos["entry"]) if pos else None,
                "sl": pf(pos["sl"]) if pos else None,
                "tp": pf(pos["tp"]) if pos else None,
                "key": f"{m.get('id')}-{'L' if m.get('score', 0) > 0 else 'S'}-{m.get('grade')}-{str(generated)[:10]}",
            })
    data = {
        "markets": markets_js, "open": open_js, "alerts": a_setups,
        "balance": bal, "start": start, "slices": slices_total,
        "maxOpen": max_open, "generated": generated,
        "vetoes": desk.get("skeptic_vetoes", 0),
        "scanned": desk.get("setups_scanned", 0),
        "defaultId": best.get("id") if best else None,
        "agentColors": AGENT_COLORS,
    }
    data_json = json.dumps(data).replace("</", "<\\/")

    # ---- server-rendered fragments (first paint / no-JS) ----
    eq = [e.get("v") for e in (desk.get("equity") or []) if isinstance(e, dict)] or [start]
    if len(eq) < 2:
        eq = eq + eq
    lo, hi = min(eq), max(eq)
    rng = max(hi - lo, 0.01)
    pts = " ".join(f"{i/(len(eq)-1)*260:.0f},{80-(v-lo)/rng*70:.0f}" for i, v in enumerate(eq))
    eq_spark = (f'<svg viewBox="0 0 260 86" class="spark" aria-hidden="true">'
                f'<polyline points="{pts}" fill="none" stroke="#0a9d5c" stroke-width="2.5"/></svg>')

    heat = ""
    for m in mk:
        s = m.get("score", 0)
        a = min(abs(s) / 100, 1) * 0.75 + 0.10
        bg = f"rgba(10,157,92,{a:.2f})" if s >= 0 else f"rgba(230,59,78,{a:.2f})"
        fg = "#fff" if a > 0.45 else "#12211b"
        heat += (f'<button type="button" class="tile" data-select="{esc(m.get("id"))}" '
                 f'style="background:{bg};color:{fg}" title="Inspect {esc(m.get("name"))}">'
                 f'<b>{esc(m.get("name"))}</b><span class="num">{s:+.0f}</span>'
                 f'<small>{esc(m.get("grade", ""))}</small></button>')

    tape = ""
    for m in sorted(mk, key=lambda x: -abs(x.get("change_pct", 0))):
        chg = m.get("change_pct", 0)
        tape += (f'<button type="button" class="tape-row" data-select="{esc(m.get("id"))}">'
                 f'<b>{esc(m.get("name"))}</b>'
                 f'<span class="num {"up" if chg >= 0 else "down"}">{chg:+.2f}%</span>'
                 f'<span class="num dim">{pf(m.get("price"))}</span></button>')

    news_items = ""
    for n in (desk.get("news") or [])[:10]:
        tag = str(n.get("tag", "Neutral"))
        cls = "bear" if tag.lower().startswith("bear") else "bull" if tag.lower().startswith("bull") else "neut"
        news_items += (f'<div class="news-row"><span class="tag {cls}">{esc(tag)}</span>'
                       f'<span>{esc(n.get("title", ""))}</span></div>')
    if not news_items:
        news_items = '<div class="dim">No headlines in the latest scan.</div>'

    log_rows = ""
    for l in reversed((desk.get("log") or [])[-30:]):
        amt = f" ${float(l['amt']):,.2f}" if isinstance(l.get("amt"), (int, float)) else ""
        log_rows += (f'<div class="log-row"><span class="tz-time num" data-t="{esc(l.get("t", ""))}">'
                     f'{qatar_hm(l.get("t", ""))}</span><b>{esc(l.get("kind", "SCAN"))}</b>'
                     f'<span class="grow">{esc(l.get("msg", ""))}{esc(amt)}</span></div>')
    if not log_rows:
        log_rows = '<div class="dim">No log entries yet.</div>'

    wallet_cards = ""
    for p in open_js:
        wallet_cards += (f'<button type="button" class="pos-card" data-select="{esc(p["market"])}">'
                         f'<b>{esc(p["name"])}</b> <span class="side {str(p["side"]).lower()}">{esc(p["side"])}</span>'
                         f'<span class="num">{p["r_now"]:+.2f}R</span>'
                         f'<small class="num">ENTRY {pf(p["entry"])} · NOW {pf(p["now"])} · '
                         f'STOP {pf(p["sl"])} · TARGET {pf(p["tp"])}</small></button>')
    if not wallet_cards:
        wallet_cards = '<div class="dim">No open paper positions — desk is waiting for Grade A/A+.</div>'

    mult = bal / start if start else 1
    news_score = desk.get("news_score", 0)
    risk_pct = rules.get("risk_pct", 0.01)
    risk_txt = f"{risk_pct * 100:g}%" if isinstance(risk_pct, (int, float)) else "1%"

    doc = TEMPLATE
    for key, val in {
        "__DATA__": data_json,
        "__BALANCE__": money(bal),
        "__LOOP__": esc(desk.get("loop", 1)),
        "__ORDERS__": f"{desk.get('orders', 0):,}",
        "__RECORD__": f"{wins}W {losses}L",
        "__OPEN_N__": f"{len(open_pos)}/{max_open}",
        "__ALERT_N__": str(len(a_setups)),
        "__SCAN_HM__": qatar_hm(generated),
        "__GENERATED__": esc(generated),
        "__EQ_SPARK__": eq_spark,
        "__MULT__": f"{mult:.2f}x",
        "__START__": money(start),
        "__HEAT__": heat,
        "__TAPE__": tape,
        "__NEWS__": news_items,
        "__NEWS_SCORE__": f"{news_score:+g}" if isinstance(news_score, (int, float)) else esc(news_score),
        "__LOG__": log_rows,
        "__WALLET__": wallet_cards,
        "__RISK__": risk_txt,
        "__CLOSED__": f"{closed} closed · {wins} wins",
    }.items():
        doc = doc.replace(key, val)
    open(path, "w").write(doc)
    return path



TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Routine Desk — Paper Bot</title>
<link rel="icon" href="data:image/webp;base64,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">
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#0b1f16">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Routine Desk">
<link rel="apple-touch-icon" href="data:image/webp;base64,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">
<meta name="theme-color" content="#0b1f16">
<style>
*{box-sizing:border-box}
html,body{overflow-x:hidden}
body{margin:0;background:#eef6f1;color:#12211b;
font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif;padding:10px}
.num{font-variant-numeric:tabular-nums;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.wrap{max-width:1440px;margin:0 auto}
header{display:flex;gap:14px;align-items:center;background:#fff;border:1px solid #cfe3d8;
border-radius:14px;padding:10px 16px;flex-wrap:wrap}
.logo{display:flex;gap:10px;align-items:center}
.rmark{width:42px;height:42px;border-radius:11px;flex:none;object-fit:cover;
display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:900}
.logo b{font-size:19px;display:block;line-height:1.05}
.logo span{color:#5c7a6e;font-weight:700;font-size:10px;letter-spacing:1.6px}
.hstats{display:flex;gap:20px;flex-wrap:wrap;align-items:center}
.hstats small{display:block;color:#7a948a;font-size:9px;letter-spacing:1.5px;font-weight:800}
.hstats b{font-size:15px}
.head-r{margin-left:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
#clock{background:#101613;color:#fff;border-radius:8px;padding:6px 10px;font-weight:800;font-size:13px}
#tz{border:1px solid #cfe3d8;border-radius:8px;padding:6px;font-size:12px;font-weight:700;background:#fff;color:#12211b;width:100%}
.settings-wrap{position:relative}
#settings-btn{border:1px solid #cfe3d8;border-radius:8px;padding:6px 10px;font-size:14px;background:#fff;cursor:pointer}
#settings-pop{position:absolute;right:0;top:calc(100% + 8px);z-index:60;background:#fff;border:1px solid #cfe3d8;border-radius:12px;padding:12px;width:200px;box-shadow:0 12px 32px rgba(10,40,28,.18);display:none}
#settings-pop.open{display:block}
#settings-pop label{display:block;font-size:11px;font-weight:800;letter-spacing:.6px;color:#5b7267;margin-bottom:6px}
#bell{position:relative;border:1px solid #cfe3d8;border-radius:8px;padding:6px 10px;font-size:14px;background:#fff;cursor:pointer}
#bell-badge{position:absolute;top:-7px;right:-7px;background:#e63b4e;color:#fff;font-size:10px;font-weight:900;
min-width:18px;height:18px;border-radius:9px;display:flex;align-items:center;justify-content:center;padding:0 4px}
#refresh{border:1px solid #cfe3d8;border-radius:8px;padding:6px 12px;font-size:12px;font-weight:800;
background:#e6f2ec;color:#0a7d4c;cursor:pointer}
.status{font-size:12px;color:#5c7a6e;padding:8px 4px 0}
.grid{display:grid;grid-template-columns:300px minmax(0,1fr) 330px;gap:10px;margin-top:10px;
grid-template-areas:"vortex radar chart" "build radar heat" "equity agents tape";align-items:stretch}
.panel{background:#fff;border:1px solid #cfe3d8;border-radius:14px;padding:11px 13px;min-width:0;height:100%}
.panel h3{margin:0 0 8px;font-size:10px;letter-spacing:1.8px;color:#7a948a;font-weight:800;
display:flex;justify-content:space-between;gap:8px}
.live{color:#0a9d5c}.live:before{content:'● ';font-size:8px}
.a-vortex{grid-area:vortex}.a-radar{grid-area:radar}.a-chart{grid-area:chart}
.a-build{grid-area:build}.a-heat{grid-area:heat}.a-equity{grid-area:equity}
.a-agents{grid-area:agents}.a-tape{grid-area:tape}
.dark{background:#0b1f16;border-color:#0b1f16;color:#dff5e9}
.dark h3{color:#8fc7ab}
canvas{width:100%;height:auto;display:block}
#radar{cursor:pointer}
.caption{text-align:center;font-size:12px;font-weight:700;color:#bfe8d2;padding:8px 2px 2px;line-height:1.5}
.vortex-wrap{position:relative}
#vortex-overlay{position:absolute;left:0;right:0;bottom:6px;text-align:center;font-size:11px;
font-weight:800;color:#dff5e9;text-shadow:0 1px 6px #000;letter-spacing:.4px;padding:0 6px}
button{font-family:inherit}
button:focus-visible,[tabindex]:focus-visible{outline:2px solid #0a9d5c;outline-offset:2px}
/* agent room */
.agent-head{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
.agent-head .focus{font-size:18px;font-weight:900}
.agent-head .price{font-size:13px;color:#5c7a6e}
.decision{margin-left:auto;font-size:11px;font-weight:900;padding:4px 10px;border-radius:7px;background:#fdeeda;color:#b96a00}
.decision.trade{background:#0a9d5c;color:#fff}
.agent{display:flex;gap:9px;padding:6px 0;border-bottom:1px solid #eef4f0;align-items:flex-start}
.avatar{width:24px;height:24px;border-radius:50%;color:#fff;font-weight:800;font-size:11px;
display:flex;align-items:center;justify-content:center;flex:none;margin-top:1px}
.agent-main{flex:1;min-width:0}
.agent-name{font-weight:800;font-size:12.5px}
.agent-name small{color:#7a948a;font-weight:600;font-size:10.5px;margin-left:6px}
.reason{font-size:11.5px;color:#33514a;line-height:1.45;overflow-wrap:anywhere}
.conf{height:5px;background:#e8f0eb;border-radius:4px;overflow:hidden;margin-top:4px;max-width:220px}
.conf i{display:block;height:100%;border-radius:4px}
.vote{font-size:10px;font-weight:900;padding:3px 0;width:46px;text-align:center;border-radius:6px;flex:none}
.vote.long{background:#dff5e9;color:#0a7d4c}
.vote.short{background:#fde3e7;color:#c62f45}
.vote.no{background:#eef1ef;color:#7a948a}
.vote.veto{background:#e63b4e;color:#fff}
.agent-foot{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}
.agent-foot div{background:#f4faf6;border:1px solid #dcebe2;border-radius:9px;padding:8px;text-align:center;
font-size:10px;letter-spacing:.8px;color:#5c7a6e;font-weight:800}
.agent-foot b{display:block;font-size:15px;color:#12211b;letter-spacing:0}
/* chart */
.chart-price{font-size:20px;font-weight:900}
.up{color:#0a7d4c}.down{color:#c62f45}.dim{color:#7a948a}
.tf{width:100%;border-collapse:collapse;font-size:11.5px;margin-top:6px}
.tf th{text-align:right;color:#7a948a;font-size:9.5px;letter-spacing:1px;padding:3px 4px}
.tf th:first-child,.tf td:first-child{text-align:left}
.tf td{text-align:right;padding:3.5px 4px;border-top:1px solid #eef4f0}
/* position build */
.build-btns{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}
.build-btns button{border:1px solid #cfe3d8;background:#f4faf6;border-radius:8px;padding:6px 10px;
font-size:11px;font-weight:900;cursor:pointer;color:#33514a}
.build-btns button.sel{background:#0a9d5c;color:#fff;border-color:#0a9d5c}
.build-meta{font-size:12px;color:#33514a;line-height:1.7}
.slice-grid{display:grid;grid-template-columns:repeat(14,1fr);gap:3px;margin:9px 0}
.slice-grid i{aspect-ratio:1;border-radius:2.5px;background:#e2efe7}
.slice-grid i.on{background:#0a9d5c}
.slice-grid i.on.short{background:#e63b4e}
/* heatmap + tape */
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.tile{border:2px solid transparent;border-radius:9px;padding:7px 4px;cursor:pointer;text-align:center;line-height:1.25}
.tile b{display:block;font-size:10.5px}
.tile span{font-size:13px;font-weight:800}
.tile small{display:block;font-size:9px;font-weight:900;opacity:.85}
.tile.sel{border-color:#101613}
.tape-row{display:flex;gap:10px;width:100%;align-items:center;background:none;border:0;
border-bottom:1px solid #eef4f0;padding:5.5px 6px;cursor:pointer;font-size:12px;text-align:left;border-radius:6px}
.tape-row b{flex:1}
.tape-row.sel{background:#dff5e9}
.eq-big{font-size:24px;font-weight:900;color:#0a7d4c}
.spark{width:100%;height:86px}
/* full-width sections */
.section{margin-top:10px}
.tm-grid{display:grid;grid-template-columns:250px minmax(0,1fr);gap:16px;align-items:center}
.tm-cards{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.tm-cards div{background:#f4faf6;border:1px solid #dcebe2;border-radius:9px;padding:9px}
.tm-cards small{display:block;color:#7a948a;font-size:9px;letter-spacing:1.2px;font-weight:800}
.tm-cards b{font-size:16px}
.disclaimer{font-size:11px;color:#7a948a;margin-top:8px;line-height:1.55}
/* data flow */
.flow{display:grid;grid-template-columns:repeat(5,1fr);gap:22px;position:relative}
.stage{background:#f4faf6;border:1.5px solid #cfe3d8;border-radius:11px;padding:10px;position:relative;min-width:0}
.stage .n{width:20px;height:20px;border-radius:50%;background:#0a9d5c;color:#fff;font-size:11px;font-weight:900;
display:flex;align-items:center;justify-content:center;margin-bottom:6px}
.stage b{font-size:12px;display:block}
.stage span{font-size:11px;color:#5c7a6e;line-height:1.5;display:block;overflow-wrap:anywhere}
.stage.amber{border-color:#e67e22;background:#fdf3e3}
.stage.amber .n{background:#e67e22}
.stage:not(:last-child):after{content:'→';position:absolute;right:-19px;top:42%;color:#0a9d5c;font-weight:900}
.flow-dots{display:flex;gap:6px;margin-top:10px;align-items:center}
.flow-dots i{width:7px;height:7px;border-radius:50%;background:#0a9d5c;opacity:.25;animation:pulse 1.6s infinite}
.flow-dots i:nth-child(2){animation-delay:.2s}.flow-dots i:nth-child(3){animation-delay:.4s}
.flow-dots i:nth-child(4){animation-delay:.6s}.flow-dots i:nth-child(5){animation-delay:.8s}
@keyframes pulse{0%,100%{opacity:.25}50%{opacity:1}}
@media(prefers-reduced-motion:reduce){.flow-dots i{animation:none;opacity:.7}}
/* wallet */
.wallet-head{font-size:12.5px;color:#33514a;margin-bottom:10px;line-height:1.7}
.pos-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.pos-card{text-align:left;background:#f4faf6;border:1.5px solid #dcebe2;border-radius:11px;padding:11px;cursor:pointer;width:100%}
.pos-card.sel{border-color:#0a9d5c}
.pos-card .top{display:flex;gap:8px;align-items:center}
.pos-card .top b{font-size:15px}
.side{font-size:10px;font-weight:900;padding:2.5px 8px;border-radius:6px}
.side.long{background:#dff5e9;color:#0a7d4c}.side.short{background:#fde3e7;color:#c62f45}
.pos-card .r{margin-left:auto;font-size:16px;font-weight:900}
.progress{display:block;height:8px;background:#e2efe7;border-radius:5px;margin:10px 0 4px;position:relative;overflow:hidden}
.progress i{display:block;height:100%;background:#0a9d5c;border-radius:5px}
.progress i.neg{background:#e63b4e}
.progress-labels{display:flex;justify-content:space-between;font-size:9.5px;color:#7a948a;font-weight:800;letter-spacing:.6px}
.pos-nums{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:9px}
.pos-nums small{display:block;color:#7a948a;font-size:9px;letter-spacing:1px;font-weight:800}
.pos-nums b{font-size:12.5px}
.pos-meta{display:block;font-size:11px;color:#5c7a6e;margin-top:8px;line-height:1.6}
/* headlines + log */
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
.news-row{display:flex;gap:9px;padding:6px 0;border-bottom:1px solid #eef4f0;font-size:12.5px;line-height:1.45;align-items:flex-start}
.tag{font-size:9.5px;font-weight:900;padding:2.5px 7px;border-radius:6px;flex:none;margin-top:1px}
.tag.bear{background:#fde3e7;color:#c62f45}.tag.bull{background:#dff5e9;color:#0a7d4c}
.tag.neut{background:#eef1ef;color:#7a948a}
.log-row{display:flex;gap:12px;font-size:12px;padding:4.5px 0;border-bottom:1px solid #f0f5f2;color:#33514a}
.log-row b{width:52px;flex:none;color:#12211b;font-size:11px}
.log-row .grow{flex:1;min-width:0;overflow-wrap:anywhere}
footer{font-size:11px;color:#5c7a6e;padding:12px 4px;line-height:1.65}
/* economic news (same section as Market Monitor) */
.news-panel{height:auto}
.news-panel h3{font-size:15px;letter-spacing:0;color:#12211b;text-transform:none;align-items:center}
.news-panel h3 .live{font-size:10px;letter-spacing:1.8px}
.news-head,.news-row2{display:grid;grid-template-columns:62px 64px minmax(0,1fr) auto;
grid-template-areas:"time cur event vals";gap:8px;align-items:center;padding:8px 4px;
border-bottom:1px solid #eef4f0}
.news-head{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#7a948a;font-weight:800}
.news-row2{padding:10px 4px;font-size:13px}
.news-time{grid-area:time}.news-cur{grid-area:cur;white-space:nowrap}
.news-event{grid-area:event;min-width:0;overflow-wrap:anywhere}
.news-vals{grid-area:vals;text-align:right;white-space:nowrap}
.news-cd{color:#7a948a;font-size:11px}
.news-cd.hot{color:#e5484d;font-weight:800}
.news-note{font-size:11.5px;color:#7a948a;line-height:1.6;margin:9px 0 0}
.news-empty{color:#7a948a;font-size:13px;padding:8px 4px;margin:0}
@media(max-width:640px){
 .news-head,.news-row2{grid-template-columns:52px 52px minmax(0,1fr);
 grid-template-areas:"time cur event" ". . vals";gap:6px}
 .news-head .news-vals{display:none}
 .news-vals{text-align:left;white-space:normal}
}
/* alert popup */
#alert-bg,#news-bg{position:fixed;inset:0;background:rgba(8,30,22,.55);display:none;align-items:center;justify-content:center;z-index:99;padding:16px}
#alert-card,#news-card{background:#fff;border-radius:18px;max-width:430px;width:100%;padding:22px;
box-shadow:0 24px 60px rgba(0,0,0,.35);border-top:8px solid #0a9d5c;animation:pop .35s ease}
@keyframes pop{from{transform:scale(.88);opacity:0}to{transform:scale(1);opacity:1}}
#alert-card h2,#news-card h2{margin:0 0 4px;font-size:24px}
#alert-card .sub,#news-card .sub{color:#7a948a;font-size:12px;margin-bottom:12px}
.alert-row{border:1px solid #dcebe2;border-radius:12px;padding:12px;margin-bottom:9px;background:#f4faf6;
width:100%;text-align:left;cursor:pointer}
.alert-row .t{font-size:19px;font-weight:900}
.alert-row .d{font-size:12.5px;color:#33514a;line-height:1.65}
.gradeA{background:#0a9d5c;color:#fff;padding:2px 9px;border-radius:7px;font-size:12px;vertical-align:2px}
#alert-card .btns,#news-card .btns{display:flex;gap:9px;margin-top:6px}
#alert-card .btns button,#news-card .btns button{border:0;border-radius:10px;padding:11px 16px;font-weight:800;cursor:pointer;font-size:14px}
#alert-ok{background:#0a9d5c;color:#fff;flex:1}
#alert-notify{background:#e6f2ec;color:#0a7d4c}
#news-bg{z-index:98}
#news-card{border-top-color:#e5484d}
#news-ok{background:#e5484d;color:#fff;flex:1}
.news-pop-row{border:1px solid #f3d2d4;border-radius:12px;padding:12px;margin-bottom:9px;background:#fdf3f3}
.news-pop-row .t{font-size:18px;font-weight:900;line-height:1.3}
.news-pop-row .d{font-size:12.5px;color:#33514a;margin-top:3px}
.news-kv{display:flex;justify-content:space-between;font-size:13px;padding:5px 0;
border-bottom:1px solid #eef4f0}
.news-warn{font-size:12.5px;color:#5c7a6e;line-height:1.6}
/* tablet */
@media(max-width:1180px){.grid{grid-template-columns:260px minmax(0,1fr) 280px}}
/* phone: Space order */
@media(max-width:980px){
 .grid{grid-template-columns:minmax(0,1fr);
 grid-template-areas:"agents" "radar" "vortex" "chart" "build" "heat" "equity" "tape"}
 .two-col{grid-template-columns:1fr}
 .tm-grid{grid-template-columns:1fr}
 .pos-grid{grid-template-columns:1fr}
 .flow{grid-template-columns:1fr;gap:10px}
 .stage:not(:last-child):after{content:'↓';right:14px;top:auto;bottom:-16px}
 .head-r{margin-left:0}
}
@media(max-width:640px){
 body{padding:6px}
 header{padding:10px 12px}
 .hstats{gap:14px}
 .panel{padding:10px 11px}
 .tiles{grid-template-columns:repeat(3,1fr)}
 .agent-foot{grid-template-columns:repeat(3,1fr)}
 .pos-nums{grid-template-columns:repeat(2,1fr)}
 #alert-card,#news-card{padding:17px}#alert-card h2,#news-card h2{font-size:20px}
 .log-row{gap:8px}.log-row b{width:44px}
}

/* night mode */
#night-btn{border:1px solid #cfe3d8;border-radius:8px;padding:6px 10px;font-size:14px;background:#fff;cursor:pointer}
body.night{background:#08110c;color:#e3f2e9}
body.night header,body.night .panel:not(.dark){background:#101d15;border-color:#244233;color:#e3f2e9}
body.night .panel h3,body.night .hstats small,body.night .logo span{color:#8fc7ab}
body.night .status,body.night .agent-head .price,body.night #settings-pop label{color:#9db8ab}
body.night #bell,body.night #settings-btn,body.night #night-btn{background:#16261c;border-color:#2c4a38;color:#e3f2e9}
body.night #refresh{background:#173626;border-color:#2c4a38;color:#5ee0a0}
body.night #settings-pop{background:#101d15;border-color:#244233;color:#e3f2e9}
body.night #tz{background:#16261c;border-color:#2c4a38;color:#e3f2e9}
body.night .tile,body.night .agent,body.night .pos,body.night .log-row,body.night .news-row,body.night .tape-row,body.night .flow-stage,body.night .wallet-card{background:#16261c!important;border-color:#244233!important;color:#e3f2e9}
body.night .sub,body.night footer,body.night .news-note,body.night .muted{color:#9db8ab}
body.night a{color:#5ee0a0}
</style></head><body><div class="wrap">
<header>
  <div class="logo"><img class="rmark" src="data:image/webp;base64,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" alt="Routine Bot icon">
    <div><b>Routine Bot</b><span>ROUTINE DESK · PAPER</span></div></div>
  <div class="hstats">
    <div><small>LOOP</small><b class="num">#__LOOP__</b></div>
    <div><small>ORDERS</small><b class="num">__ORDERS__</b></div>
    <div><small>EQUITY</small><b class="num">__BALANCE__</b></div>
    <div><small>RECORD</small><b class="num">__RECORD__</b></div>
    <div><small>OPEN</small><b class="num">__OPEN_N__</b></div>
  </div>
  <div class="head-r">
    <span id="clock" class="num">--:--:-- Qatar</span>
    <button id="install-btn" type="button" title="Install app" style="display:none;border:1px solid #2ee59d;border-radius:8px;padding:6px 10px;font-size:13px;font-weight:800;background:#0b1f16;color:#2ee59d;cursor:pointer">📲 Install app</button>
    <button id="night-btn" type="button" title="Night mode" aria-label="Night mode">🌙</button>
    <span class="settings-wrap"><button id="settings-btn" type="button" title="Settings" aria-label="Settings" aria-expanded="false">⚙️</button>
    <span id="settings-pop"><label for="tz">TIME ZONE</label>
    <select id="tz" aria-label="Time zone">
      <option value="Asia/Qatar">🇶🇦 Qatar</option><option value="UTC">UTC</option>
      <option value="Europe/London">🇬🇧 London</option><option value="America/New_York">🇺🇸 New York</option>
      <option value="Asia/Dubai">🇦🇪 Dubai</option><option value="Asia/Karachi">🇵🇰 Karachi</option>
      <option value="Asia/Kolkata">🇮🇳 India</option><option value="Asia/Singapore">🇸🇬 Singapore</option>
      <option value="Australia/Sydney">🇦🇺 Sydney</option><option value="local">📱 Device local</option>
    </select></span></span>
    <button id="bell" type="button" title="Grade A/A+ alerts">🔔<span id="bell-badge">__ALERT_N__</span></button>
    <button id="refresh" type="button" onclick="location.reload()">Refresh</button>
  </div>
</header>
<div class="status">Last scan <span class="tz-time num" data-t="__GENERATED__">__SCAN_HM__</span>
<span id="scan-tz">Qatar</span><span id="scan-age"></span> · Hosted desk · Paper only</div>

<section class="panel section news-panel"><h3>🗞️ Today's news — 🔴 high &amp; 🟠 medium impact
<span class="live">LIVE</span></h3>
<div id="newsEvents">Loading economic calendar…</div>
<p class="news-note">Source: ForexFactory. Only 🔴 red-folder (high) and 🟠 orange-folder (medium)
USD events are shown. Actual values refresh every 15 seconds around each release until they land. Pop-ups with sound &amp; vibration fire 30, 15 and 5 minutes before each
🔴 red-folder release while the desk is open. Avoid opening new trades right before these releases.</p>
</section>

<div class="grid">
  <section class="panel dark a-vortex"><h3>THE VORTEX <span class="live">LIVE</span></h3>
    <div class="vortex-wrap"><canvas id="vortex" width="520" height="420"></canvas>
    <div id="vortex-overlay"></div></div></section>
  <section class="panel dark a-radar"><h3>RADAR <span class="live">LIVE</span></h3>
    <canvas id="radar" width="640" height="560" title="Tap a blip to inspect that market"></canvas>
    <div class="caption" id="radar-caption"></div></section>
  <section class="panel a-chart"><h3 id="chart-title">$— · CHART <span class="live">LIVE</span></h3>
    <div id="chart-body"></div></section>
  <section class="panel a-build"><h3>POSITION BUILD <span class="live">SIM</span></h3>
    <div id="build-body"></div></section>
  <section class="panel a-heat"><h3>SETUP HEATMAP <span class="live">LIVE</span></h3>
    <div class="tiles" id="heat">__HEAT__</div></section>
  <section class="panel a-equity"><h3>EQUITY <span class="live">SIM</span></h3>
    <div class="eq-big num">__BALANCE__</div>
    <div class="dim" style="font-size:12px;margin-bottom:4px">__MULT__ from __START__ paper start</div>
    __EQ_SPARK__</section>
  <section class="panel a-agents"><h3>AGENT ROOM · 13 VOTES <span class="live">LIVE</span></h3>
    <div id="agents-body"></div></section>
  <section class="panel a-tape"><h3>NIGHT TAPE <span class="live">SIM</span></h3>
    <div id="tape">__TAPE__</div></section>
</div>

<section class="panel section"><h3>🦶 FOOTPRINT CHART · DERIV TICKS <span class="live">LIVE</span></h3>
<div id="footprint">Loading footprint…</div>
<p class="news-note">Last 4 × 15m columns · cell = buy ticks × sell ticks by tick direction (estimated volume, Deriv has no bid/ask volume) · gold row = POC (most ticks) · green = buy imbalance, red = sell imbalance.</p></section>
<section class="panel section"><h3>⏳ TIME MACHINE · 2,000 SIMULATIONS × NEXT 20 TRADES <span class="live">SIM</span></h3>
  <div class="tm-grid"><div class="tm-cards" id="tm-cards"></div>
  <canvas id="timemachine" width="1000" height="240"></canvas></div>
  <div class="disclaimer">Win probability is estimated from setup score strength — a simulation,
  not a proven win rate. 1% risk, 1.67R payoff, compounding.</div></section>

<section class="panel section"><h3>DATA FLOW <span class="live">LIVE</span></h3>
  <div class="flow" id="flow"></div>
  <div class="flow-dots"><i></i><i></i><i></i><i></i><i></i>
  <span class="dim" style="font-size:11px" id="flow-note"></span></div></section>

<section class="panel section"><h3>THE WALLET · PAPER ACCOUNT <span class="live">PAPER</span></h3>
  <div class="wallet-head">Balance <b class="num">__BALANCE__</b> from __START__ start ·
  risk __RISK__ per trade · max __OPEN_N__ open · __CLOSED__</div>
  <div class="pos-grid" id="wallet">__WALLET__</div></section>

<div class="two-col">
  <section class="panel"><h3>HEADLINES · FUND FEED <span class="live">LIVE</span></h3>
    <div style="font-size:12.5px;margin-bottom:6px">Sentiment score
    <b class="num">__NEWS_SCORE__</b></div>__NEWS__</section>
  <section class="panel"><h3>ROUTINE BOT · ROUTINE LOG <span class="live">SIM</span></h3>
    __LOG__</section>
</div>

<div id="alert-bg"><div id="alert-card" role="alertdialog" aria-label="Grade A setup alert">
<h2>🚨 Grade A/A+ Setup</h2>
<div class="sub">Routine Desk · paper only · <span class="tz-time" data-t="__GENERATED__"></span>
<span id="alert-tz"></span> · tap a setup to inspect it</div>
<div id="alert-list"></div>
<div class="btns"><button id="alert-notify" type="button">🔔 Enable notifications</button>
<button id="alert-ok" type="button">Got it</button></div>
<div style="font-size:11px;color:#7a948a;margin-top:9px">Dismissed setups won't pop up again today.
A new A, or an upgrade to A+, will.</div>
</div></div>

<div id="news-bg"><div id="news-card" role="alertdialog" aria-label="High-impact news alert">
<h2>🗞️ HIGH-IMPACT NEWS</h2>
<div class="sub">Routine Desk · paper only</div>
<div id="news-pop-list"></div>
<div class="news-kv"><span>⏰ Starts in</span><b id="news-pop-mins"></b></div>
<div class="news-kv"><span>🕐 Time</span><b id="news-pop-time"></b></div>
<p class="news-warn">Expect sharp Gold, Nasdaq and forex moves and wider spreads. Consider waiting
until after the release before opening new trades, or move stops to breakeven.</p>
<div class="btns"><button id="news-ok" type="button">Got it</button></div>
</div></div>

<footer>Generated <span class="tz-time" data-t="__GENERATED__" data-full="1">__GENERATED__</span> ·
Universe: Gold, Nasdaq (US100), S&amp;P 500 + forex EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF,
NZDUSD, EURGBP, EURJPY, GBPJPY (TradingView scanner) + RSS headlines. Paper only: $100 start, 1% risk,
Grade A/A+ + 9/13 votes + no veto, max 2 open / 2 per day. BOOK is a labelled liquidity proxy,
not a real order book. Simulated/paper results do not guarantee profit.</footer>
</div>
"""

TEMPLATE += r"""<script>
const DATA = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g,
  c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pf = v => { if (v == null || isNaN(v)) return '—'; const a = Math.abs(v);
  return a < 10 ? v.toFixed(5) : a < 1000 ? v.toFixed(3) : v.toLocaleString('en-US',
  {minimumFractionDigits:2, maximumFractionDigits:2}); };
const money = v => (v == null || isNaN(v)) ? '$—' : '$' + Number(v).toLocaleString('en-US',
  {minimumFractionDigits:2, maximumFractionDigits:2});
const dirOf = m => m.score > 0 ? 'LONG' : m.score < 0 ? 'SHORT' : 'FLAT';
const byId = id => DATA.markets.find(m => m.id === id);
const posFor = id => DATA.open.find(p => p.market === id);
let selectedId = DATA.defaultId || (DATA.markets[0] && DATA.markets[0].id);
let buildMarket = DATA.open.length ? DATA.open[0].market : null;

/* ---------- time zone + clock ---------- */
const store = {get(k){try{return localStorage.getItem(k);}catch(e){return null;}},
               set(k,v){try{localStorage.setItem(k,v);}catch(e){}}};
const tzSel = $('tz');
let TZ = store.get('routine-tz') || 'Asia/Qatar';
if (![...tzSel.options].some(o => o.value === TZ)) TZ = 'Asia/Qatar';
tzSel.value = TZ;
function fmtT(date, full, secs){
  const opts = {hour:'2-digit', minute:'2-digit', hour12:false};
  if (secs) opts.second = '2-digit';
  if (full){opts.day='2-digit'; opts.month='short'; opts.year='numeric'; opts.second='2-digit';}
  if (TZ !== 'local') opts.timeZone = TZ;
  return new Intl.DateTimeFormat('en-GB', opts).format(date);
}
function tzLabel(){
  if (TZ === 'local') return Intl.DateTimeFormat().resolvedOptions().timeZone.split('/').pop().replace('_',' ');
  return TZ.split('/').pop().replace('_',' ');
}
function clock(){
  $('clock').textContent = fmtT(new Date(), false, true) + ' ' + tzLabel();
  document.querySelectorAll('.tz-time').forEach(el => {
    if (el.dataset.t) el.textContent = fmtT(new Date(el.dataset.t), el.dataset.full);
  });
  $('scan-tz').textContent = tzLabel();
  const gen = new Date(DATA.generated), ageMin = Math.round((Date.now() - gen) / 60000);
  $('scan-age').textContent = isNaN(ageMin) ? '' :
    ' (' + (ageMin < 1 ? 'just now' : ageMin < 60 ? ageMin + 'm ago'
      : Math.floor(ageMin/60) + 'h ' + (ageMin%60) + 'm ago') + ')';
  document.querySelectorAll('.pos-opened').forEach(el => {
    if (el.dataset.t) el.textContent = fmtT(new Date(el.dataset.t), true);
  });
}
tzSel.addEventListener('change', () => { TZ = tzSel.value; store.set('routine-tz', TZ); clock(); renderNews(); });
clock(); setInterval(clock, 1000);

/* ---------- selection ---------- */
function select(id, scroll){
  if (!byId(id)) return;
  selectedId = id;
  if (posFor(id)) buildMarket = id;
  renderFocus();
  if (scroll) document.querySelector('.a-agents').scrollIntoView({behavior:'smooth', block:'nearest'});
}
document.addEventListener('click', e => {
  const el = e.target.closest('[data-select]');
  if (el) select(el.dataset.select);
  const b = e.target.closest('[data-build]');
  if (b){ buildMarket = b.dataset.build; select(buildMarket); }
});

/* ---------- agent room ---------- */
function renderAgents(m){
  const d = dirOf(m), trade = m.decision && m.decision !== 'NO TRADE';
  const rows = (m.votes || []).map(v => {
    const col = DATA.agentColors[v.agent] || '#33514a';
    const vote = String(v.vote || 'NO').toUpperCase();
    const cls = vote === 'LONG' ? 'long' : vote === 'SHORT' ? 'short'
              : vote === 'VETO' ? 'veto' : 'no';
    return '<div class="agent"><span class="avatar" style="background:' + col + '">' +
      esc(String(v.agent || '?')[0]) + '</span><div class="agent-main">' +
      '<div class="agent-name" style="color:' + col + '">' + esc(v.agent) +
      (v.role ? '<small>' + esc(v.role) + '</small>' : '') + '</div>' +
      '<div class="reason">' + esc(v.reason) + '</div>' +
      '<div class="conf"><i style="width:' + Math.max(0, Math.min(100, v.conf || 0)) +
      '%;background:' + col + '"></i></div></div>' +
      '<span class="vote ' + cls + '">' + esc(vote) + '</span></div>';
  }).join('') || '<div class="dim">No agent votes in this scan.</div>';
  const total = (m.votes || []).length || 13;
  const pct = Math.round((m.agree || 0) / total * 100);
  $('agents-body').innerHTML =
    '<div class="agent-head"><span class="focus">' + d + ' ' + esc(m.name) +
    ' <span class="num">' + (m.score >= 0 ? '+' : '') + Math.round(m.score) + '</span> · Grade ' +
    esc(m.grade) + '</span><span class="price num">' + pf(m.price) + ' (' +
    (m.change_pct >= 0 ? '+' : '') + Number(m.change_pct).toFixed(2) + '%)</span>' +
    '<span class="decision' + (trade ? ' trade' : '') + '">' + esc(m.decision || 'NO TRADE') +
    '</span></div>' + rows +
    '<div class="agent-foot"><div><b class="num">' + (m.agree || 0) + '/' + total + ' · ' + pct +
    '%</b>AGREE · GATE 9</div><div><b class="num">' + DATA.vetoes +
    '</b>SKEPTIC VETOES</div><div><b class="num">' + Number(DATA.scanned).toLocaleString() +
    '</b>SETUPS SCANNED</div></div>';
}

/* ---------- chart ---------- */
function renderChart(m){
  $('chart-title').innerHTML = '$' + esc(m.name) + ' · CHART <span class="live">LIVE</span>';
  const pos = posFor(m.id);
  let hist = (m.history || []).filter(v => v != null);
  if (hist.length < 2) hist = [m.day_low, m.price, m.day_high, m.price].filter(v => v != null);
  const W = 320, H = 150, padL = 6, padR = 58, padT = 12, padB = 10;
  const levels = pos ? [{v:pos.tp, t:'TP', c:'#0a9d5c'}, {v:pos.entry, t:'ENTRY', c:'#2456e6'},
                        {v:pos.sl, t:'SL', c:'#e63b4e'}] : [];
  const vals = hist.concat(levels.map(l => l.v), [m.day_low, m.day_high]).filter(v => v != null);
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const pad = (hi - lo) * 0.08 || hi * 0.001 || 1; lo -= pad; hi += pad;
  const X = i => padL + i / Math.max(hist.length - 1, 1) * (W - padL - padR);
  const Y = v => padT + (hi - v) / (hi - lo) * (H - padT - padB);
  const line = hist.map((v, i) => X(i).toFixed(1) + ',' + Y(v).toFixed(1)).join(' ');
  const lvl = levels.map(l =>
    '<line x1="' + padL + '" x2="' + (W - padR + 6) + '" y1="' + Y(l.v) + '" y2="' + Y(l.v) +
    '" stroke="' + l.c + '" stroke-dasharray="5 4" stroke-width="1.4"/>' +
    '<text x="' + (W - padR + 10) + '" y="' + (Y(l.v) + 4) + '" font-size="10" font-weight="800" fill="' +
    l.c + '">' + l.t + '</text>').join('');
  const tfRows = (m.reads || []).map(r =>
    '<tr><td><b>' + esc(r.label) + '</b></td><td class="num">' +
    (r.score >= 0 ? '+' : '') + Math.round(r.score) + '</td><td class="num">' +
    Number(r.rsi).toFixed(1) + '</td><td class="num">' + pf(r.ema9) +
    '</td><td class="num">' + pf(r.ema21) + '</td></tr>').join('');
  $('chart-body').innerHTML =
    '<div class="chart-price num">' + pf(m.price) + ' <span class="' +
    (m.change_pct >= 0 ? 'up' : 'down') + '" style="font-size:14px">' +
    (m.change_pct >= 0 ? '+' : '') + Number(m.change_pct).toFixed(2) + '%</span></div>' +
    (pos ? '<div class="dim" style="font-size:11.5px">fills ' + pos.slices + '/' + DATA.slices +
      ' · ' + esc(pos.side) + ' @ ' + pf(pos.entry) + '</div>' : '') +
    '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%" role="img" aria-label="Price chart">' +
    lvl + '<polyline points="' + line + '" fill="none" stroke="#2456e6" stroke-width="2.2"/></svg>' +
    '<div class="dim num" style="font-size:11.5px">Day ' + pf(m.day_low) + ' – ' + pf(m.day_high) + '</div>' +
    '<table class="tf"><tr><th>TF</th><th>SCORE</th><th>RSI</th><th>EMA9</th><th>EMA21</th></tr>' +
    tfRows + '</table>';
}

/* ---------- position build ---------- */
function renderBuild(m){
  const btns = DATA.open.map(p =>
    '<button type="button" data-build="' + esc(p.market) + '"' +
    (p.market === buildMarket ? ' class="sel"' : '') + '>' + esc(p.side) + ' ' +
    esc(p.name) + '</button>').join('');
  const pos = DATA.open.find(p => p.market === buildMarket);
  let body;
  if (pos){
    const squares = Array.from({length: DATA.slices}, (_, i) =>
      '<i class="' + (i < pos.slices ? 'on' + (pos.side === 'SHORT' ? ' short' : '') : '') +
      '"></i>').join('');
    body = '<div class="build-meta"><b>' + esc(pos.side) + ' ' + esc(pos.name) + '</b> · risk ' +
      money(pos.risk_usd) + ' · now <b class="num ' + (pos.r_now >= 0 ? 'up' : 'down') + '">' +
      (pos.r_now >= 0 ? '+' : '') + Number(pos.r_now).toFixed(2) + 'R</b> · order ' +
      pos.slices + '/' + DATA.slices + '</div><div class="slice-grid">' + squares + '</div>' +
      '<div class="build-meta num">Entry ' + pf(pos.entry) + ' · SL ' + pf(pos.sl) +
      ' · TP ' + pf(pos.tp) + '</div>';
  } else {
    const squares = Array.from({length: DATA.slices}, () => '<i></i>').join('');
    body = '<div class="build-meta"><b>Waiting</b> — ' + dirOf(m) + ' ' + esc(m.name) +
      ' Grade ' + esc(m.grade) + ' · ' + (m.agree || 0) + '/13 votes · needs Grade A/A+ + 9/13</div>' +
      '<div class="slice-grid">' + squares + '</div>' +
      '<div class="build-meta num">order 0/' + DATA.slices + '</div>';
  }
  $('build-body').innerHTML = (btns ? '<div class="build-btns">' + btns + '</div>' : '') + body;
}
"""

TEMPLATE += r"""
/* ---------- time machine ---------- */
function renderTM(m){
  const tm = m.tm || {};
  const has = tm.median != null;
  $('tm-cards').innerHTML =
    '<div><small>MEDIAN · ' + esc(m.name) + '</small><b class="num">' +
      (has ? money(tm.median) : '—') + '</b></div>' +
    '<div><small>10TH – 90TH</small><b class="num">' +
      (has ? money(tm.p10) + ' – ' + money(tm.p90) : '—') + '</b></div>' +
    '<div><small>EST. WIN PROB</small><b class="num">' +
      (tm.p_win != null ? Math.round(tm.p_win * 100) + '%' : '—') + '</b></div>' +
    '<div><small>EV / TRADE</small><b class="num">' +
      (tm.ev_r != null ? (tm.ev_r >= 0 ? '+' : '') + Number(tm.ev_r).toFixed(2) + 'R' : '—') +
      '</b></div>';
  const c = $('timemachine'), x = c.getContext('2d'), W = c.width, H = c.height;
  x.clearRect(0, 0, W, H);
  const fan = tm.fan || {};
  if (!fan.median || fan.median.length < 2){
    x.fillStyle = '#7a948a'; x.font = '16px sans-serif'; x.textAlign = 'center';
    x.fillText('Time Machine data arrives with the next hosted scan.', W/2, H/2);
    return;
  }
  const pad = 52, all = fan.p10.concat(fan.p90);
  let lo = Math.min(...all), hi = Math.max(...all);
  const rng = Math.max(hi - lo, 1); lo -= rng * 0.08; hi += rng * 0.08;
  const X = i => pad + i / (fan.median.length - 1) * (W - pad - 20);
  const Y = v => H - 28 - (v - lo) / (hi - lo) * (H - 52);
  x.beginPath();
  fan.p90.forEach((v, i) => i ? x.lineTo(X(i), Y(v)) : x.moveTo(X(i), Y(v)));
  for (let i = fan.p10.length - 1; i >= 0; i--) x.lineTo(X(i), Y(fan.p10[i]));
  x.closePath(); x.fillStyle = 'rgba(8,145,178,.16)'; x.fill();
  const line = (vals, color, w) => { x.beginPath();
    vals.forEach((v, i) => i ? x.lineTo(X(i), Y(v)) : x.moveTo(X(i), Y(v)));
    x.strokeStyle = color; x.lineWidth = w; x.stroke(); x.lineWidth = 1; };
  line(fan.p90, 'rgba(8,145,178,.55)', 1.5);
  line(fan.p10, 'rgba(230,59,78,.55)', 1.5);
  line(fan.median, '#0891b2', 3);
  x.beginPath(); x.setLineDash([6,6]); x.strokeStyle = 'rgba(90,120,110,.6)';
  x.moveTo(pad, Y(DATA.balance)); x.lineTo(W - 20, Y(DATA.balance)); x.stroke(); x.setLineDash([]);
  x.fillStyle = '#5c7a6e'; x.font = '13px sans-serif'; x.textAlign = 'left';
  x.fillText('$' + hi.toFixed(0), 8, 20); x.fillText('$' + lo.toFixed(0), 8, H - 30);
  x.fillText('now', pad - 10, H - 8); x.fillText('20 trades →', W - 110, H - 8);
}

/* ---------- data flow ---------- */
function renderFlow(m){
  const trade = m.decision && m.decision !== 'NO TRADE';
  const stages = [
    ['Scanner Feed', DATA.markets.length + ' markets · 15m/1h/4h · ' + esc(m.name) + ' ' +
      (m.score >= 0 ? '+' : '') + Math.round(m.score)],
    ['13 Agents Vote', (m.agree || 0) + '/13 agree on ' + esc(m.name) + ' · Grade ' + esc(m.grade)],
    ['Gate', 'Grade A/A+ · 9/13 · no veto → ' + esc(m.decision || 'NO TRADE')],
    [DATA.slices + ' Slices', '1% risk · SL 1.5×ATR · TP 2.5×ATR · BE +1R'],
    ['Wallet', money(DATA.balance) + ' paper · ' + DATA.open.length + '/' + DATA.maxOpen + ' open'],
  ];
  $('flow').innerHTML = stages.map((s, i) =>
    '<div class="stage' + (i === 2 && !trade ? ' amber' : '') + '"><div class="n">' + (i + 1) +
    '</div><b>' + s[0] + '</b><span>' + s[1] + '</span></div>').join('');
  $('flow-note').textContent = trade ? 'Trade open — monitoring TP / SL / breakeven.'
    : 'NO TRADE → loop back and rescan.';
}

/* ---------- wallet ---------- */
function renderWallet(){
  if (!DATA.open.length){
    $('wallet').innerHTML = '<div class="dim">No open paper positions — desk is waiting for Grade A/A+.</div>';
    return;
  }
  $('wallet').innerHTML = DATA.open.map(p => {
    const span = (p.tp - p.sl) || 1;
    const pct = Math.max(0, Math.min(100, (p.now - p.sl) / span * 100));
    return '<button type="button" class="pos-card' + (p.market === selectedId ? ' sel' : '') +
      '" data-select="' + esc(p.market) + '"><span class="top"><b>' + esc(p.name) + '</b>' +
      '<span class="side ' + String(p.side).toLowerCase() + '">' + esc(p.side) + '</span>' +
      '<span class="r num ' + (p.r_now >= 0 ? 'up' : 'down') + '">' +
      (p.r_now >= 0 ? '+' : '') + Number(p.r_now).toFixed(2) + 'R</span></span>' +
      '<span class="progress"><i class="' + (p.r_now >= 0 ? '' : 'neg') +
      '" style="width:' + pct.toFixed(1) + '%"></i></span>' +
      '<span class="progress-labels"><span>STOP</span><span>TARGET</span></span>' +
      '<span class="pos-nums">' +
      '<span><small>ENTRY</small><b class="num">' + pf(p.entry) + '</b></span>' +
      '<span><small>NOW</small><b class="num">' + pf(p.now) + '</b></span>' +
      '<span><small>STOP</small><b class="num">' + pf(p.sl) + '</b></span>' +
      '<span><small>TARGET</small><b class="num">' + pf(p.tp) + '</b></span></span>' +
      '<span class="pos-meta">Opened <span class="pos-opened" data-t="' + esc(p.opened_at) +
      '"></span> · risk ' + money(p.risk_usd) + ' · ' + p.slices + ' slices · breakeven ' +
      (p.be ? 'armed (+1R reached)' : 'at +1R') + '</span></button>';
  }).join('');
  clock();
}

/* ---------- radar ---------- */
const radarC = $('radar'), rx = radarC.getContext('2d');
let radarAngle = 0, blips = [];
function drawRadar(){
  radarAngle += 0.011;
  const W = radarC.width, H = radarC.height, cx = W/2, cy = H/2, R = Math.min(W, H)/2 - 34;
  rx.clearRect(0, 0, W, H);
  [0.33, 0.66, 1].forEach(f => { rx.beginPath();
    rx.strokeStyle = 'rgba(120,220,170,.28)'; rx.arc(cx, cy, R*f, 0, 7); rx.stroke(); });
  // Grade A ring at |score| = 65
  rx.beginPath(); rx.setLineDash([7,6]); rx.strokeStyle = 'rgba(255,209,102,.85)'; rx.lineWidth = 1.6;
  rx.arc(cx, cy, R * 0.65, 0, 7); rx.stroke(); rx.setLineDash([]); rx.lineWidth = 1;
  rx.fillStyle = '#ffd166'; rx.font = '800 13px sans-serif'; rx.textAlign = 'center';
  rx.fillText('GRADE A ≥65', cx, cy - R * 0.65 - 8);
  rx.beginPath(); rx.strokeStyle = 'rgba(120,220,170,.28)';
  rx.moveTo(cx - R, cy); rx.lineTo(cx + R, cy); rx.moveTo(cx, cy - R); rx.lineTo(cx, cy + R); rx.stroke();
  rx.beginPath(); rx.moveTo(cx, cy); rx.arc(cx, cy, R, radarAngle, radarAngle + 0.55);
  rx.closePath(); rx.fillStyle = 'rgba(10,200,130,.18)'; rx.fill();
  rx.beginPath(); rx.strokeStyle = '#2ee59d'; rx.lineWidth = 2; rx.moveTo(cx, cy);
  rx.lineTo(cx + Math.cos(radarAngle + 0.55) * R, cy + Math.sin(radarAngle + 0.55) * R);
  rx.stroke(); rx.lineWidth = 1;
  blips = DATA.markets.map((m, i) => {
    const ang = i / DATA.markets.length * Math.PI * 2 - Math.PI/2;
    const rad = R * Math.min(Math.abs(m.score), 100) / 100;
    return {id: m.id, x: cx + Math.cos(ang) * rad, y: cy + Math.sin(ang) * rad, m};
  });
  blips.forEach(b => {
    rx.beginPath(); rx.fillStyle = b.m.score >= 0 ? '#2ee59d' : '#ff5c72';
    rx.arc(b.x, b.y, b.id === selectedId ? 7 : 5, 0, 7); rx.fill();
    if (b.id === selectedId){ rx.beginPath(); rx.strokeStyle = '#fff'; rx.lineWidth = 2.4;
      rx.arc(b.x, b.y, 11, 0, 7); rx.stroke(); rx.lineWidth = 1; }
    rx.fillStyle = '#bfe8d2'; rx.font = '700 12px sans-serif'; rx.textAlign = 'center';
    rx.fillText(b.m.name, b.x, b.y - 12);
  });
  requestAnimationFrame(drawRadar);
}
radarC.addEventListener('click', e => {
  const r = radarC.getBoundingClientRect();
  const x = (e.clientX - r.left) * radarC.width / r.width;
  const y = (e.clientY - r.top) * radarC.height / r.height;
  let bestB = null, bestD = 1e9;
  blips.forEach(b => { const d = Math.hypot(b.x - x, b.y - y);
    if (d < bestD){ bestD = d; bestB = b; } });
  if (bestB && bestD <= 30 * radarC.width / r.width) select(bestB.id);
});

/* ---------- vortex ---------- */
const vortexC = $('vortex'), vx = vortexC.getContext('2d');
const particles = Array.from({length: 260}, () => ({
  a: Math.random() * Math.PI * 2, r: 14 + Math.pow(Math.random(), 0.65) * 185,
  s: 0.004 + Math.random() * 0.012, o: 0.15 + Math.random() * 0.6,
  len: 0.25 + Math.random() * 0.5}));
function drawVortex(){
  const m = byId(selectedId), short = m && m.score < 0;
  const W = vortexC.width, H = vortexC.height, cx = W/2, cy = H/2;
  vx.clearRect(0, 0, W, H);
  particles.forEach(p => {
    p.a += p.s * (short ? -1 : 1);
    const x1 = cx + Math.cos(p.a) * p.r, y1 = cy + Math.sin(p.a) * p.r * 0.84;
    const x2 = cx + Math.cos(p.a + p.len) * p.r, y2 = cy + Math.sin(p.a + p.len) * p.r * 0.84;
    vx.beginPath();
    vx.strokeStyle = short ? 'rgba(255,92,114,' + p.o + ')' : 'rgba(46,229,157,' + p.o + ')';
    vx.moveTo(x1, y1); vx.lineTo(x2, y2); vx.stroke();
  });
  const g = vx.createRadialGradient(cx, cy, 2, cx, cy, 62);
  g.addColorStop(0, short ? 'rgba(255,220,225,.95)' : 'rgba(220,255,238,.95)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  vx.fillStyle = g; vx.beginPath(); vx.arc(cx, cy, 62, 0, 7); vx.fill();
  requestAnimationFrame(drawVortex);
}



/* ---------- footprint chart ---------- */
function renderFootprint(m){
  const el = $('footprint'); if (!el) return;
  const fp = m.footprint;
  if (!fp || !fp.rows || !fp.rows.length){ el.innerHTML = '<p class="muted">No tick footprint for ' + m.name + ' this scan.</p>'; return; }
  const dec = m.price < 10 ? 5 : m.price < 1000 ? 3 : 2;
  const rows = fp.rows, n = rows.length;
  const maxCell = Math.max(1, ...rows.flatMap(r => r.cells.map(c => c[0] + c[1])));
  const W = 720, H = Math.max(300, n * 26 + 70), padL = 86, padT = 34, padB = 46;
  const colW = (W - padL - 70) / 4, rowH = (H - padT - padB) / n;
  let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;height:auto;display:block" role="img" aria-label="Footprint chart ' + m.name + '">';
  svg += '<text x="' + padL + '" y="20" font-size="15" font-weight="800" fill="currentColor">' + m.name +
    ' footprint · buy×sell ticks</text>';
  fp.cols.forEach((c, i) => {
    const x = padL + i * colW + colW / 2;
    svg += '<text x="' + x + '" y="' + (H - 24) + '" font-size="12" text-anchor="middle" fill="currentColor" opacity=".7">' +
      fmtT(new Date(c * 1000)) + '</text>';
    let d = 0; rows.forEach(r => { d += r.cells[i][0] - r.cells[i][1]; });
    svg += '<text x="' + x + '" y="' + (H - 6) + '" font-size="12" font-weight="800" text-anchor="middle" fill="' +
      (d > 0 ? '#0a8a5c' : d < 0 ? '#d33' : 'currentColor') + '">Δ ' + (d > 0 ? '+' : '') + d + '</text>';
  });
  rows.forEach((r, ri) => {
    const y = padT + ri * rowH;
    const poc = Math.abs(r.price - fp.poc) < fp.step / 2;
    if (poc) svg += '<rect x="0" y="' + y + '" width="' + W + '" height="' + rowH + '" fill="rgba(255,209,102,.28)"/>';
    svg += '<text x="' + (padL - 8) + '" y="' + (y + rowH / 2 + 4) + '" font-size="12" text-anchor="end" ' +
      (poc ? 'font-weight="800"' : '') + ' fill="currentColor">' + r.price.toFixed(dec) + (poc ? ' POC' : '') + '</text>';
    let tot = 0;
    r.cells.forEach((c, ci) => {
      const b = c[0], s2 = c[1]; tot += b - s2;
      const x = padL + ci * colW, cx = x + colW / 2;
      const bw = (b / maxCell) * (colW / 2 - 14), sw = (s2 / maxCell) * (colW / 2 - 14);
      if (s2) svg += '<rect x="' + (cx - sw) + '" y="' + (y + 2) + '" width="' + sw + '" height="' + (rowH - 4) + '" rx="3" fill="rgba(255,90,90,.75)"/>';
      if (b) svg += '<rect x="' + cx + '" y="' + (y + 2) + '" width="' + bw + '" height="' + (rowH - 4) + '" rx="3" fill="rgba(46,201,140,.85)"/>';
      if (b + s2) svg += '<text x="' + cx + '" y="' + (y + rowH / 2 + 4) + '" font-size="11" font-weight="700" text-anchor="middle" fill="currentColor">' +
        b + '×' + s2 + '</text>';
      svg += '<line x1="' + cx + '" y1="' + y + '" x2="' + cx + '" y2="' + (y + rowH) + '" stroke="currentColor" opacity=".12"/>';
    });
    svg += '<text x="' + (W - 62) + '" y="' + (y + rowH / 2 + 4) + '" font-size="12" font-weight="800" fill="' +
      (tot > 0 ? '#0a8a5c' : tot < 0 ? '#d33' : 'currentColor') + '">' + (tot > 0 ? '+' : '') + tot + '</text>';
  });
  svg += '<text x="' + (W - 62) + '" y="20" font-size="12" font-weight="800" fill="currentColor">Δ level</text>';
  el.innerHTML = svg + '</svg>';
}

/* ---------- focus render ---------- */
function renderFocus(){
  const m = byId(selectedId);
  if (!m) return;
  document.querySelectorAll('[data-select]').forEach(el =>
    el.classList.toggle('sel', el.dataset.select === selectedId));
  const pos = posFor(m.id);
  $('radar-caption').textContent = dirOf(m) + ' ' + m.name + ' · ' +
    (m.score >= 0 ? '+' : '') + Math.round(m.score) + ' · Grade ' + m.grade + ' · ' +
    (m.agree || 0) + '/13 agree — tap a blip to inspect';
  $('vortex-overlay').textContent = pos
    ? pos.side + ' ' + pos.name + ' · ' + money(pos.risk_usd) + ' risk · paper · order ' +
      pos.slices + '/' + DATA.slices
    : dirOf(m) + ' ' + m.name + ' · Grade ' + m.grade + ' · ' + (m.agree || 0) + '/13 · paper';
  renderAgents(m); renderChart(m); renderFootprint(m); renderBuild(m); renderTM(m); renderFlow(m); renderWallet();
}
renderFocus(); drawRadar(); drawVortex();

/* ---------- Grade A/A+ popup ---------- */
const alertBg = $('alert-bg');
const dismissed = () => { try { return JSON.parse(store.get('routine-alert-dismissed') || '[]'); }
                          catch(e){ return []; } };
function beep(strong){
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.22, 0.44].forEach(off => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = strong ? 1180 : 880;
      g.gain.setValueAtTime(0.16, ctx.currentTime + off);
      g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + off + 0.2);
      o.connect(g); g.connect(ctx.destination);
      o.start(ctx.currentTime + off); o.stop(ctx.currentTime + off + 0.21);
    });
  } catch(e){}
}
function showAlerts(force){
  const seen = dismissed();
  const fresh = DATA.alerts.filter(s => force || !seen.includes(s.key));
  if (!fresh.length) return false;
  $('alert-list').innerHTML = fresh.map(s =>
    '<button type="button" class="alert-row" data-alert-select="' + esc(s.id) + '">' +
    '<span class="t"><span class="gradeA">Grade ' + esc(s.grade) + '</span> ' + esc(s.name) +
    ' <span style="color:' + (s.dir === 'LONG' ? '#0a7d4c' : '#c62f45') + '">' + s.dir +
    '</span></span><span class="d" style="display:block">Price ' + esc(s.price) + ' (' +
    (s.change >= 0 ? '+' : '') + s.change + '%) · score ' + (s.score >= 0 ? '+' : '') + s.score +
    ' · agents ' + s.agree + '/13<br>' +
    (s.entry ? 'Paper trade OPEN @ ' + esc(s.entry) + ' · SL ' + esc(s.sl) + ' · TP ' + esc(s.tp)
             : 'Decision: ' + esc(s.decision)) + '</span></button>').join('');
  $('alert-tz').textContent = tzLabel();
  alertBg.style.display = 'flex';
  if (navigator.vibrate) navigator.vibrate([200,90,200,90,320]);
  beep(fresh.some(s => s.grade === 'A+'));
  if (window.Notification && Notification.permission === 'granted'){
    fresh.forEach(s => new Notification('Grade ' + s.grade + ' ' + s.name + ' ' + s.dir,
      {body: 'Score ' + (s.score >= 0 ? '+' : '') + s.score + ' · ' + s.agree + '/13 agents · paper only'}));
  }
  return true;
}
$('alert-list').addEventListener('click', e => {
  const row = e.target.closest('[data-alert-select]');
  if (!row) return;
  alertBg.style.display = 'none';
  select(row.dataset.alertSelect, true);
  flushPendingNews();
});
$('alert-ok').addEventListener('click', () => {
  const seen = dismissed();
  DATA.alerts.forEach(s => { if (!seen.includes(s.key)) seen.push(s.key); });
  store.set('routine-alert-dismissed', JSON.stringify(seen.slice(-60)));
  alertBg.style.display = 'none';
  flushPendingNews();
});
$('alert-notify').addEventListener('click', () => {
  if (window.Notification) Notification.requestPermission().then(p => {
    $('alert-notify').textContent = p === 'granted' ? '🔔 Notifications ON' : '🔔 Notifications blocked';
  });
  beep(false);
});
$('bell').addEventListener('click', () => {
  beep(false);
  if (!showAlerts(true)) alert('No Grade A/A+ setup in the latest scan.');
});
if (!DATA.alerts.length) $('bell-badge').style.display = 'none';
showAlerts(false);

/* ---------- economic news (same section as Market Monitor) ---------- */
let NEWS = [];
let pendingNews = null;
function dayKeyInTZ(date){
  const opts = {year:'numeric', month:'2-digit', day:'2-digit'};
  if (TZ !== 'local') opts.timeZone = TZ;
  const parts = new Intl.DateTimeFormat('en-CA', opts).formatToParts(date);
  const get = t => (parts.find(p => p.type === t) || {}).value || '';
  return get('year') + '-' + get('month') + '-' + get('day');
}
async function loadNews(){
  const src = 'https://nfs.faireconomy.media/ff_calendar_thisweek.json';
  /* Fetch every source in parallel and merge, preferring whichever already
     carries the Actual value, so it appears as soon as any feed releases it. */
  const urls = [src + '?v=' + Date.now(),
        'https://api.allorigins.win/raw?url=' + encodeURIComponent(src + '?v=' + Date.now()),
        'https://shammashamza.github.io/market-monitor-bots/news.json?v=' + Date.now()];
  const tvDay = new Date(); tvDay.setUTCHours(0,0,0,0);
  const tvUrl = 'https://economic-calendar.tradingview.com/events?from=' +
    tvDay.toISOString() + '&to=' + new Date(tvDay.getTime() + 2*86400e3).toISOString() +
    '&countries=US';
  const results = await Promise.all(urls.map(async url => {
    try { const r = await fetch(url, {cache:'no-store'});
          if (r.ok){ const d = await r.json(); if (Array.isArray(d)) return d; } } catch(e){}
    return null;
  }));
  /* TradingView actuals land fastest after a release; merge them in. */
  for (const url of [tvUrl, 'https://api.allorigins.win/raw?url=' + encodeURIComponent(tvUrl)]){
    try {
      const r = await fetch(url, {cache:'no-store'});
      if (!r.ok) continue;
      const d = await r.json();
      const rows = (d && d.result) || [];
      if (rows.length){
        results.push(rows.map(e => ({
          title: e.title, date: e.date, country: 'USD',
          impact: e.importance >= 1 ? 'High' : e.importance === 0 ? 'Medium' : 'Low',
          actual: e.actual == null ? '' : String(e.actual),
          forecast: e.forecast == null ? '' : String(e.forecast),
          previous: e.previous == null ? '' : String(e.previous)
        })));
        break;
      }
    } catch(e){}
  }
  let data = null;
  const merged = {};
  for (const list of results){
    if (!list) continue;
    data = data || [];
    for (const e of list){
      const k = String(e.title).toLowerCase().replace(/[^a-z0-9]/g,'') + '|' +
        Math.round(new Date(e.date).getTime() / 60000);
      if (!merged[k]) merged[k] = e;
      else if ((merged[k].actual == null || merged[k].actual === '') &&
               e.actual != null && e.actual !== '') merged[k] = e;
    }
  }
  if (data) data = Object.values(merged);
  const el = $('newsEvents');
  if (!Array.isArray(data)){
    if (el) el.innerHTML = '<p class="news-empty">Calendar feed unavailable right now — ' +
      'check the ForexFactory calendar before trading around releases.</p>';
    return;
  }
  const now = Date.now();
  NEWS = data.filter(e => (e.impact === 'High' || e.impact === 'Medium') &&
        e.country === 'USD' && new Date(e.date).getTime() > now - 86400e3)
      .sort((a, b) => new Date(a.date) - new Date(b.date));
  renderNews(); checkNewsPopup();
}
function numVal(v){
  if (v == null || v === '') return NaN;
  return parseFloat(String(v).replace(/,/g, ''));
}
function renderNews(){
  const el = $('newsEvents'); if (!el) return;
  const now = Date.now(), today = dayKeyInTZ(new Date(now));
  const upcoming = NEWS.filter(e => dayKeyInTZ(new Date(e.date)) === today);
  if (!upcoming.length){
    el.innerHTML = '<p class="news-empty">No 🔴/🟠 USD news today. ' +
      'Quiet day for Gold &amp; Nasdaq.</p>';
    return;
  }
  const head = '<div class="news-head"><span class="news-time">Time</span>' +
    '<span class="news-cur">Cur.</span><span class="news-event">Event</span>' +
    '<span class="news-vals">Actual · Forecast · Prev.</span></div>';
  el.innerHTML = head + upcoming.map(e => {
    const t = new Date(e.date), mins = Math.round((t - now) / 60000);
    const cd = mins < 0 ? '✅ released'
      : mins < 60 ? 'in ' + mins + ' min'
      : 'in ' + Math.floor(mins / 60) + 'h ' + (mins % 60) + 'm';
    const dots = e.impact === 'High'
      ? '<span style="color:#e5484d">●●●</span>'
      : '<span style="color:#f76b15">●●</span><span style="opacity:.25">●</span>';
    const hot = (mins >= 0 && mins <= 30 && e.impact === 'High') ? ' hot' : '';
    const act = numVal(e.actual), fc = numVal(e.forecast);
    const actHtml = (e.actual == null || e.actual === '')
      ? '<b class="dim">—</b>'
      : '<b' + (!isNaN(act) && !isNaN(fc)
          ? ' style="color:' + (act >= fc ? '#0a9d5c' : '#e5484d') + '"' : '') + '>' +
        esc(e.actual) + '</b>';
    return '<div class="news-row2"><span class="news-time"><b class="num">' + fmtT(t) +
      '</b><br><small class="news-cd' + hot + '">' + cd + '</small></span>' +
      '<span class="news-cur">🇺🇸 ' + esc(e.country) + '</span>' +
      '<span class="news-event">' + dots + ' ' + esc(e.title) + '</span>' +
      '<span class="news-vals num"><small class="dim">Actual</small> ' + actHtml +
      ' <span class="dim">· <small>Forecast</small> ' + esc(e.forecast || '—') +
      ' · <small>Previous</small> ' + esc(e.previous || '—') + '</span></span></div>';
  }).join('');
}
function showNewsPopup(slot, mins, key){
  /* Grade A popup takes precedence: queue news until it is dismissed */
  if (alertBg.style.display === 'flex'){ pendingNews = {slot, mins, key}; return; }
  if (key) store.set(key, '1');
  $('news-pop-list').innerHTML = slot.events.map(x =>
    '<div class="news-pop-row"><div class="t">' + esc(x.title) + ' (USD)</div>' +
    '<div class="d">Forecast ' + esc(x.forecast || '—') + ' · Previous ' +
    esc(x.previous || '—') + '</div></div>').join('');
  $('news-pop-mins').textContent = mins + ' minutes';
  $('news-pop-time').textContent = fmtT(new Date(slot.date)) + ' ' + tzLabel();
  $('news-bg').style.display = 'flex';
  if (navigator.vibrate) navigator.vibrate([200,90,200,90,320]);
  beep(true);
  if (window.Notification && Notification.permission === 'granted'){
    new Notification('🗞️ High-impact news in ' + mins + ' min',
      {body: slot.events.map(x => x.title).join(', ') + ' (USD)'});
  }
}
function flushPendingNews(){
  if (!pendingNews) return;
  const p = pendingNews; pendingNews = null;
  showNewsPopup(p.slot, p.mins, p.key);
}
function checkNewsPopup(){
  const now = Date.now();
  /* group red-folder events by release time: ONE pop-up per stage per slot */
  const slots = {};
  for (const e of NEWS){
    if (e.impact !== 'High') continue;
    (slots[e.date] = slots[e.date] || []).push(e);
  }
  for (const date of Object.keys(slots)){
    const mins = Math.round((new Date(date).getTime() - now) / 60000);
    const stage = mins > 15 && mins <= 30 ? 30
                : mins > 5 && mins <= 15 ? 15
                : mins > 0 && mins <= 5 ? 5 : 0;
    if (!stage) continue;
    const key = 'routine-news-' + stage + '-' + date;
    if (store.get(key)) continue;
    showNewsPopup({date: date, events: slots[date]}, mins, key);
    return;
  }
}
$('news-ok').addEventListener('click', () => {
  $('news-bg').style.display = 'none';
  setTimeout(checkNewsPopup, 300); /* next slot, if one is also due */
});
loadNews();
/* Fast polling around releases: every 15s from 2 min before until the Actual
   lands (max 30 min after), otherwise every 60s. */
setInterval(() => {
  const now = Date.now();
  const hot = NEWS.some(e => {
    const t = new Date(e.date).getTime();
    return now >= t - 120e3 && now <= t + 1800e3 &&
           (e.actual == null || e.actual === '');
  });
  if (hot || now - (loadNews._last || 0) >= 60000){ loadNews._last = now; loadNews(); }
}, 15000);

(function(){var b=document.getElementById('settings-btn'),p=document.getElementById('settings-pop');
if(!b||!p)return;
b.addEventListener('click',function(e){e.stopPropagation();var o=p.classList.toggle('open');b.setAttribute('aria-expanded',o);});
document.addEventListener('click',function(e){if(!p.contains(e.target)){p.classList.remove('open');b.setAttribute('aria-expanded','false');}});
document.getElementById('tz').addEventListener('change',function(){p.classList.remove('open');b.setAttribute('aria-expanded','false');});})();

(function(){var b=document.getElementById('night-btn');if(!b)return;
function apply(on){document.body.classList.toggle('night',on);b.textContent=on?'\u2600\uFE0F':'\uD83C\uDF19';b.title=on?'Day mode':'Night mode';b.setAttribute('aria-label',b.title);}
var saved=null;try{saved=localStorage.getItem('routine-night');}catch(e){}
apply(saved==='1');
b.addEventListener('click',function(){var on=!document.body.classList.contains('night');apply(on);try{localStorage.setItem('routine-night',on?'1':'0');}catch(e){}});})();
</script><script>
if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js').catch(function(){});}
var deferredInstall=null;
window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();deferredInstall=e;document.getElementById('install-btn').style.display='';});
document.getElementById('install-btn').addEventListener('click',function(){
  if(deferredInstall){deferredInstall.prompt();deferredInstall.userChoice.then(function(){deferredInstall=null;document.getElementById('install-btn').style.display='none';});}
  else{alert('To install: open browser menu ⋮ / Share, then tap "Add to Home Screen" / "Install app".');}
});
if(/iphone|ipad|ipod/i.test(navigator.userAgent)&&!window.navigator.standalone){document.getElementById('install-btn').style.display='';}
window.addEventListener('appinstalled',function(){document.getElementById('install-btn').style.display='none';});
</script></body></html>
"""
