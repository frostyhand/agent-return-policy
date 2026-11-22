#!/usr/bin/env python3
"""Save each retailer's own returns page (rendered in headless Chrome, honest UA, robots-checked)
as ground truth for the stated-window versus holiday-policy comparison.

Usage: .venv/bin/python study/policies.py data/policy-pages.csv data/policies-2026-11-22
"""
import asyncio, csv, re, sys, httpx
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from crawl import UA, Robots
from playwright.async_api import async_playwright

KEY = re.compile(r"holiday|extended|january|jan\.|december|dec\.|gift|\b\d{1,3}[- ]day|\bdays\b", re.I)

async def main():
    src, outdir = sys.argv[1], Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(src)))
    robots = {}
    async with httpx.AsyncClient(follow_redirects=True, timeout=15, headers={"user-agent": UA}) as c:
        for r in rows:
            host = re.match(r"https://[^/]+", r["url"]).group(0)
            if host not in robots:
                try:
                    t = await c.get(host + "/robots.txt")
                    robots[host] = Robots(t.text if t.status_code == 200 else "")
                except Exception:
                    robots[host] = Robots("")
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)
        ctx = await b.new_context(user_agent=UA, locale="en-US")
        page = await ctx.new_page()
        for r in rows:
            name = r["retailer"]
            host = re.match(r"https://[^/]+", r["url"]).group(0)
            if not robots[host].allowed(r["url"]):
                print(f"## {name}: robots disallows {r['url']}"); continue
            try:
                resp = await page.goto(r["url"], wait_until="load", timeout=40000)
                await page.wait_for_timeout(3500)
                html = await page.content()
                text = await page.evaluate("document.body.innerText")
            except Exception as e:
                print(f"## {name}: {type(e).__name__}"); continue
            (outdir / f"{name}.html").write_text(html)
            (outdir / f"{name}.txt").write_text(f"URL: {page.url}\nHTTP: {resp.status if resp else None}\n\n{text}")
            hits = [l.strip() for l in text.splitlines() if KEY.search(l) and 15 < len(l.strip()) < 600]
            print(f"## {name} ({resp.status if resp else None}) {page.url}")
            for h in hits[:14]:
                print("   ", h[:300])
            await asyncio.sleep(1)
        await b.close()

asyncio.run(main())
