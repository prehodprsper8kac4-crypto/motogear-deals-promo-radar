# ::ILANG
# [TYPE:scraper][LANG:zh]
# ::RULE{先查 robots 只收录官方公开促销中可核实的美元现价}
# ::BOUNDARY{never:绕过拦截或补造价格和日期}
import json
import re
import time
from datetime import datetime, timezone, date
from decimal import Decimal, InvalidOperation
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from config import ROOT, settings

BOT = 'MotoGearDeals'
AGENT = BOT + '/1.0 (+https://github.com/prehodprsper8kac4-crypto/motogear-deals-promo-radar)'


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url):
    req = Request(url, headers={'User-Agent': AGENT, 'Accept-Language': 'en-US'})
    with build_opener(NoRedirect).open(req, timeout=18) as response:
        raw = response.read(8000001)
        if len(raw) > 8000000:
            raise ValueError('response too large')
        return raw.decode('utf-8-sig', 'replace')


def reader(home):
    robots = download(home + '/robots.txt')
    if not re.search(r'(?im)^\s*user-agent\s*:', robots) or '<html' in robots.lower():
        raise ValueError('robots unavailable')
    parser = RobotFileParser()
    parser.parse(robots.splitlines())
    # Also enforce wildcard exclusions that urllib treats literally.
    groups = re.split(r'(?im)^\s*user-agent\s*:\s*', robots)[1:]
    denies = []
    for group in groups:
        if group.splitlines()[0].split('#')[0].strip().lower() in ('*', BOT.lower()):
            for pat in re.findall(r'(?im)^\s*disallow:\s*([^\n#]*)', group):
                if pat.strip():
                    denies.append(re.escape(pat.strip().removesuffix('$')).replace(r'\*','.*')
                                  + ('$' if pat.strip().endswith('$') else ''))

    def fetch(url):
        path = url[len(home):]
        if (not url.startswith(home + '/') or not parser.can_fetch(BOT, url)
                or any(re.match(pat, path) for pat in denies)):
            raise PermissionError('robots restriction')
        time.sleep(max(3, parser.crawl_delay(BOT) or 0))
        return download(url)
    return fetch


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ld = False
        self.products = []
        self.links = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.ld = tag == 'script' and a.get('type') == 'application/ld+json'
        if tag == 'a' and a.get('href'):
            self.links.add(a['href'].split('?')[0])

    def handle_data(self, data):
        if self.ld:
            try:
                self.walk(json.loads(data))
            except ValueError:
                pass

    def walk(self, item):
        if isinstance(item, list):
            for value in item:
                self.walk(value)
        if isinstance(item, dict):
            if item.get('@type') == 'Product':
                self.products.append(item)
            for key in ('@graph', 'itemListElement', 'item', 'mainEntity'):
                self.walk(item.get(key))


def money(value):
    if not re.fullmatch(r'\d{1,6}(\.\d{1,2})?', str(value)):
        raise ValueError('ambiguous price')
    result = Decimal(str(value))
    if result <= 0:
        raise ValueError('invalid price')
    return f'{result:.2f}'


