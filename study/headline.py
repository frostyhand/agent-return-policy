#!/usr/bin/env python3
"""Headline table: among measured sites whose product pages state a price in markup, the share that
publish each other fact; split by platform and by CrUX rank bucket. Optionally merges a rendered view.

Usage: .venv/bin/python study/headline.py results/run.jsonl [--rendered FILE]
"""
import json
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from summarise import product_pages, merge, page_facts  # noqa: E402

KEYS = ["availability", "gtin", "return_any", "return_window", "shipping", "shipping_delivery_time"]


def site_facts(path, rendered=None):
    rend = {}
    if rendered:
        for l in open(rendered):
            d = json.loads(l)
            rend[d["input"]] = {q.get("url"): q for q in d.get("rendered_pages", [])}
    out = {}
    for l in open(path):
        r = json.loads(l)
        if r.get("outcome") != "measured":
            continue
        org = (r.get("home") or {}).get("org_return_policy") or {"present": False, "usable_window": False}
        pages = product_pages(r)
        if not pages:
            continue
        rr = rend.get(r["input"], {})
        facts = [page_facts(merge(p, rr.get(p.get("url"))), org) for p in pages]
        f = {k: any(x[k] for x in facts) for k in facts[0]}
        f["all5"] = f["price"] and f["availability"] and f["gtin"] and f["shipping"] and f["return_window"]
        f["platform"] = "shopify" if "shopify" in (r.get("platform") or []) else "other"
        f["panel"] = r.get("panel", "")
        out[r["input"]] = f
    return out


def table(sites, label):
    priced = [f for f in sites.values() if f["price"]]
    n = len(priced)
    print(f"\n{label}: {n} priced sites")
    for k in KEYS + ["all5"]:
        c = sum(f[k] for f in priced)
        print(f"  {k:24s} {c:4d} {100 * c / n:5.1f}%")
    groups = defaultdict(list)
    for f in priced:
        groups["shopify" if f["platform"] == "shopify" else "not shopify"].append(f)
        groups[f"rank {f['panel']}"].append(f)
    for g, fs in sorted(groups.items()):
        print(f"  [{g}] n={len(fs)} gtin={100*sum(x['gtin'] for x in fs)/len(fs):.0f}% window={100*sum(x['return_window'] for x in fs)/len(fs):.0f}%")
    return priced


if __name__ == "__main__":
    rendered = sys.argv[sys.argv.index("--rendered") + 1] if "--rendered" in sys.argv else None
    table(site_facts(sys.argv[1], rendered), sys.argv[1])
