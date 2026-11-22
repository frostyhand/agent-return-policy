#!/usr/bin/env python3
"""For a short list of pages, record every MerchantReturnPolicy object (raw HTML and after JavaScript),
including any returnPolicySeasonalOverride, the schema.org property for holiday return terms.

Usage: python study/seasonal_check.py data/seasonal-check-urls.txt results/us/seasonal-check.jsonl
"""
import asyncio, json, re, sys
from pathlib import Path
import extruct, httpx
sys.path.insert(0, str(Path(__file__).parent))
from crawl import UA, Robots  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402


def policies(html, url):
    found = []
    def walk(o, path=""):
        if isinstance(o, list):
            for x in o: walk(x, path)
        elif isinstance(o, dict):
            t = o.get("@type")
            ts = t if isinstance(t, list) else [t]
            if any(isinstance(x, str) and "ReturnPolicy" in x for x in ts):
                found.append(o)
            for v in o.values(): walk(v, path)
    try:
        data = extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"], uniform=True)
        walk(data)
    except Exception as e:
        found.append({"parse_error": type(e).__name__})
    return found


async def main():
    urls = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]
    out = Path(sys.argv[2]); out.parent.mkdir(parents=True, exist_ok=True)
    robots = {}
    async with httpx.AsyncClient(follow_redirects=True, timeout=20, headers={"user-agent": UA}) as c, async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)
        ctx = await b.new_context(user_agent=UA, locale="en-US")
        page = await ctx.new_page()
        with out.open("w") as f:
            for u in urls:
                host = re.match(r"https://[^/]+", u).group(0)
                if host not in robots:
                    try:
                        r = await c.get(host + "/robots.txt"); robots[host] = Robots(r.text if r.status_code == 200 else "")
                    except Exception:
                        robots[host] = Robots("")
                rec = {"url": u}
                if not robots[host].allowed(u):
                    rec["skipped"] = "robots"; f.write(json.dumps(rec) + "\n"); continue
                try:
                    r = await c.get(u)
                    rec.update(raw_status=r.status_code, raw_final=str(r.url), raw_seasonal_text="SeasonalOverride" in r.text,
                               raw_policies=policies(r.text, str(r.url)))
                except Exception as e:
                    rec["raw_error"] = type(e).__name__
                try:
                    resp = await page.goto(u, wait_until="load", timeout=45000)
                    await page.wait_for_timeout(3000)
                    html = await page.content()
                    rec.update(rendered_status=resp.status if resp else None, rendered_final=page.url,
                               rendered_seasonal_text="SeasonalOverride" in html, rendered_policies=policies(html, page.url))
                except Exception as e:
                    rec["rendered_error"] = type(e).__name__
                f.write(json.dumps(rec) + "\n"); f.flush()
                print(u, rec.get("raw_seasonal_text"), rec.get("rendered_seasonal_text"),
                      len(rec.get("raw_policies", [])), len(rec.get("rendered_policies", [])))
                await asyncio.sleep(1)
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
