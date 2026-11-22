# Can an AI Agent Read Your Return Policy?

Do US product pages publish, in schema.org markup, the facts an AI shopping agent needs: price, stock, barcode, shipping and a return window? No language models are used; every result is a parse of markup the store publishes.

* Protocol: [PROTOCOL.md](PROTOCOL.md)
* First results, 22 Nov 2026: [results/REPORT-2026-11-22.md](results/REPORT-2026-11-22.md)

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install httpx extruct lxml protego playwright
.venv/bin/python study/crawl.py --list data/us-retailers-curated.csv --out results/named.jsonl
.venv/bin/python study/render.py results/named.jsonl results/named-rendered.jsonl
.venv/bin/python study/summarise.py results/named.jsonl --rendered results/named-rendered.jsonl --sites
```

The top-sites list comes from the Chrome UX Report (`chrome-ux-report.country_us.202610`, popularity rank 10,000 or better), queried in BigQuery.

Code: MIT. Results: CC BY 4.0.

## US re-run

Edition 1 ran from a network in Poland. The `US re-run` workflow (`.github/workflows/us-rerun.yml`) repeats every crawl on GitHub's US runners. It is started by hand, checks its own location first and stops if it is not in the US, and returns its results as downloadable artifacts.

```bash
gh workflow run us-rerun.yml
```
