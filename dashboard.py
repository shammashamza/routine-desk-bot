"""Routine Desk dashboard — layout matched to Shammas's reference video:
light mint desk, header with routine/equity, RADAR left, AGENT ROOM centre-top,
ticker chart right, POSITION BUILD + EQUITY left, THE VORTEX centre with green
strands reaching into every panel, SETUP HEATMAP + NIGHT TAPE right,
THE WALLET and ROUTINE LOG full width below. Own branding, PAPER labelled,
every number from the paper bot's real state (no copied profit claims).
"""
import html, json
from datetime import datetime, timezone, timedelta

AGENT_COLORS = {"SCAN": "#2456e6", "FUND": "#7b3fe4", "BOOK": "#0a9d7a",
                "SKEPTIC": "#e63b4e", "SIZER": "#e67e22", "UNLOAD": "#16a34a", "TIME MACHINE": "#0891b2",
                "STRUCTURE": "#b45309", "REGIME": "#0f766e", "JOURNAL": "#9333ea",
                "CORRELATION": "#0369a1", "CANDLE": "#db2777", "SPREAD": "#65a30d"}


def esc(x):
    return html.escape(str(x))


def money(v, dec=2):
    return f"${v:,.{dec}f}"


def pf(v):
    """Price format: forex 5dp, JPY crosses 3dp, gold/indices 2dp."""
    return f"{v:,.5f}" if abs(v) < 10 else f"{v:,.3f}" if abs(v) < 1000 else f"{v:,.2f}"


