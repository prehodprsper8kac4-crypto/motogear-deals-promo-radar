# motogear-deals

[Plan Radar](https://motogear-deals.pages.dev/) compares US VPS hosting and AI software subscription offers. The original project name and Pages origin stay unchanged.

## Reproduce

Python 3.12 standard library. Run `python scraper.py`, `python build.py`, `python verify.py`. Pages builds main with `python build.py` into site/. Check the deployment with `python verify.py --online`. The preview PNG is generated at build time. No paid inference or permanent API secrets. GitHub Actions uses the temporary checkout credential to commit data every six hours when the job succeeds.

## Prices and sources

The two sections, providers, URLs, order, freshness window, fields and templates are configured in .ilang/site.ilang. Each provider row lists name, home, official pricing, approved tracking link or blank, category and partner application. Only the fourth field enables sponsored links and a commission disclosure beside the button. Use a public tracking link or an approved {url} template only after the program accepts this site and promotion method. Never put private credentials here. Program signup URLs are for the owner only.

Official US pricing pages are checked after robots.txt. Extractors require a named plan, an explicit billing term and a lower monthly rate than the comparison or subsequent price. First-month rates are separate from renewals. Annual rates are advertised monthly equivalents, not a promise of monthly billing. Source checks and dates are in data/offers.json. The catalog is a sample. Missing prices stay off the site. When a category is empty, the refresh fails before replacing the last successful deployment. Inspect failed Actions runs. Timestamps on the existing deployment do not advance on failure.

Price-page layouts vary. A new host can be added through PROVIDERS and gets a page immediately. To show prices for a new markup format add a strict matcher in scraper.py. Run python config.py after changing cron. Change both domain and base_url only after confirming the live origin.

站点规则用 I-Lang 协议描述，见 .ilang/site.ilang，协议说明 ilang.ai
