#!/usr/bin/env python3
"""Find and save each shop's own returns policy page, then print the lines that mention a holiday
window, for hand coding against the shop's markup window.

Discovery: links on the rendered home page whose text or URL mentions returns or refunds (same site),
plus Shopify's standard /policies/refund-policy on Shopify shops. Up to two pages per shop are saved.
Headless Chrome with the study's honest user agent; every URL is checked against robots.txt.

Usage: .venv/bin/python study/policy_discover.py data/topsites-window-shops.csv data/policies-topsites-2026-11-22 > results/topsites-policy-lines.txt
"""
import asyncio
import csv
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from crawl import UA, Robots, same_site  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

LINK_RE = re.compile(r"return|refund|exchange", re.I)
SKIP_RE = re.compile(r"return_to=|returnUrl|/account|/login|/cart|mailto:|tel:", re.I)
HOLIDAY_RE = re.compile(
    r"holiday|extended return|gift return|\bjan(?:uary)?\.?\s+\d{1,2}|\b1/\d{1,2}/(?:20)?2[67]\b|"
    r"\bdec(?:ember)?\.?\s+\d{1,2}|\bnov(?:ember)?\.?\s+\d{1,2}|\boct(?:ober)?\.?\s+\d{1,2}",
    re.I,
)
DAYS_RE = re.compile(r"\b\d{1,3}[- ]?(?:calendar |business )?days?\b", re.I)
CONCURRENCY = 4


def slug(origin: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "_", urlparse(origin).hostname or origin)


async def robots_for(client, origin):
    try:
        r = await client.get(origin + "/robots.txt")
        return Robots(r.text if r.status_code == 200 else "")
    except Exception:
        return Robots("")


async def text_of(page, url):
    resp = await page.goto(url, wait_until="load", timeout=40000)
    await page.wait_for_timeout(3000)
    return resp.status if resp else None, page.url, await page.evaluate("document.body ? document.body.innerText : ''")


async def one(browser, client, row, outdir, sem):
    async with sem:
        origin = row["origin"].rstrip("/")
        name = slug(origin)
        rb = await robots_for(client, origin)
        ctx = await browser.new_context(user_agent=UA, locale="en-US")
        page = await ctx.new_page()
        report = [f"## {row['input']} | markup window {row['markup_window']} ({row['markup_where']}) | {row['platform'] or 'other'}"]
        candidates = []
        try:
            if rb.allowed(origin + "/"):
                await page.goto(origin + "/", wait_until="load", timeout=40000)
                await page.wait_for_timeout(2500)
                links = await page.evaluate(
                    "[...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText || '').trim().slice(0, 80)])"
                )
                for href, label in links:
                    if same_site(href, origin) and (LINK_RE.search(label) or LINK_RE.search(urlparse(href).path)) and not SKIP_RE.search(href):
                        candidates.append(href.split("#")[0])
        except Exception as e:
            report.append(f"   home: {type(e).__name__}")
        if row["platform"] == "shopify":
            candidates.append(origin + "/policies/refund-policy")
        # prefer URLs that name returns or refunds in the path, then dedupe
        candidates = sorted(dict.fromkeys(candidates), key=lambda u: 0 if LINK_RE.search(urlparse(u).path) else 1)
        saved = 0
        for url in candidates:
            if saved >= 2:
                break
            if not rb.allowed(url):
                continue
            try:
                status, final, text = await text_of(page, url)
            except Exception as e:
                report.append(f"   {url}: {type(e).__name__}")
                continue
            if status != 200 or len(text) < 200:
                continue
            saved += 1
            (outdir / f"{name}-{saved}.txt").write_text(f"URL: {final}\nHTTP: {status}\n\n{text}")
            lines = [l.strip() for l in text.splitlines() if 12 < len(l.strip()) < 700]
            hol = [l for l in lines if HOLIDAY_RE.search(l)]
            days = [l for l in lines if DAYS_RE.search(l) and LINK_RE.search(l)]
            report.append(f"   page {saved}: {final}")
            for l in days[:4]:
                report.append(f"     DAYS: {l[:260]}")
            for l in hol[:8]:
                report.append(f"     HOLIDAY: {l[:300]}")
            await asyncio.sleep(1)
        if not saved:
            report.append("   no returns page read")
        await ctx.close()
        return "\n".join(report)


async def main():
    src, outdir = sys.argv[1], Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(src)))
    skip = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else set()
    rows = [r for r in rows if r["input"].replace("https://", "").replace("www.", "") not in skip]
    sem = asyncio.Semaphore(CONCURRENCY)
    async with httpx.AsyncClient(follow_redirects=True, timeout=15, headers={"user-agent": UA}) as client:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel="chrome", headless=True)
            out = await asyncio.gather(*(one(browser, client, r, outdir, sem) for r in rows))
            await browser.close()
    print("\n".join(out))


if __name__ == "__main__":
    asyncio.run(main())
