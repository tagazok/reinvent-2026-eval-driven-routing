"""Render the final Act 2 table from data/recorded_run.json to board/../demo/data/act2-final.png (backup slide)."""
import json
import subprocess

from rich.console import Console

from routing_demo import paths
from routing_demo.stage import demo

ROOT = paths.DEMO_ROOT
rec = json.loads(demo.RECORD.read_text())
bench = json.loads(demo.BENCH.read_text())
base, routed = demo.Lane("base"), demo.Lane("routed")
for ev in rec["events"]:
    (base if ev["lane"] == "base" else routed).add(ev, bench)
con = Console(record=True, width=110, file=open("/dev/null", "w"))
con.print(demo.render(base, routed, 50, f"recorded {rec['recorded_at']} · {rec['router']}"))
svg = ROOT / "data" / "act2-final.svg"
con.save_svg(str(svg), title="Act 2 — all-Large vs routed")
png = ROOT / "data" / "act2-final.png"
subprocess.run(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--headless=new", "--disable-gpu",
                "--hide-scrollbars", f"--screenshot={png}", "--window-size=1420,900", svg.resolve().as_uri()],
               check=True, capture_output=True)
print(png)
