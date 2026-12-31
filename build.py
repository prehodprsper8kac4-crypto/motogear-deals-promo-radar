# ::ILANG
# [TYPE:static-build][LANG:zh]
# ::RULE{从配置和官方快照生成页面 不臆测价格日期或域名}
import csv
import json
import os
import re
import shutil
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from html import escape as esc
from string import Template
from urllib.parse import urlsplit, quote
from xml.etree import ElementTree as ET
from config import settings, ROOT
from scraper import current, money

cfg, stores = settings()
src, dest = ROOT/'templates', ROOT/'site'
snapshot = json.loads((ROOT/'data/offers.json').read_text(encoding='utf8'))
base = cfg['base_url']
if base.startswith('http://localhost') and os.getenv('CF_PAGES_URL'):
    base = os.environ['CF_PAGES_URL'].rstrip('/')
brand = cfg['brand']
clock = datetime.now(timezone.utc)
cutoff = clock - timedelta(hours=int(cfg['max_age_hours']))
month = clock.strftime('%B %Y')
checks = snapshot['checks']
live = []
for row in snapshot['offers']:
    if row['provider'] not in stores or not current(row):
        continue
    home, source, _ = stores[row['provider']]
    if row['source_url'] != source or row['currency'] != cfg['currency']:
        continue
    if not all(row[k].startswith(home+'/') for k in ('offer_url','evidence_url')):
        raise ValueError('Non-official outbound URL')
    if not cutoff <= datetime.fromisoformat(row['fetched_at']) <= clock + timedelta(minutes=5):
        continue
    money(row['price'])
    live.append(row)


def slug(s):
    return re.sub('[^a-z0-9]+','-',s.lower()).strip('-')


def storepath(name):
    return '/stores/'+slug(name)+'/'


def path(r):
    return '/deals/'+slug(r['provider']+' '+r['title'])+'/'


def savings(r):
    if 'reference_price' not in r:
        return 0
    old = Decimal(money(r['reference_price']))
    return int((old-Decimal(r['price']))*100/old)


def label(r):
    return f"{r['provider']} {r['title']}"


def price(r):
    return '$'+r['price']+' USD'


def old(r):
    if not savings(r):
        return ''
    return f'<del>&#36;{r["reference_price"]}</del> <mark>−{savings(r)}%</mark>'


def time(r):
    return r['fetched_at'][:16].replace('T',' ')+' UTC'


def tmpl(file, **data):
    return Template((src/file).read_text(encoding='utf8')).substitute(**data)


def product(r):
    o = dict(price=r['price'], priceCurrency=r['currency'], url=r['offer_url'],
             seller={'@type':'Organization','name':r['provider']})
    o['@type'] = 'Offer'
    if r.get('availability'):
        o['availability'] = 'https://schema.org/'+r['availability']
    if r.get('valid_until'):
        o['priceValidUntil'] = r['valid_until']
    if r.get('valid_from'):
        o['validFrom'] = r['valid_from']
    result = {'@type':'Product','name':label(r),'url':base+path(r),'offers':o,
              'description':f"{label(r)} was listed at {price(r)} on the official store page."}
    if r.get('image'):
        result['image'] = r['image']
    return result


def listing(rows):
    return {'@type':'ItemList','itemListElement':[
        {'@type':'ListItem','position':i, 'url':base+path(r)} for i,r in enumerate(rows,1)]}


def photo(r):
    if not r.get('image'):
        return ''
    return f'<img loading="lazy" referrerpolicy="no-referrer" src="{esc(r["image"])}" alt="{esc(label(r))}" class="product-photo">'


def cards(rows):
    return '<div class="cards">'+''.join(
        f'<a href="{path(r)}">{photo(r)}<small>{esc(r["provider"])}</small><b>{esc(r["title"])}</b>'
        f'<strong>{price(r)} {old(r)}</strong><span class="stamp">{time(r)} ↗</span></a>'
        for r in rows)+'</div>' if rows else empty


def page(route, title, desc, body, graph, stamp, trail):
    url = base+route
    if url in seen:
        raise ValueError('URL collision '+url)
    seen.add(url)
    if trail:
        links = [('Home','/')]+trail
        graph.append({'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','name':n,'position':i,'item':base+p} for i,(n,p) in enumerate(links,1)]})
        crumbs = '<div class="trail">'+' / '.join(f'<a href="{p}">{esc(n)}</a>' for n,p in links)+'</div>'
    else:
        crumbs = ''
    schema = json.dumps({'@context':'https://schema.org','@graph':graph},ensure_ascii=False).replace('<', r'\u003c')
    html = tmpl('base.html', lang=cfg['locale'],brand=esc(brand),title=esc(title+' | '+month+' · '+brand),
                desc=esc(desc+' '+month+'.'),url=esc(url),base=esc(base),body=body,
                crumbs=crumbs,schema=schema,disclosure=disclosure)
    folder = dest / route.strip('/')
    folder.mkdir(exist_ok=True, parents=True)
    (folder/'index.html').write_text(html, encoding='utf8')
    node = ET.SubElement(xml,'url')
    ET.SubElement(node,'loc').text = url
    if stamp:
        ET.SubElement(node,'lastmod').text = stamp


