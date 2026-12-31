# motogear-deals

US motorcycle gear and rider apparel sale listings. Compare dated observations and export the price sheet. Independent, with direct store links until a program explicitly approves this type of site.

**Website:** [motogear-deals](https://motogear-deals.pages.dev/)

## Run

Python 3.12, standard library. Run `python scraper.py`, `python build.py`, `python verify.py`, then `python -m http.server 8000 --directory site`. For Pages use the main branch, build command `python build.py` and output `site`. Set both domain and base_url to the assigned production host in .ilang/site.ilang before indexing. Run `python verify.py --online` after publishing.

Configuration controls store rows, fields, templates, order, freshness and schedule. Run `python config.py` after changing the cron and commit the synchronized workflow. The job uses the repository's temporary checkout credentials. No stored API secrets, paid inference or self-hosted server are required.

The public source status and check times are in data/offers.json. Storefronts can rate-limit requests. The scraper drops uncertain, expired or unavailable prices. It supports single-price in-stock Product/Offer JSON-LD on sale pages and USD public collection feeds with matching product links and an explicit markdown. No historical list price is presented as a sale. This is a sample of qualifying listings, not complete inventory. Inspect failed runs and re-enable scheduled workflows if GitHub suspends them.

## Commercial options

1. Only after written program approval for coupon traffic, put the approved public tracking URL in column four. Use {url} only for an approved deep link template. Otherwise keep direct product links. [RevZilla's program](https://www.revzilla.com/customer-service-affiliates-and-partnerships) is a possible application, with no affiliation implied.
2. Separately negotiated paid placement may be added with visible sponsorship labels and sponsored link attributes. Never sell organic ranking. Preserve source links.
3. Keep payout statements and domain records private for a future transfer. No bidding on brand names, fake reviews, tracking injection or self-referrals.

站点规则用 I-Lang 协议描述，见 .ilang/site.ilang，协议说明 ilang.ai