def extract(name, home, source, fetch, currency):
    html = fetch(source)
    if 'data-currency="USD"' in html and 'class="product-tile ' in html and currency == 'USD':
        for tile in html.split('class="product-tile ')[1:]:
            tile = tile.split('<!-- END_dwmarker')[0]
            pdp = re.search(r'class="pdp-link">\s*<a[^>]+href="(/product/[^"]+)"[^>]*>([^<]+)</a>', tile)
            old = re.findall(r'class="strike-through list">\s*<span class="value" content="([\d.]+)"', tile)
            sale = re.findall(r'class="sales">\s*<span class="value" content="([\d.]+)"[^>]*></span>\s*\$([\d.]+)', tile)
            if not pdp or len(old)!=1 or len(sale)!=1 or re.search(r'sold out|out of stock',tile,re.I):
                continue
            value, shown = sale[0]
            if money(value) == money(shown) and Decimal(value)<Decimal(money(old[0])):
                image = re.search(r'<img[^>]+\bdata-src="(https://[^"]+)"',tile)
                yield dict(image=unescape(image[1]) if image else None, title=unescape(pdp[2]), price=money(value), reference_price=money(old[0]),
                           offer_url=home+unescape(pdp[1]), evidence_url=source)
        return
    page = Markup()
    page.feed(html)
    if '/collections/' in source and re.search(r'Shopify.currency\s*=\s*\{[^}]*"active"\s*:\s*"USD"', html):
        feed = source.rstrip('/') + '/products.json'
        products = json.loads(fetch(feed))['products']
        for item in products:
            path = '/products/' + item['handle']
            if not any(link.endswith(path) for link in page.links):
                continue
            variants = [v for v in item['variants'] if v.get('available') is True]
            try:
                values = {(money(v['price']), money(v['compare_at_price'])) for v in variants}
            except (ValueError, KeyError):
                continue
            if len(values) != 1 or currency != 'USD':
                continue
            value, reference = values.pop()
            if Decimal(value) < Decimal(reference):
                yield dict(image=(item.get('images') or [{}])[0].get('src'), title=item['title'], price=value, reference_price=reference,
                           offer_url=home+path, evidence_url=feed, availability='InStock')
        return
    for item in page.products:
        offers = item.get('offers', [])
        if isinstance(offers, dict):
            offers = [offers]
        current = [o for o in offers if o.get('@type') == 'Offer'
                   and o.get('priceCurrency') == currency and str(o.get('availability')).endswith('/InStock')]
        if not current or len({str(o.get('price')) for o in current}) != 1:
            continue
        o = current[0]
        path = item.get('url') or o.get('url')
        if not path or not item.get('name'):
            continue
        try:
            data = dict(title=item['name'], price=money(o.get('price')),
                        offer_url=urljoin(source, path), availability='InStock', evidence_url=source)
            for field, key in [('valid_until','priceValidUntil'),('valid_from','validFrom')]:
                if o.get(key):
                    data[field] = date.fromisoformat(o[key][:10]).isoformat()
            image = item.get('image')
            if isinstance(image,list):
                image = next(iter(image), None)
            if isinstance(image,dict):
                image = image.get('url')
            if isinstance(image,str):
                data['image'] = urljoin(source,image)
            yield data
        except (ValueError, TypeError):
            continue


def current(row):
    today = now()[:10]
    return row.get('valid_from', '0001-01-01') <= today <= row.get('valid_until', '9999-12-31')


def main():
    cfg, stores = settings()
    rows, checks = [], {}
    for name, (home, source, _) in stores.items():
        status, offers = 'read', {}
        try:
            fetch = reader(home)
            for row in extract(name, home, source, fetch, cfg['currency']):
                title = ' '.join(row['title'].split())
                if not 4 <= len(title) <= 110 or not row['offer_url'].startswith(home+'/') or not current(row):
                    continue
                image = row.get('image')
                if not image or urlsplit(image).scheme != 'https' or not urlsplit(image).hostname:
                    row.pop('image',None)
                key = (name, title.casefold(), cfg['currency'])
                row.update(title=title, provider=name, currency=cfg['currency'], source_url=source)
                if key in offers and offers[key] != row:
                    offers[key] = None
                else:
                    offers[key] = row
        except HTTPError as error:
            status = f'HTTP {error.code}'
        except Exception as error:
            status = type(error).__name__
        stamp = now()
        good = [r for r in offers.values() if r][:int(cfg['max_per_store'])] if status == 'read' else []
        for row in good:
            row['fetched_at'] = stamp
            rows.append({k:row[k] for k in cfg['fields'] if k in row})
        checks[name] = dict(checked_at=stamp, status=status, count=len(good), url=source)
        print(name, status, len(good), flush=True)
    data = ROOT / 'data'
    data.mkdir(exist_ok=True)
    path = data / 'offers.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(checks=checks, offers=rows), indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    tmp.replace(path)


if __name__ == '__main__':
    main()