def write_dashboard(desk, path):
    mk = desk["markets"]
    best = max(mk, key=lambda m: abs(m["score"])) if mk else None
    bal, start = desk["balance"], desk["start_balance"]
    mult = bal / start if start else 1
    wins, closed = desk["wins"], desk["closed"]
    losses = closed - wins
    open_pnl = sum((1 if p["side"] == "LONG" else -1) * (p.get("now", p["entry"]) - p["entry"]) * p["qty"]
                   for p in desk["open"])
    now = datetime.now(timezone.utc)
    def pnl_since(days):
        cut = now - timedelta(days=days)
        return sum(c["pnl"] for c in desk.get("closed_pnl", [])
                   if datetime.fromisoformat(c["t"]) >= cut)
    pnl24, pnl7, pnlall = pnl_since(1), pnl_since(7), bal - start

    eq = [e["v"] for e in desk["equity"]] or [start]
    def spark(vals, w, h, color="#0a9d5c"):
        if len(vals) < 2:
            vals = vals + vals
        lo, hi = min(vals), max(vals); rng = max(hi - lo, 0.01)
        pts = " ".join(f"{i/(len(vals)-1)*w:.0f},{h-4-(v-lo)/rng*(h-10):.0f}" for i, v in enumerate(vals))
        return (f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:{h}px">'
                f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/></svg>')

    # ---- agent room ----
    agent_rows, yes = "", 0
    if best:
        for v in best["votes"]:
            is_yes = v["vote"] in ("LONG", "SHORT")
            yes += 1 if is_yes else 0
            pill = "YES" if is_yes else ("VETO" if v["vote"] == "VETO" else "NO")
            col = AGENT_COLORS.get(v["agent"], "#333")
            agent_rows += f"""<div class="agent{' is-yes' if is_yes else ' is-veto' if pill=='VETO' else ''}">
              <span class="dot" style="background:{col}">{esc(v['agent'][0])}</span>
              <span class="aname" style="color:{col}">{esc(v['agent'])}<small title="{esc(v['reason'])}">{esc(v['reason'][:64])}</small></span>
              <span class="abar"><i style="width:{v['conf']}%;background:{col}"></i></span>
              <span class="pill {'yes' if is_yes else 'veto' if pill=='VETO' else 'no'}">{pill}</span></div>"""
    yes_pct = round(yes / 13 * 100) if best else 0
    in_trade = "IN TRADE" if desk["open"] else "WAITING"

    # ---- heatmap: ticker x (15m,1h,4h score, RSI dev, MACD sign, day chg) ----
    heat = ""
    for m in mk:
        cells = ""
        vals = [r["score"] for r in m["reads"]] + \
               [(r["rsi"] - 50) * 2 for r in m["reads"]] + \
               [60 if r["macd_hist"] > 0 else -60 for r in m["reads"]] + \
               [m["change_pct"] * 30, m["score"], m["score"] * 0.7]
        for s in vals:
            a = min(abs(s) / 100, 1) * 0.85 + 0.08
            bg = f"rgba(10,157,92,{a})" if s >= 0 else f"rgba(230,59,78,{a})"
            cells += f'<i style="background:{bg}" title="{s:+.0f}"></i>'
        heat += f'<div class="hrow"><span>{esc(m["name"])}</span><div class="hcells">{cells}</div></div>'

    # ---- night tape: biggest movers ----
    movers = sorted(mk, key=lambda m: -abs(m["change_pct"]))[:9]
    tape = "".join(
        f"""<div class="tape {'up' if m['change_pct']>=0 else 'down'}"><b>{esc(m['name'])}</b>
        <span>{m['change_pct']:+.2f}%</span><small>{pf(m['price'])}</small></div>""" for m in movers)

    # ---- position build ----
    if desk["open"]:
        p = desk["open"][0]
        build_title = f"{p['side']} {esc(p['name'])}"
        build_sub = f"{money(p['risk_usd'])} risk · paper · order {len(p['slices'])}/{len(p['slices'])}"
        bars = "".join(f'<i style="height:{18 + (i * 37) % 46}px"></i>' for i in range(48))
    elif best:
        build_title = f"{'LONG' if best['score']>0 else 'SHORT'} {esc(best['name'])} — waiting"
        build_sub = f"Grade {best['grade']} · needs A/A+ · order 0/{desk['rules']['slices']}"
        bars = "".join(f'<i class="dim" style="height:{12 + (i * 29) % 34}px"></i>' for i in range(48))
    else:
        build_title, build_sub, bars = "—", "no data", ""

    # ---- wallet positions ----
    if desk["open"]:
        wallet_rows = "".join(
            f"""<div class="wrow"><b class="wname">{esc(p['name'])}</b>
            <span class="side {'long' if p['side']=='LONG' else 'short'}">{p['side']}</span>
            <span class="wpx">@ {pf(p['entry'])}<small>SL {pf(p['sl'])} · TP {pf(p['tp'])}</small></span>
            <b class="rbadge {'pos' if p.get('r_now',0)>=0 else 'neg'}">{p.get('r_now',0):+.2f}R</b></div>"""
            for p in desk["open"])
    else:
        wallet_rows = '<div class="wrow dim">No open paper positions — desk is waiting for Grade A/A+</div>'

    # ---- routine log (initial text in Qatar time; JS converts on tz change) ----
    from zoneinfo import ZoneInfo
    log_rows = ""
    for l in reversed(desk["log"][-14:]):
        amt = f"${l['amt']:,.2f}" if "amt" in l else ""
        lt = datetime.fromisoformat(l["t"]).astimezone(ZoneInfo("Asia/Qatar")).strftime("%H:%M")
        kind = str(l.get('kind', 'SCAN')).upper()
        log_rows += f"""<div class="lrow"><span class="tz-time" data-t="{esc(l['t'])}">{lt}</span>
        <b class="kind k-{esc(kind.lower())}">{esc(kind)}</b><span class="grow">{esc(l['msg'])}</span><span class="lamt">{amt}</span></div>"""

    hist = [h["p"] for h in desk.get("price_history", {}).get(best["id"], [])] if best else []
    if len(hist) < 2 and best:
        hist = [best["day_low"], best["price"], best["day_high"], best["price"]]
    radar_pts = json.dumps([{"name": m["name"], "score": m["score"], "chg": m["change_pct"]} for m in mk])
    flow_data = json.dumps({
        "markets": len(mk), "focus": best["name"] if best else "-",
        "score": best["score"] if best else 0, "grade": best["grade"] if best else "-",
        "agree": best["agree"] if best else 0, "decision": best["decision"] if best else "NO TRADE",
        "news": desk["news_score"], "orders": desk.get("orders", 0),
        "slices": desk["rules"]["slices"], "balance": bal,
        "open": len(desk["open"]), "closed": closed, "vetoes": desk.get("skeptic_vetoes", 0),
        "scanned": desk.get("setups_scanned", 0)})
    a_setups = []
    for m in mk:
        if abs(m["score"]) >= 65:
            pos = next((p for p in desk["open"] if p["market"] == m["id"]), None)
            a_setups.append({"name": m["name"], "dir": "LONG" if m["score"] > 0 else "SHORT",
                             "price": pf(m["price"]), "score": m["score"], "grade": m["grade"],
                             "agree": m["agree"], "decision": m["decision"],
                             "change": round(m["change_pct"], 2),
                             "entry": pf(pos["entry"]) if pos else None,
                             "sl": pf(pos["sl"]) if pos else None,
                             "tp": pf(pos["tp"]) if pos else None,
                             "key": f"{m['id']}-{'L' if m['score']>0 else 'S'}-{m['grade']}-{desk['generated_at'][:10]}"})
    a_json = json.dumps(a_setups)
    tm = (best.get("tm") if best else None) or {}
    tm_json = json.dumps({"focus": focus_name if False else (best["name"] if best else "-"),
                          "fan": tm.get("fan", {}), "median": tm.get("median"),
                          "p10": tm.get("p10"), "p90": tm.get("p90"),
                          "ev": tm.get("ev_r"), "pwin": tm.get("p_win"),
                          "balance": bal})
    qatar_now = datetime.now(ZoneInfo("Asia/Qatar")).strftime("%H:%M") + " Qatar"
    focus_name = best["name"] if best else "—"
    building = f"{'BUILDING' if desk['open'] else 'WATCHING'} {focus_name}"
    # ---- KPI strip ----
    if best:
        bdir = "LONG" if best["score"] > 0 else "SHORT"
        grade_cls = "g-" + best["grade"].replace("+", "plus").lower()
        vetoed = any(v["vote"] == "VETO" for v in best["votes"])
        sizer_ok = any(v["agent"] == "SIZER" and v["vote"] in ("LONG", "SHORT") for v in best["votes"])
        if best["decision"] in ("LONG", "SHORT"):
            gate_txt, gate_cls, gate_why = f"TRADE · {best['decision']}", "gate-go", "Grade A/A+ · 9/13 votes · no veto · SIZER approved"
        else:
            reasons = []
            if abs(best["score"]) < 65:
                reasons.append(f"Grade {best['grade']} — below A")
            if best["agree"] < 9:
                reasons.append(f"votes {best['agree']}/13 < 9")
            if vetoed:
                reasons.append("Skeptic veto")
            if not sizer_ok:
                reasons.append("SIZER risk gate closed")
            gate_txt, gate_cls = "NO TRADE", "gate-wait"
            gate_why = " · ".join(reasons) or "waiting for Grade A/A+"
        kpi_best = (f'<b>{esc(best["name"])} <span class="{"up-t" if bdir=="LONG" else "down-t"}">{bdir}</span></b>'
                    f'<span class="grade {grade_cls}">Grade {esc(best["grade"])}</span>'
                    f'<small>score {best["score"]:+.0f} · {best["agree"]}/13 votes · {pf(best["price"])}</small>')
    else:
        gate_txt, gate_cls, gate_why, kpi_best = "NO TRADE", "gate-wait", "no market data", "<b>—</b><small>no scan yet</small>"
    open_names = " · ".join(f"{esc(p['name'])} {p['side']}" for p in desk["open"]) or "waiting for Grade A/A+"
    pnl_cls = "pos" if open_pnl >= 0 else "neg"
    pnl_txt = f"{'+' if open_pnl >= 0 else '-'}${abs(open_pnl):,.2f}"

    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Routine Desk — Paper Bot</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:linear-gradient(180deg,#e3f0e9,#d5e8dd);
color:#12211b;font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif;padding:10px}}
.wrap{{max-width:1520px;margin:0 auto}}
header{{display:flex;gap:16px;align-items:center;background:rgba(255,255,255,.55);
border:1px solid #bcd8c9;border-radius:16px;padding:10px 16px;flex-wrap:wrap}}
.logo{{display:flex;gap:10px;align-items:center}}
.face{{width:44px;height:44px;background:#101613;border-radius:12px;position:relative;flex:none}}
.face:before,.face:after{{content:'';position:absolute;top:16px;width:8px;height:13px;background:#fff;border-radius:4px;transform:rotate(18deg)}}
.face:before{{left:12px}}.face:after{{right:12px}}
.logo b{{font-size:20px;display:block;line-height:1}}.logo span{{color:#0a9d5c;font-weight:700;font-size:13px}}
.routine{{background:#fff;border:1px solid #cfe3d8;border-radius:12px;padding:7px 14px;display:flex;gap:22px;align-items:center}}
.routine small{{display:block;color:#7a948a;font-size:9px;letter-spacing:1.5px}}
.routine .bld{{color:#0a7d4c;font-weight:800;background:#dff5e9;padding:2px 8px;border-radius:6px}}
.head-r{{margin-left:auto;text-align:right}}
.big{{font-size:34px;font-weight:900;letter-spacing:-.5px;line-height:1}}
.chips span{{display:inline-block;padding:2px 9px;border-radius:7px;font-size:11px;font-weight:800;margin-left:5px;background:#e6f2ec}}
.chips .sim{{background:#fdeeda;color:#b96a00}}.chips .x{{background:#0a9d5c;color:#fff}}
.chips .w{{color:#0a7d4c}}.chips .l{{background:#fde3e7;color:#c62f45}}.chips .utc{{background:#101613;color:#fff}}
.grid{{display:grid;grid-template-columns:300px minmax(0,1fr) 300px;gap:10px;margin-top:10px;
grid-template-areas:"vortex agents chart" "build radar heat" "equity radar tape";
align-items:stretch}}
.grid>.panel{{height:100%;min-width:0}}
.a-radar{{grid-area:radar}}.a-agents{{grid-area:agents}}.a-chart{{grid-area:chart}}
.a-build{{grid-area:build}}.a-vortex{{grid-area:vortex}}.a-heat{{grid-area:heat}}
.a-equity{{grid-area:equity}}.a-tape{{grid-area:tape}}
.a-vortex,.a-radar{{display:flex;flex-direction:column}}
.a-vortex canvas,.a-radar canvas{{flex:1;object-fit:contain;width:100%}}
.panel{{background:#fff;border:1px solid #c9dfd2;border-radius:14px;padding:11px 13px;position:relative}}
.panel h3{{margin:0 0 8px;font-size:10px;letter-spacing:1.8px;color:#7a948a;font-weight:800;display:flex;justify-content:space-between}}
.live{{color:#0a9d5c}}.live:before{{content:'● ';font-size:8px}}
canvas{{width:100%;display:block}}
.agent{{display:flex;align-items:center;gap:9px;padding:4.5px 0;border-bottom:1px solid #eef4f0}}
.dot{{width:22px;height:22px;border-radius:50%;color:#fff;font-weight:800;font-size:11px;
display:flex;align-items:center;justify-content:center;flex:none}}
.aname{{font-weight:800;font-size:12px;width:42%;min-width:0}}
.aname small{{display:block;color:#7a948a;font-weight:500;font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.abar{{flex:1;height:5px;background:#e8f0eb;border-radius:4px;overflow:hidden}}
.abar i{{display:block;height:100%;border-radius:4px}}
.pill{{font-size:10px;font-weight:800;color:#9db8ac;width:38px;text-align:center}}
.pill.yes{{color:#0a7d4c}}.pill.veto{{color:#fff;background:#e63b4e;border-radius:6px;padding:2px 0}}
.afoot{{display:flex;justify-content:space-between;font-size:10px;color:#7a948a;padding-top:8px;letter-spacing:.6px}}
.afoot b{{color:#12211b}}
.build-t{{font-size:19px;font-weight:900;color:#0a7d4c}}
.build-s{{font-size:11px;color:#7a948a;margin-bottom:8px}}
.bars{{display:flex;align-items:flex-end;gap:2px;height:66px}}
.bars i{{flex:1;background:linear-gradient(180deg,#35c98a,#0a9d5c);border-radius:2px 2px 0 0}}
.bars i.dim{{background:#cfe3d8}}
.eq-big{{font-size:24px;font-weight:900;color:#0a7d4c}}.eq-x{{font-size:12px;color:#7a948a;margin-bottom:4px}}
.hrow{{display:flex;align-items:center;gap:7px;margin:2.5px 0}}
.hrow span{{width:44px;font-size:9px;font-weight:800;color:#5c7a6e;text-align:right}}
.hcells{{flex:1;display:grid;grid-template-columns:repeat(12,1fr);gap:2px}}
.hcells i{{height:13px;border-radius:2.5px}}
.tape-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}}
.tape{{border:1px solid #dcebe2;border-radius:9px;padding:7px 8px;background:#f4faf6}}
.tape b{{font-size:11px;display:block}}.tape span{{font-size:12px;font-weight:800}}
.tape small{{display:block;color:#7a948a;font-size:10px}}
.tape.up span{{color:#0a7d4c}}.tape.down span{{color:#c62f45}}
.wallet{{display:grid;grid-template-columns:1.5fr 1fr;gap:18px}}
.wnums{{display:flex;gap:34px;margin-bottom:8px}}
.wnums b{{font-size:25px;display:block;line-height:1.05}}
.wnums small{{color:#7a948a;font-size:10px}}
.wnums .green{{color:#0a9d5c}}
.wrow{{display:flex;gap:16px;font-size:12px;padding:4px 0;border-top:1px solid #eef4f0}}
.wrow .grow,.lrow .grow{{flex:1}}
.wside div{{display:flex;justify-content:space-between;font-size:12px;padding:5px 0;border-bottom:1px solid #eef4f0}}
.wside small{{color:#7a948a;letter-spacing:1px;font-size:10px}}
.wside b{{color:#0a7d4c}}
.up-t{{color:#0a7d4c;font-weight:800}}.down-t{{color:#c62f45;font-weight:800}}.dim{{color:#7a948a}}
.lrow{{display:flex;gap:16px;font-size:12px;padding:4.5px 0;border-bottom:1px solid #f0f5f2;color:#33514a}}
.lrow b{{width:52px;color:#12211b;font-size:11px}}
footer{{font-size:11px;color:#5c7a6e;padding:10px 4px;line-height:1.6}}
#alert-bg{{position:fixed;inset:0;background:rgba(8,30,22,.55);display:none;align-items:center;justify-content:center;z-index:99;padding:16px}}
#alert-card{{background:#fff;border-radius:18px;max-width:430px;width:100%;padding:22px;box-shadow:0 24px 60px rgba(0,0,0,.35);border-top:8px solid #0a9d5c;animation:pop .35s ease}}
@keyframes pop{{from{{transform:scale(.88);opacity:0}}to{{transform:scale(1);opacity:1}}}}
#alert-card h2{{margin:0 0 4px;font-size:24px}}
#alert-card .sub{{color:#7a948a;font-size:12px;margin-bottom:12px}}
.alert-row{{border:1px solid #dcebe2;border-radius:12px;padding:12px;margin-bottom:9px;background:#f4faf6}}
.alert-row .t{{font-size:19px;font-weight:900}}
.alert-row .d{{font-size:12.5px;color:#33514a;line-height:1.65}}
.gradeA{{background:#0a9d5c;color:#fff;padding:2px 9px;border-radius:7px;font-size:12px;vertical-align:2px}}
#alert-card button{{border:0;border-radius:10px;padding:11px 16px;font-weight:800;cursor:pointer;font-size:14px}}
#alert-ok{{background:#0a9d5c;color:#fff;flex:1}}
#alert-notify{{background:#e6f2ec;color:#0a7d4c}}
.tm-grid{{display:grid;grid-template-columns:1fr 260px;gap:16px;align-items:center}}
/* desktop alignment polish */
@media(min-width:981px){{
 header{{align-items:center}}
 .routine{{flex:1;justify-content:space-between;min-width:0}}
 .head-r{{flex:none}}
 .chips{{white-space:nowrap}}
 #tz{{max-width:112px}}
 .a-radar canvas{{margin-top:2px}}
 .a-chart svg{{width:100%}}
 .a-heat .hrow{{margin:3.5px 0}}
 .a-tape .tape{{min-height:64px}}
}}
img,svg,canvas{{max-width:100%}}canvas{{height:auto}}
html,body{{overflow-x:hidden}}
/* tablet */
@media(max-width:1180px){{.grid{{grid-template-columns:260px minmax(0,1fr) 260px}}}}
/* small tablet / large phone: single column, centre desk first */
@media(max-width:980px){{
 .grid{{grid-template-columns:minmax(0,1fr);
  grid-template-areas:"agents" "radar" "vortex" "chart" "build" "heat" "tape" "equity"}}
 .wallet{{grid-template-columns:1fr}}
 .tm-grid{{grid-template-columns:1fr}}
 header{{gap:10px}}.head-r{{margin-left:0;text-align:left}}
 .routine{{flex-wrap:wrap;gap:14px;width:100%}}
}}
/* phone */
@media(max-width:640px){{
 body{{padding:6px}}
 header{{padding:10px 12px;border-radius:13px}}
 .logo b{{font-size:18px}}.face{{width:38px;height:38px}}
 .big{{font-size:27px}}
 .chips span{{margin:3px 4px 0 0}}
 #tz{{max-width:118px}}#bell{{padding:6px 10px}}
 .panel{{padding:10px 11px;border-radius:12px}}
 .agent{{gap:7px}}.aname{{width:38%;font-size:11px}}
 .aname small{{font-size:9.5px}}
 .abar{{min-width:36px}}.pill{{width:32px}}
 .afoot{{flex-wrap:wrap;gap:6px}}
 .tape-grid{{grid-template-columns:repeat(3,1fr)}}
 .hrow span{{width:40px;font-size:8.5px}}
 .wnums{{gap:18px;flex-wrap:wrap}}.wnums b{{font-size:21px}}
 .wrow,.lrow{{flex-wrap:wrap;gap:6px 12px}}
 .lrow b{{width:44px}}
 #alert-card{{padding:17px}}#alert-card h2{{font-size:20px}}
 #alert-card button{{padding:12px 10px}}
 footer{{font-size:10.5px}}
}}
/* small phone */
@media(max-width:400px){{
 .tape-grid{{grid-template-columns:repeat(2,1fr)}}
 .routine{{gap:10px}}.big{{font-size:24px}}
 .aname{{width:34%}}
}}

/* ===== UI polish (2026-12-22): hierarchy, KPI strip, badges ===== */
:root{{--ink:#12211b;--mut:#6d8a7d;--line:#cfe3d8;--grn:#0a9d5c;--grn-d:#0a7d4c;--red:#c62f45;
 --shadow:0 1px 2px rgba(18,60,44,.05),0 10px 26px -14px rgba(18,60,44,.22)}}
body{{background:radial-gradient(1100px 480px at 50% -120px,rgba(255,255,255,.85),rgba(255,255,255,0) 60%),
 linear-gradient(180deg,#e6f2ec,#d3e7db 55%,#cfe6da);padding:14px 12px 8px;
 font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',sans-serif;
 -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}}
.wrap{{max-width:1520px}}
header{{background:rgba(255,255,255,.72);backdrop-filter:blur(14px) saturate(1.25);
 -webkit-backdrop-filter:blur(14px) saturate(1.25);border-color:rgba(255,255,255,.8);
 border-radius:18px;box-shadow:var(--shadow);padding:12px 18px}}
@media(min-width:641px){{header{{position:sticky;top:10px;z-index:60}}}}
.logo b{{font-size:21px;letter-spacing:-.3px}}
.routine{{background:rgba(255,255,255,.85);box-shadow:inset 0 0 0 1px #e3efe8}}
.big{{font-variant-numeric:tabular-nums}}
.chips span,.chips button,.chips select{{vertical-align:middle}}
#bell:hover{{background:#e6f2ec}}
button:focus-visible,select:focus-visible{{outline:2px solid var(--grn);outline-offset:2px}}
/* KPI strip */
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:10px}}
.kpi{{background:rgba(255,255,255,.88);border:1px solid rgba(255,255,255,.9);border-radius:16px;
 box-shadow:var(--shadow);padding:11px 15px;display:flex;flex-direction:column;gap:2px;min-width:0}}
.kpi>small:first-child{{font-size:9.5px;font-weight:800;letter-spacing:1.7px;color:var(--mut)}}
.kpi b{{font-size:21px;font-weight:900;letter-spacing:-.3px;line-height:1.15;font-variant-numeric:tabular-nums}}
.kpi small{{font-size:11px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.kof{{color:var(--mut);font-size:15px}}
.kdelta{{font-size:12px;font-weight:800;font-variant-numeric:tabular-nums}}
.kdelta.pos{{color:var(--grn-d)}}.kdelta.neg{{color:var(--red)}}
.grade{{display:inline-block;align-self:flex-start;padding:2px 9px;border-radius:7px;font-size:11px;font-weight:900}}
.g-aplus{{background:#067a45;color:#fff}}.g-a{{background:var(--grn);color:#fff}}
.g-b{{background:#fdeeda;color:#b96a00}}.g-c{{background:#eef2f0;color:#7a948a}}
.kpi.gate-go{{border-color:#9fd8bb;background:linear-gradient(180deg,#f0fbf4,#e2f6ea)}}
.kpi.gate-go b{{color:var(--grn-d)}}
.kpi.gate-wait b{{color:#b96a00}}
/* panels */
.panel{{border-color:rgba(255,255,255,.9);border-radius:18px;box-shadow:var(--shadow);padding:13px 15px}}
.panel h3{{font-size:10.5px;letter-spacing:2px;color:#5f7f70;align-items:center;
 padding-bottom:8px;border-bottom:1px solid #e7f1eb;margin-bottom:10px}}
.live{{display:inline-flex;align-items:center;gap:5px;background:#e6f6ee;color:var(--grn-d);
 padding:2px 8px;border-radius:20px;font-size:9px;letter-spacing:1.2px}}
.live:before{{content:'';width:6px;height:6px;border-radius:50%;background:var(--grn);
 animation:pulse 2s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:1;box-shadow:0 0 0 0 rgba(10,157,92,.45)}}
 50%{{opacity:.65;box-shadow:0 0 0 5px rgba(10,157,92,0)}}}}
@media(hover:hover) and (min-width:981px){{
 .panel{{transition:transform .18s ease,box-shadow .18s ease}}
 .panel:hover{{transform:translateY(-2px);
  box-shadow:0 2px 3px rgba(18,60,44,.06),0 18px 34px -16px rgba(18,60,44,.30)}}}}
/* agent room: 2 columns on wide screens */
.agents{{display:grid;grid-template-columns:minmax(0,1fr);column-gap:22px}}
@media(min-width:1240px){{.agents{{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}}}
.agent{{padding:5px 6px;border-radius:9px;border-bottom:1px solid #eef4f0;gap:8px}}
.agent.is-yes{{background:linear-gradient(90deg,rgba(10,157,92,.07),rgba(10,157,92,0) 70%)}}
.agent.is-veto{{background:linear-gradient(90deg,rgba(230,59,78,.10),rgba(230,59,78,0) 70%)}}
.aname{{flex:1 1 auto;width:auto;font-size:12.5px}}
.aname small{{font-size:10.5px}}
.abar{{flex:0 1 74px;min-width:34px;height:6px}}
.pill{{flex:none;width:40px;padding:3px 0;border-radius:7px;font-size:10px;letter-spacing:.6px}}
.pill.yes{{background:#dff5e9;color:var(--grn-d)}}
.pill.no{{background:#eef2f0;color:#93aca0}}
.pill.veto{{background:#e63b4e;color:#fff}}
.afoot{{font-size:10.5px;padding-top:10px}}
.a-chart{{display:flex;flex-direction:column}}
.a-chart svg{{flex:1;min-height:90px}}
/* build / equity / tape */
.build-t{{font-size:21px;letter-spacing:-.3px}}
.bars i{{border-radius:3px 3px 0 0}}
.eq-big{{font-size:27px;letter-spacing:-.4px;font-variant-numeric:tabular-nums}}
.tape{{border-radius:11px;background:linear-gradient(180deg,#fbfefc,#f0f8f3);border-color:#e0eee5}}
.tape span{{font-variant-numeric:tabular-nums}}
.hcells i{{border-radius:3px}}
/* wallet */
.wnums b{{font-variant-numeric:tabular-nums}}
.wrow{{align-items:center;gap:12px;padding:7px 2px}}
.wname{{font-size:13px;min-width:64px}}
.side{{font-size:10px;font-weight:900;letter-spacing:.8px;padding:3px 8px;border-radius:7px}}
.side.long{{background:#dff5e9;color:var(--grn-d)}}.side.short{{background:#fde3e7;color:var(--red)}}
.wpx{{flex:1;font-weight:700;font-variant-numeric:tabular-nums}}
.wpx small{{display:block;color:var(--mut);font-weight:500;font-size:10.5px}}
.rbadge{{font-variant-numeric:tabular-nums;padding:3px 9px;border-radius:8px;font-size:12.5px}}
.rbadge.pos{{background:#dff5e9;color:var(--grn-d)}}.rbadge.neg{{background:#fde3e7;color:var(--red)}}
.wside b{{font-variant-numeric:tabular-nums}}
/* log */
.lrow{{align-items:center;gap:12px;padding:5.5px 2px;border-radius:8px}}
.lrow:nth-child(even){{background:rgba(230,242,236,.45)}}
.lrow .tz-time{{font-variant-numeric:tabular-nums;color:var(--mut);font-weight:700;font-size:11px}}
.kind{{flex:none;width:58px;text-align:center;font-size:9.5px;font-weight:900;letter-spacing:.8px;
 padding:3px 0;border-radius:6px;background:#e6f2ec;color:#33514a}}
.k-opened,.k-open,.k-buy{{background:#dff5e9;color:var(--grn-d)}}
.k-closed,.k-close,.k-sell,.k-veto{{background:#fde3e7;color:var(--red)}}
.k-alert,.k-news{{background:#fdeeda;color:#b96a00}}
.lamt{{font-weight:800;font-variant-numeric:tabular-nums}}
/* responsive KPI + spacing */
@media(max-width:980px){{.kpis{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media(max-width:640px){{
 body{{padding:8px 6px 4px}}
 .kpis{{gap:7px;margin-top:8px}}
 .kpi{{padding:9px 11px;border-radius:13px}}
 .kpi b{{font-size:17px}}.kpi small{{font-size:10px}}
 .panel{{border-radius:14px;padding:11px 12px}}
 .agent{{padding:4.5px 2px}}
 .abar{{flex-basis:44px}}
 .pill{{width:34px}}
 .kind{{width:50px}}
 .lrow{{gap:8px}}
 .wname{{min-width:52px}}
}}
.lrow .grow,.wpx{{min-width:0}}
@media(max-width:640px){{
 .kpi small{{white-space:normal}}
 .wpx{{flex:1 1 130px}}
}}
@media(prefers-reduced-motion:reduce){{
 .live:before,#alert-card{{animation:none}}
 .panel{{transition:none}}
}}
</style></head><body><div class="wrap">
<header>
  <div class="logo"><div class="face"></div><div><b>Routine Bot</b><span>Routine Desk</span></div></div>
  <div class="routine">
    <div><small>ROUTINE</small><span class="bld">{esc(building)}</span></div>
    <div><small>LOOP</small><b>#{desk.get('loop',1)}/24</b></div>
    <div><small>ORDERS</small><b>{desk.get('orders',0):,}</b></div>
    <div><small>EQUITY</small>{spark(eq,90,26)}</div>
  </div>
  <div class="head-r"><div class="big">{money(bal)}</div>
    <div class="chips"><span class="sim">SIM · PAPER</span><span class="x">{mult:.2f}x</span>
    <span class="w">{wins} W</span><span class="l">{losses} L</span><button id="bell" title="A/A+ alerts" style="margin-left:5px;border:1px solid #cfe3d8;border-radius:7px;padding:3px 8px;font-size:12px;background:#fff;cursor:pointer">🔔</button><span class="utc" id="clock">{qatar_now}</span><select id="tz" aria-label="Time zone" style="margin-left:5px;border:1px solid #cfe3d8;border-radius:7px;padding:3px 6px;font-size:11px;font-weight:700;background:#fff;color:#12211b">
<option value="Asia/Qatar">🇶🇦 Qatar</option><option value="UTC">UTC</option>
<option value="Europe/London">🇬🇧 London</option><option value="America/New_York">🇺🇸 New York</option>
<option value="Asia/Dubai">🇦🇪 Dubai</option><option value="Asia/Karachi">🇵🇰 Karachi</option>
<option value="Asia/Kolkata">🇮🇳 India</option><option value="Asia/Singapore">🇸🇬 Singapore</option>
<option value="Australia/Sydney">🇦🇺 Sydney</option><option value="local">📱 Device local</option></select></div></div>
</header>

<div class="kpis">
  <div class="kpi"><small>PAPER BALANCE</small><b>{money(bal)}</b>
    <span class="kdelta {pnl_cls}">open PnL {pnl_txt}</span><small>{mult:.2f}x from {money(start)} start</small></div>
  <div class="kpi"><small>BEST SETUP</small>{kpi_best}</div>
  <div class="kpi {gate_cls}"><small>DECISION GATE</small><b>{gate_txt}</b><small>{esc(gate_why)}</small></div>
  <div class="kpi"><small>OPEN POSITIONS</small><b>{len(desk['open'])}<span class="kof"> / {desk['rules'].get('max_open',2)}</span></b>
    <small>{open_names}</small></div>
</div>

<div class="grid">
    <section class="panel a-radar"><h3>RADAR <span class="live">LIVE</span></h3>
      <canvas id="radar" width="560" height="430"></canvas></section>
    <section class="panel a-build"><h3>POSITION BUILD <span class="live">SIM</span></h3>
      <div class="build-t">{build_title}</div><div class="build-s">{esc(build_sub)}</div>
      <div class="bars">{bars}</div></section>
    <section class="panel a-equity"><h3>EQUITY <span class="live">SIM</span></h3>
      <div class="eq-big">{money(bal)}</div><div class="eq-x">{mult:.2f}x from {money(start)} paper start</div>
      {spark(eq,260,86)}</section>
    <section class="panel a-agents"><h3>AGENT ROOM · 13 VOTES PER SLICE <span class="live">LIVE</span></h3>
      <div class="agents">{agent_rows}</div>
      <div class="afoot"><span>SKEPTIC VETOES <b>{desk.get('skeptic_vetoes',0)}</b></span>
      <span>SETUPS SCANNED <b>{desk.get('setups_scanned',0):,}</b></span>
      <span><b>{yes_pct}%</b> YES · {in_trade}</span></div></section>
    <section class="panel a-vortex"><h3>THE VORTEX · 9,000 STRANDS <span class="live">LIVE</span></h3>
      <canvas id="vortex" width="900" height="760"></canvas>
      <div style="text-align:center;font-size:11px;color:#0a7d4c;font-weight:800;letter-spacing:1px">
      {esc(build_title)} · {esc(build_sub)}</div></section>
    <section class="panel a-chart"><h3>${esc(focus_name)} · CHART <span class="live">LIVE</span></h3>
      {spark(hist,260,110,'#2456e6')}
      <div style="font-size:11px;color:#7a948a">our fills {len(desk['open'][0]['slices']) if desk['open'] else 0}/{desk['rules']['slices']} ·
      {pf(best['price']) if best else ''} <span class="{'up-t' if best and best['change_pct']>=0 else 'down-t'}">{best['change_pct']:+.2f}%</span></div></section>
    <section class="panel a-heat"><h3>SETUP HEATMAP <span class="live">LIVE</span></h3>{heat}</section>
    <section class="panel a-tape"><h3>NIGHT TAPE <span class="live">SIM</span></h3>
      <div class="tape-grid">{tape}</div></section>
</div>

<section class="panel" style="margin-top:10px"><h3>⏳ TIME MACHINE · 2,000 SIMULATIONS × NEXT 20 TRADES <span class="live">SIM</span></h3>
  <div class="tm-grid">
  <canvas id="timemachine" width="1100" height="240"></canvas>
  <div id="tm-stats" style="font-size:13px;line-height:1.9;color:#33514a"></div></div>
  <div style="font-size:11px;color:#7a948a">Win probability is estimated from setup score strength — a simulation, not a proven win rate. 1% risk, 1.67R payoff, compounding.</div></section>

<section class="panel" style="margin-top:10px"><h3>DATA FLOW · SCAN → VOTE → GATE → BUILD → WALLET <span class="live">LIVE</span></h3>
  <canvas id="dataflow" width="1460" height="320"></canvas></section>

<section class="panel" style="margin-top:10px"><h3>THE WALLET · PAPER ACCOUNT · LAST 24H <span class="live">PAPER</span></h3>
  <div class="wallet"><div>
    <div class="wnums">
      <div><b>{desk.get('orders',0):,}</b><small>orders (slices)</small></div>
      <div><b class="green">{wins} / {closed}</b><small>closes green</small></div>
      <div><b class="green">{open_pnl:+,.2f}</b><small>open PnL $, {len(desk['open'])} positions</small></div>
    </div>{wallet_rows}</div>
    <div class="wside">
      <div><small>24H PNL</small><b>{pnl24:+,.2f}</b></div>
      <div><small>7D PNL</small><b>{pnl7:+,.2f}</b></div>
      <div><small>ALL-TIME</small><b>{pnlall:+,.2f}</b></div>
      <div><small>ACCOUNT</small><b style="color:#12211b">{money(bal)}</b></div>
    </div></div></section>

<section class="panel" style="margin-top:10px"><h3>ROUTINE BOT · ROUTINE LOG <span class="live">SIM</span></h3>
  {log_rows}</section>

<div id="alert-bg"><div id="alert-card" role="alertdialog" aria-label="Grade A setup alert">
<h2>🚨 Grade A/A+ Setup</h2><div class="sub">Routine Desk · paper only · <span class="tz-time" data-t="{esc(desk['generated_at'])}"></span> <span id="alert-tz"></span></div>
<div id="alert-list"></div>
<div style="display:flex;gap:9px;margin-top:6px">
<button id="alert-notify">🔔 Enable notifications</button>
<button id="alert-ok">Got it</button></div>
<div style="font-size:11px;color:#7a948a;margin-top:9px">Dismissed setups won't pop up again today. A new A, or an upgrade to A+, will.</div>
</div></div>

<footer>Generated <span class="tz-time" data-t="{esc(desk['generated_at'])}" data-full="1">{esc(desk['generated_at'])}</span> · Universe: Gold, Nasdaq (US100), S&P 500 + forex EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD, EURGBP, EURJPY, GBPJPY
(TradingView scanner) + RSS headlines. Paper only: $100 start, 1% risk, Grade A/A+ + 9/13 votes + no veto, max 2 open / 2 per day.
BOOK is a labelled liquidity proxy, not a real order book. Simulated/paper results do not guarantee profit.</footer>
</div>
<script>
const pts={radar_pts};
const store={{get(k){{try{{return localStorage.getItem(k);}}catch(e){{return null;}}}},
 set(k,v){{try{{localStorage.setItem(k,v);}}catch(e){{}}}}}};
const tzSel=document.getElementById('tz');
let TZ=store.get('routine-tz')||'Asia/Qatar';
if(![...tzSel.options].some(o=>o.value===TZ))TZ='Asia/Qatar';
tzSel.value=TZ;
function fmtT(date,full){{const opts={{hour:'2-digit',minute:'2-digit',hour12:false}};
 if(full){{opts.day='2-digit';opts.month='short';opts.year='numeric';opts.second='2-digit';}}
 if(TZ!=='local')opts.timeZone=TZ;
 return new Intl.DateTimeFormat('en-GB',opts).format(date);}}
function tzLabel(){{if(TZ==='local')return Intl.DateTimeFormat().resolvedOptions().timeZone.split('/').pop().replace('_',' ');
 return TZ.split('/').pop().replace('_',' ');}}
function clock(){{document.getElementById('clock').textContent=fmtT(new Date())+' '+tzLabel();
 document.querySelectorAll('.tz-time').forEach(el=>{{el.textContent=fmtT(new Date(el.dataset.t),el.dataset.full);}});}}
tzSel.addEventListener('change',()=>{{TZ=tzSel.value;store.set('routine-tz',TZ);clock();}});
clock();setInterval(clock,20000);
// RADAR sweep
const rc=document.getElementById('radar'),rx=rc.getContext('2d');let ra=0;
function radar(){{ra+=0.012;const cx=280,cy=215,R=195;rx.clearRect(0,0,560,430);
 [0.33,0.66,1].forEach(f=>{{rx.beginPath();rx.strokeStyle='rgba(10,157,92,.25)';
  rx.arc(cx,cy,R*f,0,7);rx.stroke();}});
 rx.beginPath();rx.strokeStyle='rgba(10,157,92,.25)';rx.moveTo(cx-R,cy);rx.lineTo(cx+R,cy);
 rx.moveTo(cx,cy-R);rx.lineTo(cx,cy+R);rx.stroke();
 const g=rx.createConicGradient?null:null;
 rx.beginPath();rx.moveTo(cx,cy);rx.arc(cx,cy,R,ra,ra+0.55);rx.closePath();
 rx.fillStyle='rgba(10,157,92,.20)';rx.fill();
 rx.beginPath();rx.strokeStyle='#0a9d5c';rx.lineWidth=2;rx.moveTo(cx,cy);
 rx.lineTo(cx+Math.cos(ra+0.55)*R,cy+Math.sin(ra+0.55)*R);rx.stroke();rx.lineWidth=1;
 pts.forEach((p,i)=>{{const ang=i/pts.length*Math.PI*2+0.4,rad=R*(1-Math.min(Math.abs(p.score),100)/130);
  const px=cx+Math.cos(ang)*rad,py=cy+Math.sin(ang)*rad;
  rx.beginPath();rx.fillStyle=p.score>=0?'#0a9d5c':'#e63b4e';rx.arc(px,py,4.5,0,7);rx.fill();
  rx.fillStyle='#5c7a6e';rx.font='11px sans-serif';rx.textAlign='center';rx.fillText(p.name,px,py-8);}});
 requestAnimationFrame(radar);}}radar();
// THE VORTEX: fuzzy green strands + tentacles to panel edges + bot face
const vc=document.getElementById('vortex'),vx=vc.getContext('2d');let vt=0;
const strands=[];for(let i=0;i<900;i++){{strands.push({{a:Math.random()*Math.PI*2,
 r:30+Math.pow(Math.random(),0.6)*215,l:26+Math.random()*70,s:(Math.random()-0.5)*0.004,
 o:0.05+Math.random()*0.30}});}}
function vortex(){{vt+=1;const cx=450,cy=380;vx.clearRect(0,0,900,760);
 // tentacles reaching out to the panels
 const tips=[[30,60],[870,40],[40,700],[860,690],[450,16],[120,380],[790,360],[450,745]];
 tips.forEach((tip,i)=>{{const wob=Math.sin(vt*0.02+i*1.7)*26;
  vx.beginPath();vx.strokeStyle='rgba(8,140,80,.75)';vx.lineWidth=5;
  vx.moveTo(cx,cy);vx.bezierCurveTo(cx+(tip[0]-cx)*0.35,cy+(tip[1]-cy)*0.1+wob,
   cx+(tip[0]-cx)*0.7,cy+(tip[1]-cy)*0.75-wob,tip[0],tip[1]);vx.stroke();}});
 vx.lineWidth=1;
 strands.forEach(s=>{{s.a+=s.s;const x1=cx+Math.cos(s.a)*s.r,y1=cy+Math.sin(s.a)*s.r*0.82;
  const x2=cx+Math.cos(s.a+0.35)*(s.r+s.l),y2=cy+Math.sin(s.a+0.35)*(s.r+s.l)*0.82;
  vx.beginPath();vx.strokeStyle='rgba(10,160,95,'+s.o+')';
  vx.moveTo(x1,y1);vx.quadraticCurveTo(cx+Math.cos(s.a+0.18)*(s.r+s.l*0.6),
   cy+Math.sin(s.a+0.18)*(s.r+s.l*0.6)*0.82,x2,y2);vx.stroke();}});
 // glow + face
 const g=vx.createRadialGradient(cx,cy,4,cx,cy,120);
 g.addColorStop(0,'rgba(220,255,238,.95)');g.addColorStop(1,'rgba(10,200,130,0)');
 vx.fillStyle=g;vx.beginPath();vx.arc(cx,cy,120,0,7);vx.fill();
 vx.fillStyle='#101613';const fw=92,fh=78;
 vx.beginPath();vx.roundRect(cx-fw/2,cy-fh/2,fw,fh,20);vx.fill();
 vx.fillStyle='#fff';
 [[-20,-6],[16,-6]].forEach(e=>{{vx.save();vx.translate(cx+e[0],cy+e[1]);vx.rotate(0.32);
  vx.beginPath();vx.roundRect(-6,-14,12,28,6);vx.fill();vx.restore();}});
 requestAnimationFrame(vortex);}}vortex();

// DATA FLOW chart: market data + news -> agents -> gate -> slices -> wallet
const FLOW={flow_data};
const fc=document.getElementById('dataflow'),fx=fc.getContext('2d');let ft=0;
const trade=FLOW.decision!=='NO TRADE';
const nodes=[
 {{x:30,y:70,w:200,h:86,t:'MARKET DATA',c:'#2456e6',l:[FLOW.markets+' markets · Gold/Nasdaq/SPX/FX','TradingView 15m · 1h · 4h','focus '+FLOW.focus+' score '+(FLOW.score>=0?'+':'')+FLOW.score]}},
 {{x:30,y:196,w:200,h:86,t:'NEWS / FUND',c:'#7b3fe4',l:['RSS headlines','sentiment '+(FLOW.news>=0?'+':'')+FLOW.news,'feeds FUND agent']}},
 {{x:330,y:130,w:220,h:96,t:'AGENT ROOM',c:'#0a9d7a',l:['SCAN · FUND · BOOK','13 AGENTS VOTING',FLOW.agree+'/13 YES on '+FLOW.focus]}},
 {{x:650,y:130,w:220,h:96,t:'DECISION GATE',c:trade?'#0a9d5c':'#e67e22',l:['Grade A/A+ · 9/13 votes','Skeptic no veto','→ '+FLOW.decision+' (Grade '+FLOW.grade+')']}},
 {{x:970,y:130,w:220,h:96,t:'POSITION BUILD',c:trade?'#0a9d5c':'#9db8ac',l:[FLOW.slices+' micro-slices','1% risk · SL 1.5xATR','TP 2.5xATR · BE +1R']}},
 {{x:1240,y:130,w:190,h:96,t:'WALLET + LOG',c:'#101613',l:['$'+FLOW.balance.toFixed(2)+' paper',FLOW.open+' open · '+FLOW.closed+' closed',FLOW.orders+' slice orders']}}];
const links=[[0,2],[1,2],[2,3],[3,4],[4,5]];
function rr(x,y,w,h,r){{fx.beginPath();fx.roundRect(x,y,w,h,r);}}
function dataflow(){{ft+=1;fx.clearRect(0,0,1460,320);
 // return loop: NO TRADE -> rescan
 fx.beginPath();fx.strokeStyle=trade?'rgba(10,157,92,.25)':'rgba(230,126,34,.65)';
 fx.lineWidth=2;fx.setLineDash([7,7]);fx.lineDashOffset=-ft*0.6;
 fx.moveTo(760,226);fx.bezierCurveTo(760,300,130,300,130,162);fx.stroke();fx.setLineDash([]);
 fx.fillStyle='#b96a00';fx.font='700 13px sans-serif';fx.textAlign='center';
 fx.fillText(trade?'trade open — monitoring TP / SL / breakeven':'NO TRADE → loop back and rescan · setups scanned '+FLOW.scanned+' · skeptic vetoes '+FLOW.vetoes,445,312);
 links.forEach(function(L,li){{const a=nodes[L[0]],b=nodes[L[1]];
  const x1=a.x+a.w,y1=a.y+a.h/2,x2=b.x,y2=b.y+b.h/2;
  const active=li<3||trade;
  fx.beginPath();fx.strokeStyle=active?'rgba(10,157,92,.75)':'rgba(157,184,172,.6)';
  fx.lineWidth=active?3:2;fx.moveTo(x1,y1);
  fx.bezierCurveTo(x1+45,y1,x2-45,y2,x2,y2);fx.stroke();
  // arrow head
  fx.beginPath();fx.fillStyle=active?'#0a9d5c':'#9db8ac';
  fx.moveTo(x2,y2);fx.lineTo(x2-10,y2-5);fx.lineTo(x2-10,y2+5);fx.closePath();fx.fill();
  // moving data packets
  for(let k=0;k<3;k++){{const p=((ft*0.006)+(k/3)+(li*0.13))%1;
   const mx=Math.pow(1-p,3)*x1+3*Math.pow(1-p,2)*p*(x1+45)+3*(1-p)*p*p*(x2-45)+p*p*p*x2;
   const my=Math.pow(1-p,3)*y1+3*Math.pow(1-p,2)*p*y1+3*(1-p)*p*p*y2+p*p*p*y2;
   fx.beginPath();fx.fillStyle=active?'#0a9d5c':'#c4d8cd';fx.arc(mx,my,4.5,0,7);fx.fill();}}}});
 nodes.forEach(function(n){{rr(n.x,n.y,n.w,n.h,13);
  fx.fillStyle='#f4faf6';fx.fill();fx.strokeStyle=n.c;fx.lineWidth=2;fx.stroke();
  fx.beginPath();fx.fillStyle=n.c;fx.arc(n.x+17,n.y+19,6,0,7);fx.fill();
  fx.fillStyle='#12211b';fx.font='800 15px sans-serif';fx.textAlign='left';
  fx.fillText(n.t,n.x+30,n.y+24);
  fx.font='12.5px sans-serif';fx.fillStyle='#5c7a6e';
  n.l.forEach(function(line,i){{fx.fillText(line,n.x+14,n.y+50+i*17);}});}});
 requestAnimationFrame(dataflow);}}dataflow();

// A/A+ POP-UP ALERTS (sound + vibration after first tap, like Market Monitor)
const A_SETUPS={a_json};
const alertBg=document.getElementById('alert-bg');
function dismissed(){{try{{return JSON.parse(store.get('routine-alert-dismissed')||'[]');}}catch(e){{return [];}}}}
function beep(strong){{try{{const ctx=new (window.AudioContext||window.webkitAudioContext)();
 [0,0.22,0.44].forEach(function(off,i){{const o=ctx.createOscillator(),g=ctx.createGain();
  o.frequency.value=strong?1180:880;g.gain.setValueAtTime(0.16,ctx.currentTime+off);
  g.gain.exponentialRampToValueAtTime(0.001,ctx.currentTime+off+0.2);
  o.connect(g);g.connect(ctx.destination);o.start(ctx.currentTime+off);o.stop(ctx.currentTime+off+0.21);}});}}catch(e){{}}}}
function showAlerts(force){{const seen=dismissed();
 const fresh=A_SETUPS.filter(s=>force||!seen.includes(s.key));
 if(!fresh.length)return false;
 document.getElementById('alert-list').innerHTML=fresh.map(s=>
  '<div class="alert-row"><div class="t"><span class="gradeA">Grade '+s.grade+'</span> '+s.name+
  ' <span style="color:'+(s.dir==='LONG'?'#0a7d4c':'#c62f45')+'">'+s.dir+'</span></div>'+
  '<div class="d">Price '+s.price+' ('+(s.change>=0?'+':'')+s.change+'%) · score '+(s.score>=0?'+':'')+s.score+
  ' · agents '+s.agree+'/13 YES<br>'+(s.entry?('Paper trade OPEN @ '+s.entry+' · SL '+s.sl+' · TP '+s.tp):'Decision: '+s.decision)+'</div></div>').join('');
 document.getElementById('alert-tz').textContent=tzLabel();
 alertBg.style.display='flex';
 if(navigator.vibrate)navigator.vibrate([200,90,200,90,320]);
 beep(fresh.some(s=>s.grade==='A+'));
 if(window.Notification&&Notification.permission==='granted'){{
  fresh.forEach(s=>new Notification('Grade '+s.grade+' '+s.name+' '+s.dir,
   {{body:'Score '+(s.score>=0?'+':'')+s.score+' · '+s.agree+'/13 agents · paper only'}}));}}
 return true;}}
document.getElementById('alert-ok').addEventListener('click',function(){{
 const seen=dismissed();A_SETUPS.forEach(s=>{{if(!seen.includes(s.key))seen.push(s.key);}});
 store.set('routine-alert-dismissed',JSON.stringify(seen.slice(-60)));
 alertBg.style.display='none';}});
document.getElementById('alert-notify').addEventListener('click',function(){{
 if(window.Notification)Notification.requestPermission().then(function(p){{
  document.getElementById('alert-notify').textContent=p==='granted'?'🔔 Notifications ON':'🔔 Notifications blocked';}});
 beep(false);}});
document.getElementById('bell').addEventListener('click',function(){{beep(false);
 if(!showAlerts(true))alert('No Grade A/A+ setup in the latest scan.');}});
showAlerts(false);
// TIME MACHINE fan chart
const TM={tm_json};
(function(){{const c=document.getElementById('timemachine');if(!c||!TM.fan.median)return;
 const x=c.getContext('2d'),W=1100,H=240,pad=46;
 const all=TM.fan.p10.concat(TM.fan.p90);let lo=Math.min.apply(null,all),hi=Math.max.apply(null,all);
 const rng=Math.max(hi-lo,1);lo-=rng*0.08;hi+=rng*0.08;
 const X=i=>pad+i/(TM.fan.median.length-1)*(W-pad-16);
 const Y=v=>H-26-(v-lo)/(hi-lo)*(H-48);
 // fan band p10-p90
 x.beginPath();TM.fan.p90.forEach((v,i)=>i?x.lineTo(X(i),Y(v)):x.moveTo(X(i),Y(v)));
 for(let i=TM.fan.p10.length-1;i>=0;i--)x.lineTo(X(i),Y(TM.fan.p10[i]));
 x.closePath();x.fillStyle='rgba(8,145,178,.16)';x.fill();
 function line(vals,color,width){{x.beginPath();vals.forEach((v,i)=>i?x.lineTo(X(i),Y(v)):x.moveTo(X(i),Y(v)));
  x.strokeStyle=color;x.lineWidth=width;x.stroke();x.lineWidth=1;}}
 line(TM.fan.p90,'rgba(8,145,178,.55)',1.5);line(TM.fan.p10,'rgba(230,59,78,.55)',1.5);
 line(TM.fan.median,'#0891b2',3);
 // start balance dashed
 x.beginPath();x.setLineDash([6,6]);x.strokeStyle='rgba(90,120,110,.6)';
 x.moveTo(pad,Y(TM.balance));x.lineTo(W-16,Y(TM.balance));x.stroke();x.setLineDash([]);
 x.fillStyle='#5c7a6e';x.font='12px sans-serif';x.textAlign='left';
 x.fillText('$'+hi.toFixed(0),6,18);x.fillText('$'+lo.toFixed(0),6,H-28);
 x.fillText('now',pad-8,H-8);x.fillText('20 trades →',W-92,H-8);
 x.fillStyle='#0891b2';x.font='800 13px sans-serif';
 x.fillText('median $'+TM.median.toFixed(2),X(20)-118,Y(TM.median)-10);
 document.getElementById('tm-stats').innerHTML=
  '<b style="font-size:17px;color:#0891b2">⏳ '+TM.focus+'</b><br>'+
  'Median <b>$'+TM.median.toFixed(2)+'</b><br>'+
  '10th percentile <b>$'+TM.p10.toFixed(2)+'</b><br>'+
  '90th percentile <b>$'+TM.p90.toFixed(2)+'</b><br>'+
  'Est. win prob <b>'+Math.round(TM.pwin*100)+'%</b> · EV <b>'+(TM.ev>=0?'+':'')+TM.ev.toFixed(2)+'R</b>/trade';
}})();
</script></body></html>"""
    open(path, "w").write(doc)
    return path
