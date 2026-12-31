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
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from config import ROOT, settings

BOT = 'PlanRadar'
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


def money(value):
    if not re.fullmatch(r'\d{1,6}(\.\d{1,2})?', str(value)):
        raise ValueError('ambiguous price')
    result = Decimal(str(value))
    if result <= 0:
        raise ValueError('invalid price')
    return f'{result:.2f}'


def visible(html):
    html = re.sub(r'(?is)<(script|style|svg|noscript)\b.*?</\1>', ' ', html)
    return ' '.join(unescape(re.sub('<[^>]+>', ' ', html)).split())


def plans(home, html):
    """Require the plan name, offer and billing context together. Never parse arbitrary dollar amounts."""
    s = visible(html)
    if re.search(r'(?:€|£|CA\$|AU\$|₹)\s*\d+\.\d+\s*/mo', s):
        return
    def plan(title, sale, term, feature, *, reference=None, renewal=None, upfront=None):
        row = dict(title=title, price=money(sale), term=term, feature=feature)
        for key, value in [('reference_price',reference), ('renewal',renewal), ('upfront',upfront)]:
            if value:
                row[key] = money(value.replace(',',''))
        if Decimal(row['price']) >= Decimal(row.get('reference_price') or row['renewal']):
            raise ValueError('no confirmed saving')
        return row

    host = urlsplit(home).hostname
    if host == 'www.hostinger.com':
        for title,old,p,total,n,renew,period,cpu,ram in re.findall(
                r'\d+% off (KVM \d+) [^$]{1,175}\$ ([\d.]+) \$ ([\d.]+) /mo Choose plan Today you pay \$([\d.]+) for (\d+) months\. Renews at \$([\d.]+)/mo for (\d+) months\. Cancel anytime\. (\d+) vCPU cores? (\d+) GB RAM',s):
            if Decimal(p)*int(n)==Decimal(total) and n==period:
                yield plan(title,p,f'{n} months prepaid',f'{cpu} vCPU · {ram} GB RAM',reference=old,renewal=renew,upfront=total)
    elif host == 'www.dreamhost.com':
        for title,n,p,renew,k,cpu,ram in re.findall(
                r'(Stack \d+) [^$]{1,115}On Sale First (\d+) months at \$([\d.]+) /mo SAVE \d+% .{0,65}?Auto-renews at \$([\d.]+) /mo after (\d+) months\. (\d+) vCPU .{0,50}?(\d+) GB RAM',s):
            if n==k:
                yield plan(title,p,f'First {n} months',f'{cpu} vCPU · {ram} GB RAM',renewal=renew)
    elif host == 'www.scalahosting.com':
        for title,p,renew,cpu,ram in re.findall(
                r'\d+ % OFF (Build #\d+) Turbo-fast NVMe SSD 12 M 36 M 1 M \$ ([\d.]+) /mo Get Started \$ ([\d.]+) /mo when you renew Core Features (\d+) CPU Cores (\d+) GB RAM',s):
            annual = '"annually":{"baseprice":"'+p+'","renewalprice":"'+renew+'"}'
            if annual in html and '"billingCycle":12,"billingCycleName":"annually"' in html:
                yield plan(title,p,'Billed annually',f'{cpu} CPU cores · {ram} GB RAM',renewal=renew)
    elif host == 'www.greengeeks.com':
        for title,old,p,shown,n,renew,cpu,ram in re.findall(
                r'(Self-managed VPS \d+GB) [^$]{1,140}Special Price Save \d+% Original price: \$([\d.]+) \$([\d.]+) /month Today you pay \$([\d.]+)/mo for (\d+) months\. Renews at \$([\d.]+)/mo for the same term\. Cancel anytime\. Core Resources \D{0,5}(\d+) vCPU \D{0,5}(\d+) GB RAM',s):
            if shown==p and title.endswith(' '+ram+'GB'):
                yield plan(title,p,f'{n}-month term',f'{cpu} vCPU · {ram} GB RAM',reference=old,renewal=renew)
    elif host == 'www.inmotionhosting.com':
        # The first switcher is the default self-managed package. Ignore add-ons.
        for title,p,n,renew in re.findall(
                r'(Self-Managed VPS \d+ vCPU) You Save \d+% \$([\d.]+) /mo For (\d+) month term Renews at \$([\d.]+) /mo Select',s):
            yield plan(title,p,f'{n}-month term','Default configuration · Self-managed',renewal=renew)
    elif host == 'elevenlabs.io':
        for title,p,renew in re.findall(r'(Starter|Creator)(?: Popular)? Billed monthly \$([\d.]+) first month Then \$([\d.]+) per month',s):
            yield plan(title,p,'First month','AI voice generation',renewal=renew)
    elif host == 'www.descript.com' and 'Monthly Annual Saving' in s:
        for title,p,old in re.findall(r'(Hobbyist|Creator|Business) \$ ([\d.]+) \$ ([\d.]+) per person / month',s):
            yield plan(title,p,'Annual · per person','AI video & audio editing',reference=old)
    elif host == 'www.synthesia.io':
        for title,old,p,renew,credits in re.findall(r'(Starter) \$([\d.]+) \$([\d.]+) first month /month then \$([\d.]+) per month ([\d,]+) credits / month',s):
            if old==renew:
                yield plan(title,p,'First month',credits+' credits per month',renewal=renew)
    elif host == 'www.heygen.com':
        for title,old,p in re.findall(r'the (Creator) plan costs \$([\d.]+)/month \(or \$([\d.]+)/month if you pay annually\)',s):
            yield plan(title,p,'Billed annually','AI avatar video',reference=old)
    elif host == 'runway.com':
        for title,saved,old,p,credits in re.findall(r'(Standard|Pro|Max)(?: Credits roll over 1 mo\.)? Billed annually\. Save \$([\d.]+)/year\. [^$]{1,90}\$([\d.]+) \$([\d.]+) /month ([\d,]+) credits /mo',s):
            if (Decimal(old)-Decimal(p))*12==Decimal(saved):
                yield plan(title,p,'Billed annually',credits+' credits per month',reference=old)


def extract(name, home, source, fetch, currency):
    if currency != 'USD':
        raise ValueError('US sources only')
    for row in plans(home, fetch(source)):
        row.update(offer_url=source, evidence_url=source)
        yield row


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
                if not 2 <= len(title) <= 110 or not row['offer_url'].startswith(home+'/') or not current(row):
                    continue
                if re.search(r'clearance|closeout|last size|sold out', title, re.I):
                    continue
                row['category'] = cfg['groups'][name]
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
    if set(r['category'] for r in rows) != set(cfg['categories']):
        raise RuntimeError('Missing category. Review sources before replacing the last successful snapshot.')
    data = ROOT / 'data'
    data.mkdir(exist_ok=True)
    path = data / 'offers.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(checks=checks, offers=rows), indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    tmp.replace(path)


if __name__ == '__main__':
    main()
