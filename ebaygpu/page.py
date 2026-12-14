"""Static HTML price page built from the daily rollups."""
import html
import os
import tempfile
from datetime import datetime, timedelta, timezone

from . import catalog

CONDS = ("used", "new")


def rows(db, days=30):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    out = {}
    for model, cond, lo, hi, sold in db.execute(
            "SELECT model, cond, MIN(median), MAX(median), SUM(sold_n) FROM daily "
            "WHERE day >= ? GROUP BY model, cond", (since,)):
        cur = db.execute("SELECT median, n FROM daily WHERE model=? AND cond=? "
                         "ORDER BY day DESC LIMIT 1", (model, cond)).fetchone()
        out[(model, cond)] = dict(now=cur[0], n=cur[1], lo=lo, hi=hi, sold=sold or 0)
    return out


def _money(v):
    return f"${v:,.0f}" if v else "&ndash;"


def render(db, days=30):
    data = rows(db, days)
    last = db.execute("SELECT MAX(day) FROM daily").fetchone()[0] or "never"
    body = []
    for model, query, _rx in catalog.MODELS:
        vram = catalog.VRAM_GB.get(model)
        u = data.get((model, "used"), {})
        n = data.get((model, "new"), {})
        if not u and not n:
            continue
        per = f"${u['now'] / vram:,.0f}" if u.get("now") and vram else "&ndash;"
        body.append(
            f"<tr><td>{html.escape(query.upper())}</td>"
            f"<td class=n>{vram or '&ndash;'}</td>"
            f"<td class=n><b>{_money(u.get('now'))}</b></td>"
            f"<td class=n>{_money(u.get('lo'))} &ndash; {_money(u.get('hi'))}</td>"
            f"<td class=n>{per}</td>"
            f"<td class=n>{u.get('n') or 0}</td>"
            f"<td class=n>{u.get('sold', 0)}</td>"
            f"<td class=n>{_money(n.get('now'))}</td></tr>")
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>promptcorn &mdash; eBay GPU prices</title>
<style>
body{{font:15px/1.4 system-ui,sans-serif;background:#111;color:#ddd;margin:0;padding:24px}}
main{{max-width:960px;margin:auto}} h1{{font-size:22px;margin:0 0 4px}} p{{color:#999;margin:0 0 16px}}
.w{{overflow-x:auto}} table{{border-collapse:collapse;width:100%}}
th,td{{padding:6px 10px;border-bottom:1px solid #2a2a2a;white-space:nowrap}}
th{{text-align:left;color:#aaa;font-weight:600;cursor:pointer;position:sticky;top:0;background:#111}}
.n{{text-align:right}} tr:hover td{{background:#1b1b1b}} b{{color:#fff}}
</style></head><body><main>
<h1>eBay GPU prices</h1>
<p>Median asking price of US eBay Buy It Now listings, used condition unless noted. 
Range = lowest and highest daily median over {days} days. Sold = listings that ended early (likely sold).
Updated every 6 h; last data {html.escape(last)} UTC. Click a header to sort.</p>
<div class=w><table id=t><thead><tr><th>GPU</th><th class=n>VRAM GB</th><th class=n>Used now</th>
<th class=n>{days}-day range</th><th class=n>$/GB</th><th class=n>Listings</th><th class=n>Sold</th>
<th class=n>New now</th></tr></thead><tbody>
{chr(10).join(body)}
</tbody></table></div></main>
<script>
document.querySelectorAll('th').forEach((h,i)=>h.onclick=()=>{{const b=document.querySelector('tbody'),
r=[...b.rows],d=h.dataset.d=h.dataset.d==='1'?'-1':'1',v=c=>{{const t=c.cells[i].innerText.replace(/[$,]/g,'');
const x=parseFloat(t);return isNaN(x)?t:x}};r.sort((a,c)=>{{const x=v(a),y=v(c);
return (typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y)))*d}});r.forEach(x=>b.appendChild(x))}});
</script></body></html>
"""


def write(db, path, days=30):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
    with os.fdopen(fd, "w") as f:
        f.write(render(db, days))
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
