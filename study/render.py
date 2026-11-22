#!/usr/bin/env python3
"""Second view: the same product pages after JavaScript runs.

Many agents read the raw HTML a server sends; Google and browser-based agents see the page after
scripts run. This re-opens every product page the raw crawl read, in headless Chrome with the same
honest user agent, and records the same facts from the rendered page. Pages are already robots-allowed.

Usage: .venv/bin/python study/render.py results/named-2026-11-22.jsonl results/named-2026-11-22-rendered.jsonl
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from crawl import UA, analyse_product_page, walled  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

CONCURRENCY = 4
SETTLE_MS = 3000


async def render_site(browser, rec, sem):
    async with sem:
        ctx = await browser.new_context(user_agent=UA, locale="en-US", viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()
        out = []
        for p in rec.get("pages", []):
            url = p["url"]
            try:
                resp = await page.goto(url, wait_until="load", timeout=30000)
                await page.wait_for_timeout(SETTLE_MS)
                html = await page.content()
                status = resp.status if resp else None
                if walled({"status": status, "body": html.encode()}):
                    out.append({"url": url, "status": status, "walled": True})
                    continue
                res = analyse_product_page(html, page.url)
                res["status"] = status
                out.append(res)
            except Exception as e:
                out.append({"url": url, "error": type(e).__name__})
            await asyncio.sleep(1.0)
        await ctx.close()
        return {"input": rec["input"], "rendered_pages": out}


async def main():
    src, dst = sys.argv[1], sys.argv[2]
    recs = [json.loads(l) for l in open(src) if l.strip()]
    recs = [r for r in recs if r.get("outcome") == "measured" and r.get("pages")]
    sem = asyncio.Semaphore(CONCURRENCY)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        results = await asyncio.gather(*(render_site(browser, r, sem) for r in recs))
        await browser.close()
    with open(dst, "w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    print(f"rendered {len(results)} sites -> {dst}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
