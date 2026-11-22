#!/usr/bin/env python3
"""Summarise a crawl: which shopping facts do product pages publish in machine-readable form?

A page counts as a product page when it carries schema.org Product markup, declares og:type product,
or came from a sitemap the site labels as its product sitemap. A site is "measured" when at least one
product page was fetched. A site publishes a fact when at least one of its product pages carries it
(page-level shares are reported too). The return policy counts at product level or, as Google also
accepts, as an Organization-level policy on the home page.

With --rendered FILE, a fact also counts when it appears only after JavaScript runs (the render.py view),
and the raw-HTML-only figure is shown beside it.

Usage: .venv/bin/python study/summarise.py results/named-2026-11-22.jsonl [--rendered FILE] [--sites]
"""
import json
import sys
from collections import Counter

FIELDS = [
    ("product", "Product markup at all"),
    ("price", "Price"),
    ("availability", "In stock or not"),
    ("gtin", "Barcode (GTIN)"),
    ("shipping", "Shipping details"),
    ("shipping_delivery_time", "Delivery time"),
    ("return_any", "Return policy (product or organization)"),
    ("return_window", "Return window a machine can use"),
]


def product_pages(r):
    return [p for p in r.get("pages", []) if p.get("product") or p.get("og_product") or r.get("discovery") == "product_sitemap"]


def merge(p, q):
    """A fact counts if either the raw page or its rendered copy carries it."""
    if not q or "return_policy" not in q:
        return p
    m = {k: (p.get(k) or q.get(k)) if isinstance(p.get(k), bool) else p.get(k) for k in p}
    m["return_policy"] = {
        "present": p["return_policy"]["present"] or q["return_policy"]["present"],
        "usable_window": p["return_policy"]["usable_window"] or q["return_policy"]["usable_window"],
    }
    return m


def page_facts(p, org):
    rp = p["return_policy"]
    return {
        "product": p["product"],
        "price": p["price"],
        "availability": p["availability"],
        "gtin": p["gtin"],
        "shipping": p["shipping"],
        "shipping_delivery_time": p["shipping_delivery_time"],
        "return_any": rp["present"] or org["present"],
        "return_window": rp["usable_window"] or org["usable_window"],
    }


def main():
    path = sys.argv[1]
    show_sites = "--sites" in sys.argv
    recs = [json.loads(l) for l in open(path) if l.strip()]
    rendered = {}
    if "--rendered" in sys.argv:
        for l in open(sys.argv[sys.argv.index("--rendered") + 1]):
            r = json.loads(l)
            for q in r["rendered_pages"]:
                rendered[q["url"]] = q
    raw_site_has = Counter()
    outcomes = Counter()
    measured = []
    for r in recs:
        pp = product_pages(r)
        if r.get("outcome") == "measured" and pp:
            measured.append((r, pp))
            outcomes["measured"] += 1
        elif r.get("outcome") == "measured":
            outcomes["no_product_pages_found"] += 1
        else:
            outcomes[r.get("outcome", "error")] += 1
    print(f"# {path}\n")
    print(f"Sites in list: {len(recs)}\n")
    print("| Outcome | Sites |\n|---|---:|")
    for k, v in outcomes.most_common():
        print(f"| {k} | {v} |")
    n = len(measured)
    print(f"\nMeasured sites: {n}\n")
    if not n:
        return
    site_has = Counter()
    page_has = Counter()
    pages_total = 0
    rows = []
    for r, pp in measured:
        org = (r.get("home") or {}).get("org_return_policy") or {"present": False, "usable_window": False}
        raw_facts = [page_facts(p, org) for p in pp]
        for k, _ in FIELDS:
            raw_site_has[k] += any(f[k] for f in raw_facts)
        facts = [page_facts(merge(p, rendered.get(p["url"])), org) for p in pp]
        pages_total += len(facts)
        any_f = {k: any(f[k] for f in facts) for k, _ in FIELDS}
        for k, _ in FIELDS:
            site_has[k] += any_f[k]
            page_has[k] += sum(f[k] for f in facts)
        rows.append((r["input"], r.get("platform") or [], len(pp), any_f, org["present"]))
    if rendered:
        print("| Fact in machine-readable markup | Sites | Share of sites | Share of pages | Raw HTML only (sites) |\n|---|---:|---:|---:|---:|")
    else:
        print("| Fact in machine-readable markup | Sites | Share of sites | Share of pages |\n|---|---:|---:|---:|")
    for k, label in FIELDS:
        extra = f" {raw_site_has[k]} ({100 * raw_site_has[k] / n:.0f}%) |" if rendered else ""
        print(f"| {label} | {site_has[k]} | {100 * site_has[k] / n:.0f}% | {100 * page_has[k] / pages_total:.0f}% |{extra}")
    org_n = sum(1 for _, _, _, _, o in rows if o)
    print(f"\nProduct pages read: {pages_total}. Sites with an Organization-level return policy on the home page: {org_n}.")
    plat = Counter(p for _, pl, _, _, _ in rows for p in (pl or ["none detected"]))
    print("\nPlatforms among measured sites: " + ", ".join(f"{k} {v}" for k, v in plat.most_common()))
    if show_sites:
        print("\n| Site | Pages | Price | Stock | GTIN | Shipping | Return policy | Usable window |\n|---|---:|---|---|---|---|---|---|")
        yn = lambda b: "yes" if b else "no"
        for site, pl, k, f, _ in sorted(rows):
            print(f"| {site} | {k} | {yn(f['price'])} | {yn(f['availability'])} | {yn(f['gtin'])} | {yn(f['shipping'])} | {yn(f['return_any'])} | {yn(f['return_window'])} |")


if __name__ == "__main__":
    main()