def summary(rows):
    best = max(map(savings, rows), default=0)
    return f'Up to {best}% off' if best else ('US sale prices' if rows else 'Official sale links')


def partner(name, link):
    affiliate = stores[name][2]
    return affiliate.replace('{url}', quote(link,safe='')) if affiliate else link


if cfg['order'] == 'savings':
    live.sort(key=lambda r:(-savings(r),Decimal(r['price']),label(r)))
else:
    live.sort(key=lambda r:Decimal(r['price']))
if dest.exists():
    shutil.rmtree(dest)
dest.mkdir()
for asset in ('style.css','share.png','lid.svg'):
    shutil.copyfile(src/asset,dest/asset)
seen = set()
xml = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
empty = '<p class="empty">No confirmed prices available. Check the official store for current offers.</p>'
disclosure = ('We may earn a commission on purchases through marked partner links.' if any(v[2] for v in stores.values())
              else 'Independent price guide. Links go directly to stores. We receive no referral commission.')
ts = max((c['checked_at'] for c in checks.values() if c['status']=='read'), default=None)
storelinks = ''
for name, (home, source, aff) in stores.items():
    rows = [r for r in live if r['provider']==name]
    url = storepath(name)
    status = checks.get(name,{})
    stamp = status.get('checked_at') if status.get('status')=='read' and status.get('url')==source else None
    count = f'{len(rows)} prices' if rows else 'Official offers'
    storelinks += f'<a href="{url}">{esc(name)} ↗<span>{count}</span></a>'
    note = f'{len(rows)} confirmed US listings.' if rows else 'No confirmed prices available for this store.'
    if stamp:
        note += ' Source checked '+stamp[:16].replace('T',' ')+' UTC.'
    shop = f'<a rel="sponsored nofollow" href="{esc(partner(name,source))}">Partner link ↗</a>' if aff else ''
    body = tmpl(cfg['provider'], name=esc(name),note=note,source=esc(source),partner=shop,cards=cards(rows))
    graph = [product(r) for r in rows]
    service = {'@type':'Service','name':name+' US gear price comparison','url':base+url}
    if len(rows)>1:
        prices = sorted([r['price'] for r in rows], key=Decimal)
        service['offers'] = {'@type':'AggregateOffer','lowPrice':prices[0],'highPrice':prices[-1],
                             'offerCount':len(rows),'priceCurrency':cfg['currency'],
                             'offers':[p['offers'] for p in graph]}
    page(url, name+' · '+summary(rows), name+' motorcycle deals. '+summary(rows)+'. '+note,
         body, [service]+graph, stamp, [(name,url)])
    for r in rows:
        direct = r['offer_url']
        paid = aff and '{url}' in aff
        target = partner(name,direct) if paid else direct
        sentence = f"{label(r)} was listed at {price(r)} on the official store page."
        info = 'Checked '+time(r)+('. Price valid through '+r['valid_until'] if r.get('valid_until') else '. No end date confirmed.')
        body = tmpl(cfg['deal'],photo=photo(r),name=esc(name),model=esc(r['title']),price=price(r),old=old(r),
                    sentence=esc(sentence),target=esc(target),rel='rel="sponsored nofollow"' if paid else '',
                    source=esc(source),raw=esc(r['evidence_url']),time=esc(info))
        if paid:
            body = body.replace('View at ', 'Partner link · View at ')
        page(path(r),label(r)+' · '+price(r)+(f' · {savings(r)}% off' if savings(r) else ''),
             sentence+' '+summary([r])+'. '+info, body,[product(r)],r['fetched_at'],[(name,url),(r['title'],path(r))])

names = ', '.join(n for n in stores if any(r['provider']==n for r in live)) or ', '.join(stores)
page('/', 'Motorcycle gear deals · '+summary(live), cfg['niche'].capitalize()+'. '+summary(live)+' from '+names+'.',
     tmpl(cfg['index'], stores=storelinks,cards=cards(live)),[listing(live)],ts,[])
table = ''.join(f'<tr data-price="{r["price"]}"><td><a href="{path(r)}">{esc(label(r))}</a></td>'
                f'<td>{price(r)}</td><td>{str(savings(r))+"%" if savings(r) else "—"}</td><td>{time(r)}</td></tr>' for r in live)
page('/compare/', 'Compare riding gear · '+summary(live), ('Download US listings for ' if live else 'Check official sources for ')+names+'. '+summary(live)+'.',
     tmpl(cfg['compare'],rows=table,empty='' if live else empty),[listing(live)],ts,[('Compare','/compare/')])
with (dest/'offers.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(cfg['fields'])
    for r in live:
        writer.writerow([("'" if str(r.get(k,'')).lstrip().startswith(('=','+','-','@')) else '')+str(r.get(k,'')) for k in cfg['fields']])
ET.ElementTree(xml).write(dest/'sitemap.xml',encoding='utf-8',xml_declaration=True)
(dest/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+base+'/sitemap.xml\n',encoding='utf8')
(dest/'404.html').write_text('<title>Listing unavailable</title><h1>Listing unavailable</h1><a href="/">Current offers</a>',encoding='utf8')
print(len(live),'listings,',len(seen),'sitemap URLs,',base)
