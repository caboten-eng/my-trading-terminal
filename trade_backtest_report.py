#!/usr/bin/env python3
"""Generate offline HTML results report from the trade backtest CSV/JSON files."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

OUT = Path("results/trade_backtest")


def main():
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    equity = pd.read_csv(OUT / "equity.csv")
    trades = pd.read_csv(OUT / "trades.csv")
    equity["date"] = pd.to_datetime(equity["date"])
    equity["year"] = equity["date"].dt.year
    yearly = equity.groupby("year")["equity_usd"].last()
    previous = yearly.shift(1)
    previous.iloc[0] = summary["initial_usd"]
    annual = [{"year": int(y), "return_pct": round(100 * (float(v) / float(previous.loc[y]) - 1), 2)}
              for y, v in yearly.items()]
    sampled = equity.iloc[::max(1, len(equity) // 750)]
    if sampled.index[-1] != equity.index[-1]:
        sampled = pd.concat([sampled, equity.iloc[-1:]])
    series = [{"date": str(row.date.date()), "value": float(row.equity_usd)}
              for row in sampled.itertuples()]
    transactions = trades.where(pd.notna(trades), None).to_dict("records")
    data = json.dumps(dict(summary=summary, annual=annual, series=series, trades=transactions),
                      ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    (OUT / "dashboard.json").write_text(data, encoding="utf-8")
    page = r'''<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>My Trading Terminal | 売買バックテスト</title>
<style>
*{box-sizing:border-box}body{background:#101827;color:#e6ecf4;font:14px system-ui,sans-serif;margin:auto;max-width:1100px;padding:30px 18px}
h1{font-size:25px}h2{font-size:19px;margin-top:0}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px}
.metric,.panel{background:#182538;border:1px solid #35455c;border-radius:12px;padding:17px;margin:12px 0}
.metric small{display:block;color:#a4b5c9;margin-bottom:10px}.metric b{font-size:22px}
.muted{color:#a4b5c9}.scroll{max-height:460px;overflow:auto}
table{border-collapse:collapse;width:100%;font-size:12px}th,td{padding:10px;border-bottom:1px solid #35455c;white-space:nowrap;text-align:right}
th:first-child,td:first-child{text-align:left}th{position:sticky;top:0;background:#182538}
svg{width:100%;height:300px;display:block}input{background:#0d1522;color:#e6ecf4;border:1px solid #52627b;border-radius:8px;padding:9px}
.green{color:#63d6b1}.red{color:#ff9999}
</style></head><body>
<h1>My Trading Terminal | 売買バックテスト</h1>
<p class="muted">200日線上抜け戦略（試作版）・米国株・USD建て</p>
<section class="metrics" id="metrics"></section>
<section class="panel"><h2>資産推移</h2><svg id="curve" viewBox="0 0 1000 300" preserveAspectRatio="none"></svg><p class="muted">現金＋保有株の時価評価額。ドル建て。</p></section>
<section class="panel"><h2>年別リターン</h2><div class="scroll"><table><thead><tr><th>年</th><th>年間騰落率</th></tr></thead><tbody id="annual"></tbody></table></div></section>
<section class="panel"><h2>決済済み売買履歴</h2><p><input id="filter" placeholder="銘柄コードで絞り込み"><span class="muted"> 最新500件を表示</span></p>
<div class="scroll"><table><thead><tr><th>銘柄</th><th>購入日</th><th>売却日</th><th>購入価格</th><th>売却価格</th><th>損益 USD</th><th>損益 %</th><th>売却理由</th></tr></thead><tbody id="trades"></tbody></table></div></section>
<section class="panel"><h2>検証上の注意</h2><p>現在のS&amp;P500構成銘柄と現在の監視銘柄を過去に遡って検証しているため、生存者バイアスがある。上場廃止銘柄を含まず、各時点の当時の構成銘柄も再現していない。調整後の日足OHLCによる売買価格の近似、税・為替の未考慮などの制限がある。投資判断の根拠として単独で使わないこと。</p></section>
<script type="application/json" id="data">__DATA__</script>
<script>
const d=JSON.parse(document.getElementById('data').textContent),s=d.summary;
const fmt=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:2});
const pct=x=>(x>=0?'+':'')+Number(x).toFixed(2)+'%';
const m=[['期間',s.start+' ～ '+s.end],['銘柄数',fmt(s.universe_downloaded)],
['累積リターン',pct(s.total_return_pct)],['CAGR',pct(s.cagr_pct)],
['最大ドローダウン',pct(s.max_drawdown_pct)],['勝率',s.win_rate_pct===null?'--':pct(s.win_rate_pct)],
['確定売買回数',fmt(s.closed_trades)],['最終評価額','$'+fmt(s.final_equity_usd)],
['SPY価格騰落率',pct(s.spy_price_return_pct)]];
function node(tag,text,cls){const e=document.createElement(tag);e.textContent=String(text);if(cls)e.className=cls;return e}
for(const [label,value] of m){let box=node('div','', 'metric');box.append(node('small',label),node('b',value));document.getElementById('metrics').append(box)}
for(const y of d.annual){let tr=document.createElement('tr');tr.append(node('td',y.year),node('td',pct(y.return_pct),y.return_pct<0?'red':'green'));document.getElementById('annual').append(tr)}
const svg=document.getElementById('curve'),vals=d.series.map(x=>x.value),lo=Math.min(...vals),hi=Math.max(...vals),range=hi-lo||1;
const ns='http://www.w3.org/2000/svg';
function line(x1,y1,x2,y2,color,w){let e=document.createElementNS(ns,'line');for(const [k,v] of Object.entries({x1,y1,x2,y2,stroke:color,'stroke-width':w}))e.setAttribute(k,v);svg.append(e)}
for(let i=0;i<5;i++){let y=15+i*66;line(70,y,990,y,'#35455c',1);let t=document.createElementNS(ns,'text');t.setAttribute('x',0);t.setAttribute('y',y+4);t.setAttribute('fill','#a4b5c9');t.textContent='$'+Math.round((hi-(hi-lo)*i/4)/1000)+'k';svg.append(t)}
let points=d.series.map((p,i)=>(70+920*i/Math.max(1,d.series.length-1))+','+(15+(hi-p.value)/range*264)).join(' ');
let path=document.createElementNS(ns,'polyline');path.setAttribute('points',points);path.setAttribute('fill','none');path.setAttribute('stroke','#60b7ed');path.setAttribute('stroke-width','2');svg.append(path);
const trades=d.trades.slice().reverse(),body=document.getElementById('trades');
function render(){body.replaceChildren();let q=document.getElementById('filter').value.trim().toUpperCase();
for(const t of trades.filter(x=>!q||String(x.symbol).toUpperCase().includes(q)).slice(0,500)){let tr=document.createElement('tr');
const cells=[t.symbol,t.entry_date,t.exit_date,fmt(t.entry_price),fmt(t.exit_price),fmt(t.pnl_usd),pct(t.return_pct),t.reason];
cells.forEach((x,i)=>tr.append(node('td',x,i===5||i===6?(Number(t.pnl_usd)<0?'red':'green'):'')));body.append(tr)}}
document.getElementById('filter').addEventListener('input',render);render();
</script></body></html>''';
    (OUT / "report.html").write_text(page.replace("__DATA__", data), encoding="utf-8")
    print("Wrote", OUT / "report.html")


if __name__ == "__main__":
    main()
