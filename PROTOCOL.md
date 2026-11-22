# Can an AI Agent Read Your Return Policy?

Protocol v1, 22 November 2026. Tejaswi Suresh, RankSaga Ltd.

## Question

When an AI shopping agent, or Google, reads a US store's product page, can it find the facts a shopper needs before buying, written in a form a machine can read without guessing? I check five facts:

1. **Price**
2. **Availability** (in stock or not)
3. **Barcode** (GTIN), which lets an agent match the same product across stores
4. **Shipping** (cost and delivery time)
5. **Return policy**, and in particular a **return window a machine can use**: a stated number of days, a fixed last date, "unlimited", or "no returns"

The standard vocabulary is schema.org (`Product`, `Offer`, `OfferShippingDetails`, `MerchantReturnPolicy`), written as JSON-LD, microdata or RDFa. Google documents these fields for merchant listings, and they are the fields AI shopping tools read when they read structured data at all.

No language models are used anywhere in this study. Every result is a parse of markup the store itself publishes.

## Panels

* **Named US retailers.** 157 well-known US online retailers across 30 segments (`data/us-retailers-curated.csv`), compiled 22 November 2026.
* **Top US sites.** The 10,000 most-visited origins for US Chrome users in the Chrome UX Report, October 2026 (`chrome-ux-report.country_us.202610`, popularity rank 10,000 or better), saved as `data/crux-us-202610-top10k.csv`. Shops are identified by the crawl itself (below), not chosen by hand.

## Method

For each site:

1. Read `robots.txt`. The crawler identifies itself as `AgenticWebCensus/0.1.0 (+https://github.com/frostyhand/agentic-web-census; research; read-only; product-page check)` and obeys robots rules for the `AgenticWebCensus` token, including wildcards (Protego parser, Google matching rules). If robots.txt is behind a bot wall or answers 5xx, the site is not crawled.
2. Read the home page and record any `Organization`-level `hasMerchantReturnPolicy` or `hasShippingService`, which Google also accepts.
3. Find product pages through the site's own sitemaps: those listed in robots.txt first (product sitemaps first), else `/sitemap.xml`. Sitemaps a site lists in robots.txt are read even where a robots rule matches the sitemap path, because listing them is an invitation to crawlers. If no product sitemap exists, URLs that look like product pages are taken from other sitemaps or from home page links.
4. Pick up to 10 candidates at random (seeded by the site's origin, so reruns pick the same pages), skip any disallowed by robots.txt, and read up to 5.
5. Parse every page with extruct (JSON-LD, microdata, RDFa), resolve `@id` references, and record each fact.

One request at a time per site, at least 0.6 seconds apart. 12 second timeout, 3 MB cap per page.

**Second view (named panel).** Many agents read the raw HTML a server sends. Google and browser-based agents see the page after JavaScript runs. Every product page from the raw crawl is opened again in headless Chrome, with the same user agent, and read the same way. A fact counts if it appears in either view; the raw-only figure is reported beside it.

## Definitions

* **Product page:** carries `Product` markup, declares `og:type` product, or came from a sitemap the site labels as its product sitemap.
* **Measured site:** at least one product page read.
* **Site publishes a fact:** at least one of its product pages carries it. Page-level shares are reported too.
* **Return window a machine can use:** a `MerchantReturnPolicy` (on the offer, the product or the organization) with `returnPolicyCategory` of unlimited or not permitted, or a `merchantReturnDays` value (a number or a date).
* **Not measured:** bot wall (401, 403, 405, 429 or 503, or a challenge page), unreachable, robots.txt disallows the crawler, or no product pages found. These are reported as counts and never treated as "does not publish".

## Limits

* A bot wall in front of an honestly labelled crawler hides many large retailers. They are reported as not measured, not guessed.
* Merchants can give Google return and shipping policies through Merchant Center instead of page markup. That data is not public, so this study measures only what any agent can read on the page.
* Five pages per site is a sample. A site counts as publishing a fact if any sampled page has it, which favours the site.
* **Vantage point.** Shops can vary pages by visitor location. Edition 1 (22 November 2026) first ran from a network in Poland, then in full from GitHub-hosted US runners (`.github/workflows/us-rerun.yml`, `us-policies.yml`). Each US job records its location (`study/vantage.py`) and stops if it is not in the US. Published figures come from the US run. US runners are cloud servers, which some shops treat differently from home connections.
* Headless Chrome is sometimes served a different page from a person's browser. Named findings about a single retailer are checked by hand in a normal browser before they are published.
