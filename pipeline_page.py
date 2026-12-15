"""Bonus: build pipeline.html, one page that shows the whole journey:
messy data -> every cleaning step (with real before/after examples) -> database -> dashboard charts.
"""
import base64
import html
import io
import json
from pathlib import Path

import pandas as pd

import charts
import clean

PAGE = Path("pipeline.html")


def chart_image(df):
    """The 'what could you sell them' chart for all the data, as an image inside the page."""
    return charts.needs(df)


def build():
    summary = json.loads(clean.STEPS_FILE.read_text(encoding="utf-8"))
    df = pd.read_parquet(clean.CLEAN_FILE)
    def e(text):
        """Escape for HTML, and show `code` in backticks as code."""
        return __import__("re").sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text))
    steps = []
    for number, s in enumerate(summary["steps"], start=1):
        rows = "".join(f"<tr><td class=old>{e(str(a))}</td><td>→</td><td class=new>{e(str(b))}</td></tr>"
                       for a, b in s["examples"])
        steps.append(f"""
        <div class=step><div class=num>{number}</div><div class=body>
          <h3>{e(s['title'])} <span class=count>{s['changed']:,} changed</span></h3>
          <p><b>Problem:</b> {e(s['problem'])}</p>
          <p><b>What it caused:</b> {e(s['effect'])}</p>
          <p><b>Fix:</b> {e(s['fix'])}</p>
          {f'<table>{rows}</table>' if rows else ''}
        </div></div>""")
    raw = json.loads(sorted(clean.RAW_DIR.glob("*.json"))[0].read_text(encoding="utf-8"))
    # A messy example: a business with many tags
    sample = raw["elements"][0]
    page = f"""<!DOCTYPE html><html><head><meta charset=utf-8><title>Lead Finder pipeline</title><style>
body{{background:#11151c;color:#e6edf3;font:16px/1.5 -apple-system,Helvetica,sans-serif;max-width:1000px;margin:auto;padding:30px}}
h1{{color:#f2c14e;margin-bottom:0}} h2{{margin-top:50px;border-bottom:1px solid #2b3240;padding-bottom:6px}}
.flow{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:24px 0}}
.box{{background:#1a1f29;border:1px solid #2b3240;border-radius:10px;padding:12px 16px;text-align:center}}
.box b{{display:block;font-size:24px;color:#f2c14e}} .arrow{{color:#8b949e;font-size:24px}}
.step{{display:flex;gap:16px;background:#1a1f29;border-radius:10px;padding:16px;margin:12px 0}}
.num{{color:#f2c14e;font-size:26px;font-weight:bold;min-width:34px}} .body p{{margin:4px 0;color:#c9d1d9}}
h3{{margin:0 0 6px}} .count{{font-size:13px;color:#11151c;background:#f2c14e;border-radius:6px;padding:2px 8px;margin-left:8px}}
table{{margin-top:8px;font:13px Menlo,monospace;border-collapse:collapse}} td{{padding:3px 8px}}
.old{{color:#ff7b72}} .new{{color:#7ee787}} pre{{background:#1a1f29;padding:14px;border-radius:10px;overflow:auto;font-size:12px}}
img{{max-width:640px;width:100%;border-radius:10px}} code{{color:#f2c14e}}
</style></head><body>
<h1>Lead Finder: the pipeline</h1>
<p>Businesses scraped from Google Maps, cleaned with pandas, saved in SQLite, shown in a web dashboard.</p>
<div class=flow>
 <div class=box><b>{summary['raw_rows']:,}</b>raw rows<br>{summary['raw_columns']} columns</div><span class=arrow>→</span>
 <div class=box><b>{len(summary['steps'])}</b>cleaning steps</div><span class=arrow>→</span>
 <div class=box><b>{summary['kept']:,}</b>clean rows<br>{summary['quarantined']:,} quarantined</div><span class=arrow>→</span>
 <div class=box><b>SQLite</b>leads.db<br>+ Parquet</div><span class=arrow>→</span>
 <div class=box><b>{summary['with_phone']:,}</b>with a phone<br>in the dashboard</div>
</div>
<h2>1. The messy data</h2>
<p>Scraped from Google Maps. One raw result looks like this:</p>
<pre>{html.escape(chr(10).join(json.dumps(sample, ensure_ascii=False, indent=1).splitlines()[:22]))}
 ...</pre>
<h2>2. Cleaning, step by step</h2>
{''.join(steps)}
<h2>3. Database</h2>
<p>The clean table goes into <code>data/leads.db</code> (SQLite): table <code>businesses</code>
({summary['kept']:,} rows), plus <code>runs</code> and <code>steps</code> that keep the history of every run.
The same table is saved as <code>data/clean.parquet</code>.</p>
<p>Check: {summary['kept']:,} kept + {summary['quarantined']:,} quarantined = {summary['raw_rows']:,} raw rows.</p>
<h2>4. Dashboard</h2>
<img src="data:image/png;base64,{chart_image(df)}">
</body></html>"""
    PAGE.write_text(page, encoding="utf-8")
    return PAGE


if __name__ == "__main__":
    print("Wrote", build())
