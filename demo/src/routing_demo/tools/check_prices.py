"""Compare config.json prices with the official AWS Price List API.

  uv run python -m routing_demo.tools.check_prices         # report only; exit 1 if a price differs
  uv run python -m routing_demo.tools.check_prices --fix   # update config.json, rescale saved runs, regenerate the backup image

The price that applies depends on the inference profile prefix in the model id:
Anthropic 'global.' -> Global rate, 'us.'/'eu.'/... (geo) -> Regional rate (+10%). Nova bills the same either way.
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys

import boto3

from routing_demo import paths

ROOT = paths.DEMO_ROOT
CFG_PATH = paths.CONFIG_PATH
_ENV = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(paths.PACKAGE_DIR.parent), os.environ.get("PYTHONPATH", "")]))}
CFG = json.loads(CFG_PATH.read_text())


def products(pricing, service: str, region: str) -> list[dict]:
    out, token = [], None
    while True:
        kw = {"ServiceCode": service, "Filters": [{"Type": "TERM_MATCH", "Field": "regionCode", "Value": region}]}
        if token:
            kw["NextToken"] = token
        r = pricing.get_products(**kw)
        out += [json.loads(p) for p in r["PriceList"]]
        token = r.get("NextToken")
        if not token:
            return out


def on_demand_usd(p: dict) -> float:
    for term in p["terms"].get("OnDemand", {}).values():
        for dim in term["priceDimensions"].values():
            return float(dim["pricePerUnit"]["USD"])
    raise ValueError("no on-demand price")


def official_price(model: dict, region: str, catalog: dict[str, list[dict]]) -> tuple[float, float]:
    """(input, output) USD per 1M tokens for this model id, from the Price List API."""
    label, mid = model["label"], model["id"]
    if mid.startswith("amazon.") or ".amazon." in mid:
        # Nova: AmazonBedrock, attribute model == label, usagetype '<REG>-NovaMicro-input-tokens', priced per 1K tokens
        key = label.replace(" ", "")
        found = {}
        for p in catalog["AmazonBedrock"]:
            a = p["product"]["attributes"]
            ut = a.get("usagetype", "")
            for kind in ("input", "output"):
                if a.get("model") == label and ut.endswith(f"-{key}-{kind}-tokens"):
                    found[kind] = on_demand_usd(p) * 1000
        return found["input"], found["output"]
    # Anthropic & other Marketplace models: AmazonBedrockFoundationModels, per 1M tokens
    suffix = "_Global-Units" if mid.startswith("global.") else "-Units"
    found = {}
    for p in catalog["AmazonBedrockFoundationModels"]:
        a = p["product"]["attributes"]
        if not str(a.get("servicename", "")).startswith(label + " ("):
            continue
        ut = a.get("usagetype", "")
        for kind, tag in (("input", "_InputTokenCount"), ("output", "_OutputTokenCount")):
            if ut.endswith(tag + suffix):
                found[kind] = on_demand_usd(p)
    return found["input"], found["output"]


def main() -> int:
    fix = "--fix" in sys.argv
    region = CFG["region"]
    pricing = boto3.Session(profile_name=__import__("os").environ.get("DEMO_AWS_PROFILE") or CFG["aws_profile"]).client("pricing", region_name="us-east-1")
    catalog = {s: products(pricing, s, region) for s in ("AmazonBedrock", "AmazonBedrockFoundationModels")}
    changed = []
    for tier, m in CFG["models"].items():
        try:
            new_in, new_out = official_price(m, region, catalog)
        except KeyError:
            print(f"  ?  {tier:6} {m['label']}: not found in the Price List API -- check it by hand")
            continue
        ok = abs(new_in - m["in"]) < 1e-9 and abs(new_out - m["out"]) < 1e-9
        mark = "OK" if ok else "DIFF"
        print(f"  {mark:4} {tier:6} {m['label']:18} config ${m['in']}/${m['out']}  official ${new_in:g}/${new_out:g}  ({m['id'].split('.')[0]}.)")
        if not ok:
            changed.append((tier, m["in"], m["out"], new_in, new_out))
    if not changed:
        print("prices: all match the official Price List API")
        return 0
    if not fix:
        print("prices: some differ. Re-run with --fix to update config.json and the saved runs.")
        return 1
    for tier, old_in, old_out, new_in, new_out in changed:
        CFG["models"][tier]["in"], CFG["models"][tier]["out"] = new_in, new_out
    CFG["price_date"] = datetime.date.today().isoformat()
    CFG_PATH.write_text(json.dumps(CFG, indent=2, ensure_ascii=False) + "\n")
    for tier, old_in, old_out, _, _ in changed:
        subprocess.run([sys.executable, "-m", "routing_demo.tools.reprice", str(old_in), str(old_out), tier], cwd=ROOT, check=True, env=_ENV)
    subprocess.run([sys.executable, "-m", "routing_demo.stage.snapshot"], cwd=ROOT, check=True, env=_ENV)
    print(f"prices: config.json updated (price_date {CFG['price_date']}), saved runs rescaled, backup image regenerated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
